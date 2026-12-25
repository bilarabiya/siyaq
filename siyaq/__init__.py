import gzip
import json
import math
import re
import zlib
from array import array
from bisect import bisect_left
from itertools import accumulate
from pathlib import Path

HERE = Path(__file__).resolve().parent
MARKS = re.compile("[\u0610-\u061a\u0640\u064b-\u065f\u0670\u06d6-\u06ed\u200b-\u200f\u061c]")
TOKEN = re.compile("[\u0620-\u065f\u066e-\u06d3\u06d5-\u06ef\u06fa-\u06ff\u200c-\u200f\u061c]+|[0-9\u0660-\u0669\u06f0-\u06f9]+|[A-Za-z]+|[.\u060c\u061b:\u061f!?\n()\u00ab\u00bb\"|*=]")
SAME = str.maketrans("\u0671\u06cc\u06a9", "\u0627\u064a\u0643")
ALEF = str.maketrans("أإآ", "ااا")
LAST = {"ى": "ي", "ة": "ه"}
STOP, NUMBER, LATIN = "<s>", "<n>", "<l>"
PLACES = ((-1,), (1,), (-1, 1), (-2, -1), (1, 2))
SMOOTH = (4.0, 4.0, 2.0, 2.0, 2.0)
SHARE = (1.0, 1.0, 0.6, 0.4, 0.4)
SWAPS = ("اأ", "اإ", "اآ", "هة", "ةه", "يى", "ىي", "إا", "أا", "أإ", "إأ")
STEP = 12


def bare(word):
    return MARKS.sub("", word).translate(SAME)


def fold(word):
    word = word.translate(ALEF)
    return word[:-1] + LAST.get(word[-1], word[-1]) if len(word) > 1 else word


def tokens(text):
    found = [(STOP, 0, 0)]
    for match in TOKEN.finditer(text):
        first = match.group()[0]
        if first.isalpha() and first.isascii():
            word = LATIN
        elif first.isdigit():
            word = NUMBER
        elif first in ".،؛:؟!?\n()«»\"|*=":
            word = STOP
        else:
            word = bare(match.group())
        if word and not (word == STOP and found[-1][0] == STOP):
            found.append((word, match.start(), match.end()))
    return found + [(STOP, len(text), len(text))] * 2


def key(table, word, around):
    return zlib.crc32(f"{table} {word} {' '.join(around)}".encode())


def swaps(typed, offered):
    return {a + b for a, b in zip(typed, offered) if a != b}


def clues(typed, offered, times, counts, cost, left, right):
    (nt, no), odds, sides = times, 0.0, []
    odds = math.log((no + 0.5) / (nt + 0.5))
    for (ct, co), smooth, share in zip(counts, SMOOTH, SHARE):
        both, gain = ct + co, 0.0
        if both:
            usual = (both + 1) / (nt + no + 2)
            gain = math.log((co + smooth * usual) / (no + 0.5 + smooth)) - math.log((ct + smooth * usual) / (nt + 0.5 + smooth))
            odds += share * gain
        sides.append(gain)
    odds -= cost
    against = any(sum(counts[side]) >= 3 and sides[side] < -1 for side in (0, 1))
    support = any(counts[side][1] >= 2 and sides[side] > 0 for side in (0, 1))
    if odds <= -1 or against or not support:
        return None
    size = lambda number: math.log1p(number) / 3
    plain = [math.log((co + 0.5) / (no + 1)) - math.log((ct + 0.5) / (nt + 1)) for ct, co in counts[:2]]
    changed = swaps(typed, offered)
    return [
        odds / 5,
        math.log(no) / 5,
        math.log(nt + 1) / 5,
        *(size(number) for pair in counts for number in pair),
        max(plain) / 5,
        min(plain) / 5,
        sum(co > 0 for _, co in counts[2:]) / 3,
        sum(ct > 0 for ct, _ in counts[2:]) / 3,
        *(float(swap in changed) for swap in SWAPS),
        float(len(typed) <= 3),
        float(typed.endswith(("علي", "على"))),
        float(left.startswith("<")),
        float(right.startswith("<")),
    ]


class Siyaq:
    def __init__(self, path=HERE / "siyaq.gz"):
        data = gzip.decompress(Path(path).read_bytes())
        if data[:4] == b"SYQ2":
            data = data[-int.from_bytes(data[20:24], "little") :]
        size = int.from_bytes(data[:4], "little")
        head = json.loads(data[4 : 4 + size])
        self.times, self.pairs, self.weights, self.line = head["times"], head["pairs"], head["weights"], head["line"]
        gaps, at, end = array("L"), 4 + size, len(data) - head["entries"]
        value = shift = 0
        for byte in data[at:end]:
            value |= (byte & 127) << shift
            shift += 7
            if byte < 128:
                gaps.append(value)
                value = shift = 0
        self.keys, self.levels = array("L", accumulate(gaps)), data[end:]

    def count(self, table, word, around):
        wanted = key(table, word, around)
        at = bisect_left(self.keys, wanted)
        return 2 ** (self.levels[at] / STEP) if at < len(self.keys) and self.keys[at] == wanted else 0.0

    def look(self, words, at, typed, offered, cost):
        near = lambda step: fold(words[at + step]) if 0 <= at + step < len(words) else STOP
        counts = []
        for table, places in enumerate(PLACES):
            around = [near(step) for step in places]
            counts.append((self.count(table, typed, around), self.count(table, offered, around)))
        return clues(typed, offered, (self.times[typed], self.times[offered]), counts, cost, near(-1), near(1))

    def sure(self, found):
        middle, spread, weights = self.weights
        total = weights[-1] + sum(w * (value - m) / s for value, m, s, w in zip(found, middle, spread, weights))
        return 1 / (1 + math.exp(-total))

    def best(self, words, at):
        typed, top = words[at], None
        for offered, cost in self.pairs.get(typed, ()):
            found = self.look(words, at, typed, offered, cost)
            if found:
                sure = self.sure(found)
                if not top or sure > top[1]:
                    top = (offered, sure)
        return top

    def check(self, text, line=None):
        line = self.line if line is None else line
        found = tokens(text)
        words = [word for word, _, _ in found]
        for at, (word, start, end) in enumerate(found):
            top = self.best(words, at)
            if top and top[1] > line:
                yield {"start": start, "end": end, "typed": text[start:end], "offered": top[0], "sure": round(top[1], 3)}
