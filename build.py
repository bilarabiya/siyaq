#!/usr/bin/env python3
import argparse
import csv
import gzip
import json
import re
import subprocess
from collections import defaultdict
from pathlib import Path

import numpy as np

from siyaq import LATIN, NUMBER, PLACES, SHARE, SMOOTH, STEP, STOP, Siyaq, fold, key, swaps

HERE = Path(__file__).resolve().parent
UNKNOWN = "<?>"
LEAVE = {"كأن", "وكأن", "فكأن", "أتي", "آتي", "لدي", "ولدي", "آن", "وآن"}
MINE = re.compile("^[وف]?أ.+ي$")
COMMON = {"أدي", "وأدي", "فأدي", "أخري", "وأخري", "أعلي", "وأعلي", "أولي"}
MIX, ROOM = 1000003, 1 << 38
COST = {"اأ": 0, "اإ": 0, "هة": 0, "يى": 1, "ىي": 1, "اآ": 1}
THAT = re.compile("^[وفبلك]?[اأإ]ن(ه|ها|هم|هما|هن|ني|نا|ك|كم|ي|ا)?$")


def rows(path):
    with open(path, encoding="utf-8", newline="") as source:
        return list(csv.DictReader(source, delimiter="\t", quoting=csv.QUOTE_NONE))


def accepted(dictionary, words):
    command = ["hunspell", "-i", "utf-8", "-d", str(dictionary), "-l"]
    marked = set(subprocess.run(command, input="\n".join(words), capture_output=True, text=True, check=True).stdout.split())
    return [word not in marked for word in words]


class Text:
    def __init__(self, paths, imla):
        self.words = [STOP, UNKNOWN, NUMBER, LATIN] + [row["word"] for row in rows(imla / "words/common.tsv")]
        self.parts = [np.memmap(path, np.uint32, "r") for path in paths]
        numbers = {word: number for number, word in enumerate(self.words[:4])}
        self.folded = [word if number < 4 else fold(word) for number, word in enumerate(self.words)]
        self.fold = np.array([numbers.setdefault(word, len(numbers)) for word in self.folded], np.int64)
        self.names = list(numbers)
        self.times = sum(np.bincount(part, minlength=len(self.words)) for part in self.parts)
        good = [True] * 4 + accepted(imla / "build/dictionary/ar", self.words[4:])
        groups = defaultdict(list)
        for number in range(4, len(self.words)):
            if good[number]:
                groups[self.fold[number]].append(number)
        self.groups = [group for group in groups.values() if len(group) > 1]
        self.rival = np.zeros(len(self.words), bool)
        for group in self.groups:
            self.rival[group] = True

    def places(self, part):
        at = np.nonzero(self.rival[part])[0]
        return at[(at > 1) & (at < len(part) - 2)]

    def around(self, part, at, places):
        found = self.fold[part[at + places[0]]]
        if len(places) > 1:
            found = (found * MIX + self.fold[part[at + places[1]]]) % ROOM + len(self.names)
        return found


def tables(text):
    found = []
    for places in PLACES:
        whole = []
        for part in text.parts:
            at = text.places(part)
            whole.append(part[at].astype(np.int64) << 40 | text.around(part, at, places))
        whole = np.concatenate(whole)
        whole.sort()
        first = np.nonzero(np.r_[True, whole[1:] != whole[:-1]])[0]
        found.append((whole[first], np.diff(np.r_[first, len(whole)]).astype(np.int32)))
    return found


def count(table, wanted):
    at = np.minimum(np.searchsorted(table[0], wanted), len(table[0]) - 1)
    return np.where(table[0][at] == wanted, table[1][at], 0).astype(float)


def apart(text, found, sample=50):
    random, chosen = np.random.default_rng(3), defaultdict(list)
    for part in text.parts:
        at = random.permutation(text.places(part))[:12_000_000]
        word = part[at]
        order = np.argsort(word, kind="stable")
        at, word = at[order], word[order]
        first = np.nonzero(np.r_[True, word[1:] != word[:-1]])[0]
        for begin, end in zip(first, np.r_[first[1:], len(word)]):
            chosen[int(word[begin])].append((part, at[begin : min(end, begin + sample)]))
    result = {}
    for group in text.groups:
        group = sorted(group, key=lambda number: -text.times[number])
        for rare in group[1:]:
            if text.times[rare] < 20:
                continue
            common, good, seen = group[0], 0, 0
            for part, at in chosen[rare]:
                total = np.zeros(len(at))
                for table, places, smooth, share in zip(found, PLACES, SMOOTH, SHARE):
                    around = text.around(part, at, places)
                    one, two = count(table, common << 40 | around), np.maximum(count(table, rare << 40 | around) - 1, 0)
                    size_one, size_two = text.times[common], text.times[rare] - 1
                    usual = (one + two + 1) / (size_one + size_two)
                    total += share * (np.log((two + smooth * usual) / (size_two + smooth)) - np.log((one + smooth * usual) / (size_one + smooth)))
                good += (total > 0).sum()
                seen += len(at)
            if seen:
                result[common, rare] = result[rare, common] = good / seen
    return result


def offers(text, separate):
    hamza = lambda word: sum(letter in "أإآ" for letter in word)
    level = lambda word: word.translate(str.maketrans("أإ", "##"))
    pairs = {}
    for group in text.groups:
        for typed in group:
            for offered in group:
                one, two, times = text.words[typed], text.words[offered], text.times
                if typed == offered or one in LEAVE or times[offered] < 20:
                    continue
                if MINE.match(one) and one not in COMMON and "يى" in swaps(one, two):
                    continue
                ratio = times[offered] / max(times[typed], 1)
                if level(one) == level(two) and ratio < (20 if THAT.match(one) else 5):
                    continue
                if any("آ" in swap for swap in swaps(one, two)) and ratio < 3:
                    continue
                better = any(times[other] > times[offered] and hamza(text.words[other]) > hamza(two) and text.words[other][-1] == two[-1] for other in group)
                if hamza(two) < hamza(one) and (ratio < 0.2 or better):
                    continue
                if separate.get((typed, offered), 0.9) < 0.8 and (level(one) == level(two) or ratio <= 5):
                    continue
                cost = max(COST.get(swap, 3) for swap in swaps(one, two))
                if one[-1] + two[-1] in ("يى", "ىي") and 1 / 12 < 1 / ratio < 12:
                    cost += 2
                if one.endswith("على") and two.endswith("علي") and len(one) < 5:
                    cost += 5
                pairs.setdefault(one, []).append((two, cost))
    return pairs


def pack(text, found, pairs, least):
    wanted = np.zeros(len(text.words), bool)
    used = set(pairs) | {offered for offers in pairs.values() for offered, _ in offers}
    for number, word in enumerate(text.words):
        wanted[number] = word in used
    names, entries = {}, {}
    for one in range(len(text.names)):
        names[one] = text.names[one]
    known = [name != UNKNOWN for name in text.names]
    double = {}
    for part in text.parts:
        for table, places in list(enumerate(PLACES))[2:]:
            keep = found[table][0][found[table][1] >= least[1]] & (1 << 40) - 1
            at = text.places(part)
            around = text.around(part, at, places)
            keep = np.unique(keep)
            spot = np.minimum(np.searchsorted(keep, around), len(keep) - 1)
            at, around = at[keep[spot] == around], around[keep[spot] == around]
            around, first = np.unique(around, return_index=True)
            at = at[first]
            for code, left, right in zip(around.tolist(), text.fold[part[at + places[0]]].tolist(), text.fold[part[at + places[1]]].tolist()):
                double[code] = (left, right)
    for table, (keys, counts) in enumerate(found):
        keep = (counts >= least[table > 1]) & wanted[keys >> 40]
        for code, number in zip(keys[keep].tolist(), counts[keep].tolist()):
            around = code & (1 << 40) - 1
            around = (around,) if table < 2 else double[around]
            if all(known[one] for one in around):
                name = key(table, text.words[code >> 40], [names[one] for one in around])
                entries[name] = max(entries.get(name, 0), number)
    times = {word: int(times) for word, times, need in zip(text.words, text.times, wanted) if need}
    return entries, times


def write(path, entries, head):
    keys = sorted(entries)
    gaps, before = bytearray(), 0
    for one in keys:
        gap, before = one - before, one
        while gap > 127:
            gaps.append(gap & 127 | 128)
            gap >>= 7
        gaps.append(gap)
    levels = bytes(round(STEP * float(np.log2(entries[one]))) for one in keys)
    head = json.dumps({**head, "entries": len(keys)}, ensure_ascii=False, separators=(",", ":")).encode()
    path.write_bytes(gzip.compress(len(head).to_bytes(4, "little") + head + bytes(gaps) + levels, 9, mtime=0))


def fit(model, marks, pull=5.0):
    samples, right = [], []
    for row in marks:
        words = row["text"].split()
        at = next(number for number, word in enumerate(words) if word[0] == "[")
        words = [STOP, STOP] + [word.strip("[]") for word in words] + [STOP, STOP]
        typed = words[at + 2]
        cost = dict(model.pairs.get(typed, ())).get(row["offered"])
        found = cost is not None and model.look(words, at + 2, typed, row["offered"], cost)
        if found:
            samples.append(found)
            right.append(row["right"] == "yes")
    samples, right = np.array(samples), np.array(right, float)

    def solve(samples, right):
        middle, spread = samples.mean(0), samples.std(0) + 0.1
        full = np.c_[(samples - middle) / spread, np.ones(len(samples))]
        weights, hold = np.zeros(full.shape[1]), np.r_[np.full(samples.shape[1], pull), 1e-6]
        for _ in range(60):
            sure = 1 / (1 + np.exp(-full @ weights))
            weights -= np.linalg.solve((full * (sure * (1 - sure))[:, None]).T @ full + np.diag(hold), full.T @ (sure - right) + hold * weights)
        return middle, spread, weights

    fold_of = np.random.default_rng(0).permutation(len(right)) % 10
    tested = np.zeros(len(right))
    for number in range(10):
        middle, spread, weights = solve(samples[fold_of != number], right[fold_of != number])
        tested[fold_of == number] = 1 / (1 + np.exp(-np.c_[(samples[fold_of == number] - middle) / spread, np.ones((fold_of == number).sum())] @ weights))
    print(len(right), "judged marks used,", int(right.sum()), "right")
    for line in (0.5, 0.6, 0.65, 0.7, 0.75, 0.8, 0.85, 0.9):
        kept = right[tested > line]
        print(f"  above {line}: right {int(kept.sum())}, wrong {int((1 - kept).sum())}, {100 * kept.mean():.0f}%")
    return [[round(float(value), 4) for value in part] for part in solve(samples, right)]


def main():
    parser = argparse.ArgumentParser(description="Learn which word fits its neighbours")
    parser.add_argument("texts", nargs="+")
    parser.add_argument("--imla", type=Path, default=HERE.parent / "imla")
    parser.add_argument("--least", type=int, nargs=2, default=(3, 5))
    parser.add_argument("--line", type=float, default=0.8)
    parser.add_argument("--out", type=Path, default=HERE / "siyaq/siyaq.gz")
    options = parser.parse_args()
    text = Text(options.texts, options.imla)
    found = tables(text)
    pairs = offers(text, apart(text, found))
    entries, times = pack(text, found, pairs, options.least)
    head = {"times": times, "pairs": pairs, "weights": [[0], [1], [0, 0]], "line": options.line}
    write(options.out, entries, head)
    head["weights"] = fit(Siyaq(options.out), rows(HERE / "judged/marks.tsv"))
    write(options.out, entries, head)
    print(len(times), "words,", sum(map(len, pairs.values())), "pairs,", len(entries), "entries,", options.out.stat().st_size, "bytes")


if __name__ == "__main__":
    main()
