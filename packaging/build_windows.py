"""Gerar e validar distribuição portátil Windows x64."""
import hashlib
import importlib.metadata as metadata
import os
from pathlib import Path
import platform
import subprocess
import sys
import tempfile
import zipfile
import struct

from packaging.version import Version

from bundle_notices import collect_notices, include_cloudflared

ROOT = Path(__file__).resolve().parents[1]
DIST = ROOT / "dist"
OUTPUT = ROOT / "release-assets"


def release_tag(version):
    parsed = Version(version)
    if parsed.epoch or parsed.local or parsed.post or parsed.dev or len(parsed.release) != 3:
        raise ValueError("Release must be major.minor.patch, optionally alpha/beta/rc")
    base = ".".join(map(str, parsed.release))
    if parsed.pre:
        kind, number = parsed.pre
        base += f"-{dict(a='alpha', b='beta', rc='rc')[kind]}.{number}"
    return "v" + base


def build_icon():
    """Gera ICO multirresolução a partir do SVG original da aplicação."""
    from PySide6.QtCore import QBuffer, QIODevice, Qt, QRectF
    from PySide6.QtGui import QImage, QPainter
    from PySide6.QtSvg import QSvgRenderer

    svg = ROOT / "src" / "virtualdrive" / "assets" / "hmi.svg"
    renderer = QSvgRenderer(str(svg))
    if not renderer.isValid():
        raise RuntimeError("SVG do ícone inválido")
    images = []
    for size in (16, 24, 32, 48, 64, 128, 256):
        image = QImage(size, size, QImage.Format.Format_ARGB32)
        image.fill(Qt.GlobalColor.transparent)
        painter = QPainter(image)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        renderer.render(painter, QRectF(0, 0, size, size))
        painter.end()
        buf = QBuffer()
        buf.open(QIODevice.OpenModeFlag.WriteOnly)
        if not image.save(buf, "PNG"):
            raise RuntimeError("Falha ao gerar PNG do ícone")
        images.append((size, bytes(buf.data())))
    header = struct.pack("<HHH", 0, 1, len(images))
    offset = 6 + 16 * len(images)
    entries = []
    for size, data in images:
        dim = size % 256
        entries.append(struct.pack("<BBBBHHII", dim, dim, 0, 0, 1, 32, len(data), offset))
        offset += len(data)
    path = ROOT / "build" / "VirtualDrive.ico"
    path.parent.mkdir(exist_ok=True)
    path.write_bytes(header + b"".join(entries) + b"".join(data for _, data in images))
    return path


def main():
    if sys.platform != "win32" or platform.machine().lower() not in ("amd64", "x86_64"):
        raise RuntimeError("Build on Windows x64")
    version = metadata.version("virtualdrive")
    tag = release_tag(version)
    if os.environ.get("GITHUB_REF_TYPE") == "tag" and os.environ.get("GITHUB_REF_NAME") != tag:
        raise RuntimeError(f"Tag must match package version: {tag}")
    OUTPUT.mkdir(exist_ok=True)
    icon = build_icon()
    subprocess.run([
        sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean",
        "--onedir", "--windowed", "--name", "VirtualDrive",
        "--copy-metadata", "virtualdrive",
        "--collect-data", "virtualdrive",
        "--hidden-import", "PySide6.QtSvg",
        "--hidden-import", "uvicorn.protocols.http.h11_impl",
        "--hidden-import", "uvicorn.lifespan.on",
        "--hidden-import", "uvicorn.loops.asyncio",
        "--icon", str(icon),
        "--distpath", str(DIST), "--workpath", str(ROOT / "build" / "pyinstaller"),
        "--specpath", str(ROOT / "build"),
        str(ROOT / "packaging" / "launcher.py"),
    ], cwd=ROOT, check=True)
    bundle = DIST / "VirtualDrive"
    executable = include_cloudflared(bundle)
    collect_notices(bundle, ROOT, executable)
    name = f"VirtualDrive-{tag}-windows-x64"
    archive = OUTPUT / (name + ".zip")
    with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        for path in sorted(bundle.rglob("*")):
            if path.is_file():
                z.write(path, Path("VirtualDrive") / path.relative_to(bundle))
    # Testar o ZIP extraído, não apenas o diretório de build.
    with tempfile.TemporaryDirectory(prefix="virtualdrive-smoke-") as temp:
        temp = Path(temp)
        with zipfile.ZipFile(archive) as z:
            z.extractall(temp)
        marker = temp / "smoke-ok.txt"
        env = os.environ.copy()
        env["QT_QPA_PLATFORM"] = "offscreen"
        exe = temp / "VirtualDrive" / "VirtualDrive.exe"
        result = subprocess.run([str(exe), "--smoke-test", str(marker)], cwd=temp, env=env, timeout=90)
        report = marker.read_text(encoding="utf-8") if marker.is_file() else "Sem relatório do executável."
        print(report, flush=True)
        if result.returncode or not report.startswith("PASS:"):
            raise RuntimeError("Frozen GUI did not complete the smoke test")
    with archive.open("rb") as stream:
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
    checksum = OUTPUT / (archive.name + ".sha256")
    checksum.write_text(f"{digest}  {archive.name}\n", encoding="ascii")
    summary = (f"Validated {archive.name}\n"
               f"ZIP size: {archive.stat().st_size:,} bytes\n"
               f"SHA-256: {digest}\n")
    print(summary, end="")
    if location := os.environ.get("GITHUB_STEP_SUMMARY"):
        with Path(location).open("a", encoding="utf-8") as output:
            output.write(f"### VirtualDrive Windows x64\n\n```text\n{summary}```\n\n"
                         f"```text\n{report}```\n")


if __name__ == "__main__":
    main()
