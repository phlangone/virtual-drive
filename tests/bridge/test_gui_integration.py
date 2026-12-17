"""Sessão gráfica com HTTP e Modbus reais em loopback e túnel simulado."""

import os
import socket
import sys
from functools import partial
from time import monotonic, sleep

import pytest

httpx = pytest.importorskip("httpx")
pytest.importorskip("fastapi")
if os.environ.get("VIRTUALDRIVE_TEST_GUI") == "1":
    import PySide6
else:
    pytest.importorskip("PySide6")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QSettings
from PySide6.QtWidgets import QApplication, QLineEdit, QMessageBox

from virtualdrive.bridge import service, tunnel
from virtualdrive.bridge.session import SessionManager, SessionState
from virtualdrive.bridge.status import BridgeState
from virtualdrive.ui.main_window import MainWindow

from test_tunnel import ChildFactory, URL


def wait_for(condition, timeout=8):
    deadline = monotonic() + timeout
    while not condition() and monotonic() < deadline:
        QApplication.processEvents()
        sleep(0.01)
    assert condition()


def free_port():
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        return listener.getsockname()[1]


@pytest.fixture
def window(tmp_path):
    app = QApplication.instance() or QApplication([])
    settings = QSettings(str(tmp_path / "gui.ini"), QSettings.Format.IniFormat)
    win = MainWindow(settings)
    win.show()
    win.navigation.setCurrentRow(2)
    wait_for(lambda: win.snapshot is not None)
    win.send("preset", "tcp-ready")
    wait_for(lambda: win.snapshot.preset == "tcp-ready")
    win.send("start", "tcp", ("127.0.0.1", 0, 1))
    wait_for(lambda: win.snapshot.tcp_endpoint is not None)
    try:
        yield win
    finally:
        win.close()
        wait_for(lambda: win._closed)
        app.clipboard().clear()
        app.processEvents()


def start(window, *, use_tunnel=False):
    port = free_port()
    panel = window.communication.external
    panel.set_config((port, 7200, use_tunnel, ""))
    panel.start.click()
    return port


def request(port, path, *, token=None, payload=None):
    headers = {"Authorization": f"Bearer {token}"} if token is not None else {}
    with httpx.Client(base_url=f"http://127.0.0.1:{port}/api/v1", trust_env=False, timeout=4) as client:
        if payload is None:
            return client.get(path, headers=headers)
        return client.post(path, headers=headers, json=payload)


def wait_state(window, expected):
    wait_for(lambda: window.bridge_status.state is expected)


def test_local_session_and_retranslation(window):
    port = start(window)
    wait_state(window, BridgeState.LOCAL)
    current = window.bridge_status
    assert current.url == f"http://127.0.0.1:{port}/api/v1"
    assert 7000 < current.deadline - monotonic() <= 7200
    assert current.token and current.token not in repr(current)
    assert request(port, "/health").status_code == 401
    assert request(port, "/health", token=current.token).status_code == 200
    assert request(port, "/modbus/read", token=current.token, payload={"address": 5, "count": 1}).json() == {
        "ok": True, "address": 5, "values": [0]
    }

    other_port = free_port()
    window.start_bridge()
    window.worker.submit("bridge_start", other_port, 7200, False, None)
    QApplication.processEvents()
    assert window.bridge_status is current
    with pytest.raises(httpx.ConnectError):
        request(other_port, "/health")

    window.language.setCurrentIndex(1)
    window.theme.setCurrentIndex(1)
    assert window.dark and not window.pt
    panel = window.communication.external
    assert panel.title() == "External integration — Wokwi / IoT"
    assert panel.config()[0] == port and window.bridge_status is current
    assert panel.token.echoMode() == QLineEdit.EchoMode.Password
    panel.show_token.click()
    assert panel.token.echoMode() == QLineEdit.EchoMode.Normal
    panel.copy(panel.token)
    assert QApplication.clipboard().text() == current.token
    assert request(port, "/health", token=current.token).status_code == 200

    panel.stop.click()
    assert not panel.token.text() and not panel.url.text()
    wait_state(window, BridgeState.IDLE)
    assert window.snapshot.tcp_endpoint is not None
    with pytest.raises(httpx.ConnectError):
        request(port, "/health", token=current.token)
    window.settings.sync()
    assert all(secret not in str(window.settings.value(key)) for key in window.settings.allKeys()
               for secret in (current.token, current.url))


def test_expiration_invalidates_old_token(window, monkeypatch):
    offset = [0]
    monkeypatch.setattr(service, "SessionManager", partial(SessionManager, clock=lambda: monotonic() + offset[0]))
    port = start(window)
    wait_state(window, BridgeState.LOCAL)
    previous = window.bridge_status.token
    offset[0] = 9000
    assert request(port, "/health", token=previous).status_code == 401
    wait_state(window, BridgeState.EXPIRED)
    assert not window.communication.external.token.text()
    assert window.snapshot.tcp_endpoint is not None


def test_port_unavailable_and_stopping_modbus(window):
    with socket.socket() as occupied:
        occupied.bind(("127.0.0.1", 0))
        occupied.listen()
        panel = window.communication.external
        panel.set_config((occupied.getsockname()[1], 7200, False, ""))
        panel.start.click()
        wait_state(window, BridgeState.FAILED)
        assert window.bridge_status.issue == "http_port"
        assert not panel.token.text()
    port = start(window)
    wait_state(window, BridgeState.LOCAL)
    window.communication.stop.click()
    wait_state(window, BridgeState.IDLE)
    wait_for(lambda: window.snapshot.tcp_endpoint is None)
    with pytest.raises(httpx.ConnectError):
        request(port, "/health")
    window.communication.external.start.click()
    assert window.bridge_status.issue == "modbus"


@pytest.mark.parametrize("child_mode", ["normal", "silent", "exit", "late-exit", "rate-limited"])
def test_tunnel_and_window_close(window, monkeypatch, tmp_path, child_mode, simulated_readiness):
    children = []

    def mock_tunnel(manager, port, *, binary):
        factory = ChildFactory(manager, child_mode)
        children.append(factory)
        return tunnel.QuickTunnel(manager, port, binary=sys.executable, spawn=factory)

    monkeypatch.setattr(tunnel.Path, "home", lambda: tmp_path)
    monkeypatch.setattr(tunnel, "MAX_ATTEMPTS", 1)
    monkeypatch.setattr(service, "BridgeService", partial(service.BridgeService, tunnel_factory=mock_tunnel))
    monkeypatch.setattr(QMessageBox, "question", lambda *args: QMessageBox.StandardButton.Yes)
    port = start(window, use_tunnel=True)
    if child_mode in ("normal", "late-exit"):
        wait_state(window, BridgeState.TUNNEL)
        assert window.bridge_status.url == URL + "/api/v1"
        assert "acesso HTTPS inicial confirmado" in window.communication.external.status.text()
    if child_mode in ("exit", "late-exit", "rate-limited"):
        wait_state(window, BridgeState.FAILED)
        assert window.bridge_status.issue == (
            "provisioning_rate_limit" if child_mode == "rate-limited" else "process_exited")
        if child_mode == "rate-limited":
            assert "limitou temporariamente" in window.communication.external.status.text()
            assert "HTTP 429" in window.communication.external.tunnel_details.text()
        assert not window.communication.external.token.text()
    else:
        wait_for(lambda: children and len(children[0].children) == 2)
        if child_mode == "silent":
            assert window.bridge_status.state is BridgeState.STARTING
            panel = window.communication.external
            assert not panel.start.isEnabled()
            assert panel.stop.isEnabled()
            wait_for(lambda: "tentativa 1 de 1" in panel.status.text())
            assert not panel.url.text() and not panel.token.text()
            assert window.bridge_status.deadline is None
            assert panel.stop.text() == "Cancelar"
            panel.stop.click()
            wait_state(window, BridgeState.IDLE)
        window.close()
        wait_for(lambda: window._closed)
        assert children[0].signals
        assert all(state is SessionState.REVOKED for _, state in children[0].signals)

    assert children[0].children and all(child.returncode is not None for child in children[0].children)
    with pytest.raises(httpx.ConnectError):
        request(port, "/health")



def test_cloudflared_missing(window, monkeypatch, tmp_path):
    monkeypatch.setattr(tunnel.Path, "home", lambda: tmp_path)
    monkeypatch.setattr(tunnel.shutil, "which", lambda _name: None)
    monkeypatch.setattr(QMessageBox, "question", lambda *args: QMessageBox.StandardButton.Yes)
    port = start(window, use_tunnel=True)
    wait_state(window, BridgeState.FAILED)
    assert window.bridge_status.issue == "cloudflared_missing"
    assert window.snapshot.tcp_endpoint is not None
    with pytest.raises(httpx.ConnectError):
        request(port, "/health")
