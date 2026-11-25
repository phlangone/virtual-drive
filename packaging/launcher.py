"""PyInstaller entry point (absolute import for frozen execution)."""
from virtualdrive.app import main

if __name__ == "__main__":
    raise SystemExit(main())
