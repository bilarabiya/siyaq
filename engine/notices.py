#!/usr/bin/env python3
import json
import subprocess
from pathlib import Path

HERE = Path(__file__).resolve().parent


def cargo(*words):
    return subprocess.run(["cargo", *words], capture_output=True, text=True, check=True, cwd=HERE).stdout


used = {tuple(line.split()[:2]) for line in cargo("tree", "--locked", "-e", "normal", "--prefix", "none", "--format", "{p}").splitlines()}
texts = {}
for package in json.loads(cargo("metadata", "--locked", "--format-version", "1"))["packages"]:
    if (package["name"], "v" + package["version"]) not in used or package["name"] == "siyaq":
        continue
    folder = Path(package["manifest_path"]).parent
    files = sorted(file for file in folder.iterdir() if file.name.lower().startswith(("license", "copying", "notice")))
    if not files:
        raise SystemExit(f"{package['name']} has no license text")
    for file in files:
        title = f"{package['name']} {package['version']} ({package['license']}) {package['repository']}: {file.name}"
        texts.setdefault(file.read_text(encoding="utf-8").strip(), []).append(title)
line = "=" * 78
parts = ["The library in this package is built with the following free software, and with the Rust standard library (MIT OR Apache-2.0) https://github.com/rust-lang/rust."]
parts += ["\n".join([line, *names, line]) + "\n\n" + text for text, names in sorted(texts.items(), key=lambda item: item[1][0])]
(HERE / "NOTICES.txt").write_text("\n\n".join(parts) + "\n", encoding="utf-8")
print(len(used) - 1, "packages,", len(texts), "license texts")
