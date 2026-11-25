"""Bancada virtual principal: IHM funcional, dados em tempo real, terminais e falhas."""
from PySide6.QtCore import Qt, QSignalBlocker
from PySide6.QtWidgets import (
    QWidget, QLabel, QPushButton, QFrame, QGroupBox, QGridLayout, QHBoxLayout,
    QVBoxLayout, QFormLayout, QCheckBox, QComboBox, QDoubleSpinBox, QSpinBox,
    QSplitter, QScrollArea,
)

from .labels import enum_label, STATE, FAULTS, ALARMS
from .trend import Trend


def spin(minimum, maximum, decimals=1, suffix=""):
    w = QDoubleSpinBox()
    w.setRange(minimum, maximum)
    w.setDecimals(decimals)
    w.setSuffix(suffix)
    w.setKeyboardTracking(False)
    return w


def sync(widget, value):
    if not widget.hasFocus():
        with QSignalBlocker(widget):
            if isinstance(widget, QCheckBox):
                widget.setChecked(bool(value))
            elif isinstance(widget, QComboBox):
                widget.setCurrentIndex(int(value))
            else:
                widget.setValue(value)


class Workspace(QWidget):
    def __init__(self, window):
        super().__init__()
        self.window = window
        self.t = window.t
        self.send = window.send
        self.snapshot = None
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        bar = QHBoxLayout()
        self.server_state = QLabel()
        self.server_state.setMinimumWidth(200)
        bar.addWidget(self.server_state, 1)
        self.server_start = QPushButton(self.t("Start server","Iniciar servidor"))
        self.server_stop = QPushButton(self.t("Stop server","Parar servidor"))
        self.server_pause = QPushButton(self.t("Pause traffic","Interromper tráfego"))
        for button, action in ((self.server_start, window.start_server),
                               (self.server_stop, lambda: self.send("stop")),
                               (self.server_pause, window.toggle_pause)):
            button.clicked.connect(action)
            bar.addWidget(button)
        layout.addLayout(bar)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        content = QWidget()
        bench = QVBoxLayout(content)
        bench.setContentsMargins(0, 0, 0, 0)
        bench.setSpacing(0)
        top = QSplitter(Qt.Orientation.Horizontal)
        hmi = self.build_hmi()
        hmi.setMinimumWidth(250)
        hmi.setMaximumWidth(380)
        top.addWidget(hmi)
        top.addWidget(self.build_monitor())
        top.setChildrenCollapsible(False)
        top.setHandleWidth(10)
        top.setStretchFactor(0, 0)
        top.setStretchFactor(1, 1)
        top.setSizes([295, 900])
        bottom = QSplitter(Qt.Orientation.Horizontal)
        bottom.addWidget(self.build_io())
        bottom.addWidget(self.build_simulation())
        bottom.setChildrenCollapsible(False)
        bottom.setHandleWidth(10)
        bottom.setStretchFactor(0, 3)
        bottom.setStretchFactor(1, 2)
        bottom.setSizes([720, 480])
        split = QSplitter(Qt.Orientation.Vertical)
        split.addWidget(top)
        split.addWidget(bottom)
        split.setChildrenCollapsible(False)
        split.setHandleWidth(10)
        split.setStretchFactor(0, 4)
        split.setStretchFactor(1, 1)
        split.setSizes([400, 220])
        self.bench_split = split
        self.bench_scroll = scroll
        bench.addWidget(split, 1)
        scroll.setWidget(content)
        layout.addWidget(scroll, 1)

    def build_hmi(self):
        group = QGroupBox(self.t("Virtual drive / Local HMI","Inversor virtual / IHM local"))
        outer = QVBoxLayout(group)
        frame = QFrame()
        frame.setObjectName("hmi")
        frame.setMinimumWidth(200)
        frame.setMaximumWidth(270)
        v = QVBoxLayout(frame)
        v.setSpacing(5)
        header = QLabel("CFW500  ·  VIRTUAL")
        header.setObjectName("hmiHeader")
        self.hmi_state = QLabel()
        self.hmi_state.setObjectName("hmiState")
        self.display = QLabel("0.0 Hz")
        self.display.setObjectName("hmiDisplay")
        self.display.setAlignment(Qt.AlignmentFlag.AlignCenter)
        for w in (header, self.hmi_state, self.display):
            v.addWidget(w)
        grid = QGridLayout()
        self.loc = QPushButton("LOC / REM")
        self.loc.clicked.connect(lambda: self.send("hmi", "remote", not self.snapshot.remote) if self.snapshot else None)
        reset = QPushButton("RESET")
        reset.clicked.connect(lambda: self.send("reset"))
        self.start = QPushButton(self.t("START","GIRA"))
        self.start.setObjectName("start")
        self.start.clicked.connect(lambda: self.send("hmi", "run", True))
        self.stop = QPushButton(self.t("STOP","PARA"))
        self.stop.setObjectName("stop")
        self.stop.clicked.connect(lambda: self.send("hmi", "run", False))
        self.direction = QPushButton(self.t("Direction","Sentido"))
        self.direction.clicked.connect(lambda: self.send("hmi", "forward", not self.snapshot.hmi[5]) if self.snapshot else None)
        self.jog = QPushButton("JOG")
        self.jog.pressed.connect(lambda: self.send("hmi", "jog", True))
        self.jog.released.connect(lambda: self.send("hmi", "jog", False))
        self.enable = QPushButton(self.t("Enable","Habilitar"))
        self.enable.clicked.connect(lambda: self.send("hmi", "enable", not self.snapshot.hmi[6]) if self.snapshot else None)
        self.ref = spin(0, 500, 1, " Hz")
        self.ref.editingFinished.connect(lambda: self.send("hmi","reference", self.ref.value()) if self.ref.isEnabled() else None)
        for i, w in enumerate((self.loc, reset, self.direction, self.jog, self.start, self.stop)):
            grid.addWidget(w, i//2, i%2)
        grid.addWidget(self.enable, 3, 0, 1, 2)
        v.addLayout(grid)
        row = QHBoxLayout()
        label = QLabel(self.t("Reference","Referência"))
        label.setStyleSheet("color: #263039")
        row.addWidget(label)
        row.addWidget(self.ref)
        v.addLayout(row)
        vents = QLabel("▥ ▥ ▥ ▥ ▥ ▥ ▥ ▥ ▥ ▥")
        vents.setAlignment(Qt.AlignmentFlag.AlignCenter)
        vents.setStyleSheet("color: #929ba2; font-size: 12px")
        v.addWidget(vents)
        outer.addWidget(frame, alignment=Qt.AlignmentFlag.AlignHCenter)
        self.source_note = QLabel()
        self.source_note.setWordWrap(True)
        outer.addWidget(self.source_note)
        outer.addStretch()
        return group

    def build_monitor(self):
        g = QGroupBox(self.t("Motor monitoring","Monitoramento do motor"))
        v = QVBoxLayout(g)
        grid = QGridLayout()
        grid.setHorizontalSpacing(18)
        grid.setVerticalSpacing(10)
        for column in range(4):
            grid.setColumnStretch(column, 1)
        self.metrics = {}
        for i, (key,en,pt,unit) in enumerate((
            ("freq","Frequency","Frequência","Hz"),("rpm","Speed","Rotação","rpm"),
            ("current","Current","Corrente","A"),("voltage","Voltage","Tensão","V"),
            ("power","Power","Potência","kW"),("torque","Torque","Torque","N·m"),
            ("dc","DC link","Link DC","V"),("pf","Power factor","Fator de potência",""),
        )):
            box = QVBoxLayout()
            box.setSpacing(1)
            title = QLabel(self.t(en,pt))
            value = QLabel("—")
            value.setStyleSheet("font-size: 19px; font-weight: 500")
            box.addWidget(title)
            box.addWidget(value)
            grid.addLayout(box, i//4, i%4)
            self.metrics[key] = (value, unit)
        v.addLayout(grid)
        row = QHBoxLayout()
        self.trend = Trend()
        self.series = []
        for i,(en,pt) in enumerate((("Reference","Referência"),("Frequency","Frequência"),("Current","Corrente"))):
            check = QCheckBox(self.t(en,pt))
            check.setChecked(i != 2)
            check.toggled.connect(lambda value, i=i: self.trend.set_series(i,value))
            self.series.append(check)
            row.addWidget(check)
        row.addStretch()
        self.period = QComboBox()
        for n in (5,10,30,60,120):
            self.period.addItem(f"{n} s",n)
        self.period.setCurrentIndex(self.period.findData(30))
        self.period.currentIndexChanged.connect(lambda _: self.trend.set_window(self.period.currentData()))
        row.addWidget(self.period)
        v.addLayout(row)
        v.addWidget(self.trend,1)
        return g

    def build_io(self):
        g = QGroupBox(self.t("Virtual terminals","Terminais virtuais"))
        v = QGridLayout(g)
        v.setHorizontalSpacing(14)
        v.setVerticalSpacing(10)
        v.setColumnStretch(0, 1)
        v.setColumnStretch(1, 1)
        v.setColumnStretch(2, 1)
        self.di = []
        self.do = []
        for i in range(4):
            check = QCheckBox(f"DI{i+1}")
            check.toggled.connect(lambda value,i=i: self.send("di",i+1,value))
            v.addWidget(check,i//2,i%2)
            self.di.append(check)
        for i in range(2):
            label = QLabel(f"DO{i+1} —")
            v.addWidget(label,i,2)
            self.do.append(label)
        self.ai = spin(0,10,2)
        self.ai_unit = QComboBox()
        self.ai_unit.addItems(["V","mA"])
        self.ai_unit.currentTextChanged.connect(self.ai_unit_changed)
        self.ai.editingFinished.connect(self.send_ai)
        airow = QHBoxLayout()
        self.ai_label = QLabel("AI1")
        airow.addWidget(self.ai_label)
        airow.addWidget(self.ai)
        airow.addWidget(self.ai_unit)
        self.ai_processed = QLabel("0.0 %")
        airow.addWidget(self.ai_processed)
        v.addLayout(airow,2,0,1,3)
        self.ao = QLabel("AO1 —")
        v.addWidget(self.ao,3,0,1,3)
        v.setRowStretch(4,1)
        return g

    def ai_unit_changed(self, unit):
        self.ai.setMaximum(10 if unit=="V" else 20)
        self.send_ai()

    def send_ai(self):
        self.send("ai", self.ai.value(), self.ai_unit.currentText())

    def build_simulation(self):
        g = QGroupBox(self.t("Simulation","Simulação"))
        v = QFormLayout(g)
        v.setHorizontalSpacing(14)
        v.setVerticalSpacing(8)
        v.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.AllNonFixedFieldsGrow)
        self.load = QSpinBox()
        self.load.setRange(0,100)
        self.load.setSuffix(" %")
        self.load.setKeyboardTracking(False)
        self.load.editingFinished.connect(lambda: self.send("load",self.load.value()/100))
        self.supply = spin(0,600,1," V")
        self.supply.editingFinished.connect(lambda: self.send("supply",self.supply.value()))
        v.addRow(self.t("Mechanical load","Carga mecânica"),self.load)
        v.addRow(self.t("Supply voltage","Tensão de alimentação"),self.supply)
        self.inject = QComboBox()
        for kind, codes, mapping in (("fault",(21,22,51,70,72,248),FAULTS),
                                      ("alarm",(46,50,148),ALARMS)):
            for code in codes:
                self.inject.addItem(f"{kind[0].upper()}{code:04d} — {mapping[code][int(self.window.pt)]}",(kind,code))
        button = QPushButton(self.t("Inject","Injetar"))
        button.clicked.connect(lambda: self.send(*self.inject.currentData()))
        row = QHBoxLayout()
        row.addWidget(self.inject,1)
        row.addWidget(button)
        v.addRow(row)
        clear = QPushButton(self.t("Clear cause","Remover causa"))
        clear.clicked.connect(lambda: self.send("clear_injection"))
        reset = QPushButton("Reset")
        reset.clicked.connect(lambda: self.send("reset"))
        row = QHBoxLayout()
        row.addWidget(clear)
        row.addWidget(reset)
        v.addRow(row)
        self.fault_state = QLabel()
        self.fault_state.setWordWrap(True)
        v.addRow(self.fault_state)
        return g

    def update_snapshot(self, s, values):
        self.snapshot = s
        t = self.t
        self.server_state.setText((t("Server paused","Servidor interrompido") if s.paused else t("Server running","Servidor ativo"))
                                  + " · " + s.transport.upper() if s.transport else t("Server stopped","Servidor parado"))
        self.server_start.setEnabled(not s.transport)
        self.server_stop.setEnabled(bool(s.transport))
        self.server_pause.setEnabled(bool(s.transport))
        self.server_pause.setText(t("Resume traffic","Retomar tráfego") if s.paused else t("Pause traffic","Interromper tráfego"))
        state = STATE.get(int(float(values[6][0])), ("Unknown","Desconhecido"))[int(self.window.pt)]
        self.hmi_state.setText(("REM" if s.remote else "LOC") + "   ·   " + state)
        self.display.setText(f"{abs(s.frequency):.1f} Hz")
        run,ref,direction,remote,jog,forward,enabled,hmi_run = s.hmi
        self.start.setEnabled(run and not s.fault)
        self.stop.setEnabled(run)
        self.ref.setEnabled(ref)
        self.loc.setEnabled(remote)
        self.direction.setEnabled(direction)
        self.direction.setText(t("Forward","Horário") if forward else t("Reverse","Anti-horário"))
        self.jog.setEnabled(jog and not s.fault)
        self.enable.setEnabled(run)
        self.enable.setText(t("Disable","Desabilitar") if enabled else t("Enable","Habilitar"))
        sync(self.ref,float(values[121][0]))
        self.source_note.setText(t("Run source: ","Fonte de comando: ")+enum_label(227 if s.remote else 224,int(float(values[227 if s.remote else 224][0])),self.window.pt))
        numbers = {"freq":s.frequency,"rpm":s.motor.rpm,"current":s.motor.current,
                   "voltage":s.motor.voltage,"power":s.motor.electrical_w/1000,
                   "torque":s.motor.torque_nm,"dc":float(values[4][0]),"pf":s.motor.power_factor}
        for key, n in numbers.items():
            value,unit = self.metrics[key]
            precision = 0 if key in ("rpm","voltage","dc") else 2 if key in ("current","torque","pf","power") else 1
            value.setText(f"{n:.{precision}f} {unit}".strip())
        self.trend.add(s)
        for i, w in enumerate(self.di):
            w.setToolTip(f"P{263+i:04d} · "+enum_label(263+i,int(float(values[263+i][0])),self.window.pt))
            with QSignalBlocker(w):
                w.setChecked(s.di[i])
        for i,w in enumerate(self.do):
            w.setText(f"DO{i+1} · "+("ON" if s.do[i] else "OFF"))
            w.setToolTip(f"P{275+i:04d} · "+enum_label(275+i,int(float(values[275+i][0])),self.window.pt))
            w.setStyleSheet("color: #32845a; font-weight: 600" if s.do[i] else "")
        if not self.ai.hasFocus() and not self.ai_unit.hasFocus():
            with QSignalBlocker(self.ai_unit), QSignalBlocker(self.ai):
                self.ai_unit.setCurrentText(s.ai[1])
                self.ai.setMaximum(10 if s.ai[1]=="V" else 20)
                self.ai.setValue(s.ai[0])
        self.ai_processed.setText(f"{s.ai[2]:.1f} %")
        self.ai_label.setToolTip("P0231 · "+enum_label(231,int(float(values[231][0])),self.window.pt))
        self.ao.setText(f"AO1: {s.ao[0]:.2f} {s.ao[1]} ({s.ao[2]:.1f} %)")
        self.ao.setToolTip("P0251 · "+enum_label(251,int(float(values[251][0])),self.window.pt))
        sync(self.load,round(s.load*100))
        sync(self.supply,s.supply)
        parts=[]
        if s.fault:
            parts.append(f"F{s.fault:04d} — "+FAULTS.get(s.fault,("Fault","Falha"))[int(self.window.pt)])
        if s.alarm:
            parts.append(f"A{s.alarm:04d} — "+ALARMS.get(s.alarm,("Alarm","Alarme"))[int(self.window.pt)])
        if any(s.injection):
            parts.append(t("Injected cause active","Causa injetada ativa"))
        self.fault_state.setText(" · ".join(parts) or t("No active faults or alarms","Sem falhas ou alarmes ativos"))
        self.fault_state.setStyleSheet("color: #c45b5b" if s.fault else "color: #b58a35" if s.alarm else "")
