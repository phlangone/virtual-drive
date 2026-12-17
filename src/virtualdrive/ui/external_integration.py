"""Controles da integração externa, consumindo apenas estados do worker."""

from math import ceil
from time import monotonic

from PySide6.QtCore import Qt, QTime, QTimer
from PySide6.QtWidgets import (
    QApplication, QCheckBox, QComboBox, QFileDialog, QFormLayout, QGroupBox,
    QHBoxLayout, QLabel, QLineEdit, QPushButton, QSpinBox, QTimeEdit, QWidget,
)

from virtualdrive.bridge.status import BridgeState, DEFAULT_TTL, MAX_TTL, MIN_TTL


BUSY = {BridgeState.STARTING, BridgeState.LOCAL, BridgeState.TUNNEL, BridgeState.STOPPING}
ACTIVE = {BridgeState.LOCAL, BridgeState.TUNNEL}

STATES = {
    BridgeState.IDLE: ("Inactive", "Inativo"),
    BridgeState.STARTING: ("Starting…", "Inicializando…"),
    BridgeState.LOCAL: ("Local Bridge active", "Bridge local ativo"),
    BridgeState.TUNNEL: ("Session ready · initial HTTPS access confirmed",
                         "Sessão disponível · acesso HTTPS inicial confirmado"),
    BridgeState.STOPPING: ("Stopping…", "Encerrando…"),
    BridgeState.EXPIRED: ("Session expired", "Sessão expirada"),
    BridgeState.FAILED: ("Failed", "Falha"),
}

ISSUES = {
    "dependencies": ("Install the optional Bridge dependencies (virtualdrive[bridge]).",
                     "Instale as dependências opcionais do Bridge (virtualdrive[bridge])."),
    "modbus": ("Start Modbus TCP on 127.0.0.1 with Unit ID 1 and traffic enabled.",
               "Inicie o Modbus TCP em 127.0.0.1 com Unit ID 1 e tráfego ativo."),
    "same_port": ("Choose an HTTP port different from the Modbus TCP port.",
                  "Escolha uma porta HTTP diferente da porta Modbus TCP."),
    "http_port": ("The HTTP port is unavailable. Try another port.",
                  "A porta HTTP está indisponível. Tente outra porta."),
    "http_start": ("The Bridge could not start or complete the session.",
                   "O Bridge não conseguiu iniciar ou concluir a sessão."),
    "cloudflared_missing": ("Install cloudflared or select its executable.",
                            "Instale o cloudflared ou selecione o executável."),
    "cloudflared_version": ("Use the cloudflared version listed in the Quick Tunnel guide.",
                            "Use a versão do cloudflared indicada no guia do Quick Tunnel."),
    "provisioning_rate_limit": ("Cloudflare temporarily limited tunnel creation. Wait before trying again.",
                                "A Cloudflare limitou temporariamente a criação de túneis. Aguarde antes de tentar novamente."),
    "provisioning_failed": ("The tunnel provisioning request failed.", "A solicitação de criação do túnel falhou."),
    "tunnel_url": ("Could not obtain a valid tunnel URL in time.", "Não foi possível obter uma URL válida a tempo."),
    "tunnel_metrics": ("Timed out waiting for the local metrics port.", "Tempo limite para obter a porta local de métricas."),
    "availability_timeout": ("Timed out waiting for public access.", "Tempo limite para disponibilizar o acesso público."),
    "global_timeout": ("Preparation time limit reached.", "Limite global de preparação atingido."),
    "process_exited": ("The cloudflared process exited unexpectedly.", "O processo cloudflared encerrou inesperadamente."),
    "connector_unavailable": ("Cloudflare connector is not ready.", "Conector da Cloudflare indisponível."),
    "dns_name_not_found": ("Public hostname not found by DNS.", "Nome público não encontrado no DNS."),
    "dns_failure": ("DNS lookup failed.", "Falha na resolução DNS."),
    "tcp_tls_failure": ("Public TCP/TLS connection failed.", "Falha na conexão TCP/TLS pública."),
    "health_authentication": ("The health check credential was rejected.", "A credencial da sonda foi rejeitada."),
    "health_response": ("Unexpected response from the health check.", "Resposta inesperada da sonda HTTPS."),
    "tunnel": ("The tunnel failed. Check the connection and cloudflared setup.",
               "O túnel falhou. Confira a conexão e a configuração do cloudflared."),
}


TUNNEL_STAGES = {
    "requesting": ("Requesting Quick Tunnel…", "Solicitando Quick Tunnel…"),
    "connector": ("Connecting to Cloudflare…", "Estabelecendo conexão com a Cloudflare…"),
    "dns": ("Waiting for the public hostname…", "Aguardando disponibilização do domínio público…"),
    "https": ("Validating HTTPS access…", "Validando acesso HTTPS…"),
}


class ExternalIntegration(QGroupBox):
    def __init__(self, window):
        self.t = window.t
        super().__init__(self.t("External integration — Wokwi / IoT", "Integração externa — Wokwi / IoT"))
        self.window = window
        form = QFormLayout(self)
        self.modbus = QLabel()
        self.modbus.setWordWrap(True)
        form.addRow("Modbus TCP", self.modbus)

        self.port = QSpinBox()
        self.port.setRange(1, 65535)
        self.ttl = QTimeEdit()
        self.ttl.setDisplayFormat("HH:mm:ss")
        self.ttl.setTimeRange(QTime.fromMSecsSinceStartOfDay(MIN_TTL * 1000),
                              QTime.fromMSecsSinceStartOfDay(MAX_TTL * 1000))
        self.ttl.setToolTip(self.t("Hours:minutes:seconds", "Horas:minutos:segundos"))
        setup = QHBoxLayout()
        setup.addWidget(QLabel(self.t("HTTP port", "Porta HTTP")))
        setup.addWidget(self.port)
        setup.addSpacing(12)
        setup.addWidget(QLabel(self.t("Session duration", "Duração da sessão")))
        setup.addWidget(self.ttl)
        setup.addStretch()
        form.addRow(setup)

        self.mode = QComboBox()
        self.mode.addItems([self.t("Local only", "Somente local"), "Cloudflare Quick Tunnel"])
        form.addRow(self.t("Mode", "Modo"), self.mode)
        self.binary = QLineEdit()
        self.binary.setReadOnly(True)
        self.binary.setPlaceholderText(self.t("Automatic detection", "Detecção automática"))
        self.browse = QPushButton(self.t("Choose…", "Selecionar…"))
        self.browse.clicked.connect(self.choose_binary)
        binary_row = QHBoxLayout()
        binary_row.addWidget(self.binary, 1)
        binary_row.addWidget(self.browse)
        form.addRow("cloudflared", binary_row)
        self.mode.currentIndexChanged.connect(self.refresh_controls)
        self.port.setValue(8080)
        self.ttl.setTime(QTime.fromMSecsSinceStartOfDay(DEFAULT_TTL * 1000))

        self.start = QPushButton(self.t("Start session", "Iniciar sessão"))
        self.start.clicked.connect(window.start_bridge)
        self.stop = QPushButton()
        self.stop.clicked.connect(window.stop_bridge)
        self.status = QLabel()
        self.status.setWordWrap(True)
        buttons = QHBoxLayout()
        buttons.addWidget(self.start)
        buttons.addWidget(self.stop)
        buttons.addStretch()
        self.remaining = QLabel()
        buttons.addWidget(self.remaining)
        form.addRow(buttons)
        form.addRow(self.status)
        self.tunnel_details = QLabel()
        self.tunnel_details.setWordWrap(True)
        self.tunnel_details.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        form.addRow(self.tunnel_details)

        self.credentials = QWidget()
        rows = QFormLayout(self.credentials)
        rows.setContentsMargins(0, 0, 0, 0)
        self.url = self._credential_row(rows, "URL", self.t("Copy URL", "Copiar URL"))
        self.token = self._credential_row(rows, "Token", self.t("Copy token", "Copiar token"))
        self.show_token = QCheckBox(self.t("Show token", "Mostrar token"))
        self.show_token.toggled.connect(self.reveal_token)
        self.reveal_token(False)
        rows.addRow(self.show_token)
        form.addRow(self.credentials)

        timer = QTimer(self)
        timer.timeout.connect(self.update_countdown)
        timer.start(250)
        self.refresh()

    def _credential_row(self, form, title, button_text):
        value = QLineEdit()
        value.setReadOnly(True)
        button = QPushButton(button_text)
        button.clicked.connect(lambda: self.copy(value))
        row = QHBoxLayout()
        row.addWidget(value, 1)
        row.addWidget(button)
        form.addRow(title, row)
        return value

    def copy(self, field):
        self.refresh()
        if field.text():
            QApplication.clipboard().setText(field.text())

    def choose_binary(self):
        path, _ = QFileDialog.getOpenFileName(self, self.t("Select cloudflared", "Selecionar cloudflared"))
        if path:
            self.binary.setText(path)

    def reveal_token(self, visible):
        self.token.setEchoMode(QLineEdit.EchoMode.Normal if visible else QLineEdit.EchoMode.Password)

    def config(self):
        ttl = self.ttl.time().msecsSinceStartOfDay() // 1000
        return self.port.value(), ttl, bool(self.mode.currentIndex()), self.binary.text()

    def set_config(self, config):
        port, ttl, tunnel, binary = config
        self.port.setValue(port)
        self.ttl.setTime(QTime.fromMSecsSinceStartOfDay(ttl * 1000))
        self.mode.setCurrentIndex(int(tunnel))
        self.binary.setText(binary)

    def update_tcp(self, snapshot):
        tcp = snapshot.tcp_endpoint
        if tcp is None:
            text = self.t("Start a Modbus TCP server.", "Inicie um servidor Modbus TCP.")
        elif tcp.host != "127.0.0.1" or tcp.unit_id != 1 or tcp.paused:
            text = snapshot.endpoint + " · " + self.t(*ISSUES["modbus"])
        else:
            text = snapshot.endpoint + " · " + self.t("Ready", "Pronto")
        self.modbus.setText(text)
        self.refresh_controls()

    def refresh_controls(self):
        state = self.window.bridge_status.state
        busy = state in BUSY
        for widget in (self.port, self.ttl, self.mode):
            widget.setEnabled(not busy)
        self.binary.setEnabled(not busy and bool(self.mode.currentIndex()))
        self.browse.setEnabled(self.binary.isEnabled())
        self.start.setEnabled(not busy and self.window.snapshot is not None)
        self.stop.setEnabled(state in ACTIVE or state is BridgeState.STARTING)
        self.stop.setText(self.t("Cancel", "Cancelar") if state is BridgeState.STARTING
                          else self.t("End session", "Encerrar sessão"))

    def update_countdown(self):
        status = self.window.bridge_status
        progress = status.tunnel_progress
        if status.state is BridgeState.STARTING and progress:
            elapsed = int(max(0, monotonic() - progress.started))
            self.remaining.setText(self.t("{} s elapsed", "{} s decorridos").format(elapsed))
            return
        if status.deadline is None:
            self.remaining.clear()
            return
        left = max(0, ceil(status.deadline - monotonic()))
        minutes, seconds = divmod(left, 60)
        hours, minutes = divmod(minutes, 60)
        self.remaining.setText(f"{hours:02d}:{minutes:02d}:{seconds:02d}")
        if left == 0:
            self.url.clear()
            self.token.clear()
            self.credentials.hide()

    def refresh(self):
        status = self.window.bridge_status
        label = self.t(*STATES[status.state])
        progress = status.tunnel_progress
        if status.state is BridgeState.STARTING and progress:
            label = (self.t(*TUNNEL_STAGES[progress.stage]) + " " +
                     self.t("(attempt {} of {})", "(tentativa {} de {})").format(
                         progress.attempt, progress.total_attempts))
        self.status.setText(label +
                            (f" · {self.t(*ISSUES[status.issue])}" if status.issue in ISSUES else ""))
        details = self._diagnostic_line(progress, status.issue) if progress else ""
        if progress and progress.previous:
            previous = self._diagnostic_line(progress.previous)
            if previous:
                details = "\n".join(filter(None, (
                    self.t("Previous attempt", "Tentativa anterior") + " · " + previous, details,
                )))
        self.tunnel_details.setText(details)
        self.tunnel_details.setVisible(bool(details))
        active = status.state in ACTIVE
        if not active:
            self.show_token.setChecked(False)
        self.url.setText(status.url if active else "")
        self.token.setText(status.token if active else "")
        self.credentials.setVisible(active)
        self.refresh_controls()
        self.update_countdown()


    def _diagnostic_line(self, progress, issue=""):
        details = []
        if progress.issue and progress.issue != issue and progress.issue in ISSUES:
            details.append(self.t(*ISSUES[progress.issue]))
        if progress.http_status is not None:
            details.append(f"HTTP {progress.http_status}")
        for seconds, caption in (
            (progress.url_at, "URL"), (progress.dns_at, "DNS"),
            (progress.https_at, "HTTPS"), (progress.ready_at, self.t("Ready", "Disponível")),
            (progress.total_at, self.t("Total", "Total")),
        ):
            if seconds is not None:
                details.append(f"{caption} {seconds:.1f} s")
        if progress.ended_at is not None and progress.ready_at is None:
            details.append(self.t("Attempt ended at {:.1f} s", "Tentativa encerrada em {:.1f} s").format(
                progress.ended_at))
        return " · ".join(details)
