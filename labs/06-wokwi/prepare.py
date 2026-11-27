"""Reunir os arquivos para copiar ao editor Web do Wokwi."""

import argparse
import shutil
from pathlib import Path


LAB = Path(__file__).resolve().parent
CLIENT = LAB.parents[1] / "libraries" / "VirtualDriveClient" / "src"
LAB_FILES = ("sketch.ino", "diagram.json", "libraries.txt", "root_ca.h")


def prepare(output):
    sources = sorted(path for path in CLIENT.iterdir() if path.suffix in {".cpp", ".h"})
    output.mkdir(parents=True)
    for source in [*(LAB / name for name in LAB_FILES), *sources]:
        shutil.copyfile(source, output / source.name)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="Diretório novo para os arquivos.")
    args = parser.parse_args()
    try:
        prepare(args.output)
    except OSError as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
