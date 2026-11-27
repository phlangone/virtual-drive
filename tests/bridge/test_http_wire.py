"""Validação do CLI e do HTTP real pelo Uvicorn/h11 em loopback."""

import asyncio
import socket
import subprocess
import sys

import pytest

pytest.importorskip("fastapi")
pytest.importorskip("httpx")

from virtualdrive.bridge.__main__ import BridgeServer
from virtualdrive.bridge.api import create_app


def test_bridge_does_not_print_token_on_failed_bind():
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        listener.listen()
        result = subprocess.run([
            sys.executable, "-m", "virtualdrive.bridge",
            "--http-port", str(listener.getsockname()[1]), "--modbus-port",
            "1502" if listener.getsockname()[1] != 1502 else "1503",
        ], capture_output=True, timeout=10)
        assert result.returncode != 0
        assert b"Token" not in result.stdout + result.stderr


def test_h11_framing_header_limits_and_shutdown(session_manager, backend, capsys, caplog):
    async def scenario():
        with socket.socket() as listener:
            listener.bind(("127.0.0.1", 0))
            port = listener.getsockname()[1]
            app = create_app(session=session_manager, backend=backend)
            server = BridgeServer(app, session_manager, port)
            serving = asyncio.create_task(server.serve(sockets=[listener]))
            try:
                async with asyncio.timeout(3):
                    while not server.started:
                        await asyncio.sleep(0.005)
                stdout = capsys.readouterr().out
                assert stdout.count("Token da sess") == 1
                token = stdout.split()[-1].encode("ascii")
                assert session_manager.take_token() is None

                async def send(raw):
                    reader, writer = await asyncio.open_connection("127.0.0.1", port)
                    try:
                        writer.write(raw)
                        await writer.drain()
                        response = await asyncio.wait_for(reader.read(), 3)
                        assert token not in response
                        return response
                    finally:
                        writer.close()
                        await writer.wait_closed()

                host = b"Host: 127.0.0.1\r\n"
                auth = b"Authorization: Bearer " + token + b"\r\n"
                close = b"Connection: close\r\n"
                health = b"GET /api/v1/health HTTP/1.1\r\n"
                post = b"POST /api/v1/modbus/read HTTP/1.1\r\n"
                json_type = b"Content-Type: application/json\r\n"
                length = b"Content-Length: 1\r\n"
                chunked = b"Transfer-Encoding: chunked\r\n"
                assert (await send(health + host + auth + close + b"\r\n")).startswith(b"HTTP/1.1 200")
                assert (await send(health + host + auth + auth + close + b"\r\n")).startswith(b"HTTP/1.1 401")
                assert (await send(health + host + host + auth + close + b"\r\n")).startswith(b"HTTP/1.1 400")
                assert (await send(post + host + auth + json_type + length
                                   + b"Content-Length: 2\r\n" + close + b"\r\n")).startswith(b"HTTP/1.1 400")
                response = await send(post + host + auth + json_type + length + chunked + close + b"\r\n0\r\n\r\n")
                assert response.startswith((b"HTTP/1.1 400", b"HTTP/1.1 422"))
                response = await send(post + host + auth + json_type + chunked + close
                                      + b"\r\n1001\r\n" + b"x" * 4097 + b"\r\n0\r\n\r\n")
                assert response.startswith(b"HTTP/1.1 413")
                oversized = b"X-Large: " + b"x" * 8200
                assert (await send(health + host + auth + oversized)).startswith(b"HTTP/1.1 400")
                assert (await send(health + host + auth + oversized
                                   + b"\r\n" + close + b"\r\n")).startswith((b"HTTP/1.1 400", b"HTTP/1.1 422"))
                idle_writers = []
                try:
                    for _ in range(server.config.limit_concurrency):
                        _, idle = await asyncio.open_connection("127.0.0.1", port)
                        idle_writers.append(idle)
                    async with asyncio.timeout(2):
                        while len(server.server_state.connections) < server.config.limit_concurrency:
                            await asyncio.sleep(0.01)
                    overloaded = await send(health + host + auth + close + b"\r\n")
                    assert overloaded.startswith(b"HTTP/1.1 503")
                finally:
                    for idle in idle_writers:
                        idle.close()
                    await asyncio.gather(*(idle.wait_closed() for idle in idle_writers))
                async with asyncio.timeout(2):
                    while server.server_state.connections:
                        await asyncio.sleep(0.01)

                reader, writer = await asyncio.open_connection("127.0.0.1", port)
                try:
                    writer.write(health + host + auth + b"\r\n")
                    await writer.drain()
                    reply = await asyncio.wait_for(reader.read(), 4)
                    assert reply.startswith(b"HTTP/1.1 200")
                finally:
                    writer.close()
                    await writer.wait_closed()

                session_manager.revoke()
                assert (await send(health + host + auth + close + b"\r\n")).startswith(b"HTTP/1.1 401")
                assert token.decode() not in caplog.text + capsys.readouterr().out
                assert not backend.calls
            finally:
                server.should_exit = True
                await asyncio.wait_for(serving, 4)
            assert backend.closed

    asyncio.run(scenario())
