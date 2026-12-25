#!/usr/bin/env python3
import argparse
import gzip
import json
import struct
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np
import torch

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent)]

from formula import DEAREST
from letters import FOLD, GROUP, LONG, SETS
from prepare import refused

COMMON = 8
SPLIT = {"ا": SETS[0], "ض": SETS[3]}
LAST = {"ي": SETS[1], "ه": SETS[2]}


def all_forms(table, arrays, dictionary):
    words, times = table["words"], arrays["times"].tolist()
    groups = defaultdict(dict)
    for word, good, count in zip(words, arrays["good"], times):
        if good and count >= COMMON and len(word) <= LONG:
            groups[word.translate(FOLD)][word] = count
    others = set()
    for plain, group in groups.items():
        open_places = [(at, SPLIT.get(letter) or (LAST.get(letter) if at == len(plain) - 1 else None)) for at, letter in enumerate(plain)]
        for word in group:
            others.update(word[:at] + letter + word[at + 1 :] for at, letters in open_places if letters for letter in letters)
    others = [word for word in others if word not in groups[word.translate(FOLD)]]
    counts, bad = dict(zip(words, times)), refused(dictionary, others)
    for word in others:
        if word not in bad:
            groups[word.translate(FOLD)][word] = counts.get(word, 0)
    return sorted((plain, sorted(group.items())) for plain, group in groups.items() if len(group) > 1)


def write_forms(groups):
    out, before = bytearray(), b""
    level = lambda count: min(255, 1 + round(np.log2(count) * 10)) if count else 0
    for plain, group in groups:
        name, same = plain.encode(), 0
        while same < min(len(name), len(before), 255) and name[same] == before[same]:
            same += 1
        out += bytes([same, len(name) - same]) + name[same:] + bytes([len(group)])
        before = name
        for word, count in group:
            changes = [at << 2 | GROUP[letter][1] for at, letter in enumerate(word) if letter != plain[at]]
            out += bytes([level(count), len(changes), *changes])
    return bytes(out)


def write_net(saved):
    names, out = [], bytearray()
    for name, tensor in saved["sd"].items():
        tensor = tensor.float()
        small = tensor.dim() > 1 and name != "pos"
        names.append([name, list(tensor.shape), int(small)])
        if small:
            scale = (tensor.flatten(1).abs().amax(1) / 127).clamp(min=1e-9)
            tensor = (tensor / scale.view(-1, *[1] * (tensor.dim() - 1))).round().clamp(-127, 127).to(torch.int8)
            out += scale.numpy().astype("<f4").tobytes() + tensor.numpy().tobytes()
        else:
            out += tensor.numpy().astype("<f4").tobytes()
    return names, bytes(out)


def main():
    parser = argparse.ArgumentParser(description="Put everything learned in one file")
    parser.add_argument("--imla", type=Path, default=HERE.parent.parent / "imla")
    parser.add_argument("--data", type=Path, default=HERE.parent / "build/teach")
    parser.add_argument("--out", type=Path, default=HERE.parent / "siyaq/sentences.gz")
    options = parser.parse_args()
    table = json.loads((options.data / "table.json").read_text(encoding="utf-8"))
    forms = all_forms(table, np.load(options.data / "table.npz"), options.imla / "build/dictionary/ar")
    saved = torch.load(options.data / "net.pt", map_location="cpu", weights_only=True)
    tensors, net = write_net(saved)
    costs = json.loads((HERE / "costs.json").read_text(encoding="utf-8"))
    head = {
        "cfg": saved["cfg"],
        "tensors": tensors,
        "chars": "".join(table["letters"]),
        "formula": json.loads((options.data / "formula.json").read_text(encoding="utf-8")),
        "cost": {swap: round(min(cost, DEAREST), 5) for swap, cost in costs.items()},
    }
    beside = gzip.decompress((HERE.parent / "siyaq/siyaq.gz").read_bytes())
    parts = [json.dumps(head, ensure_ascii=False).encode(), "\n".join(table["known"]).encode(), write_forms(forms), net, beside]
    data = b"SYQ2" + b"".join(struct.pack("<I", len(part)) for part in parts) + b"".join(parts)
    options.out.write_bytes(gzip.compress(data, 9, mtime=0))
    print(len(forms), "groups of words,", options.out.stat().st_size, "bytes")


if __name__ == "__main__":
    main()
