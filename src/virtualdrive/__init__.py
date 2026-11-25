"""Emulador educacional VirtualDrive."""
from importlib.metadata import version, PackageNotFoundError

try:
    __version__ = version("virtualdrive")
except PackageNotFoundError:
    __version__ = "0+unknown"
