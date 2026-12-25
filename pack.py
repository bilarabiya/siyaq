#!/usr/bin/env python3
import argparse
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
COUNTRIES = "AE BH DJ DZ EG IQ JO KM KW LB LY MA MR OM PS QA SA SD SO SY TD TN YE".split()
MOMENT = (2026, 1, 1, 0, 0, 0)

CHECKERS = """<?xml version="1.0" encoding="UTF-8"?>
<oor:component-data xmlns:oor="http://openoffice.org/2001/registry" xmlns:xs="http://www.w3.org/2001/XMLSchema" oor:name="Linguistic" oor:package="org.openoffice.Office">
  <node oor:name="ServiceManager">
    <node oor:name="GrammarCheckers">
      <node oor:name="io.github.bilarabiya.siyaq" oor:op="fuse">
        <prop oor:name="Locales" oor:type="oor:string-list"><value>{locales}</value></prop>
      </node>
    </node>
  </node>
</oor:component-data>
"""

DESCRIPTION = """<?xml version="1.0" encoding="UTF-8"?>
<description xmlns="http://openoffice.org/extensions/description/2006" xmlns:xlink="http://www.w3.org/1999/xlink">
  <version value="{version}"/>
  <identifier value="io.github.bilarabiya.siyaq"/>
  <display-name><name lang="en">Siyaq, Arabic words in their sentence</name><name lang="ar">سياق</name></display-name>
  <publisher><name xlink:href="https://bilarabiya.github.io" lang="en">Bilarabiya</name><name xlink:href="https://bilarabiya.github.io" lang="ar">بالعربية</name></publisher>
  <platform value="all"/>
</description>
"""

MANIFEST = """<?xml version="1.0" encoding="UTF-8"?>
<manifest:manifest xmlns:manifest="http://openoffice.org/2001/manifest">
  <manifest:file-entry manifest:media-type="application/vnd.sun.star.uno-component;type=Python" manifest:full-path="checker.py"/>
  <manifest:file-entry manifest:media-type="application/vnd.sun.star.configuration-data" manifest:full-path="checkers.xcu"/>
</manifest:manifest>
"""


def pack(model, library, target, version):
    files = {
        "checker.py": (HERE / "office/checker.py").read_bytes(),
        "pythonpath/siyaq/__init__.py": (HERE / "siyaq/__init__.py").read_bytes(),
        "pythonpath/siyaq/engine.py": (HERE / "siyaq/engine.py").read_bytes(),
        "pythonpath/siyaq/sentences.gz": model.read_bytes(),
        "pythonpath/siyaq/libsiyaq.so": library.read_bytes(),
        "LICENSE": (HERE / "LICENSE").read_bytes(),
        "LICENSES/CC-BY-SA-4.0.txt": (HERE / "LICENSES/CC-BY-SA-4.0.txt").read_bytes(),
        "LICENSES/NOTICES.txt": (HERE / "engine/NOTICES.txt").read_bytes(),
        "SOURCES.md": (HERE / "siyaq/SOURCES.md").read_bytes(),
        "checkers.xcu": CHECKERS.format(locales=" ".join(f"ar-{country}" for country in COUNTRIES)),
        "description.xml": DESCRIPTION.format(version=version),
        "META-INF/manifest.xml": MANIFEST,
    }
    target.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as package:
        for name, content in sorted(files.items()):
            entry = zipfile.ZipInfo(name, MOMENT)
            entry.compress_type = zipfile.ZIP_DEFLATED
            entry.external_attr = 0o644 << 16
            package.writestr(entry, content)
    return target


def main():
    parser = argparse.ArgumentParser(description="Pack the checker for LibreOffice")
    parser.add_argument("--model", type=Path, default=HERE / "siyaq/sentences.gz")
    parser.add_argument("--library", type=Path, default=HERE / "build/libsiyaq.so")
    parser.add_argument("--out", type=Path, default=HERE / "build/packages")
    options = parser.parse_args()
    version = (HERE / "VERSION").read_text(encoding="utf-8").strip()
    print(pack(options.model, options.library, options.out / f"siyaq-{version}.oxt", version))


if __name__ == "__main__":
    main()
