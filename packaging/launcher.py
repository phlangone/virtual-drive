"""Ponto de entrada PyInstaller (import absoluto para execução empacotada)."""
from virtualdrive.app import main

if __name__ == "__main__":
    raise SystemExit(main())
