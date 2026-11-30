"""Controles de autenticação, tamanho, prazo, taxa e concorrência."""

import asyncio

import pytest

pytest.importorskip("fastapi")
pytest.importorskip("httpx")

from virtualdrive.bridge import security


HEALTH = "/api/v1/health"
READ = "/api/v1/modbus/read"
JSON = {"Content-Type": "application/json"}


def test_auth_and_host_before_body(http, backend, headers):
    async def must_not_read():
        raise AssertionError("O corpo não deveria ser lido.")
        yield b""

    async def scenario():
        async with http:
            for auth in ("", "Basic abc", "Bearer inválido"):
                supplied = auth.encode("latin-1")
                response = await http.post(
                    READ, content=must_not_read(), headers={**JSON, "Authorization": supplied}
                )
                assert response.status_code == 401
                assert response.headers["WWW-Authenticate"] == "Bearer"
                assert response.headers["Cache-Control"] == "no-store"
            for host in ("example.org", "localhost.evil", "localhost:", "127.0.0.1:99999"):
                response = await http.post(READ, content=must_not_read(), headers={"Host": host, **JSON})
                assert response.status_code == 422
            forwarded = await http.get(HEALTH, headers={
                "Host": "localhost:8080", "X-Forwarded-Host": "example.org",
                "X-Forwarded-For": "192.0.2.10", "Forwarded": "host=example.org",
            })
            assert forwarded.status_code == 200
            assert "Access-Control-Allow-Origin" not in forwarded.headers
            duplicate = await http.get(HEALTH, headers=[
                ("Authorization", headers["Authorization"]), ("Authorization", "Bearer outro"),
            ])
            assert duplicate.status_code == 401
            assert not backend.calls

    asyncio.run(scenario())


def test_body_size_counts_actual_bytes_with_or_without_length(http, backend):
    async def chunks(parts):
        for part in parts:
            yield part

    async def scenario():
        async with http:
            declared = await http.post(READ, content=b"x" * 4097, headers=JSON)
            assert declared.status_code == 413
            for request_headers in (JSON, {**JSON, "Content-Length": "8"}):
                streamed = await http.post(
                    READ, content=chunks([b"x" * 4095, b"xx"]), headers=request_headers
                )
                assert streamed.status_code == 413
                assert streamed.json()["error"]["code"] == "body_too_large"
            assert not backend.calls
            body = b'{"address":5,"count":1}'
            accepted = await http.post(
                READ, content=chunks([body, b" " * (4096 - len(body))]), headers=JSON
            )
            assert accepted.status_code == 200

    asyncio.run(scenario())


def test_rate_and_refill(http, backend, monkeypatch):
    async def scenario():
        async with http:
            for _ in range(20):
                assert (await http.get(HEALTH)).status_code == 200
                assert (await http.get(HEALTH, headers={"Authorization": ""})).status_code == 401
            for request_headers in ({}, {"Authorization": ""}):
                limited = await http.get(HEALTH, headers=request_headers)
                assert limited.status_code == 429
                assert limited.json()["error"]["code"] == "rate_limited"
                assert limited.headers["Retry-After"] == "1"
            now[0] += 0.125
            assert (await http.get(HEALTH)).status_code == 200
            assert (await http.get(HEALTH)).status_code == 429
            assert (await http.get(HEALTH, headers={"Authorization": ""})).status_code == 401
            assert not backend.calls

    now = [0]
    original = security.TokenBucket
    monkeypatch.setattr(security, "TokenBucket", lambda _clock: original(lambda: now[0]))
    asyncio.run(scenario())


def test_capacity_and_body_deadline(http, monkeypatch):
    async def scenario():
        entered = asyncio.Event()
        release = asyncio.Event()
        received = 0

        async def stalled_body():
            nonlocal received
            received += 1
            if received == 8:
                entered.set()
            await release.wait()
            yield b'{"address":5,"count":1}'

        async with http:
            requests = [
                asyncio.create_task(http.post(READ, headers=JSON, content=stalled_body()))
                for _ in range(8)
            ]
            try:
                await asyncio.wait_for(entered.wait(), 1)
                rejected = await http.get(HEALTH)
                assert rejected.status_code == 429
                assert rejected.json()["error"]["code"] == "busy"
                assert rejected.headers["Retry-After"] == "1"
                results = await asyncio.wait_for(asyncio.gather(*requests), 1)
                assert all(result.status_code == 422 for result in results)
                assert (await http.get(HEALTH)).status_code == 200
            finally:
                release.set()
                await asyncio.gather(*requests, return_exceptions=True)

    monkeypatch.setattr(security, "BODY_TIMEOUT", 0.25)
    asyncio.run(scenario())


@pytest.mark.parametrize(("body", "expected"), [
    (b'{"address":5,"address":6,"count":1}', 400),
    (b'{"address":5,"count":1,"extra":{"x":0,"x":1}}', 400),
    (b'{"address":5,"count":Infinity}', 400),
    ('{"address":5,"count":1}'.encode("utf-16"), 400),
])
def test_reject_ambiguous_json(http, backend, body, expected):
    async def scenario():
        async with http:
            response = await http.post(READ, content=body, headers=JSON)
            assert response.status_code == expected
            assert not backend.calls

    asyncio.run(scenario())


def test_peer_header_size_and_framing(app, http, backend, headers):
    import httpx

    async def scenario():
        transport = httpx.ASGITransport(app=app, client=("192.0.2.1", 40000))
        async with httpx.AsyncClient(transport=transport, base_url="http://127.0.0.1", headers=headers) as remote:
            rejected = await remote.get(HEALTH, headers={"X-Forwarded-For": "127.0.0.1"})
            assert rejected.status_code == 422
        async with http:
            for invalid in (
                [("Host", "127.0.0.1"), ("Host", "localhost")],
                [("Content-Type", "application/json"), ("Content-Type", "application/json")],
                [("Content-Length", "23"), ("Content-Length", "23")],
                [("Content-Length", "23"), ("Transfer-Encoding", "chunked")],
                [("Content-Encoding", "gzip")],
                [("X-Long", "x" * 8192)],
                [("X-Counter", "X")] * 65,
            ):
                response = await http.post(
                    READ, content=b'{"address":5,"count":1}', headers=invalid,
                )
                assert response.status_code == 422
            assert not backend.calls

    asyncio.run(scenario())
