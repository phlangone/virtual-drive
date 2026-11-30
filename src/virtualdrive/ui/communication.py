"""Configuração do servidor; a bancada expõe apenas ações de ciclo de vida."""
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QFormLayout, QGroupBox, QLabel,
    QComboBox, QSpinBox, QLineEdit, QPushButton, QStackedWidget, QScrollArea, QFrame,
)
from virtualdrive.protocols.rtu import available_ports, BAUD_RATES, BYTE_FORMATS

from .external_integration import ExternalIntegration


class Communication(QWidget):
    def __init__(self,window):
        super().__init__()
        self.w=window
        self.t=window.t
        self._serial_model=None
        q=window.settings
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        scroll = QScrollArea()
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setWidgetResizable(True)
        content = QWidget()
        scroll.setWidget(content)
        outer.addWidget(scroll)
        v=QVBoxLayout(content)
        group=QGroupBox(self.t("Connection settings","Configuração da conexão"))
        form=QFormLayout(group)
        self.mode=QComboBox()
        self.mode.addItems(["Modbus RTU","Modbus TCP"])
        self.mode.setCurrentIndex(int(q.value("connection/mode",0)))
        form.addRow(self.t("Protocol","Protocolo"),self.mode)
        self.stack=QStackedWidget()
        rtu=QWidget()
        r=QFormLayout(rtu)
        self.port=QComboBox()
        self.port.setEditable(True)
        self.port.setInsertPolicy(QComboBox.InsertPolicy.NoInsert)
        self.port.addItems(available_ports())
        self.port.setCurrentText(str(q.value("connection/port","")))
        refresh=QPushButton(self.t("Refresh","Atualizar"))
        refresh.clicked.connect(self.refresh_ports)
        line=QHBoxLayout()
        line.addWidget(self.port,1)
        line.addWidget(refresh)
        r.addRow(self.t("Serial port","Porta serial"),line)
        self.address=QSpinBox()
        self.address.setRange(1,247)
        self.address.setValue(1)
        self.baud=QComboBox()
        self.baud.addItems([str(x) for x in BAUD_RATES])
        self.baud.setCurrentIndex(1)
        self.format=QComboBox()
        self.format.addItems([f"8{p}{s}" for p,s in BYTE_FORMATS])
        self.format.setCurrentIndex(1)
        r.addRow("P0308 · "+self.t("Address","Endereço"),self.address)
        r.addRow("P0310 · "+self.t("Baud rate","Taxa de transmissão"),self.baud)
        r.addRow("P0311 · "+self.t("Byte format","Formato de bytes"),self.format)
        self.stack.addWidget(rtu)
        tcp=QWidget()
        f=QFormLayout(tcp)
        self.host=QLineEdit(str(q.value("connection/host","127.0.0.1")))
        self.tcp_port=QSpinBox()
        self.tcp_port.setRange(1,65535)
        self.tcp_port.setValue(int(q.value("connection/tcp_port",502)))
        self.unit=QSpinBox()
        self.unit.setRange(0,255)
        self.unit.setValue(int(q.value("connection/unit",1)))
        f.addRow(self.t("Host IPv4","IPv4 do computador"),self.host)
        f.addRow(self.t("TCP port","Porta TCP"),self.tcp_port)
        f.addRow("Unit ID",self.unit)
        hint=QLabel(self.t("Use 127.0.0.1 for local access. Select an existing LAN IPv4 for external clients. Host network settings are not modified.",
                           "Use 127.0.0.1 para acesso local. Informe um IPv4 existente da rede para clientes externos. A rede do computador não será alterada."))
        hint.setWordWrap(True)
        f.addRow(hint)
        self.stack.addWidget(tcp)
        self.stack.setCurrentIndex(self.mode.currentIndex())
        self.mode.currentIndexChanged.connect(self.stack.setCurrentIndex)
        self.mode.currentIndexChanged.connect(self.save)
        for w,signal in ((self.port,self.port.currentTextChanged),(self.host,self.host.textChanged),
                         (self.tcp_port,self.tcp_port.valueChanged),(self.unit,self.unit.valueChanged)):
            signal.connect(self.save)
        form.addRow(self.stack)
        v.addWidget(group)
        actions=QHBoxLayout()
        self.start=QPushButton(self.t("Start server","Iniciar servidor"))
        self.stop=QPushButton(self.t("Stop server","Parar servidor"))
        self.pause=QPushButton(self.t("Pause traffic","Interromper tráfego"))
        self.disconnect=QPushButton(self.t("Disconnect clients","Desconectar clientes"))
        self.start.clicked.connect(window.start_server)
        self.stop.clicked.connect(lambda:window.send("stop"))
        self.pause.clicked.connect(window.toggle_pause)
        self.disconnect.clicked.connect(lambda:window.send("disconnect"))
        for w in (self.start,self.stop,self.pause,self.disconnect):
            actions.addWidget(w)
        actions.addStretch()
        v.addLayout(actions)
        self.state=QLabel()
        self.state.setWordWrap(True)
        v.addWidget(self.state)
        self.external = ExternalIntegration(window)
        v.addWidget(self.external)
        v.addStretch()

    def refresh_ports(self):
        previous=self.port.currentText()
        self.port.clear()
        self.port.addItems(available_ports())
        self.port.setCurrentText(previous)

    def save(self,*_):
        q=self.w.settings
        for name,value in (("mode",self.mode.currentIndex()),("port",self.port.currentText()),
                           ("host",self.host.text()),("tcp_port",self.tcp_port.value()),("unit",self.unit.value())):
            q.setValue("connection/"+name,value)

    def config(self):
        if self.mode.currentIndex()==0:
            return "rtu",(self.port.currentText().strip(),self.address.value(),self.baud.currentIndex(),self.format.currentIndex())
        return "tcp",(self.host.text().strip(),self.tcp_port.value(),self.unit.value())

    def update_snapshot(self,s,values):
        serial=tuple(int(float(values[a][0])) for a in (308,310,311))
        if serial!=self._serial_model:
            self._serial_model=serial
            self.address.setValue(serial[0])
            self.baud.setCurrentIndex(serial[1])
            self.format.setCurrentIndex(serial[2])
        active=bool(s.transport)
        self.mode.setEnabled(not active)
        self.stack.setEnabled(not active)
        self.start.setEnabled(not active)
        self.stop.setEnabled(active)
        self.pause.setEnabled(active)
        self.disconnect.setEnabled(s.transport=="tcp")
        self.pause.setText(self.t("Resume traffic","Retomar tráfego") if s.paused else self.t("Pause traffic","Interromper tráfego"))
        text=s.endpoint if active else self.t("Server stopped","Servidor parado")
        if s.transport=="tcp":
            text+=f" · {s.clients}/4 "+self.t("clients","clientes")
        if s.restart_required:
            text+="\n"+self.t("Serial parameters changed; restart required.","Parâmetros seriais alterados; reinicialização necessária.")
        self.state.setText(text)
        self.external.update_tcp(s)
