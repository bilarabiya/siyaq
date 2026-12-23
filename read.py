#!/usr/bin/env python3
import argparse
import csv
import re
import subprocess
import sys
import zlib
from concurrent.futures import FIRST_COMPLETED, ProcessPoolExecutor, wait
from html import unescape
from pathlib import Path

import numpy as np

from siyaq import MARKS, SAME, TOKEN

HERE = Path(__file__).resolve().parent
WORDS = {}


def start(imla):
    sys.path.insert(0, str(imla))
    with open(imla / "words/common.tsv", encoding="utf-8", newline="") as source:
        rows = csv.DictReader(source, delimiter="\t", quoting=csv.QUOTE_NONE)
        WORDS.update({row["word"]: number for number, row in enumerate(rows, 4)})


def numbers(text):
    found = [0]
    for token in TOKEN.findall(text):
        if token[0] in ".،؛:؟!?\n()«»\"|*=":
            if found[-1]:
                found.append(0)
        elif token[0].isdigit():
            found.append(2)
        elif token[0].isascii():
            found.append(3)
        else:
            word = MARKS.sub("", token).translate(SAME)
            if word:
                found.append(WORDS.get(word, 1))
    return found


def read(pages, left_out, every):
    from count import plain

    used, kept = [], []
    for page in pages:
        title = unescape(re.search(r"<title>(.*?)</title>", page).group(1))
        body = re.search(r"<text[^>]*>(.*?)</text>", page, re.S)
        if "<ns>0</ns>" not in page or "<redirect " in page or not body:
            continue
        aside = title in left_out or zlib.crc32(title.encode()) % every == 0
        (kept if aside else used).extend(numbers(plain(unescape(body.group(1)))))
    return np.array(used, np.uint32).tobytes(), np.array(kept, np.uint32).tobytes()


def main():
    parser = argparse.ArgumentParser(description="Turn Wikipedia dumps into numbered words")
    parser.add_argument("dumps", nargs="+")
    parser.add_argument("--imla", type=Path, default=HERE.parent / "imla")
    parser.add_argument("--name", default="text")
    parser.add_argument("--every", type=int, default=50, help="one article in this many is kept aside")
    parser.add_argument("--workers", type=int, default=5)
    options = parser.parse_args()
    options.imla = options.imla.resolve()
    start(options.imla)
    from count import pages

    with open(options.imla / "correct/articles.tsv", encoding="utf-8", newline="") as source:
        left_out = {row["title"] for row in csv.DictReader(source, delimiter="\t")}
    out = HERE / "build"
    out.mkdir(exist_ok=True)
    total = 0
    with open(out / f"{options.name}.bin", "wb") as used, open(out / f"{options.name}-aside.bin", "wb") as kept, ProcessPoolExecutor(options.workers, initializer=start, initargs=(options.imla,)) as pool:
        waiting = set()

        def save(done):
            nonlocal total
            for job in done:
                one, two = job.result()
                used.write(one)
                kept.write(two)
                total += len(one) + len(two)

        for dump in options.dumps:
            unpack = subprocess.Popen(["bzip2", "-dc", dump], stdout=subprocess.PIPE, text=True, encoding="utf-8")
            for group in pages(unpack.stdout, 200):
                waiting.add(pool.submit(read, group, left_out, options.every))
                if len(waiting) > 16:
                    done, waiting = wait(waiting, return_when=FIRST_COMPLETED)
                    save(done)
            if unpack.wait():
                raise SystemExit(f"{dump} could not be unpacked")
        save(wait(waiting).done)
    print(total // 4, "words and signs")


if __name__ == "__main__":
    main()
