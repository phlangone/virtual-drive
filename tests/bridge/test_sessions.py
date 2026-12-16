"""Prazo absoluto, revogação e limpeza da sessão, sem relógio de parede."""

import asyncio

import pytest

pytest.importorskip("fastapi")
httpx = pytest.importorskip("httpx")

from virtualdrive.bridge.session import SessionManager, SessionState


@pytest.mark.parametrize("ttl", [9, 28801, True, 10.0, "10"])
def test_ttl_range(ttl):
    with pytest.raises(ValueError):
        SessionManager(ttl)


def test_absolute_deadline_and_one_time_token():
    now = [0.0]
    session = SessionManager(10, clock=lambda: now[0])
    token = session.take_token()
    assert token and len(token) == 43
    assert session.take_token() is None
    assert not session.accepts(b"outro")
    now[0] = 9.999
    assert session.accepts(token.encode())
    now[0] = 10
    assert not session.accepts(token.encode())
    assert session.state is SessionState.EXPIRED
    session.revoke()
    assert session.state is SessionState.EXPIRED
    new_session = SessionManager(28800)
    assert new_session.take_token() != token
    assert not new_session.accepts(token.encode())


def test_revoke_idempotent_and_wakes_cleanup():
    async def scenario():
        session = SessionManager()
        waiting = asyncio.create_task(session.wait_invalidated())
        await asyncio.sleep(0)
        session.revoke()
        session.revoke()
        await asyncio.wait_for(waiting, 1)
        assert session.state is SessionState.REVOKED
        assert session.take_token() is None

    asyncio.run(scenario())


@pytest.fixture
def session_clock():
    return [0.0]


@pytest.fixture
def session_manager(session_clock):
    return SessionManager(10, clock=lambda: session_clock[0])


@pytest.mark.parametrize("reason", ["expired", "revoked"])
def test_invalidated_token_and_slow_body(app, http, backend, session_manager, session_clock, caplog, reason):
    async def scenario():
        entered = asyncio.Event()
        release = asyncio.Event()

        async def slow_body():
            entered.set()
            await release.wait()
            yield b'{"address":100,"value":50}'

        async with app.router.lifespan_context(app), http:
            health = "/api/v1/health"
            unsigned = await http.get(health, headers={"Authorization": ""})
            assert unsigned.status_code == 401
            assert (await http.get(health)).status_code == 200
            pending = asyncio.create_task(http.post(
                "/api/v1/modbus/write", headers={"Content-Type": "application/json"}, content=slow_body(),
            ))
            try:
                await asyncio.wait_for(entered.wait(), 1)
                if reason == "expired":
                    session_clock[0] = 10
                    assert session_manager.state is SessionState.EXPIRED
                else:
                    session_manager.revoke()
                release.set()
                response = await asyncio.wait_for(pending, 1)
                denied = await http.get(health)
                for result in (response, denied):
                    assert result.status_code == 401
                    assert result.json() == unsigned.json()
                    assert result.headers["WWW-Authenticate"] == "Bearer"
                    assert result.headers["Cache-Control"] == "no-store"
                assert http.headers["Authorization"].split()[1] not in caplog.text + denied.text
                assert not backend.calls and backend.closed
            finally:
                release.set()
                await asyncio.gather(pending, return_exceptions=True)

    asyncio.run(scenario())


def test_preparation_credential_can_only_access_health(backend):
    from virtualdrive.bridge.api import create_app

    async def scenario():
        now = [0]
        session = SessionManager(10, clock=lambda: now[0])
        assert session.prepare_tunnel(100)
        token = session.start_probe()
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=create_app(session=session, backend=backend)),
            base_url="http://127.0.0.1",
        ) as client:
            headers = {"Authorization": f"Bearer {token}"}
            assert (await client.get("/api/v1/health", headers=headers)).status_code == 200
            assert (await client.post("/api/v1/modbus/write", headers=headers, json={
                "address": 133, "value": 50,
            })).status_code == 401
            assert not backend.calls and session.take_token() is None

            expired = asyncio.create_task(session.wait_invalidated())
            await asyncio.sleep(0)
            now[0] = 91
            assert session.activate_tunnel() and session.deadline == 101
            assert (await client.get("/api/v1/health", headers=headers)).status_code == 401
            final_token = session.take_token()
            assert final_token != token
            now[0] = 100  # O prazo anterior já passou.
            assert session.accepts(final_token.encode())
            await asyncio.sleep(0)
            assert not expired.done()
            now[0] = 101
            assert session.state is SessionState.EXPIRED
            await asyncio.wait_for(expired, 1)

    asyncio.run(scenario())
