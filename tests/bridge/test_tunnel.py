"""Supervisão com processos locais e proxy simulado, sem acesso externo."""

import asyncio
import os
import socket
import sys

import pytest

pytest.importorskip("fastapi")
httpx = pytest.importorskip("httpx")

from virtualdrive.bridge.__main__ import BridgeServer
from virtualdrive.bridge.api import create_app
from virtualdrive.bridge.session import SessionManager, SessionState
from virtualdrive.bridge import tunnel


URL = "https://example-bridge.trycloudflare.com"
CHILD = """\
import signal
import sys
import time

mode, url, version = sys.argv[1:]
if mode == '--version':
    print('cloudflared version ' + version + ' (built local)', flush=True)
    sys.exit(0)
if mode == 'kill':
    signal.signal(signal.SIGTERM, signal.SIG_IGN)
if mode == 'exit':
    sys.exit(7)
if mode == 'oversized':
    print('x' * 10000, file=sys.stderr, flush=True)
if mode not in ('silent', 'oversized'):
    print('2026-11-27T12:00:00Z INF |  ' + url[:15], end='', file=sys.stderr, flush=True)
    time.sleep(0.01)
    print(url[15:] + '  |', file=sys.stderr, flush=True)
    if mode == 'duplicate':
        print('|  ' + url + '  |', flush=True)
    if mode == 'late-exit':
        time.sleep(0.4)
        sys.exit(7)
time.sleep(60)
"""


class ChildFactory:
    def __init__(self, manager, mode, url=URL, version=tunnel.CLOUDFLARED_VERSION):
        self.manager = manager
        self.mode = mode
        self.url = url
        self.version = version
        self.calls = []
        self.children = []
        self.signals = []

    async def __call__(self, binary, command, *args, **options):
        self.calls.append((binary, command, args, options))
        mode = "--version" if command == "--version" else self.mode
        child = await asyncio.create_subprocess_exec(
            sys.executable, "-c", CHILD, mode, self.url, self.version, **options,
        )
        self.children.append(child)
        if command != "--version":
            for action in ("terminate", "kill"):
                previous = getattr(child, action)

                def record(action=action, previous=previous):
                    self.signals.append((action, self.manager.state))
                    previous()

                setattr(child, action, record)
        return child


@pytest.fixture(autouse=True)
def isolated_config(monkeypatch, tmp_path):
    monkeypatch.setattr(tunnel.Path, "home", lambda: tmp_path)


def test_default_config_conflict(tmp_path):
    config = tmp_path / ".cloudflared" / "config.yaml"
    config.parent.mkdir()
    config.write_text("tunnel: existing", encoding="ascii")
    with pytest.raises(tunnel.TunnelError, match="configuração padrão"):
        tunnel.check_default_config(tmp_path)
    assert config.read_text(encoding="ascii") == "tunnel: existing"


@pytest.mark.parametrize("reason", ["revoke", "expire"])
def test_real_child_arguments_and_session_driven_shutdown(monkeypatch, reason):
    async def scenario():
        now = [0]
        manager = SessionManager(10, clock=lambda: now[0])
        token = manager.take_token()
        monkeypatch.setenv("TUNNEL_TOKEN", token)
        child = ChildFactory(manager, "normal")
        supervisor = tunnel.QuickTunnel(manager, 8123, binary=sys.executable, spawn=child)
        assert not child.calls
        announced = []
        ready = asyncio.Event()

        def announce(url):
            announced.append(url)
            ready.set()

        supervisor.start(announce)
        try:
            await asyncio.wait_for(ready.wait(), 4)
            assert supervisor.state is tunnel.TunnelState.RUNNING
            assert announced == [URL + "/api/v1"]
            assert [call[1] for call in child.calls] == ["--version", "tunnel"]
            _, _, args, options = child.calls[-1]
            assert args[args.index("--url") + 1] == "http://127.0.0.1:8123"
            assert args[args.index("--http-host-header") + 1] == "127.0.0.1:8123"
            assert args[args.index("--metrics") + 1] == "127.0.0.1:0"
            assert "--no-autoupdate" in args
            assert token not in str(child.calls)
            assert "TUNNEL_TOKEN" not in options["env"]
            if reason == "expire":
                now[0] = 10
                assert manager.state is SessionState.EXPIRED
        finally:
            if reason == "revoke" or manager.state is SessionState.ACTIVE:
                manager.revoke()
            await asyncio.wait_for(supervisor.wait(), 7)
        assert supervisor.state is tunnel.TunnelState.STOPPED
        assert all(state is not SessionState.ACTIVE for _, state in child.signals)
        assert all(process.returncode is not None for process in child.children)
        with pytest.raises(RuntimeError):
            supervisor.start(announce)

    asyncio.run(scenario())


@pytest.mark.parametrize(("mode", "url", "version", "reason"), [
    ("silent", URL, tunnel.CLOUDFLARED_VERSION, "Tempo limite"),
    ("exit", URL, tunnel.CLOUDFLARED_VERSION, "inesperadamente"),
    ("duplicate", URL, tunnel.CLOUDFLARED_VERSION, "duplicada"),
    ("oversized", URL, tunnel.CLOUDFLARED_VERSION, "saída"),
    ("normal", URL + ".invalid", tunnel.CLOUDFLARED_VERSION, "inválida"),
    ("normal", URL + ":443", tunnel.CLOUDFLARED_VERSION, "inválida"),
    ("normal", URL + "/api/v1?x=1", tunnel.CLOUDFLARED_VERSION, "inválida"),
    ("normal", URL, "2000.1.1", "Instale"),
    ("late-exit", URL, tunnel.CLOUDFLARED_VERSION, "inesperadamente"),
])
def test_failure_revokes_and_reaps(monkeypatch, mode, url, version, reason):
    async def scenario():
        manager = SessionManager()
        child = ChildFactory(manager, mode, url, version)
        supervisor = tunnel.QuickTunnel(manager, 8123, binary=sys.executable, spawn=child)
        announcements = []
        supervisor.start(announcements.append)
        await asyncio.wait_for(supervisor.wait(), 8)
        assert supervisor.state is tunnel.TunnelState.FAILED
        assert manager.state is SessionState.REVOKED
        assert reason in supervisor.reason
        if mode == "late-exit":
            assert announcements == [URL + "/api/v1"]
        elif mode != "duplicate":
            assert not announcements
        count = 2 if version == tunnel.CLOUDFLARED_VERSION else 1
        assert len(child.calls) == count
        assert all(process.returncode is not None for process in child.children)
        assert all(state is not SessionState.ACTIVE for _, state in child.signals)

    monkeypatch.setattr(tunnel, "START_TIMEOUT", 0.5 if mode == "silent" else 3)
    asyncio.run(scenario())


@pytest.mark.parametrize("reason", ["revoked", "expired"])
def test_invalidation_before_url(reason):
    async def scenario():
        now = [0]
        manager = SessionManager(10, clock=lambda: now[0])
        child = ChildFactory(manager, "silent")
        supervisor = tunnel.QuickTunnel(manager, 8123, binary=sys.executable, spawn=child)
        announcements = []
        supervisor.start(announcements.append)
        try:
            async with asyncio.timeout(4):
                while len(child.children) < 2:
                    await asyncio.sleep(0.01)
            if reason == "expired":
                now[0] = 10
                assert manager.state is SessionState.EXPIRED
        finally:
            manager.revoke()
            await asyncio.wait_for(supervisor.wait(), 7)
        assert not announcements
        assert supervisor.state is tunnel.TunnelState.STOPPED
        assert all(process.returncode is not None for process in child.children)

    asyncio.run(scenario())


@pytest.mark.skipif(os.name == "nt", reason="TerminateProcess no Windows não permite ignorar o sinal.")
def test_kill_fallback(monkeypatch):
    async def scenario():
        manager = SessionManager()
        child = ChildFactory(manager, "kill")
        supervisor = tunnel.QuickTunnel(manager, 8123, binary=sys.executable, spawn=child)
        ready = asyncio.Event()
        supervisor.start(lambda _url: ready.set())
        try:
            await asyncio.wait_for(ready.wait(), 4)
        finally:
            manager.revoke()
            await asyncio.wait_for(supervisor.wait(), 7)
        assert child.signals == [("terminate", SessionState.REVOKED), ("kill", SessionState.REVOKED)]
        assert all(process.returncode is not None for process in child.children)

    monkeypatch.setattr(tunnel, "STOP_TIMEOUT", 0.4)
    asyncio.run(scenario())


def test_tunnel_server_loopback_and_proxy_headers(backend, capsys):
    async def scenario():
        manager = SessionManager()
        child = ChildFactory(manager, "normal")
        with socket.socket() as listener:
            listener.bind(("127.0.0.1", 0))
            port = listener.getsockname()[1]
            supervisor = tunnel.QuickTunnel(manager, port, binary=sys.executable, spawn=child)
            app = create_app(session=manager, backend=backend, no_transform=True)
            server = BridgeServer(app, manager, port, tunnel=supervisor)
            server_task = asyncio.create_task(server.serve(sockets=[listener]))
            try:
                async with asyncio.timeout(5):
                    while supervisor.state is not tunnel.TunnelState.RUNNING:
                        await asyncio.sleep(0.01)
                assert server.started and server.config.host == "127.0.0.1"
                assert not server.config.proxy_headers
                presentation = capsys.readouterr().out.splitlines()
                assert len(presentation) == 2
                assert presentation[0].endswith(URL + "/api/v1")
                assert "não verificada" in presentation[0]
                token = presentation[1].split()[-1]

                async with httpx.AsyncClient(base_url=f"http://127.0.0.1:{port}", trust_env=False) as proxy:
                    route = "/api/v1/health"
                    external = {"Host": "example-bridge.trycloudflare.com", "Authorization": f"Bearer {token}",
                                "X-Forwarded-For": "192.0.2.1"}
                    assert (await proxy.get(route, headers=external)).status_code == 422
                    assert (await proxy.get(route)).status_code == 401
                    external["Host"] = f"127.0.0.1:{port}"
                    accepted = await proxy.get(route, headers=external)
                    assert accepted.status_code == 200
                    assert accepted.headers["Cache-Control"] == "no-store, no-transform"
                    assert int(accepted.headers["Content-Length"]) == len(accepted.content)
                    assert not backend.calls
                    manager.revoke()
                    await asyncio.wait_for(supervisor.wait(), 7)
                    assert (await proxy.get(route, headers=external)).status_code == 401
            finally:
                server.should_exit = True
                await asyncio.wait_for(server_task, 8)
            assert backend.closed and all(proc.returncode is not None for proc in child.children)

    asyncio.run(scenario())


def test_revoked_session_never_spawns():
    async def scenario():
        manager = SessionManager()
        manager.revoke()
        child = ChildFactory(manager, "silent")
        supervisor = tunnel.QuickTunnel(manager, 8123, binary=sys.executable, spawn=child)
        supervisor.start(lambda _url: pytest.fail("A URL não deve ser anunciada."))
        await supervisor.wait()
        assert not child.calls and supervisor.state is tunnel.TunnelState.STOPPED

    asyncio.run(scenario())


def test_portable_cloudflared_resolves_relative_to_launcher(monkeypatch, tmp_path):
    from types import SimpleNamespace

    root = tmp_path / "pasta extraída"
    launcher = root / "VirtualDrive.exe"
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(tunnel, "sys", SimpleNamespace(platform="win32", frozen=True, executable=str(launcher)))
    assert tunnel.bundled_cloudflared() == root / "tools" / "cloudflared.exe"
    monkeypatch.setattr(tunnel.sys, "frozen", False)
    assert tunnel.bundled_cloudflared() is None
