"""Teste do executável extraído, sem serviços externos nem credenciais nos relatórios."""

import json
import socket
import subprocess
import sys
import tempfile
from pathlib import Path
from time import monotonic, sleep
from urllib.error import HTTPError
from urllib.request import ProxyHandler, Request, build_opener

from PySide6.QtCore import QSettings
from PySide6.QtWidgets import QApplication

from virtualdrive.bridge.status import BridgeState
from virtualdrive.bridge.tunnel import CLOUDFLARED_VERSION, VERSION_LINE, bundled_cloudflared

from .main_window import MainWindow


def wait_for(app, condition, message, *, timeout=8):
    deadline = monotonic() + timeout
    while monotonic() < deadline:
        app.processEvents()
        if condition():
            return
        sleep(0.01)
    raise RuntimeError(message)


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def free_port():
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        return listener.getsockname()[1]


def port_closed(port):
    with socket.socket() as client:
        client.settimeout(0.2)
        return client.connect_ex(("127.0.0.1", port)) != 0


def fetch(base_url, route, *, token=None, payload=None):
    headers = {"Authorization": f"Bearer {token}"} if token else {}
    data = None
    if payload is not None:
        headers["Content-Type"] = "application/json"
        data = json.dumps(payload).encode("utf-8")
    request = Request(base_url + route, data=data, headers=headers)
    opener = build_opener(ProxyHandler({}))
    try:
        with opener.open(request, timeout=3) as response:
            return response.status, json.load(response)
    except HTTPError as exc:
        with exc:
            return exc.code, None


def check_cloudflared():
    binary = bundled_cloudflared()
    require(binary is not None and binary.is_file(), "cloudflared incluído não localizado.")
    result = subprocess.run([str(binary), "--version"], capture_output=True, timeout=12,
                            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    version = VERSION_LINE.fullmatch(result.stdout.strip())
    require(result.returncode == 0 and version and version[1].decode("ascii") == CLOUDFLARED_VERSION,
            "cloudflared incluído não executou --version corretamente.")


def exercise(app, window, checks, errors):
    wait = lambda condition, label: wait_for(app, lambda: errors or condition(), label)
    wait(lambda: window.snapshot is not None, "GUI sem snapshot.")
    window.workspace.start.click()
    wait(lambda: window.snapshot.frequency > 0, "A frequência não subiu com o comando da bancada.")
    window.send("hmi", "run", False)
    wait(lambda: window.snapshot.stopped, "O motor simulado não parou.")
    checks.append("GUI, ícone e partida/parada na bancada.")

    window.send("preset", "tcp-ready")
    wait(lambda: window.snapshot.preset == "tcp-ready", "Perfil TCP indisponível.")
    window.send("start", "tcp", ("127.0.0.1", 0, 1))
    wait(lambda: window.snapshot.tcp_endpoint is not None, "Modbus TCP não iniciou.")
    tcp_port = window.snapshot.tcp_endpoint.port
    port = free_port()
    panel = window.communication.external

    def start(ttl):
        panel.set_config((port, ttl, False, ""))
        panel.start.click()
        wait(lambda: window.bridge_status.state in {BridgeState.LOCAL, BridgeState.FAILED},
             "Bridge não concluiu a inicialização.")
        state = window.bridge_status
        require(state.state is BridgeState.LOCAL, f"Bridge falhou: {state.issue}")
        require(state.url == f"http://127.0.0.1:{port}/api/v1" and bool(state.token),
                "Credencial local indisponível.")
        return state

    first = start(60)
    require(fetch(first.url, "/health")[0] == 401, "O Bridge aceitou uma chamada sem token.")
    require(fetch(first.url, "/health", token=first.token)[0] == 200, "Health autenticado falhou.")
    result = fetch(first.url, "/modbus/read", token=first.token, payload={"address": 5, "count": 1})
    require(result == (200, {"ok": True, "address": 5, "values": [0]}), "Leitura Modbus falhou.")
    checks.append("Modbus TCP e Bridge HTTP em loopback, 401 sem token, health e FC03 autenticados.")

    panel.stop.click()
    wait(lambda: window.bridge_status.state is BridgeState.IDLE, "Encerramento manual falhou.")
    require(port_closed(port) and not port_closed(tcp_port), "Encerrar Bridge alterou a escuta esperada.")
    require(not panel.token.text() and not panel.url.text(), "Credenciais ainda visíveis após encerrar.")
    second = start(10)
    require(second.token != first.token and fetch(second.url, "/health", token=first.token)[0] == 401,
            "A sessão nova aceitou a credencial anterior.")
    require(fetch(second.url, "/health", token=second.token)[0] == 200, "Sessão curta indisponível.")
    wait_for(app, lambda: window.bridge_status.state is BridgeState.EXPIRED,
             "A sessão curta não expirou.", timeout=16)
    require(port_closed(port) and not port_closed(tcp_port) and not panel.token.text(),
            "Expiração não encerrou HTTP ou preservou credenciais.")
    checks.append("Encerramento manual, rejeição de credencial anterior e expiração em tempo real.")

    third = start(60)
    require(fetch(third.url, "/health", token=second.token)[0] == 401, "Token expirado tornou-se válido.")
    window.close()
    wait_for(app, lambda: window._closed, "Janela não concluiu o encerramento.")
    require(port_closed(port) and port_closed(tcp_port), "O fechamento deixou portas em escuta.")
    checks.append("Fechamento da janela com Bridge ativo e liberação das portas.")


def run_package_smoke(marker, set_app_icon):
    """Gravar um resultado que o runner possa ler mesmo em build windowed."""
    checks = []
    errors = []
    try:
        check_cloudflared()
        checks.append(f"cloudflared {CLOUDFLARED_VERSION} localizado e --version executado.")
        with tempfile.TemporaryDirectory() as temp:
            app = QApplication([sys.argv[0]])
            app.setApplicationName("VirtualDrive")
            set_app_icon(app)
            settings = QSettings(str(Path(temp) / "smoke.ini"), QSettings.Format.IniFormat)
            window = MainWindow(settings=settings)
            window.worker.error.disconnect(window.show_error)
            window.worker.error.connect(lambda _message: errors.append(True))
            window.show()
            try:
                exercise(app, window, checks, errors)
                require(not errors, "O worker da interface reportou erro.")
            finally:
                if not window._closed:
                    window.close()
                    wait_for(app, lambda: window._closed, "Falha ao encerrar a janela no smoke test.")
    except RuntimeError as exc:
        Path(marker).write_text(f"FAIL: {exc}\n" + "\n".join(checks) + "\n", encoding="utf-8")
        return 1
    except Exception as exc:
        Path(marker).write_text(f"FAIL: {type(exc).__name__}\n" + "\n".join(checks) + "\n", encoding="utf-8")
        return 1
    Path(marker).write_text("PASS: VirtualDrive extraído\n" + "\n".join(checks) + "\n", encoding="utf-8")
    return 0
