import ast
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from xml.etree import ElementTree

HERE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HERE))

from pack import pack


class Pack(unittest.TestCase):
    def test_package(self):
        with tempfile.TemporaryDirectory() as folder:
            one, two = (pack(HERE / "siyaq/sentences.gz", HERE / "build/libsiyaq.so", Path(folder) / name, "9.8.7") for name in ("one.oxt", "two.oxt"))
            self.assertEqual(one.read_bytes(), two.read_bytes())
            with zipfile.ZipFile(one) as package:
                names = set(package.namelist())
                for name in names:
                    if name.endswith((".xml", ".xcu")):
                        ElementTree.fromstring(package.read(name))
                    if name.endswith(".py"):
                        ast.parse(package.read(name))
                space = "{http://openoffice.org/2001/manifest}"
                listed = {entry.get(f"{space}full-path") for entry in ElementTree.fromstring(package.read("META-INF/manifest.xml"))}
                self.assertLessEqual(listed, names)
                self.assertIn(b'"9.8.7"', package.read("description.xml"))
                self.assertLessEqual({"pythonpath/siyaq/sentences.gz", "pythonpath/siyaq/libsiyaq.so", "LICENSE", "LICENSES/CC-BY-SA-4.0.txt", "SOURCES.md"}, names)


if __name__ == "__main__":
    unittest.main()
