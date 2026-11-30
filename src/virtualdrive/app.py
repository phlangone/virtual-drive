"""Iniciar aplicação desktop VirtualDrive e teste básico do pacote congelado."""
import sys
from pathlib import Path

from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication
from .ui.main_window import MainWindow


def set_app_icon(app):
    # O recurso fica ao lado do módulo também no pacote congelado.
    icon = QIcon(str(Path(__file__).with_name('assets') / 'hmi.svg'))
    if icon.isNull():
        raise RuntimeError('Ícone da aplicação indisponível')
    app.setWindowIcon(icon)


def main():
    if len(sys.argv) == 3 and sys.argv[1] == "--smoke-test":
        from .ui.package_smoke import run_package_smoke

        return run_package_smoke(sys.argv[2], set_app_icon)
    app=QApplication(sys.argv)
    app.setApplicationName("VirtualDrive")
    set_app_icon(app)
    app.setOrganizationName("VirtualDrive")
    window=MainWindow()
    window.show()
    return app.exec()


if __name__=="__main__":
    raise SystemExit(main())
