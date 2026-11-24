"""Searchable catalog with explicit engineering-unit edits."""
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLineEdit, QComboBox, QPushButton,
    QTableWidget, QTableWidgetItem, QHeaderView, QAbstractItemView,
    QLabel, QInputDialog, QMessageBox,
)
from virtualdrive.core.parameters import Access
from virtualdrive.devices.cfw500.catalog import CATALOG
from .labels import enum_label


class Parameters(QWidget):
    def __init__(self, window):
        super().__init__()
        self.w = window
        self.t = window.t
        self.values = {}
        self.stopped = False
        self.defs = sorted(CATALOG, key=lambda d:d.address)
        self.visible = []
        v = QVBoxLayout(self)
        row = QHBoxLayout()
        self.search = QLineEdit()
        self.search.setPlaceholderText(self.t("Search number or description","Buscar número ou descrição"))
        self.group = QComboBox()
        for en,pt,limits in (("All","Todos",(0,9999)),("Monitoring","Monitoramento",(0,99)),
                             ("Motion","Movimento",(100,199)),("Command sources","Fontes de comando",(220,228)),
                             ("I/O","Entradas e saídas",(229,299)),("Serial","Serial",(300,399)),
                             ("Motor","Motor",(399,499)),("Network","Rede",(680,799)),
                             ("Ethernet","Ethernet",(800,999))):
            self.group.addItem(self.t(en,pt),limits)
        row.addWidget(self.search,1)
        row.addWidget(self.group)
        self.edit = QPushButton(self.t("Edit value","Editar valor"))
        self.edit.clicked.connect(self.edit_selected)
        row.addWidget(self.edit)
        v.addLayout(row)
        self.table = QTableWidget(0,6)
        self.table.setHorizontalHeaderLabels([self.t("Parameter","Parâmetro"),self.t("Description","Descrição"),
            self.t("Value","Valor"),self.t("Unit","Unidade"),self.t("Raw word","Palavra bruta"),self.t("Access","Acesso")])
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.table.setAlternatingRowColors(True)
        self.table.verticalHeader().hide()
        self.table.verticalHeader().setDefaultSectionSize(25)
        h=self.table.horizontalHeader()
        h.setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        h.setSectionResizeMode(1,QHeaderView.ResizeMode.Stretch)
        h.setSectionResizeMode(2,QHeaderView.ResizeMode.Stretch)
        v.addWidget(self.table,1)
        self.details = QLabel()
        self.details.setWordWrap(True)
        self.details.setTextFormat(Qt.TextFormat.PlainText)
        v.addWidget(self.details)
        self.search.textChanged.connect(self.rebuild)
        self.group.currentIndexChanged.connect(self.rebuild)
        self.table.itemSelectionChanged.connect(self.update_detail)
        self.table.cellDoubleClicked.connect(lambda *_:self.edit_selected())
        self.rebuild()

    def name(self,d):
        return d.label_pt if self.w.pt else d.label_en

    def selected(self):
        row=self.table.currentRow()
        return self.visible[row] if 0<=row<len(self.visible) else None

    def rebuild(self,*_):
        current=self.selected()
        text=self.search.text().strip().casefold()
        lo,hi=self.group.currentData()
        self.visible=[d for d in self.defs if lo<=d.address<=hi and text in
                      f"{d.name} {d.address} {d.label_pt} {d.label_en}".casefold()]
        self.table.setRowCount(len(self.visible))
        for i,d in enumerate(self.visible):
            for j,s in enumerate((d.name,self.name(d),"",d.unit,"",d.access.value)):
                self.table.setItem(i,j,QTableWidgetItem(s))
        self.update_values(self.values,self.stopped)
        if self.visible:
            row=next((i for i,d in enumerate(self.visible) if current and d.address==current.address),0)
            self.table.selectRow(row)
        self.update_detail()

    def update_values(self,values,stopped):
        self.values,self.stopped=values,stopped
        for row,d in enumerate(self.visible):
            if d.address not in values:
                continue
            value,raw=values[d.address]
            if d.choices:
                logical=int(float(value))
                value=f"{logical} — {enum_label(d.address,logical,self.w.pt)}"
            for column,text in ((2,value),(4,f"{raw} / 0x{raw:04X}")):
                item=self.table.item(row,column)
                if item and item.text()!=text:
                    item.setText(text)
        self.update_detail()

    def editable(self,d):
        return bool(d and d.address in self.values and
                    (d.access is Access.READ_WRITE or (d.access is Access.CONFIG and self.stopped)))

    def update_detail(self):
        d=self.selected()
        self.edit.setEnabled(self.editable(d))
        if not d:
            self.details.setText(self.t("Select a parameter","Selecione um parâmetro"))
            return
        access={Access.READ_ONLY:self.t("Read only","Somente leitura"),Access.READ_WRITE:self.t("Read/write","Leitura/escrita"),
                Access.CONFIG:self.t("Configuration — motor stopped","Configuração — motor parado"),
                Access.NETWORK:self.t("Network commands only","Comandos de rede apenas")}[d.access]
        default=d.to_engineering(d.default)
        detail=f"{d.name} · {self.name(d)} · {access}\n"
        detail+=self.t("Default","Padrão")+f": {default} {d.unit}  |  "
        detail+=self.t("Range","Faixa")+f": {d.to_engineering(d.minimum)} … {d.to_engineering(d.maximum)}  |  "
        detail+=self.t("Reference","Referência")+f": {d.reference}"
        if d.note:
            detail+="\n"+d.note
        self.details.setText(detail)

    def edit_selected(self):
        d=self.selected()
        if not self.editable(d):
            return
        title=f"{d.name} — {self.name(d)}"
        value=self.values[d.address][0]
        if d.choices:
            labels=[f"{i} — {enum_label(d.address,i,self.w.pt)}" for i in d.choices]
            result,ok=QInputDialog.getItem(self,title,self.t("Value","Valor"),labels,
                                           d.choices.index(int(float(value))),False)
            if ok:
                self.w.send("parameter",d.address,d.choices[labels.index(result)])
        else:
            result,ok=QInputDialog.getText(self,title,self.t("Engineering value","Valor de engenharia")+f" ({d.unit})",
                                           text=value)
            if ok:
                self.w.send("parameter",d.address,result.strip().replace(",","."))
