"""Contratos de sucesso, validação e erros públicos."""

import asyncio

import pytest

pytest.importorskip("fastapi")
pytest.importorskip("httpx")

from virtualdrive.bridge.errors import BridgeError


def test_health_and_operations(http, backend):
    async def scenario():
        async with http:
            health = await http.get("/api/v1/health")
            assert health.json() == {"ok": True, "api_version": "1", "modbus": "unknown"}
            assert not backend.calls
            for route, body, result in (
                ("read", {"address": 5, "count": 1}, {"values": [300]}),
                ("write", {"address": 100, "value": 50}, {"count": 1}),
                ("write-multiple", {"address": 684, "values": [23, 4096]}, {"count": 2}),
            ):
                response = await http.post(f"/api/v1/modbus/{route}", json=body)
                assert response.status_code == 200
                assert response.headers["Cache-Control"] == "no-store"
                assert response.json() == {"ok": True, "address": body["address"], **result}
            assert len(backend.calls) == 3

    asyncio.run(scenario())


@pytest.mark.parametrize(("route", "body", "status"), [
    ("read", {"address": True, "count": 1}, 422),
    ("read", {"address": "5", "count": 1}, 422),
    ("read", {"address": 5.0, "count": 1}, 422),
    ("read", {"address": -1, "count": 1}, 422),
    ("read", {"address": 65536, "count": 1}, 422),
    ("read", {"address": 65535, "count": 2}, 422),
    ("read", {"address": 849, "count": 2}, 403),
    ("read", {"address": 850, "count": 1}, 403),
    ("read", {"address": 849, "count": 1}, 200),
    ("read", {"address": 0, "count": 125}, 200),
    ("read", {"address": 0, "count": 126}, 422),
    ("read", {"address": 0, "count": 0}, 422),
    ("read", {"address": 0}, 422),
    ("read", {"address": 0, "count": 1, "unit_id": 2}, 422),
    ("read", {"address": 0, "count": 1, "host": "localhost"}, 422),
    ("read", [0, 1], 422),
    ("write", {"address": 100, "value": 65535}, 200),
    ("write", {"address": 100, "value": 65536}, 422),
    ("write", {"address": 100, "value": -1}, 422),
    ("write", {"address": 100, "value": False}, 422),
    ("write", {"address": 100, "value": 0.0}, 422),
    ("write", {"address": 100, "value": "50"}, 422),
    ("write", {"address": 99, "value": 50}, 403),
    ("write-multiple", {"address": 101, "values": [1, 1]}, 403),
    ("write-multiple", {"address": 685, "values": [1, 1]}, 403),
    ("write-multiple", {"address": 684, "values": []}, 422),
    ("write-multiple", {"address": 684, "values": [1] * 124}, 422),
    ("write-multiple", {"address": 65535, "values": [1, 2]}, 422),
    ("write-multiple", {"address": 684, "values": [1]}, 200),
])
def test_validation(http, backend, route, body, status):
    async def scenario():
        async with http:
            response = await http.post(f"/api/v1/modbus/{route}", json=body)
            assert response.status_code == status
            assert len(backend.calls) == (1 if status == 200 else 0)

    asyncio.run(scenario())


def test_http_errors_and_shutdown(app, http, backend):
    async def scenario():
        async with app.router.lifespan_context(app), http:
            url = "/api/v1/modbus/read"
            cases = (
                (await http.post(url, content=b"{}"), 415, "unsupported_media_type"),
                (await http.post(url, content=b"{", headers={"Content-Type": "application/json"}), 400, "invalid_json"),
                (await http.post(url, content=b'{"address":NaN}', headers={"Content-Type": "application/json"}), 400, "invalid_json"),
                (await http.get(url), 405, "method_not_allowed"),
                (await http.get("/docs"), 404, "not_found"),
                (await http.get("/openapi.json"), 404, "not_found"),
                (await http.get("/redoc"), 404, "not_found"),
                (await http.post(f"{url}?unit_id=2", json={"address": 0, "count": 1}), 422, "invalid_request"),
            )
            for response, status, code in cases:
                assert response.status_code == status
                assert response.headers["Cache-Control"] == "no-store"
                assert response.json()["error"]["code"] == code
            assert cases[3][0].headers["Allow"] == "POST"
            assert not backend.calls
            backend.error = RuntimeError("diagnóstico privado com segredo")
            failed = await http.post(url, json={"address": 0, "count": 1})
            assert failed.status_code == 500
            assert set(failed.json()["error"]) == {"code", "message"}
            assert "segredo" not in failed.text
            backend.error = BridgeError("modbus_timeout", write_unknown=True)
            timeout = await http.post("/api/v1/modbus/write", json={"address": 100, "value": 50})
            assert timeout.status_code == 504
            assert timeout.json()["error"]["write_outcome"] == "unknown"
            assert not backend.closed
        assert backend.closed

    asyncio.run(scenario())
