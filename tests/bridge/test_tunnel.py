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
    print('2026-11-27T12:00:00Z ERR credencial-ficticia', file=sys.stderr, flush=True)
    sys.exit(7)
if mode == 'rate-limited':
    print('quick tunnel provisioning failed with status 429: private-response', file=sys.stderr, flush=True)
    sys.exit(1)
if mode == 'provisioning-failed':
    print('quick tunnel provisioning failed with status 503', file=sys.stderr, flush=True)
    sys.exit(1)
if mode == 'oversized':
    print('x' * 10000, file=sys.stderr, flush=True)
if mode not in ('silent', 'oversized'):
    print('2026-11-27T12:00:00Z INF |  ' + url[:15], end='', file=sys.stderr, flush=True)
    time.sleep(0.01)
    print(url[15:] + '  |', file=sys.stderr, flush=True)
    if mode != 'missing-metrics':
        print('2026-11-27T12:00:00Z INF Starting metrics server on 127.0.0.1:23456/metrics', file=sys.stderr, flush=True)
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
        if isinstance(mode, list):
            mode = mode[len(self.calls) - 2]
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
def test_real_child_arguments_and_session_driven_shutdown(monkeypatch, reason, simulated_readiness):
    async def scenario():
        now = [0]
        manager = SessionManager(10, clock=lambda: now[0])
        token = "token-do-ambiente"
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
                now[0] = manager.deadline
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
def test_failure_revokes_and_reaps(monkeypatch, caplog, mode, url, version, reason, simulated_readiness):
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
        if mode == "exit":
            assert supervisor.failure_code == "process_exited"
            assert "credencial-ficticia" not in caplog.text
        if mode == "late-exit":
            assert announcements == [URL + "/api/v1"]
        elif mode != "duplicate":
            assert not announcements
        count = 2 if version == tunnel.CLOUDFLARED_VERSION else 1
        assert len(child.calls) == count
        assert all(process.returncode is not None for process in child.children)
        assert all(state is not SessionState.ACTIVE for _, state in child.signals)

    monkeypatch.setattr(tunnel, "MAX_ATTEMPTS", 1)
    monkeypatch.setattr(tunnel, "URL_TIMEOUT", 0.5 if mode == "silent" else 3)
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
                now[0] = manager.deadline
                assert manager.state is SessionState.EXPIRED
        finally:
            manager.revoke()
            await asyncio.wait_for(supervisor.wait(), 7)
        assert not announcements
        assert supervisor.state is tunnel.TunnelState.STOPPED
        assert all(process.returncode is not None for process in child.children)

    asyncio.run(scenario())


@pytest.mark.skipif(os.name == "nt", reason="TerminateProcess no Windows não permite ignorar o sinal.")
def test_kill_fallback(monkeypatch, simulated_readiness):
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


def test_tunnel_server_loopback_and_proxy_headers(backend, capsys, simulated_readiness):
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
                assert "acesso inicial confirmado" in presentation[0]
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


@pytest.mark.parametrize("failure", ["dns_name_not_found", "tcp_tls_failure", "connector_unavailable"])
@pytest.mark.parametrize("recovers", [True, False])
def test_retries_only_after_reaping_previous_child(monkeypatch, caplog, failure, recovers):
    async def scenario():
        now = [0]
        manager = SessionManager(10, clock=lambda: now[0])
        child = ChildFactory(manager, "normal")
        supervisor = tunnel.QuickTunnel(manager, 8123, binary=sys.executable, spawn=child)
        announced = []
        progress = []
        probes = []
        successes = 0

        async def check(url, port, token, report):
            nonlocal successes
            assert url == URL and port == 23456
            assert manager.take_token() is None
            assert manager.accepts(token.encode(), health=True)
            assert not manager.accepts(token.encode())
            assert not announced
            probes.append(token)
            if len(progress) == 1 or not recovers:
                report("dns", failure)
                return False
            successes += 1
            report("https", "tcp_tls_failure" if successes == 2 else "")
            return successes != 2

        def attempt(status):
            if status.stage != "requesting" or status.issue:
                return
            current, total = status.attempt, status.total_attempts
            assert all(p.returncode is not None for p in child.children)
            if probes:
                assert not manager.accepts(probes[-1].encode(), health=True)
            progress.append((current, total))
            now[0] = 10 + current  # A preparação pode durar mais que o TTL configurado.

        def announce(url):
            announced.append(url)
            assert manager.deadline == now[0] + 10
            assert not manager.accepts(probes[-1].encode(), health=True)
            assert manager.accepts(manager.take_token().encode())
            manager.revoke()

        monkeypatch.setattr(tunnel, "check_tunnel", check)
        supervisor.start(announce, progress=attempt)
        await asyncio.wait_for(supervisor.wait(), 8)
        assert progress == [(1, 2), (2, 2)]
        assert all(p.returncode is not None for p in child.children)
        assert len(set(probes)) == 2
        assert all(token not in caplog.text for token in probes)
        assert manager.state is SessionState.REVOKED
        if recovers:
            assert successes == 5  # Um sucesso, uma falha e três sucessos seguidos.
            assert announced == [URL + "/api/v1"]
            assert supervisor.state is tunnel.TunnelState.STOPPED
        else:
            assert not announced
            assert supervisor.failure_code == "availability_timeout"
            assert supervisor.progress.issue == failure

    monkeypatch.setattr(tunnel, "MAX_ATTEMPTS", 2)
    monkeypatch.setattr(tunnel, "AVAILABILITY_TIMEOUT", 0.35)
    monkeypatch.setattr(tunnel, "RETRY_INTERVAL", 0.01)
    monkeypatch.setattr(tunnel, "CHECK_INTERVAL", 0.02)
    asyncio.run(scenario())


@pytest.mark.parametrize("between_attempts", [True, False])
def test_cancel_preparing_tunnel(monkeypatch, between_attempts):
    async def scenario():
        manager = SessionManager()
        child = ChildFactory(manager, "normal")
        supervisor = tunnel.QuickTunnel(manager, 8123, binary=sys.executable, spawn=child)
        probing = asyncio.Event()

        async def check(_url, _port, _token, report):
            probing.set()
            if not between_attempts:
                await asyncio.Event().wait()
            report("dns", "dns_name_not_found")
            return False

        monkeypatch.setattr(tunnel, "check_tunnel", check)
        supervisor.start(lambda _url: pytest.fail("Credenciais liberadas antes da prontidão."))
        async with asyncio.timeout(5):
            await probing.wait()
            if between_attempts:
                await child.children[-1].wait()
            manager.revoke()
            await supervisor.wait()
        assert len(child.children) == 2
        assert all(p.returncode is not None for p in child.children)
        assert supervisor.state is tunnel.TunnelState.STOPPED

    monkeypatch.setattr(tunnel, "AVAILABILITY_TIMEOUT", 0.35)
    asyncio.run(scenario())


@pytest.mark.parametrize("stage", ["dns", "https"])
def test_slow_public_availability_keeps_original_child(monkeypatch, stage):
    async def scenario():
        now = [0.0]
        manager = SessionManager(10, clock=lambda: now[0])
        child = ChildFactory(manager, "normal")
        supervisor = tunnel.QuickTunnel(manager, 8123, binary=sys.executable, spawn=child)
        announcings = []
        samples = []
        statuses = []
        first_failure = asyncio.Event()
        available = asyncio.Event()

        async def check(_url, _port, token, report):
            assert manager.accepts(token.encode(), health=True)
            if not available.is_set():
                report(stage, "dns_name_not_found" if stage == "dns" else "tcp_tls_failure")
                first_failure.set()
                return False
            report("https")
            samples.append(token)
            return True

        def announce(url):
            announcings.append(url)
            assert manager.deadline == 55
            manager.revoke()

        monkeypatch.setattr(tunnel, "check_tunnel", check)
        monkeypatch.setattr(tunnel, "monotonic", lambda: now[0])
        supervisor.start(announce, progress=statuses.append)
        await asyncio.wait_for(first_failure.wait(), 4)
        now[0] = 45
        # Ultrapassar também a janela de URL no loop, com prazos reduzidos.
        await asyncio.sleep(tunnel.URL_TIMEOUT + 0.01)
        assert supervisor.state is tunnel.TunnelState.STARTING
        assert len(child.children) == 2 and child.children[-1].returncode is None
        assert manager.take_token() is None and not announcings
        available.set()
        await asyncio.wait_for(supervisor.wait(), 4)
        assert announcings == [URL + "/api/v1"]
        assert len(samples) == 3 and len(set(samples)) == 1
        assert len(child.children) == 2
        assert supervisor.progress.url_at == 0
        assert supervisor.progress.dns_at == (45 if stage == "dns" else 0)
        assert supervisor.progress.https_at == supervisor.progress.ready_at == 45
        assert all(process.returncode is not None for process in child.children)

    monkeypatch.setattr(tunnel, "URL_TIMEOUT", 0.5)
    monkeypatch.setattr(tunnel, "AVAILABILITY_TIMEOUT", 3)
    monkeypatch.setattr(tunnel, "CHECK_INTERVAL", 0.015)
    asyncio.run(scenario())


@pytest.mark.parametrize(("mode", "issue", "expected_children"), [
    ("rate-limited", "provisioning_rate_limit", 2),
    ("provisioning-failed", "provisioning_failed", 3),
    ("missing-metrics", "tunnel_metrics", 3),
    ("silent", "tunnel_url", 2),
])
def test_preparation_diagnostics(monkeypatch, caplog, mode, issue, expected_children):
    async def scenario():
        manager = SessionManager()
        child = ChildFactory(manager, mode)
        supervisor = tunnel.QuickTunnel(manager, 8123, binary=sys.executable, spawn=child)
        supervisor.start(lambda _: pytest.fail("Sessão não deveria ficar disponível."))
        await asyncio.wait_for(supervisor.wait(), 5)
        assert supervisor.failure_code == issue
        assert supervisor.progress.issue == issue
        if mode == "rate-limited":
            assert supervisor.progress.http_status == 429
            assert "private-response" not in caplog.text + supervisor.reason
        assert manager.state is SessionState.REVOKED
        assert len(child.children) == expected_children
        assert all(process.returncode is not None for process in child.children)

    monkeypatch.setattr(tunnel, "URL_TIMEOUT", 0.5)
    monkeypatch.setattr(tunnel, "AVAILABILITY_TIMEOUT", 0.2)
    monkeypatch.setattr(tunnel, "RETRY_INTERVAL", 0)
    asyncio.run(scenario())


def test_global_preparation_deadline(monkeypatch):
    async def scenario():
        manager = SessionManager()
        child = ChildFactory(manager, "normal")
        supervisor = tunnel.QuickTunnel(manager, 8123, binary=sys.executable, spawn=child)

        async def check(_url, _port, _token, report):
            report("dns", "dns_name_not_found")
            await asyncio.Event().wait()

        monkeypatch.setattr(tunnel, "check_tunnel", check)
        supervisor.start(lambda _: pytest.fail("Sessão não deveria ficar disponível."))
        await asyncio.wait_for(supervisor.wait(), 5)
        assert supervisor.failure_code == "global_timeout"
        assert supervisor.progress.issue == "dns_name_not_found"
        assert len(child.children) == 2
        assert all(process.returncode is not None for process in child.children)
        assert manager.state in (SessionState.EXPIRED, SessionState.REVOKED)

    monkeypatch.setattr(tunnel, "PREPARATION_TIMEOUT", 0.6)
    asyncio.run(scenario())


def test_recovers_after_child_exits_before_validation(monkeypatch, simulated_readiness):
    async def scenario():
        manager = SessionManager()
        child = ChildFactory(manager, ["exit", "normal"])
        supervisor = tunnel.QuickTunnel(manager, 8123, binary=sys.executable, spawn=child)
        announced = []

        def announce(url):
            assert child.children[1].returncode is not None
            announced.append(url)
            manager.revoke()

        supervisor.start(announce)
        await asyncio.wait_for(supervisor.wait(), 5)
        assert announced == [URL + "/api/v1"]
        assert len(child.children) == 3
        assert all(process.returncode is not None for process in child.children)

    monkeypatch.setattr(tunnel, "RETRY_INTERVAL", 0)
    asyncio.run(scenario())
