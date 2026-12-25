#!/usr/bin/env python3
import argparse
import csv
import re
import subprocess
import sys
import zlib
from collections import deque
from concurrent.futures import ProcessPoolExecutor
from html import unescape
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent)]

from letters import tokens

EVERY = 50


def read(group, spaces, shortest, left_out, whole):
    from count import plain

    used, aside = [], []
    for page in group:
        space = re.search(r"<ns>(\d+)</ns>", page).group(1)
        body = re.search(r"<text[^>]*>(.*?)</text>", page, re.S)
        if space not in spaces or "<redirect " in page or not body:
            continue
        words = [word for word, _, _ in tokens(plain(unescape(body.group(1))))]
        if len(words) < shortest:
            continue
        title = unescape(re.search(r"<title>(.*?)</title>", page).group(1))
        name = title if whole else title.split("/")[0]
        kept = title in left_out or zlib.crc32(name.encode()) % EVERY == 0
        (aside if kept else used).append(" ".join(words) + " <s>")
    return "\n".join(used), "\n".join(aside)


def dump(options, left_out):
    from count import pages

    wiki = options.kind == "wikipedia"
    spaces, shortest = (("0",), 40) if wiki else (("0", "104"), 30)
    unpack = subprocess.Popen(["bzip2", "-dc", options.source], stdout=subprocess.PIPE, text=True, encoding="utf-8")
    with open(options.out / f"{options.name}.txt", "w") as used, open(options.out / f"{options.name}-aside.txt", "w") as aside, ProcessPoolExecutor(options.workers) as pool:
        waiting = deque()

        def save():
            for text, file in zip(waiting.popleft().result(), (used, aside)):
                if text:
                    file.write(text + "\n")

        for group in pages(unpack.stdout, 200 if wiki else 100):
            waiting.append(pool.submit(read, group, spaces, shortest, left_out if wiki else (), wiki))
            if len(waiting) > 4 * options.workers:
                save()
        while waiting:
            save()
    if unpack.wait():
        raise SystemExit(f"{options.source} could not be unpacked")


def sentences(options):
    lines = subprocess.run(["bzip2", "-dc", options.source], capture_output=True, text=True, check=True).stdout.splitlines()
    with open(options.out / f"{options.name}.txt", "w") as used, open(options.out / f"{options.name}-aside.txt", "w") as aside:
        for line in lines:
            number, _, text = line.split("\t", 2)
            if int(number) % 10 == 0:
                aside.write(text + "\n")
            else:
                used.write(" ".join(word for word, _, _ in tokens(text)) + " <s>\n")


def main():
    parser = argparse.ArgumentParser(description="Turn a dump into lines of words, with some pages kept aside")
    parser.add_argument("kind", choices=["wikipedia", "wikisource", "wikiquote", "tatoeba"])
    parser.add_argument("source")
    parser.add_argument("name")
    parser.add_argument("--imla", type=Path, default=HERE.parent.parent / "imla")
    parser.add_argument("--out", type=Path, default=HERE.parent / "build/teach")
    parser.add_argument("--workers", type=int, default=5)
    options = parser.parse_args()
    options.out.mkdir(parents=True, exist_ok=True)
    if options.kind == "tatoeba":
        return sentences(options)
    sys.path.insert(0, str(options.imla.resolve()))
    with open(options.imla / "correct/articles.tsv", encoding="utf-8", newline="") as source:
        dump(options, {row["title"] for row in csv.DictReader(source, delimiter="\t")})


if __name__ == "__main__":
    main()
