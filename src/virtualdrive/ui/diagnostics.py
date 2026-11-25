"""Captura limitada de tráfego, bits de estado/controle e histórico de falhas da sessão."""
from collections import deque
from PySide6.QtWidgets import (
    QWidget,QVBoxLayout,QHBoxLayout,QLabel,QPushButton,QPlainTextEdit,
    QCheckBox,QTabWidget,QTableWidget,QTableWidgetItem,QHeaderView,QAbstractItemView,
)

STATUS={1:("Run command","Comando gira"),4:("Quick stop","Parada rápida"),5:("Second ramp","Segunda rampa"),
        6:("Configuration","Configuração"),7:("Alarm","Alarme"),8:("Running","Em operação"),
        9:("Enabled","Habilitado"),10:("Forward","Horário"),11:("JOG","JOG"),12:("Remote","Remoto"),
        13:("Undervoltage","Subtensão"),15:("Fault","Falha")}
CONTROL={0:("Run","Gira"),1:("Enable","Habilita"),2:("Forward","Horário"),3:("JOG","JOG"),
         4:("Remote","Remoto"),5:("Second ramp","Segunda rampa"),6:("Quick stop","Parada rápida"),7:("Reset","Reset")}


class Diagnostics(QWidget):
    def __init__(self,window):
        super().__init__()
        self.w=window
        self.t=window.t
        self.previous=None
        self.history=deque(maxlen=100)
        self.traces=None
        self.last_time=None
        v=QVBoxLayout(self)
        tabs=QTabWidget()
        v.addWidget(tabs)
        traffic=QWidget()
        tr=QVBoxLayout(traffic)
        row=QHBoxLayout()
        self.follow=QCheckBox(self.t("Auto-scroll","Rolagem automática"))
        self.follow.setChecked(True)
        row.addWidget(self.follow)
        row.addStretch()
        clear=QPushButton(self.t("Clear capture","Limpar captura"))
        clear.clicked.connect(lambda:window.send("clear_trace"))
        row.addWidget(clear)
        tr.addLayout(row)
        self.log=QPlainTextEdit()
        self.log.setReadOnly(True)
        self.log.setMaximumBlockCount(500)
        self.log.setLineWrapMode(QPlainTextEdit.LineWrapMode.NoWrap)
        self.log.setStyleSheet("font-family: Consolas, monospace;")
        tr.addWidget(self.log,1)
        tr.addWidget(QLabel(self.t("Raw RX/TX byte chunks; one entry may contain partial or multiple frames.",
                                  "Blocos brutos de bytes RX/TX; uma entrada pode conter quadros parciais ou múltiplos.")))
        tabs.addTab(traffic,self.t("Traffic","Tráfego"))
        words=QWidget()
        wl=QVBoxLayout(words)
        self.word=QLabel()
        wl.addWidget(self.word)
        self.bits=QTableWidget(16,4)
        self.bits.setHorizontalHeaderLabels(["Bit","P0680 · "+self.t("Status","Estado"),
                                             "P0682 · RTU","P0684 · TCP"])
        self.bits.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.bits.verticalHeader().hide()
        self.bits.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        wl.addWidget(self.bits)
        for i in range(16):
            for j in range(4):
                self.bits.setItem(i,j,QTableWidgetItem(str(i) if j==0 else ""))
        tabs.addTab(words,self.t("Control and status","Controle e estado"))
        faults=QWidget()
        fl=QVBoxLayout(faults)
        self.fault=QLabel()
        self.events=QPlainTextEdit()
        self.events.setReadOnly(True)
        fl.addWidget(self.fault)
        fl.addWidget(self.events)
        tabs.addTab(faults,self.t("Faults and alarms","Falhas e alarmes"))

    def update_snapshot(self,s,values):
        if self.traces!=s.traces:
            self.traces=s.traces
            scroll=self.log.verticalScrollBar().value()
            start=s.traces[0].timestamp if s.traces else 0
            self.log.setPlainText("\n".join(f"{p.timestamp-start:9.3f}  {'TX' if p.sending else 'RX'}  {p.data.hex(' ').upper()}" for p in s.traces))
            self.log.verticalScrollBar().setValue(self.log.verticalScrollBar().maximum() if self.follow.isChecked() else scroll)
        status,rtu,tcp=(values[a][1] for a in (680,682,684))
        self.word.setText(f"P0680 = 0x{status:04X}    P0682 = 0x{rtu:04X}    P0684 = 0x{tcp:04X}")
        for i in range(16):
            for j,(word,mapping) in enumerate(((status,STATUS),(rtu,CONTROL),(tcp,CONTROL)),1):
                label=mapping.get(i,("Reserved / unsupported","Reservado / não suportado"))[int(self.w.pt)]
                text=f"{(word>>i)&1}  ·  {label}"
                item=self.bits.item(i,j)
                if item.text()!=text:
                    item.setText(text)
        state=(s.fault,s.alarm,s.last_fault)
        if self.last_time is not None and s.time<self.last_time:
            self.history.clear()
            self.previous=None
        self.last_time=s.time
        if state!=self.previous:
            self.previous=state
            self.history.append(f"{s.time:9.2f} s   F{s.fault:04d}   A{s.alarm:04d}   LAST F{s.last_fault:04d}")
            self.events.setPlainText("\n".join(self.history))
        self.fault.setText(self.t("Current fault","Falha atual")+f": F{s.fault:04d}    "+
                           self.t("Alarm","Alarme")+f": A{s.alarm:04d}    "+
                           self.t("Last fault","Última falha")+f": F{s.last_fault:04d}")
