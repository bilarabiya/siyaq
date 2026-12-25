#!/usr/bin/env python3
import argparse
import csv
import json
import math
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np
import torch
from net import Net

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent)]

from letters import FOLD, GROUP, LONG, places, sentence

from siyaq import Siyaq, tokens

SWAPS = ("اأ", "اإ", "أا", "أإ", "إأ", "ةه", "هة", "يى", "ىي")
SETS = ({"يى", "ىي"}, {"هة"}, {"ةه"}, {"أا", "إا"})
LINE, DOWN, UP = 2.33, 2, 3
DEAREST = 5


class Reader:
    def __init__(self, data, net):
        saved = torch.load(net, map_location="cpu", weights_only=True)
        self.net = Net(**saved["cfg"])
        self.net.load_state_dict(saved["sd"])
        self.net.eval()
        table, arrays = json.loads((data / "table.json").read_text(encoding="utf-8")), np.load(data / "table.npz")
        self.known = {word: at for at, word in enumerate(table["known"], 1)}
        self.codes = {letter: at for at, letter in enumerate(table["letters"], 2)}
        self.times = dict(zip(table["words"], arrays["times"].tolist()))
        self.forms = defaultdict(list)
        for word, good in zip(table["words"], arrays["good"]):
            if good:
                self.forms[word.translate(FOLD)].append(word)

    def read(self, texts):
        rows, unique, spots = [sentence(text)[:400] for text in texts], {}, []
        long = max(map(len, rows))
        ids, empty = torch.zeros(len(rows), long, dtype=torch.long), torch.ones(len(rows), long, dtype=torch.bool)
        for row, words in enumerate(rows):
            for at, (word, _, _) in enumerate(words):
                ids[row, at], empty[row, at] = unique.setdefault(word.translate(FOLD), len(unique)), False
                if word[0].isalpha():
                    spots += [(row, at, place, kind) for place, kind, _ in places(word)]
        letters, known = torch.zeros(len(unique), LONG, dtype=torch.long), torch.zeros(len(unique), dtype=torch.long)
        for word, number in unique.items():
            known[number] = self.known.get(word, 0)
            if word[0].isalpha():
                for place, letter in enumerate(word[:LONG]):
                    letters[number, place] = self.codes.get(letter, 1)
        at, place, kind = (torch.tensor(part) for part in zip(*((row * long + at, place, kind) for row, at, place, kind in spots)))
        with torch.no_grad():
            chances = self.net(letters, known, ids, at, place, kind, empty).log_softmax(-1).tolist()
        found = defaultdict(dict)
        for (row, at, place, _), chance in zip(spots, chances):
            found[row, at][place] = chance
        for row, words in enumerate(rows):
            marks = {}
            for at, (word, start, end) in enumerate(words):
                chance = found.get((row, at))
                if chance:
                    value = lambda form: sum(chance[place][GROUP[form[place]][1]] for place in chance)
                    rivals = [(value(form), form) for form in self.forms[word.translate(FOLD)] if form != word]
                    if rivals:
                        best, offered = max(rivals)
                        marks[start] = word, offered, best - value(word)
            yield marks


def clues(reader, beside, costs, text, start, typed, offered, gain):
    found = tokens(text)
    at = next((at for at, (_, begin, end) in enumerate(found) if begin == start and end > begin), None)
    paired = offered in [word for word, _ in beside.pairs.get(typed, ())]
    top = beside.best([word for word, _, _ in found], at) if paired and at is not None else None
    sure = top[1] if top and top[0] == offered else 0
    changed = {a + b for a, b in zip(typed, offered) if a != b}
    price = sum(min(costs[b + a], DEAREST) for a, b in zip(typed, offered) if a != b)
    common = math.log(reader.times.get(typed, 0) + 1) / 5
    return [
        gain / 3,
        min(gain, 3) / 3,
        price / 5,
        sure,
        float(sure > 0),
        float(paired),
        math.log(reader.times.get(offered, 0) + 1) / 5,
        common,
        *(float(swap in changed) for swap in SWAPS),
        float(len(typed) < 4),
        float(typed[0] in "أن" and typed[-1] not in "ةه"),
        float(typed in ("علي", "إلي", "الي")),
        *(float(bool(changed & group)) * common for group in SETS),
    ]


def fit(rows, right, weight, hold=0.03):
    middle, spread = rows.mean(0), rows.std(0) + 1e-3
    given = np.c_[(rows - middle) / spread, np.ones(len(rows))]
    found = np.zeros(given.shape[1])
    pull = hold * len(right) * 0.3
    for _ in range(60):
        chance = 1 / (1 + np.exp(-given @ found))
        slope = given.T @ (weight * (chance - right)) + pull * np.r_[found[:-1], 0]
        bend = (given * (weight * chance * (1 - chance))[:, None]).T @ given + pull * np.diag(np.r_[np.ones(len(found) - 1), 1e-6])
        found -= np.linalg.solve(bend, slope)
    weights = found[:-1] / spread
    return weights, found[-1] - weights @ middle


def main():
    parser = argparse.ArgumentParser(description="Weigh the clues with the marks that were read and judged")
    parser.add_argument("--data", type=Path, default=HERE.parent / "build/teach")
    options = parser.parse_args()
    reader, beside = Reader(options.data, options.data / "net.pt"), Siyaq()
    costs = json.loads((HERE / "costs.json").read_text(encoding="utf-8"))
    with open(HERE.parent / "judged/fitting.tsv", encoding="utf-8", newline="") as source:
        judged = list(csv.DictReader(source, delimiter="\t", quoting=csv.QUOTE_NONE))
    rows, right, weight = [], [], []
    texts = [row["text"].replace("[", "").replace("]", "") for row in judged]
    marks = [found for at in range(0, len(texts), 32) for found in reader.read(texts[at : at + 32])]
    for row, text, found in zip(judged, texts, marks):
        start = row["text"].index("[")
        typed, offered, gain = found[start]
        if offered != row["offered"]:
            print("no longer offered:", row["text"], offered)
            continue
        rows.append(clues(reader, beside, costs, text, start, typed, offered, gain))
        right.append(row["right"] == "yes")
        weight.append(float(row["weight"]))
    weights, bias = fit(np.array(rows), np.array(right, float), np.array(weight))
    formula = {"bias": float(bias), "w": weights.tolist(), "line": LINE, "down": DOWN, "up": UP}
    (options.data / "formula.json").write_text(json.dumps(formula), encoding="utf-8")
    print(len(rows), "judged marks,", sum(right), "right")


if __name__ == "__main__":
    main()
