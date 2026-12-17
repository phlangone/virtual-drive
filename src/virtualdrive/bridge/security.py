"""Autenticação local, controle de admissão e leitura limitada de JSON."""

import asyncio
import json
from time import monotonic

from starlette.requests import ClientDisconnect, Request
from starlette.datastructures import MutableHeaders

from .errors import BridgeError


HEADER_LIMIT = 8192
HEADER_COUNT = 64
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

    def __init__(self, app, session, clock=monotonic, *, no_transform=False):
        self.app = app
        self.session = session
        self.cache_control = "no-store, no-transform" if no_transform else "no-store"
        self.authenticated = TokenBucket(clock)
        self.rejected = TokenBucket(clock)
        self.in_flight = 0

    def authorize(self, request):
        headers = request.scope["headers"]
        peer = request.client
        if (peer is not None and peer.host != LOOPBACK) or len(headers) > HEADER_COUNT or (
            sum(len(name) + len(value) + 4 for name, value in headers) > HEADER_LIMIT
        ):
            return "invalid_request" if self.rejected.acquire() else "rate_limited"

        hosts = request.headers.getlist("host")
        host, separator, port = (hosts[0].lower() if len(hosts) == 1 else "").partition(":")
        if host not in (LOOPBACK, "localhost") or (
            separator and not (port.isascii() and port.isdecimal() and 1 <= len(port) <= 5
                               and 1 <= int(port) <= 65535)
        ):
            return "invalid_request" if self.rejected.acquire() else "rate_limited"

        values = request.headers.getlist("authorization")
        scheme, _, supplied = (values[0] if len(values) == 1 else "").partition(" ")
        health = request.method == "GET" and request.scope["path"] == "/api/v1/health"
        if scheme.lower() != "bearer" or not self.session.accepts(supplied.encode("latin-1"), health=health):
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

        started = False

        async def send_no_store(message):
            nonlocal started
            if message["type"] == "http.response.start":
                started = True
                MutableHeaders(scope=message)["Cache-Control"] = self.cache_control
            await send(message)

        request = Request(scope)
        error = self.authorize(request)
        if error:
            await BridgeError(error).response()(scope, receive, send_no_store)
            return

        if scope.get("query_string") or not valid_framing(request):
            await BridgeError("invalid_request").response()(scope, receive, send_no_store)
            return

        self.in_flight += 1
        try:
            await self.app(scope, receive, send_no_store)
        except Exception:
            if started:
                raise
            await BridgeError("internal_error").response()(scope, receive, send_no_store)
        finally:
            self.in_flight -= 1


def valid_framing(request):
    headers = request.headers
    if any(len(headers.getlist(name)) > 1 for name in (
        "content-type", "content-length", "transfer-encoding", "content-encoding",
    )):
        return False
    if "content-encoding" in headers:
        return False
    if "transfer-encoding" in headers and (
        headers["transfer-encoding"].lower() != "chunked" or "content-length" in headers
    ):
        return False
    if request.method == "GET":
        return "transfer-encoding" not in headers and headers.get("content-length", "0") == "0"
    return True


def unique_object(pairs):
    result = {}
    for name, value in pairs:
        if name in result:
            raise ValueError("Chave JSON duplicada.")
        result[name] = value
    return result


def reject_constant(_value):
    raise ValueError("Constante fora da sintaxe JSON.")


async def read_json(request):
    media_type, _, charset = request.headers.get("content-type", "").lower().partition(";")
    if media_type.strip() != "application/json" or charset.strip() not in (
        "", "charset=utf-8", 'charset="utf-8"',
    ):
        raise BridgeError("unsupported_media_type")

    length = request.headers.get("content-length")
    expected_length = None
    if length is not None:
        if not length.isascii() or not length.isdecimal():
            raise BridgeError("invalid_request")
        digits = length.lstrip("0") or "0"
        if len(digits) > len(str(BODY_LIMIT)) or int(digits) > BODY_LIMIT:
            raise BridgeError("body_too_large")
        expected_length = int(digits)

    body = bytearray()
    try:
        async with asyncio.timeout(BODY_TIMEOUT):
            async for chunk in request.stream():
                if len(body) + len(chunk) > BODY_LIMIT:
                    raise BridgeError("body_too_large")
                body.extend(chunk)
    except (ClientDisconnect, TimeoutError):
        raise BridgeError("invalid_request") from None

    if expected_length is not None and expected_length != len(body):
        raise BridgeError("invalid_request")
    try:
        return json.loads(body.decode("utf-8"), parse_constant=reject_constant, object_pairs_hook=unique_object)
    except (ValueError, RecursionError):
        raise BridgeError("invalid_json") from None
