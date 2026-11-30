"""Obtém o cloudflared oficial e reúne os avisos do pacote Windows."""

import hashlib
import importlib.metadata as metadata
import json
import os
import platform
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
from pathlib import Path
from urllib.request import urlopen
from zipfile import ZipFile

from packaging.requirements import Requirement
from packaging.utils import canonicalize_name

from virtualdrive.bridge.tunnel import CLOUDFLARED_VERSION

CLOUDFLARED_RELEASE = "https://github.com/cloudflare/cloudflared/releases/download"
CLOUDFLARED_REVISION = "dc57315806d5faa8715f728fd37b5302c81c467b"
CLOUDFLARED_SHA256 = "555b46c85582461d189cac30d14ad05480d612613801be9f110b8ce08c5b2113"
CLOUDFLARED_LICENSE_SHA256 = "58d1e17ffe5109a7ae296caafcadfdbe6a7d176f0bc4ab01e12a689b0499d8bd"
QT_VERSION = "6.8.3"
PYSIDE_SOURCE_SHA256 = "4d8ba75f52ea76ec0dde75b2e13b8b630239fabd93b13d75d7dea8e8009aba97"
PYSERIAL_LICENSE_SHA256 = "f91cb9813de6a5b142b8f7f2dede630b5134160aedaeaf55f4d6a7e2593ca3f3"
NOTICE_PREFIXES = ("license", "licence", "copying", "notice", "copyright", "patents",
                   "third_party_notices", "third-party-notices", "qt_attribution")
BINARY_SUFFIXES = {".exe", ".dll", ".pyd", ".py", ".pyc", ".a", ".so"}


def download(url, destination, sha256=None):
    """Falhar antes de usar o arquivo se o hash publicado não conferir."""
    pending = destination.with_suffix(destination.suffix + ".part")
    try:
        with urlopen(url, timeout=60) as response, pending.open("wb") as output:
            shutil.copyfileobj(response, output)
        if sha256 is not None:
            with pending.open("rb") as stream:
                actual = hashlib.file_digest(stream, "sha256").hexdigest()
            if actual != sha256:
                raise RuntimeError(f"SHA-256 incorreto para {destination.name}: {actual}")
        pending.replace(destination)
    finally:
        pending.unlink(missing_ok=True)


def include_cloudflared(bundle):
    directory = bundle / "tools"
    directory.mkdir()
    executable = directory / "cloudflared.exe"
    asset = f"{CLOUDFLARED_RELEASE}/{CLOUDFLARED_VERSION}/cloudflared-windows-amd64.exe"
    download(asset, executable, CLOUDFLARED_SHA256)
    return executable


def notice_file(name):
    name = Path(name)
    return name.name.lower().startswith(NOTICE_PREFIXES) and name.suffix.lower() not in BINARY_SUFFIXES


def python_distributions():
    """Percorrer dependências aplicáveis sem habilitar os extras opcionais delas."""
    roots = [("virtualdrive", {"gui", "bridge"}), ("PyInstaller", set()),
             ("pyinstaller-hooks-contrib", set())]
    visited = set()
    distributions = {}
    while roots:
        name, extras = roots.pop()
        key = canonicalize_name(name)
        item = (key, frozenset(extras))
        if item in visited:
            continue
        visited.add(item)
        distribution = metadata.distribution(name)
        distributions[key] = distribution
        for expr in distribution.requires or ():
            requirement = Requirement(expr)
            if requirement.marker is None or any(
                requirement.marker.evaluate({"extra": extra}) for extra in extras | {""}
            ):
                roots.append((requirement.name, requirement.extras))
    return sorted(distributions.items())


def collect_python_notices(directory, report):
    python_license = Path(sys.base_prefix) / "LICENSE.txt"
    target = directory / "Python-LICENSE.txt"
    version = platform.python_version()
    if python_license.is_file():
        shutil.copyfile(python_license, target)
    else:
        download(f"https://raw.githubusercontent.com/python/cpython/v{version}/LICENSE", target)
    report.append(f"Python {version}: {target.name}")

    for name, dist in python_distributions():
        copied = 0
        for item in dist.files or ():
            if not any(notice_file(part) for part in item.parts) or item.suffix.lower() in BINARY_SUFFIXES:
                continue
            source = Path(dist.locate_file(item))
            if source.is_file():
                target = directory / name / "__".join(item.parts)
                target.parent.mkdir(exist_ok=True)
                shutil.copyfile(source, target)
                copied += 1
        report.append(f"{name} {dist.version}: {copied} arquivos de licença/aviso")


def collect_upstream_notices(directory, report):
    """Suprir os textos ausentes em wheels de PySerial e Qt for Python."""
    serial = directory / "pyserial"
    serial.mkdir(exist_ok=True)
    download("https://raw.githubusercontent.com/pyserial/pyserial/v3.5/LICENSE.txt",
             serial / "UPSTREAM-LICENSE.txt", PYSERIAL_LICENSE_SHA256)
    report.append("PySerial: licença do código-fonte oficial v3.5.")

    if metadata.version("PySide6") != QT_VERSION:
        raise RuntimeError("Atualize os avisos do Qt para a versão instalada.")
    qt = directory / "Qt-for-Python"
    qt.mkdir()
    folder = f"pyside-setup-everywhere-src-{QT_VERSION}"
    source = (f"https://download.qt.io/official_releases/QtForPython/pyside6/"
              f"PySide6-{QT_VERSION}-src/{folder}.zip")
    with TemporaryDirectory(prefix="virtualdrive-notices-") as temp:
        archive = Path(temp) / "pyside-source.zip"
        download(source, archive, PYSIDE_SOURCE_SHA256)
        with ZipFile(archive) as bundle:
            for name in bundle.namelist():
                parts = name.split("/")
                if len(parts) == 3 and parts[:2] == [folder, "LICENSES"] and parts[2].endswith(".txt"):
                    (qt / parts[2]).write_bytes(bundle.read(name))
    report.append(f"Qt for Python {QT_VERSION}: textos LICENSES do arquivo-fonte oficial.")
    (qt / "QtBase-COPYRIGHT-SOURCES.txt").write_text(
        "Textos e atribuições do QtBase na versão 6.8.3:\n"
        "https://github.com/qt/qtbase/tree/v6.8.3/LICENSES\n"
        "https://download.qt.io/official_releases/qt/6.8/6.8.3/single/\n", encoding="utf-8")
    for name, checksum in (
        ("GPL-2.0-only.txt", "8177f97513213526df2cf6184d8ff986c675afb514d4e68a404010521b880643"),
        ("GPL-3.0-only.txt", "8ceb4b9ee5adedde47b31e975c1d90c73ad27b6b165a1dcd80c7c545eb65b903"),
        ("LGPL-3.0-only.txt", "da7eabb7bafdf7d3ae5e9f223aa5bdc1eece45ac569dc21b3b037520b4464768"),
    ):
        download(f"https://raw.githubusercontent.com/qt/qtbase/v{QT_VERSION}/LICENSES/{name}",
                 qt / f"QtBase-{name}", checksum)
    report.append(f"QtBase {QT_VERSION}: textos GPL e LGPL do código-fonte oficial.")


def go_output(*args):
    env = os.environ.copy()
    env.update(GOENV="off", GOTOOLCHAIN="local", GOPROXY="https://proxy.golang.org",
               GOSUMDB="sum.golang.org", GOPRIVATE="", GONOSUMDB="", GOFLAGS="")
    return subprocess.check_output(["go", *args], env=env, encoding="utf-8", timeout=300)


def cloudflared_modules(build_info):
    """Ler inclusive os módulos substituídos, como o fork do quic-go."""
    modules = {}
    original = None
    for line in build_info.splitlines():
        fields = line.strip().split("\t")
        if fields[0] == "dep":
            original = fields[1]
            modules[original] = fields[1:]
        elif fields[0] == "=>":
            modules[original] = fields[1:]
    if not modules or any(len(parts) != 3 or not parts[2].startswith("h1:") for parts in modules.values()):
        raise RuntimeError("Metadados Go do cloudflared incompletos.")
    return list(modules.values())


def module_metadata(modules):
    remaining = go_output("mod", "download", "-json", *(f"{name}@{version}" for name, version, _ in modules)).strip()
    decoder = json.JSONDecoder()
    while remaining:
        item, end = decoder.raw_decode(remaining)
        yield item
        remaining = remaining[end:].lstrip()


def copy_notices(source, destination):
    count = 0
    for path in source.rglob("*"):
        if path.is_file() and notice_file(path.name):
            target = destination / path.relative_to(source)
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(path, target)
            count += 1
    return count


def collect_cloudflared_notices(executable, directory, report):
    directory.mkdir()
    license_url = f"https://raw.githubusercontent.com/cloudflare/cloudflared/{CLOUDFLARED_REVISION}/LICENSE"
    download(license_url, directory / "LICENSE", CLOUDFLARED_LICENSE_SHA256)
    build_info = go_output("version", "-m", str(executable))
    # Não incluir caminhos do runner no artefato.
    go_version = build_info.splitlines()[0].split()[-1]
    if go_output("env", "GOVERSION").strip() != go_version:
        raise RuntimeError("A versão do Go do build deve corresponder ao cloudflared incluído.")
    (directory / "build-info.txt").write_text(
        go_version + "\n" + "\n".join(build_info.splitlines()[1:]) + "\n", encoding="utf-8")
    goroot = Path(go_output("env", "GOROOT").strip())
    for name in ("LICENSE", "PATENTS"):
        shutil.copyfile(goroot / name, directory / f"Go-{name}.txt")
    copy_notices(goroot / "src" / "vendor", directory / "Go-stdlib-vendor")

    modules = cloudflared_modules(build_info)
    expected = {(name, version): checksum for name, version, checksum in modules}
    for item in module_metadata(modules):
        name, version = item["Path"], item["Version"]
        if expected.pop((name, version), None) != item["Sum"]:
            raise RuntimeError(f"Checksum incompatível no módulo {name}@{version}")
        copied = copy_notices(Path(item["Dir"]), directory / "modules" / name)
        report.append(f"Go {name}@{version}: {copied} arquivos de licença/aviso")
    if expected:
        raise RuntimeError("Faltam módulos do inventário do cloudflared.")
    report.append(f"cloudflared {CLOUDFLARED_VERSION} ({go_version}), SHA-256 {CLOUDFLARED_SHA256}")


def collect_notices(bundle, root, executable):
    notices = bundle / "licenses"
    notices.mkdir()
    report = ["Dependências instaladas para execução e ferramentas usadas no empacotamento."]
    collect_python_notices(notices, report)
    collect_upstream_notices(notices, report)
    collect_cloudflared_notices(executable, notices / "cloudflared", report)
    (notices / "inventory.txt").write_text("\n".join(report) + "\n", encoding="utf-8")
    shutil.copyfile(root / "LICENSE", bundle / "LICENSE.txt")
    for name in ("THIRD_PARTY_NOTICES.md", "START_HERE.md"):
        shutil.copyfile(root / "packaging" / name, bundle / name)
    modules = subprocess.check_output([
        sys.executable, "-m", "PyInstaller.utils.cliutils.archive_viewer",
        "--brief", "--recursive", "VirtualDrive.exe",
    ], cwd=bundle, encoding="utf-8", timeout=60)
    (notices / "frozen-modules.txt").write_text(modules, encoding="utf-8")
    files = sorted(path.relative_to(bundle).as_posix() for path in bundle.rglob("*") if path.is_file())
    (notices / "packaged-files.txt").write_text("\n".join(files + ["licenses/packaged-files.txt"]) + "\n",
                                                encoding="utf-8")
    print("\n".join(report), flush=True)
