"""Autenticação local, controle de admissão e leitura limitada de JSON."""

import asyncio
import json
from secrets import compare_digest
from time import monotonic

from starlette.requests import ClientDisconnect, Request
from starlette.datastructures import MutableHeaders

from .errors import BridgeError


BODY_LIMIT = 4096
BODY_TIMEOUT = 1.0
LOOPBACK = "127.0.0.1"
MAX_IN_FLIGHT = 8


class TokenBucket:
    def __init__(self, clock=monotonic):
        self.clock = clock
        self.tokens = 20.0
        self.previous = clock()

    def acquire(self):
        now = self.clock()
        self.tokens = min(20.0, self.tokens + 10.0 * (now - self.previous))
        self.previous = now
        if self.tokens < 1:
            return False
        self.tokens -= 1
        return True


class RequestGuard:
    """Aplicar os limites antes de FastAPI ler o corpo ou despachar a rota."""

    def __init__(self, app, token, clock=monotonic):
        self.app = app
        self.token = token.encode("ascii")
        self.authenticated = TokenBucket(clock)
        self.rejected = TokenBucket(clock)
        self.in_flight = 0

    def authorize(self, request):
        hosts = request.headers.getlist("host")
        host, separator, port = (hosts[0].lower() if len(hosts) == 1 else "").partition(":")
        if host not in (LOOPBACK, "localhost") or (
            separator and not (port.isascii() and port.isdecimal() and 1 <= len(port) <= 5
                               and 1 <= int(port) <= 65535)
        ):
            return "invalid_request" if self.rejected.acquire() else "rate_limited"

        values = request.headers.getlist("authorization")
        scheme, _, supplied = (values[0] if len(values) == 1 else "").partition(" ")
        if scheme.lower() != "bearer" or not compare_digest(supplied.encode("latin-1"), self.token):
            return "unauthorized" if self.rejected.acquire() else "rate_limited"
        if not self.authenticated.acquire():
            return "rate_limited"
        if self.in_flight >= MAX_IN_FLIGHT:
            return "busy"
        return None

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        error = self.authorize(Request(scope))
        if error:
            await BridgeError(error).response()(scope, receive, send)
            return

        if scope.get("query_string"):
            await BridgeError("invalid_request").response()(scope, receive, send)
            return

        started = False

        async def send_no_store(message):
            nonlocal started
            if message["type"] == "http.response.start":
                started = True
                MutableHeaders(scope=message)["Cache-Control"] = "no-store"
            await send(message)

        self.in_flight += 1
        try:
            await self.app(scope, receive, send_no_store)
        except Exception:
            if started:
                raise
            await BridgeError("internal_error").response()(scope, receive, send)
        finally:
            self.in_flight -= 1


def reject_constant(_value):
    raise ValueError("Constante fora da sintaxe JSON.")


async def read_json(request):
    media_type = request.headers.get("content-type", "").partition(";")[0].strip().lower()
    if media_type != "application/json":
        raise BridgeError("unsupported_media_type")

    length = request.headers.get("content-length")
    if length is not None:
        if not length.isascii() or not length.isdecimal():
            raise BridgeError("invalid_request")
        digits = length.lstrip("0") or "0"
        if len(digits) > len(str(BODY_LIMIT)) or int(digits) > BODY_LIMIT:
            raise BridgeError("body_too_large")

    body = bytearray()
    try:
        async with asyncio.timeout(BODY_TIMEOUT):
            async for chunk in request.stream():
                if len(body) + len(chunk) > BODY_LIMIT:
                    raise BridgeError("body_too_large")
                body.extend(chunk)
    except (ClientDisconnect, TimeoutError):
        raise BridgeError("invalid_request") from None

    try:
        return json.loads(body, parse_constant=reject_constant)
    except (ValueError, RecursionError):
        raise BridgeError("invalid_json") from None
