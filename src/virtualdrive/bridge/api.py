"""Aplicação HTTP v1 independente do modelo e da interface gráfica."""

import asyncio
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from pydantic import ValidationError
from starlette.exceptions import HTTPException

from .errors import BridgeError
from .modbus_client import ModbusBridgeClient
from .schemas import ReadRequest, WriteMultipleRequest, WriteRequest
from .security import RequestGuard, read_json
from .session import SessionManager


def create_app(*, session=None, modbus_port=1502, backend=None, no_transform=False):
    """Criar uma sessão HTTP com um destino Modbus local fixo."""
    session = session if session is not None else SessionManager()
    client = backend if backend is not None else ModbusBridgeClient(modbus_port)

    async def drain_session():
        await session.wait_invalidated()
        await client.drain()

    @asynccontextmanager
    async def lifespan(_app):
        cleanup = asyncio.create_task(drain_session())
        try:
            yield
        finally:
            session.revoke()
            await cleanup

    app = FastAPI(
        lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None,
        redirect_slashes=False,
    )
    app.add_middleware(RequestGuard, session=session, no_transform=no_transform)

    @app.exception_handler(BridgeError)
    async def bridge_error(_request, exc):
        return exc.response()

    @app.exception_handler(HTTPException)
    async def routing_error(_request, exc):
        code = {404: "not_found", 405: "method_not_allowed"}.get(exc.status_code, "internal_error")
        return BridgeError(code).response(exc.headers)

    async def execute(request, schema):
        payload = await read_json(request)
        session.require_active()
        try:
            operation = schema.model_validate(payload)
        except ValidationError:
            raise BridgeError("invalid_request") from None
        operation.check_scope()
        return await client.execute(operation, admit=session.require_active)

    @app.get("/api/v1/health")
    async def health():
        session.require_active()
        return {"ok": True, "api_version": "1", "modbus": client.state}

    @app.post("/api/v1/modbus/read")
    async def read(request: Request):
        return await execute(request, ReadRequest)

    @app.post("/api/v1/modbus/write")
    async def write(request: Request):
        return await execute(request, WriteRequest)

    @app.post("/api/v1/modbus/write-multiple")
    async def write_multiple(request: Request):
        return await execute(request, WriteMultipleRequest)

    return app
