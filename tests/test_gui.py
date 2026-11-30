"""Testes básicos Qt offscreen: todas as telas, ambos os temas e idiomas."""
import os
import time

import pytest

if os.environ.get("VIRTUALDRIVE_TEST_GUI") == "1":
    import PySide6
else:
    pytest.importorskip("PySide6")
os.environ.setdefault("QT_QPA_PLATFORM","offscreen")
from PySide6.QtCore import QSettings, QObject, Signal
from PySide6.QtWidgets import QApplication

from virtualdrive.app import set_app_icon
from virtualdrive.controller import Session
from virtualdrive.ui.main_window import MainWindow
from virtualdrive.ui.worker import Worker
from virtualdrive.ui.trend import frequency_axis


class FakeWorker(QObject):
    snapshot=Signal(object)
    bridge_changed=Signal(object)
    error=Signal(str)
    closed=Signal()

    def __init__(self):
        super().__init__()
        self.calls=[]

    def submit(self,*args):
        self.calls.append(args)

    def shutdown(self):
        self.closed.emit()


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


def test_window_navigation_and_controls(app,tmp_path):
    settings=QSettings(str(tmp_path/"gui.ini"),QSettings.Format.IniFormat)
    fake=FakeWorker()
    window=MainWindow(settings=settings,worker=fake)
    try:
        window.show()
        window.update_snapshot(Session().snapshot())
        app.processEvents()
        assert window.navigation.count()==5
        # Regressão: itens de navegação não podem se sobrepor e a bancada ocupa a área disponível.
        first=window.navigation.visualItemRect(window.navigation.item(0))
        second=window.navigation.visualItemRect(window.navigation.item(1))
        assert first.height()>=32 and second.top()>first.bottom()
        assert window.workspace.bench_split.width() >= window.workspace.bench_scroll.viewport().width()-4
        assert window.navigation.item(0).text()=="Bancada"
        assert window.workspace.period.currentData()==30
        window.workspace.period.setCurrentIndex(window.workspace.period.findData(5))
        assert window.workspace.trend.window==5
        assert window.workspace.start.isEnabled()
        window.workspace.start.click()
        assert fake.calls[-1]==("hmi","run",True)
        assert [w.text() for w in window.workspace.di]==["DI1","DI2","DI3","DI4"]
        assert window.workspace.do[0].text()=="DO1 · ON"
        assert window.workspace.ao.text().startswith("AO1:")
        assert window.workspace.di[0].toolTip().startswith("P0263")
        window.workspace.di[0].click()
        assert fake.calls[-1]==("di",1,True)
        window.parameters.search.setText("P0100")
        assert window.parameters.table.rowCount()==1
        assert window.parameters.table.columnWidth(1)==340
        assert window.parameters.table.columnWidth(2)==240
        assert window.preset.findData('io-ready')>=0
        assert window.parameters.edit.isEnabled()
        window.parameters.search.setText("P0682")
        assert not window.parameters.edit.isEnabled()
        for index in range(5):
            window.navigation.setCurrentRow(index)
            app.processEvents()
            assert window.pages.currentIndex()==index
        window.theme.setCurrentIndex(1)
        assert window.dark and settings.value("ui/theme")=="dark"
        window.language.setCurrentIndex(1)
        app.processEvents()
        assert window.navigation.item(0).text()=="Workspace"
        assert settings.value("ui/language")=="en"
        window.navigation.setCurrentRow(0)
        app.processEvents()
        assert not window.workspace.trend.grab().isNull()
        window.theme.setCurrentIndex(0)
        window.language.setCurrentIndex(0)
        app.processEvents()
        assert window.navigation.item(0).text()=="Bancada"
    finally:
        window.close()
        app.processEvents()


def test_real_worker_snapshots_and_shutdown(app):
    worker=Worker()
    snapshots=[]
    errors=[]
    closed=[]
    worker.snapshot.connect(snapshots.append)
    worker.error.connect(errors.append)
    worker.closed.connect(lambda:closed.append(True))
    def until(condition):
        deadline=time.monotonic()+5
        while not condition() and time.monotonic()<deadline:
            app.processEvents()
            time.sleep(0.01)
        assert condition()
    try:
        until(lambda:bool(snapshots))
        worker.submit("hmi","run",True)
        until(lambda:any(s.frequency>0 for s in snapshots))
        assert not errors
    finally:
        worker.shutdown()
        until(lambda:bool(closed))


@pytest.mark.parametrize("values", [[], [0], [30,30], [-30,-30], [-60,30], [0,500]])
def test_frequency_axis_headroom(values):
    low, high, ticks=frequency_axis(values)
    assert low<=0<high
    if values:
        assert high>max(values)
        if min(values)<0:
            assert low<min(values)
    assert ticks[0]==low and ticks[-1]==high
    assert all(b>a for a,b in zip(ticks,ticks[1:]))


def test_application_icon(app):
    set_app_icon(app)
    assert not app.windowIcon().isNull()
    assert not app.windowIcon().pixmap(32, 32).isNull()


def test_desktop_without_optional_bridge_dependencies(app, tmp_path, monkeypatch):
    import sys

    from virtualdrive.bridge.status import BridgeState

    monkeypatch.setitem(sys.modules, "virtualdrive.bridge.service", None)
    settings = QSettings(str(tmp_path / "without-bridge.ini"), QSettings.Format.IniFormat)
    window = MainWindow(settings)
    try:
        window.send("start", "tcp", ("127.0.0.1", 0, 1))
        deadline = time.monotonic() + 5
        while (not window.snapshot or not window.snapshot.tcp_endpoint) and time.monotonic() < deadline:
            app.processEvents()
            time.sleep(0.01)
        assert window.snapshot.tcp_endpoint is not None
        window.communication.external.start.click()
        deadline = time.monotonic() + 5
        while window.bridge_status.state is not BridgeState.FAILED and time.monotonic() < deadline:
            app.processEvents()
            time.sleep(0.01)
        assert window.bridge_status.issue == "dependencies"
        assert window.snapshot.tcp_endpoint is not None and window.isEnabled()
    finally:
        window.close()
        deadline = time.monotonic() + 5
        while not window._closed and time.monotonic() < deadline:
            app.processEvents()
            time.sleep(0.01)
        assert window._closed
