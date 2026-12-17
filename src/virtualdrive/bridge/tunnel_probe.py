"""Sondas do conector local e da rota HTTPS pública."""

import asyncio
import http.client
import json
import socket
import ssl

from .security import LOOPBACK


IO_TIMEOUT = 3
RESPONSE_LIMIT = 4096


def _get_json(connection, path, headers=None):
    """Ler uma resposta pequena, sem seguir redirecionamentos."""
    try:
        connection.request("GET", path, headers=headers or {})
        with connection.getresponse() as response:
            if response.status != 200:
                return response.status, None
            raw = response.read(RESPONSE_LIMIT + 1)
    except http.client.RemoteDisconnected:
        raise
    except http.client.HTTPException:
        return None, None
    finally:
        connection.close()
    if len(raw) > RESPONSE_LIMIT:
        return 200, None
    try:
        payload = json.loads(raw)
    except (ValueError, RecursionError):
        return 200, None
    return 200, payload if isinstance(payload, dict) else None


async def _resolve(host):
    return await asyncio.get_running_loop().getaddrinfo(host, 443, type=socket.SOCK_STREAM)


async def check_tunnel(url, metrics_port, token, report):
    """Executar uma sonda e informar somente etapas e códigos sanitizados."""
    try:
        _, ready = await asyncio.to_thread(
            _get_json, http.client.HTTPConnection(LOOPBACK, metrics_port, timeout=IO_TIMEOUT), "/ready",
        )
    except OSError:
        ready = None
    count = ready.get("readyConnections") if ready else None
    if type(count) is not int or count < 1:
        report("connector", "connector_unavailable")
        return False
    report("dns")
    host = url.removeprefix("https://")
    try:
        async with asyncio.timeout(IO_TIMEOUT):
            if not await _resolve(host):
                report("dns", "dns_failure")
                return False
    except socket.gaierror as exc:
        # getaddrinfo não fornece o RCODE. EAI_NONAME/WSAHOST_NOT_FOUND
        # indicam nome não encontrado (compatível com NXDOMAIN).
        issue = "dns_name_not_found" if exc.errno in (socket.EAI_NONAME, 11001) else "dns_failure"
        report("dns", issue)
        return False
    except (OSError, TimeoutError):
        report("dns", "dns_failure")
        return False

    report("https")

    def health():
        connection = http.client.HTTPSConnection(host, timeout=IO_TIMEOUT, context=ssl.create_default_context())
        return _get_json(connection, "/api/v1/health",
                         {"Authorization": f"Bearer {token}", "Cache-Control": "no-cache"})

    try:
        status, result = await asyncio.to_thread(health)
    except OSError:
        report("https", "tcp_tls_failure")
        return False
    if status in (401, 403):
        report("https", "health_authentication", status)
        return False
    if (status != 200 or not result or result.get("ok") is not True or result.get("api_version") != "1"
            or result.get("modbus") not in ("unknown", "connected", "disconnected")):
        report("https", "health_response", status)
        return False
    return True
