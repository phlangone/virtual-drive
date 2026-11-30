"""Composição da aplicação desktop; widgets Qt consomem apenas snapshots imutáveis."""
from PySide6.QtCore import Qt, QSettings, QSize
from PySide6.QtWidgets import (
    QApplication,QMainWindow,QWidget,QHBoxLayout,QVBoxLayout,QLabel,
    QListWidget,QStackedWidget,QFormLayout,QGroupBox,QComboBox,QPushButton,
    QMessageBox,QSizePolicy,
)

from virtualdrive import __version__
from virtualdrive.bridge.status import BridgeState, BridgeStatus
from .worker import Worker
from .theme import apply_theme
from .workspace import Workspace
from .parameters import Parameters
from .communication import Communication
from .external_integration import ACTIVE, BUSY
from .diagnostics import Diagnostics


class MainWindow(QMainWindow):
    def __init__(self, settings=None, worker=None):
        super().__init__()
        self.settings = settings if settings is not None else QSettings("VirtualDrive","VirtualDrive")
        self.pt = self.settings.value("ui/language","pt-BR") == "pt-BR"
        self.dark = self.settings.value("ui/theme","light") == "dark"
        self.snapshot = None
        self.values = {}
        self.bridge_status = BridgeStatus()
        self._closing = False
        self._closed = False
        self.setWindowTitle("VirtualDrive")
        self.resize(1220,720)
        self.setMinimumSize(780,520)
        self.worker = worker if worker is not None else Worker(self)
        self.worker.snapshot.connect(self.update_snapshot)
        self.worker.error.connect(self.show_error)
        self.worker.closed.connect(self.worker_closed)
        self.worker.bridge_changed.connect(self.update_bridge)
        apply_theme(QApplication.instance(),self.dark)
        self.build()
        geometry=self.settings.value("ui/geometry")
        if geometry is not None:
            self.restoreGeometry(geometry)

    def t(self,en,pt):
        return pt if self.pt else en

    def send(self,command,*args):
        if not self._closing:
            self.worker.submit(command,*args)

    def build(self, index=0):
        old = self.centralWidget()
        if old is not None:
            old = self.takeCentralWidget()
            old.deleteLater()
        shell=QWidget()
        h=QHBoxLayout(shell)
        h.setContentsMargins(0,0,0,0)
        h.setSpacing(0)
        self.navigation=QListWidget()
        self.navigation.setObjectName("navigation")
        self.navigation.setFixedWidth(160)
        titles=[self.t("Workspace","Bancada"),self.t("Parameters","Parâmetros"),
                self.t("Communication","Comunicação"),self.t("Diagnostics","Diagnóstico"),
                self.t("Settings","Preferências")]
        self.navigation.addItems(titles)
        self.navigation.setSpacing(2)
        self.navigation.setUniformItemSizes(True)
        for i in range(self.navigation.count()):
            self.navigation.item(i).setSizeHint(QSize(150, 36))
        h.addWidget(self.navigation)
        body=QWidget()
        v=QVBoxLayout(body)
        v.setContentsMargins(16,12,16,10)
        v.setSpacing(10)
        self.title=QLabel()
        self.title.setStyleSheet("font-size: 21px; font-weight: 600;")
        v.addWidget(self.title)
        self.pages=QStackedWidget()
        self.workspace=Workspace(self)
        self.parameters=Parameters(self)
        self.communication=Communication(self)
        self.diagnostics=Diagnostics(self)
        self.preferences=self.build_preferences()
        for page in (self.workspace,self.parameters,self.communication,self.diagnostics,self.preferences):
            self.pages.addWidget(page)
        v.addWidget(self.pages,1)
        h.addWidget(body,1)
        self.setCentralWidget(shell)
        self.navigation.currentRowChanged.connect(self.pages.setCurrentIndex)
        self.navigation.currentRowChanged.connect(lambda i:self.title.setText(titles[i]) if i>=0 else None)
        self.navigation.setCurrentRow(index)
        self.statusBar().clearMessage()
        if not hasattr(self,"status_label"):
            self.status_label=QLabel()
            self.statusBar().addPermanentWidget(self.status_label,1)
            self.statusBar().addPermanentWidget(QLabel(f"VirtualDrive · {__version__}"))
        self.status_label.setText(self.t("Starting simulation…","Iniciando simulação…"))
        if self.snapshot:
            self.update_snapshot(self.snapshot)

    def build_preferences(self):
        w=QWidget()
        v=QVBoxLayout(w)
        group=QGroupBox(self.t("Appearance","Aparência"))
        f=QFormLayout(group)
        self.language=QComboBox()
        self.language.addItems(["Português (Brasil)","English"])
        self.language.setCurrentIndex(0 if self.pt else 1)
        self.language.currentIndexChanged.connect(self.set_language)
        self.theme=QComboBox()
        self.theme.addItems([self.t("Light","Claro"),self.t("Dark","Escuro")])
        self.theme.setCurrentIndex(int(self.dark))
        self.theme.currentIndexChanged.connect(self.set_theme)
        f.addRow(self.t("Language","Idioma"),self.language)
        f.addRow(self.t("Theme","Tema"),self.theme)
        v.addWidget(group)
        preset=QGroupBox(self.t("Drive presets","Perfis do inversor"))
        p=QFormLayout(preset)
        self.preset=QComboBox()
        for en,pt,value in (("Factory defaults","Padrão de fábrica","factory"),
                            ("I/O Ready","Pronto para DIO/AIO","io-ready"),
                            ("RTU Ready","Pronto para RTU","rtu-ready"),("TCP Ready","Pronto para TCP","tcp-ready")):
            self.preset.addItem(self.t(en,pt),value)
        self.apply_preset=QPushButton(self.t("Apply preset","Aplicar perfil"))
        self.apply_preset.clicked.connect(self.change_preset)
        p.addRow(self.t("Preset","Perfil"),self.preset)
        p.addRow(self.apply_preset)
        self.preset_note=QLabel(self.t("Presets replace drive parameters and reset simulation history. Stop the server and motor first.",
                                      "Os perfis substituem os parâmetros e reiniciam o histórico. Pare o servidor e o motor antes."))
        self.preset_note.setWordWrap(True)
        p.addRow(self.preset_note)
        v.addWidget(preset)
        note=QLabel(self.t("Independent educational emulator. Not affiliated with WEG. No physical or safety equivalence is claimed.",
                          "Emulador educacional independente. Sem vínculo com a WEG. Não equivale a equipamento físico ou de segurança."))
        note.setWordWrap(True)
        v.addWidget(note)
        v.addStretch()
        return w

    def set_theme(self,index):
        self.dark=bool(index)
        self.settings.setValue("ui/theme","dark" if self.dark else "light")
        apply_theme(QApplication.instance(),self.dark)

    def set_language(self,index):
        new_pt=index==0
        if new_pt==self.pt:
            return
        self.communication.save()
        external_config = self.communication.external.config()
        self.communication.external.url.clear()
        self.communication.external.token.clear()
        serial=(self.communication.address.value(),self.communication.baud.currentIndex(),
                self.communication.format.currentIndex())
        trend=(tuple(self.workspace.trend.points),self.workspace.period.currentIndex(),
               tuple(x.isChecked() for x in self.workspace.series))
        history=(tuple(self.diagnostics.history),self.diagnostics.previous,self.diagnostics.last_time)
        search=(self.parameters.search.text(),self.parameters.group.currentIndex())
        active=self.navigation.currentRow()
        self.pt=new_pt
        self.settings.setValue("ui/language","pt-BR" if self.pt else "en")
        self.build(active)
        self.communication.external.set_config(external_config)
        self.communication.address.setValue(serial[0])
        self.communication.baud.setCurrentIndex(serial[1])
        self.communication.format.setCurrentIndex(serial[2])
        self.workspace.trend.points.clear()
        self.workspace.trend.points.extend(trend[0])
        self.workspace.period.setCurrentIndex(trend[1])
        for w,value in zip(self.workspace.series,trend[2]):
            w.setChecked(value)
        self.diagnostics.history.clear()
        self.diagnostics.history.extend(history[0])
        self.diagnostics.previous,self.diagnostics.last_time=history[1:]
        self.diagnostics.events.setPlainText("\n".join(history[0]))
        self.parameters.search.setText(search[0])
        self.parameters.group.setCurrentIndex(search[1])

    def change_preset(self):
        value=self.preset.currentData()
        answer=QMessageBox.question(self,self.t("Apply preset","Aplicar perfil"),
            self.t("Replace all drive parameters and reset the simulation?","Substituir todos os parâmetros e reiniciar a simulação?"))
        if answer==QMessageBox.StandardButton.Yes:
            self.send("preset",value)
            if value in ("rtu-ready","tcp-ready"):
                self.communication.mode.setCurrentIndex(int(value=="tcp-ready"))

    def start_server(self):
        mode,cfg=self.communication.config()
        if mode=="rtu" and not cfg[0]:
            self.navigation.setCurrentRow(2)
            self.show_error(self.t("Select a serial port first.","Selecione uma porta serial primeiro."))
            return
        if mode=="tcp" and cfg[0]!="127.0.0.1":
            answer=QMessageBox.question(self,self.t("Network access","Acesso à rede"),
                self.t("Expose unauthenticated Modbus TCP on this address? Use only a trusted local network.",
                       "Expor Modbus TCP sem autenticação neste endereço? Utilize apenas uma rede local confiável."))
            if answer!=QMessageBox.StandardButton.Yes:
                return
        self.communication.save()
        self.send("start",mode,cfg)

    def start_bridge(self):
        if self._closing or self.bridge_status.state in BUSY:
            return
        port, ttl, tunnel, binary = self.communication.external.config()
        tcp = self.snapshot.tcp_endpoint if self.snapshot else None
        if tcp is None or tcp.host != "127.0.0.1" or tcp.unit_id != 1 or tcp.paused:
            self.update_bridge(BridgeStatus(BridgeState.FAILED, issue="modbus"))
            return
        if port == tcp.port:
            self.update_bridge(BridgeStatus(BridgeState.FAILED, issue="same_port"))
            return
        if tunnel:
            answer = QMessageBox.question(
                self, self.t("Open public tunnel", "Abrir túnel público"),
                self.t("The Bridge will be accessible from the internet to clients with the session token. Open the tunnel?",
                       "O Bridge ficará acessível pela internet a clientes com o token da sessão. Abrir o túnel?"),
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No,
            )
            if answer != QMessageBox.StandardButton.Yes:
                return
        self.update_bridge(BridgeStatus(BridgeState.STARTING))
        self.send("bridge_start", port, ttl, tunnel, binary or None)

    def stop_bridge(self):
        if self.bridge_status.state not in ACTIVE | {BridgeState.STARTING}:
            return
        self.update_bridge(BridgeStatus(BridgeState.STOPPING))
        self.send("bridge_stop")

    def update_bridge(self, status):
        if self._closing and status.state in ACTIVE | {BridgeState.STARTING}:
            return
        if self.bridge_status.state is BridgeState.STOPPING and status.state in ACTIVE | {BridgeState.STARTING}:
            return
        self.bridge_status = status
        self.communication.external.refresh()

    def toggle_pause(self):
        if self.snapshot and self.snapshot.transport:
            self.send("pause",not self.snapshot.paused)

    def update_snapshot(self,s):
        self.snapshot=s
        self.values={addr:(value,raw) for addr,value,raw in s.registers}
        self.workspace.update_snapshot(s,self.values)
        self.parameters.update_values(self.values,s.stopped)
        self.communication.update_snapshot(s,self.values)
        self.diagnostics.update_snapshot(s,self.values)
        self.apply_preset.setEnabled(not s.transport and s.stopped)
        status=(s.transport.upper()+" · "+s.endpoint if s.transport else self.t("Server stopped","Servidor parado"))
        if s.paused:
            status+=" · "+self.t("Traffic paused","Tráfego interrompido")
        if s.transport=="tcp":
            status+=f" · {s.clients}/4 "+self.t("clients","clientes")
        if s.fault:
            status+=f" · F{s.fault:04d}"
        if s.alarm:
            status+=f" · A{s.alarm:04d}"
        self.status_label.setText(status)

    def show_error(self,message):
        if not self._closing:
            self.statusBar().showMessage(message,10000)
            QMessageBox.warning(self,self.t("VirtualDrive — Error","VirtualDrive — Erro"),message)

    def closeEvent(self,event):
        if self._closed:
            self.settings.setValue("ui/geometry",self.saveGeometry())
            self.settings.sync()
            event.accept()
            return
        event.ignore()
        if not self._closing:
            self._closing=True
            self.update_bridge(BridgeStatus(BridgeState.STOPPING))
            self.setEnabled(False)
            self.worker.shutdown()

    def worker_closed(self):
        self._closed=True
        self.update_bridge(BridgeStatus())
        if self._closing:
            self.close()
        else:
            self.setEnabled(False)
            self.statusBar().showMessage(self.t("Simulation worker stopped","Simulação encerrada"))
