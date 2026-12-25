#!/usr/bin/env python3
import argparse
import csv
import json
import subprocess
from pathlib import Path

from siyaq import STOP, Siyaq, bare, tokens
from siyaq.engine import Engine

HERE = Path(__file__).resolve().parent
ASIDE = {3, 6, 9, 12, 15, 18, 21, 24, 27}


def rows(path):
    with open(path, encoding="utf-8", newline="") as source:
        return list(csv.DictReader(source, delimiter="\t", quoting=csv.QUOTE_NONE))


def missed(dictionary, words):
    command = ["hunspell", "-i", "utf-8", "-d", str(dictionary), "-l"]
    marked = set(subprocess.run(command, input="\n".join(words), capture_output=True, text=True, check=True).stdout.split())
    return {word for word in words if word not in marked}


def mistakes(model, dictionary):
    found = rows(HERE / "judged/sentences.tsv")
    left = missed(dictionary, sorted({row["text"].split("[")[1].split("]")[0] for row in found}))
    result = {}
    for name, people in (("people we worked with", lambda n: n not in ASIDE), ("people kept aside", lambda n: n in ASIDE)):
        total = right = other = 0
        for row in found:
            before, rest = row["text"].split("[", 1)
            typed, after = rest.split("]", 1)
            if typed not in left or not people(int(row["person"])):
                continue
            total += 1
            text = before + typed + after
            marks = [mark for mark in model.check(text) if mark["start"] == len(before)]
            right += bool(marks) and marks[0]["offered"] == row["meant"]
            other += bool(marks) and marks[0]["offered"] != row["meant"]
        result[name] = {"mistakes": total, "right": right, "another word": other}
    return result


def outside(model):
    kept = {"yes": 0, "no": 0}
    for row in rows(HERE / "judged/outside.tsv"):
        words = [STOP, STOP] + row["text"].split() + [STOP, STOP]
        at = next(number for number, word in enumerate(words) if word[0] == "[")
        words[at] = words[at].strip("[]")
        top = model.best(words, at)
        kept[row["right"]] += bool(top) and top[1] > model.line and top[0] == row["offered"]
    return {"right": kept["yes"], "wrong": kept["no"]}


def fresh(engine):
    found = {}
    for row in rows(HERE / "judged/fresh.tsv"):
        before, rest = row["text"].split("[", 1)
        typed, after = rest.split("]", 1)
        marks = [mark for mark in engine.check(before + typed + after) if mark["start"] == len(before)]
        same = bool(marks) and marks[0]["offered"] == bare(row["offered"])
        answer = "same offer" if same else "another offer" if marks else "no mark"
        group = found.setdefault(row["kind"], {}).setdefault(row["right"], {})
        group[answer] = group.get(answer, 0) + 1
    return found


def main():
    parser = argparse.ArgumentParser(description="Measure the checker on real mistakes and on a text")
    parser.add_argument("--text", type=Path, help="a text whose marks are listed")
    parser.add_argument("--imla", type=Path, default=HERE.parent / "imla")
    parser.add_argument("--line", type=float)
    parser.add_argument("--model", type=Path, default=HERE / "siyaq/siyaq.gz")
    parser.add_argument("--small", action="store_true", help="measure the smaller checker, which reads only the neighbours")
    options = parser.parse_args()
    model = Siyaq(options.model) if options.small else Engine()
    if options.line and options.small:
        model.line = options.line
    if options.text:
        text = options.text.read_text(encoding="utf-8")
        marks = list(model.check(text))
        words = sum(not word.startswith("<") for word, _, _ in tokens(text))
        print(words, "words,", len(marks), "marks,", f"{1000 * len(marks) / words:.2f} in 1000")
        for mark in marks:
            near = " ".join(text[max(0, mark["start"] - 35) : mark["start"]].split()) + f" [{mark['typed']}] " + " ".join(text[mark["end"] : mark["end"] + 30].split())
            print(f"{mark.get('sure', mark.get('value')):.2f} {near} => {mark['offered']}")
        return
    found = mistakes(model, options.imla / "build/dictionary/ar")
    found.update({"news and books": outside(model)} if options.small else {"new text": fresh(model)})
    print(json.dumps(found, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
