"""Cliente HTTP e destino simulado para a suíte do Bridge."""

import pytest


class FakeBackend:
    state = "unknown"

    def __init__(self):
        self.calls = []
        self.closed = False
        self.error = None

    async def execute(self, request, *, admit):
        from virtualdrive.bridge.schemas import ReadRequest

        admit()
        self.calls.append(request)
        if self.error is not None:
            raise self.error
        if isinstance(request, ReadRequest):
            return {"ok": True, "address": request.address, "values": [300] * request.count}
        return {"ok": True, "address": request.address, "count": request.length}

    async def drain(self):
        self.closed = True


@pytest.fixture
def backend():
    return FakeBackend()


@pytest.fixture
def session_manager():
    from virtualdrive.bridge.session import SessionManager

    return SessionManager()


@pytest.fixture
def app(backend, session_manager):
    from virtualdrive.bridge.api import create_app

    return create_app(session=session_manager, backend=backend)


@pytest.fixture
def headers(session_manager):
    return {"Authorization": f"Bearer {session_manager.take_token()}"}


@pytest.fixture
def http(app, headers):
    import httpx

    return httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app),
        base_url="http://127.0.0.1",
        headers=headers,
    )


@pytest.fixture
def simulated_readiness(monkeypatch):
    from virtualdrive.bridge import tunnel

    async def ready(_url, _port, _token, report):
        report("https")
        return True

    monkeypatch.setattr(tunnel, "check_tunnel", ready)
    monkeypatch.setattr(tunnel, "CHECK_INTERVAL", 0.02)
