#!/usr/bin/env python3
import argparse
import json
import subprocess
import sys
from collections import Counter
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent)]

from letters import FOLD, LETTERS, LONG, MARKS, places

RARE, KNOWN = 3, 32767


def number(path):
    seen, lines = {}, []
    with open(path, encoding="utf-8") as source:
        for line in source:
            lines.append(np.fromiter((seen.setdefault(word, len(seen)) for word in line.split()), np.int32))
    words = np.concatenate(lines)
    return path, words, list(seen), np.bincount(words, minlength=len(seen))


def refused(dictionary, words):
    command = ["hunspell", "-i", "utf-8", "-d", str(dictionary), "-l"]
    ask = lambda part: set(subprocess.run(command, input="\n".join(part), capture_output=True, text=True, check=True).stdout.split())
    with ThreadPoolExecutor(8) as pool:
        return set().union(*pool.map(ask, [words[start::8] for start in range(8)]))


def main():
    parser = argparse.ArgumentParser(description="Number the words and list the letters to be learned")
    parser.add_argument("names", nargs="+", help="names given to read.py, in the order they are counted")
    parser.add_argument("--aside", nargs="*", default=[], help="names whose pages kept aside are numbered too")
    parser.add_argument("--imla", type=Path, default=HERE.parent.parent / "imla")
    parser.add_argument("--out", type=Path, default=HERE.parent / "build/teach")
    options = parser.parse_args()
    paths = [options.out / f"{name}.txt" for name in options.names] + [options.out / f"{name}-aside.txt" for name in options.aside]
    with ProcessPoolExecutor(3) as pool:
        texts = list(pool.map(number, paths))
    times = Counter()
    for _, _, words, counts in texts[: len(options.names)]:
        for word, count in zip(words, counts.tolist()):
            times[word] += count
    signs = set(MARKS)
    keep = MARKS + [word for word, count in times.most_common() if count >= RARE and word not in signs]
    bad = refused(options.imla / "build/dictionary/ar", keep[len(MARKS) :])
    good = np.array([word not in bad for word in keep], bool)
    good[: len(MARKS)] = False
    folded = Counter()
    for word in keep:
        folded[word.translate(FOLD)] += times[word]
    known = MARKS + [word for word, _ in folded.most_common(40000) if word not in signs][: KNOWN - len(MARKS)]
    numbers = {word: at for at, word in enumerate(known, 1)}
    codes = {letter: at for at, letter in enumerate(LETTERS, 2)}
    size = len(keep) + 1
    letters = np.zeros((size, LONG), np.uint8)
    kinds, right = np.full((size, LONG), 255, np.uint8), np.full((size, LONG), 255, np.uint8)
    ids = np.zeros(size, np.int32)
    for at, word in enumerate(keep):
        plain = word.translate(FOLD)
        ids[at] = numbers.get(plain, 0)
        if at < len(MARKS):
            continue
        for place, letter in enumerate(plain[:LONG]):
            letters[at, place] = codes.get(letter, 1)
        for place, kind, form in places(word):
            kinds[at, place], right[at, place] = kind, form
    where = {word: at for at, word in enumerate(keep)}
    for path, words, names, _ in texts:
        np.array([where.get(word, size - 1) for word in names], np.int32)[words].tofile(path.with_suffix(".ids"))
    np.savez(options.out / "table.npz", letters=letters, right=right, kinds=kinds, ids=ids, good=np.append(good, False), times=np.array([times[word] for word in keep] + [0]))
    (options.out / "table.json").write_text(json.dumps({"words": keep, "known": known, "letters": LETTERS}, ensure_ascii=False), encoding="utf-8")
    print(sum(times.values()), "words and signs,", int(good.sum()), "words in the dictionary")


if __name__ == "__main__":
    main()
