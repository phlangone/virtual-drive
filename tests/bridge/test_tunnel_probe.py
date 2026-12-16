"""Sondas de prontidão independentes, sem DNS ou HTTPS públicos."""

import asyncio
import http.client
import socket
import ssl

import pytest

pytest.importorskip("fastapi")

from virtualdrive.bridge import tunnel_probe


@pytest.mark.parametrize(("ready", "dns", "status", "body", "expected"), [
    (b'{"readyConnections":1}', True, 200, b'{"ok":true,"api_version":"1","modbus":"unknown"}', None),
    (b'{"readyConnections":0}', True, 200, b'{}', "conector"),
    (b'{"readyConnections":true}', True, 200, b'{}', "conector"),
    (b'{"readyConnections":1}', False, 200, b'{}', "DNS"),
    (b'{"readyConnections":1}', True, None, b'', "HTTPS"),
    (b'{"readyConnections":1}', True, 302, b'{}', "HTTPS"),
    (b'{"readyConnections":1}', True, 401, b'{}', "HTTPS"),
    (b'{"readyConnections":1}', True, 200, b'<html>error</html>', "HTTPS"),
    (b'{"readyConnections":1}', True, 200, b'{"ok":1,"api_version":"1","modbus":"connected"}', "HTTPS"),
    (b'{"readyConnections":1}', True, 200, b'{"ok":true,"api_version":"2","modbus":"unknown"}', "HTTPS"),
    (b'{"readyConnections":1}', True, 200, b'{"ok":true,"api_version":"1","modbus":"other"}', "HTTPS"),
    (b'{"readyConnections":1}', True, 200, b'{}' + b' ' * 4096, "HTTPS"),
])
def test_readiness_pipeline(monkeypatch, ready, dns, status, body, expected):
    class Response:
        def __init__(self, status, body):
            self.status = status
            self.body = body

        def __enter__(self):
            return self

        def __exit__(self, *_details):
            pass

        def read(self, limit):
            return self.body[:limit]

    class Connection:
        def __init__(self, path, headers, response):
            self.path = path
            self.headers = headers
            self.response = response
            self.closed = False
            connections.append(self)

        def request(self, method, path, *, headers):
            assert (method, path, headers) == ("GET", self.path, self.headers)
            if self.response.status is None:
                raise ssl.SSLCertVerificationError("certificado rejeitado")

        def getresponse(self):
            return self.response

        def close(self):
            self.closed = True

    connections = []
    host = "readiness-test.trycloudflare.com"

    def local(address, port, *, timeout):
        assert (address, port, timeout) == ("127.0.0.1", 12345, tunnel_probe.IO_TIMEOUT)
        return Connection("/ready", {}, Response(200, ready))

    async def resolve(address):
        assert address == host
        if not dns:
            raise socket.gaierror(socket.EAI_NONAME, "NXDOMAIN")
        return ["resultado DNS simulado"]

    def https(address, *, timeout, context):
        assert (address, timeout) == (host, tunnel_probe.IO_TIMEOUT)
        assert context.check_hostname and context.verify_mode == ssl.CERT_REQUIRED
        return Connection("/api/v1/health", {
            "Authorization": "Bearer probe-test", "Cache-Control": "no-cache",
        }, Response(status, body))

    monkeypatch.setattr(http.client, "HTTPConnection", local)
    monkeypatch.setattr(http.client, "HTTPSConnection", https)
    monkeypatch.setattr(tunnel_probe, "_resolve", resolve)
    assert asyncio.run(tunnel_probe.check_tunnel("https://" + host, 12345, "probe-test")) == expected
    assert len(connections) == (1 if expected in ("conector", "DNS") else 2)
    assert all(connection.closed for connection in connections)
