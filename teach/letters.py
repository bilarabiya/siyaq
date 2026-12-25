from siyaq import TOKEN, bare

SETS = ("اأإآ", "يى", "هة", "ضظ")
FOLD = str.maketrans("أإآىةظ", "اااي" + "هض")
GROUP = {letter: (kind, at) for kind, letters in enumerate(SETS) for at, letter in enumerate(letters)}
LETTERS = sorted("ابتثجحخدذرزسشصضطعغفقكلمنهويءؤئ")
SIGNS = '.،؛:؟!?()«»"|*='
MARKS = ["<s>", "<n>", "<l>", *SIGNS]
LONG = 16


def places(word):
    for at, letter in enumerate(word[:LONG]):
        if letter in GROUP and (GROUP[letter][0] in (0, 3) or at == len(word) - 1):
            yield at, *GROUP[letter]


def tokens(text):
    found = []
    for match in TOKEN.finditer(text):
        piece = match.group()
        first = piece[0]
        if first.isascii() and first.isalpha():
            word = "<l>"
        elif first.isdigit():
            word = "<n>"
        elif first == "\n":
            word = "<s>"
        elif first in SIGNS:
            word = first
        else:
            word = bare(piece)
        if word and not (found and found[-1][0] == word and not first.isalpha()):
            found.append((word, match.start(), match.end()))
    return found


def sentence(text):
    found = tokens(text)
    if found and found[0][0] == "<s>":
        found = found[1:]
    return [("<s>", 0, 0), *found, ("<s>", len(text), len(text))]
