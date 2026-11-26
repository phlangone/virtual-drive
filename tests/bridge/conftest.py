"""Cliente HTTP e destino simulado para a suíte do Bridge."""

import pytest


TOKEN = "token-de-teste"


class FakeBackend:
    state = "unknown"

    def __init__(self):
        self.calls = []
        self.closed = False
        self.error = None

    async def execute(self, request):
        from virtualdrive.bridge.schemas import ReadRequest

        self.calls.append(request)
        if self.error is not None:
            raise self.error
        if isinstance(request, ReadRequest):
            return {"ok": True, "address": request.address, "values": [300] * request.count}
        return {"ok": True, "address": request.address, "count": request.length}

    def close(self):
        self.closed = True


@pytest.fixture
def backend():
    return FakeBackend()


@pytest.fixture
def app(backend):
    from virtualdrive.bridge.api import create_app

    return create_app(token=TOKEN, backend=backend)


@pytest.fixture
def headers():
    return {"Authorization": f"Bearer {TOKEN}"}


@pytest.fixture
def http(app, headers):
    import httpx

    return httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app),
        base_url="http://127.0.0.1",
        headers=headers,
    )
