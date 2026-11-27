"""Verificar os arquivos distribuídos para o compilador Web."""

import re
import ssl
import tempfile
import unittest
from pathlib import Path

from prepare import CLIENT, LAB, LAB_FILES, prepare


class PrepareTests(unittest.TestCase):
    def test_copies_canonical_sources_and_project_files(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "sketch"
            prepare(output)
            sources = {item.name: item for item in CLIENT.iterdir() if item.suffix in {".h", ".cpp"}}
            sources.update({name: LAB / name for name in LAB_FILES})
            self.assertEqual({item.name for item in output.iterdir()}, set(sources))
            for name, path in sources.items():
                self.assertEqual((output / name).read_bytes(), path.read_bytes(), name)

    def test_existing_project_is_preserved(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "sketch"
            output.mkdir()
            sketch = output / "sketch.ino"
            sketch.write_text("alteracao local")
            with self.assertRaises(FileExistsError):
                prepare(output)
            self.assertEqual(sketch.read_text(), "alteracao local")

    def test_sketch_uses_placeholders(self):
        sketch = (LAB / "sketch.ino").read_text(encoding="utf-8")
        self.assertRegex(sketch, r'BRIDGE_URL\s*=\s*"SUA_URL"')
        self.assertRegex(sketch, r'SESSION_TOKEN\s*=\s*"SEU_TOKEN"')

    def test_root_bundle_loads_as_ca_certificates(self):
        header = (LAB / "root_ca.h").read_text(encoding="utf-8")
        bundle = re.search(r'R"PEM\(\n(.*?)\)PEM"', header, re.DOTALL)[1]
        context = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
        context.load_verify_locations(cadata=bundle)
        roots = re.findall(r"-----BEGIN CERTIFICATE-----.*?-----END CERTIFICATE-----", bundle, re.DOTALL)
        self.assertTrue(roots)
        trusted = set(context.get_ca_certs(binary_form=True))
        for root in roots:
            self.assertIn(ssl.PEM_cert_to_DER_cert(root), trusted)


if __name__ == "__main__":
    unittest.main()
