"""Gerar e validar distribuição portátil Windows x64."""
import hashlib
import importlib.metadata as metadata
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys
import zipfile
import struct

from packaging.version import Version

ROOT = Path(__file__).resolve().parents[1]
DIST = ROOT / "dist"
OUTPUT = ROOT / "release-assets"
RUNTIME = ("virtualdrive", "pymodbus", "pyserial", "PySide6",
           "PySide6-Essentials", "PySide6-Addons", "shiboken6", "PyInstaller",
           "pyinstaller-hooks-contrib")


def release_tag(version):
    parsed = Version(version)
    if parsed.epoch or parsed.local or parsed.post or parsed.dev or len(parsed.release) != 3:
        raise ValueError("Release must be major.minor.patch, optionally alpha/beta/rc")
    base = ".".join(map(str, parsed.release))
    if parsed.pre:
        kind, number = parsed.pre
        base += f"-{dict(a='alpha', b='beta', rc='rc')[kind]}.{number}"
    return "v" + base


def collect_notices(bundle):
    notices = bundle / "licenses"
    notices.mkdir()
    report = []
    python_license = Path(sys.base_prefix) / "LICENSE.txt"
    if python_license.is_file():
        shutil.copy2(python_license, notices / "Python-LICENSE.txt")
    for name in RUNTIME:
        dist = metadata.distribution(name)
        folder = notices / name
        folder.mkdir()
        copied = 0
        for item in dist.files or ():
            # Preservar textos de licença e avisos fornecidos pelo pacote wheel.
            if not any(part.lower().startswith(("license", "licence", "copying", "notice"))
                       for part in item.parts):
                continue
            src = Path(dist.locate_file(item))
            if src.is_file() and src.suffix.lower() not in (".py", ".pyc", ".dll", ".pyd"):
                target = folder / str(item).replace("/", "__").replace("\\", "__")
                shutil.copy2(src, target)
                copied += 1
        report.append(f"{name} {dist.version}: {copied} license/notice files copied")
    (notices / "inventory.txt").write_text("\n".join(report) + "\n", encoding="utf-8")
    shutil.copy2(ROOT / "LICENSE", bundle / "LICENSE.txt")
    shutil.copy2(ROOT / "packaging" / "THIRD_PARTY_NOTICES.md", bundle / "THIRD_PARTY_NOTICES.md")
    shutil.copy2(ROOT / "packaging" / "START_HERE.md", bundle / "START_HERE.md")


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
        "--icon", str(icon),
        "--distpath", str(DIST), "--workpath", str(ROOT / "build" / "pyinstaller"),
        "--specpath", str(ROOT / "build"),
        str(ROOT / "packaging" / "launcher.py"),
    ], cwd=ROOT, check=True)
    bundle = DIST / "VirtualDrive"
    collect_notices(bundle)
    name = f"VirtualDrive-{tag}-windows-x64"
    archive = OUTPUT / (name + ".zip")
    with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        for path in sorted(bundle.rglob("*")):
            if path.is_file():
                z.write(path, Path("VirtualDrive") / path.relative_to(bundle))
    # Testar o ZIP extraído, não apenas o diretório de build.
    import tempfile
    with tempfile.TemporaryDirectory(prefix="virtualdrive-smoke-") as temp:
        temp = Path(temp)
        with zipfile.ZipFile(archive) as z:
            z.extractall(temp)
        marker = temp / "smoke-ok.txt"
        env = os.environ.copy()
        env["QT_QPA_PLATFORM"] = "offscreen"
        exe = temp / "VirtualDrive" / "VirtualDrive.exe"
        subprocess.run([str(exe), "--smoke-test", str(marker)], cwd=temp,
                       env=env, check=True, timeout=90)
        if not marker.is_file():
            raise RuntimeError("Frozen GUI did not complete the smoke test")
    with archive.open("rb") as stream:
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
    checksum = OUTPUT / (archive.name + ".sha256")
    checksum.write_text(f"{digest}  {archive.name}\n", encoding="ascii")
    print(f"Validated {archive.name}")
    print(f"SHA-256: {digest}")


if __name__ == "__main__":
    main()
