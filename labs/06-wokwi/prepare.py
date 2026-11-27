"""Montar o sketch Web a partir das fontes canônicas do repositório."""

import argparse
import re
import shutil
import ssl
from pathlib import Path


LAB = Path(__file__).resolve().parent
CLIENT = LAB.parents[1] / "libraries" / "VirtualDriveClient" / "src"
LAB_FILES = ("sketch.ino", "tls_policy.h", "diagram.json", "libraries.txt")


def ca_header(path):
    if path is None:
        return '#pragma once\nstatic const char ROOT_CA[] = "";\n'
    pem = path.read_text(encoding="ascii").strip()
    if len(pem) > 16384:
        raise ValueError("Arquivo PEM acima de 16 KiB.")
    blocks = re.findall(r"-----BEGIN CERTIFICATE-----\n[A-Za-z0-9+/=\n]+\n-----END CERTIFICATE-----", pem)
    if not blocks or pem.split() != "\n".join(blocks).split():
        raise ValueError("Forneça somente certificados públicos no formato PEM.")
    for block in blocks:
        ssl.PEM_cert_to_DER_cert(block)
    return '#pragma once\nstatic const char ROOT_CA[] = R"VDCA(\n' + "\n".join(blocks) + '\n)VDCA";\n'


def prepare(output, ca=None):
    header = ca_header(ca)
    output = output.resolve()
    if output.name != "sketch" or output.exists():
        raise ValueError("Informe um diretório novo chamado sketch.")
    sources = sorted(path for path in CLIENT.iterdir() if path.suffix in {".cpp", ".h"})
    output.mkdir(parents=True)
    for source in [*(LAB / name for name in LAB_FILES), *sources]:
        shutil.copyfile(source, output / source.name)
    (output / "root_ca.h").write_text(header, encoding="ascii", newline="\n")
    return sources


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="Novo diretório chamado sketch.")
    parser.add_argument("--ca", type=Path, help="Arquivo PEM da CA raiz pública.")
    args = parser.parse_args()
    try:
        prepare(args.output, args.ca)
    except (OSError, ValueError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
