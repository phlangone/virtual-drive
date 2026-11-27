"""Verificar cópia determinística de fontes e separação da CA pública."""

import tempfile
import unittest
from pathlib import Path

from prepare import CLIENT, LAB, LAB_FILES, prepare


class PrepareTests(unittest.TestCase):
    def test_package_uses_canonical_sources_and_empty_trust_by_default(self):
        with tempfile.TemporaryDirectory() as directory:
            first = Path(directory) / "first" / "sketch"
            second = Path(directory) / "second" / "sketch"
            prepare(first)
            prepare(second)
            sources = {item.name: item for item in CLIENT.iterdir() if item.suffix in {".h", ".cpp"}}
            sources.update({name: LAB / name for name in LAB_FILES})
            self.assertEqual({item.name for item in first.iterdir()}, {*sources, "root_ca.h"})
            for name, path in sources.items():
                self.assertEqual((first / name).read_bytes(), path.read_bytes(), name)
            self.assertEqual((first / "root_ca.h").read_text(), '#pragma once\nstatic const char ROOT_CA[] = "";\n')
            self.assertEqual({f.name: f.read_bytes() for f in first.iterdir()},
                             {f.name: f.read_bytes() for f in second.iterdir()})

    def test_private_key_or_extra_text_is_rejected_before_writing(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            path = root / "invalid.pem"
            path.write_text("-----BEGIN PRIVATE KEY-----\nZGFkb3M=\n-----END PRIVATE KEY-----\n")
            with self.assertRaises(ValueError):
                prepare(root / "sketch", path)
            self.assertFalse((root / "sketch").exists())

    def test_existing_project_is_preserved(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "sketch"
            output.mkdir()
            (output / "sketch.ino").write_text("alteracao local")
            with self.assertRaises(ValueError):
                prepare(output)
            self.assertEqual((output / "sketch.ino").read_text(), "alteracao local")


if __name__ == "__main__":
    unittest.main()
