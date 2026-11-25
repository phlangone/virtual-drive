"""Iniciar aplicação desktop VirtualDrive e teste básico do pacote congelado."""
import sys
import tempfile
from pathlib import Path

from PySide6.QtCore import QSettings, QTimer
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication
from .ui.main_window import MainWindow


def set_app_icon(app):
    # O recurso fica ao lado do módulo também no pacote congelado.
    icon = QIcon(str(Path(__file__).with_name('assets') / 'hmi.svg'))
    if icon.isNull():
        raise RuntimeError('Ícone da aplicação indisponível')
    app.setWindowIcon(icon)


def smoke_test(marker):
    """Exercitar GUI empacotada, thread de trabalho e escuta TCP antes da distribuição."""
    with tempfile.TemporaryDirectory() as tmp:
        settings = QSettings(str(Path(tmp) / "smoke.ini"), QSettings.Format.IniFormat)
        app = QApplication([sys.argv[0]])
        app.setApplicationName("VirtualDrive")
        set_app_icon(app)
        window = MainWindow(settings=settings)
        stage = 0
        failures = []

        def failed(message):
            failures.append(str(message))
            app.exit(1)

        def observe(s):
            nonlocal stage
            if stage == 0:
                stage = 1
                window.send("hmi", "run", True)
            elif stage == 1 and s.frequency > 0:
                stage = 2
                window.send("hmi", "run", False)
            elif stage == 2 and s.stopped:
                stage = 3
                window.send("start", "tcp", ("127.0.0.1", 0, 1))
            elif stage == 3 and s.transport == "tcp":
                stage = 4
                window.send("stop")
            elif stage == 4 and not s.transport:
                stage = 5
                window.close()

        # Evitar diálogos modais de erro na execução sem tela.
        window.worker.error.disconnect(window.show_error)
        window.worker.error.connect(failed)
        window.worker.snapshot.connect(observe)
        window.show()
        timer = QTimer(window)
        timer.setSingleShot(True)
        timer.timeout.connect(lambda: failed("Smoke test timed out"))
        timer.start(20000)
        result = app.exec()
        timer.stop()
        if result == 0 and stage == 5 and window._closed and not failures:
            Path(marker).write_text("VirtualDrive frozen smoke test passed\n", encoding="utf-8")
            return 0
        return 1


def main():
    if len(sys.argv) == 3 and sys.argv[1] == "--smoke-test":
        return smoke_test(sys.argv[2])
    app=QApplication(sys.argv)
    app.setApplicationName("VirtualDrive")
    set_app_icon(app)
    app.setOrganizationName("VirtualDrive")
    window=MainWindow()
    window.show()
    return app.exec()


if __name__=="__main__":
    raise SystemExit(main())
