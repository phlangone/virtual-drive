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
                return None
            raw = response.read(RESPONSE_LIMIT + 1)
            if len(raw) > RESPONSE_LIMIT:
                return None
            payload = json.loads(raw)
            return payload if isinstance(payload, dict) else None
    except (OSError, http.client.HTTPException, ValueError, RecursionError):
        return None
    finally:
        connection.close()


async def _resolve(host):
    return await asyncio.get_running_loop().getaddrinfo(host, 443, type=socket.SOCK_STREAM)


async def check_tunnel(url, metrics_port, token):
    """Retornar a etapa com falha ou None quando todas tiverem sucesso."""
    ready = await asyncio.to_thread(
        _get_json, http.client.HTTPConnection(LOOPBACK, metrics_port, timeout=IO_TIMEOUT), "/ready",
    )
    count = ready.get("readyConnections") if ready else None
    if type(count) is not int or count < 1:
        return "conector"
    host = url.removeprefix("https://")
    try:
        async with asyncio.timeout(IO_TIMEOUT):
            if not await _resolve(host):
                return "DNS"
    except (OSError, TimeoutError):
        return "DNS"

    # HTTPSConnection usa o contexto TLS padrão, que valida a CA e o hostname.
    # A credencial só autoriza a rota de health, sem transações Modbus.
    def health():
        return _get_json(
            http.client.HTTPSConnection(host, timeout=IO_TIMEOUT, context=ssl.create_default_context()), "/api/v1/health",
            {"Authorization": f"Bearer {token}", "Cache-Control": "no-cache"},
        )

    result = await asyncio.to_thread(health)
    if (not result or result.get("ok") is not True or result.get("api_version") != "1"
            or result.get("modbus") not in ("unknown", "connected", "disconnected")):
        return "HTTPS"
    return None
