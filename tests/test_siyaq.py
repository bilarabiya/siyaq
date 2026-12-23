import json
import subprocess
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HERE))

from siyaq import Siyaq, bare, fold, tokens

MODEL = Siyaq()
SCRIPT = """
import { readFileSync } from 'node:fs';
import { gunzipSync } from 'node:zlib';
import { Siyaq, tokens } from './js/siyaq.js';
const model = new Siyaq(new Uint8Array(gunzipSync(readFileSync('siyaq/siyaq.gz'))));
const texts = JSON.parse(readFileSync(0, 'utf8'));
console.log(JSON.stringify(texts.map((text) => [tokens(text), model.check(text, 0.3)])));
"""


def fixed(text):
    for mark in reversed(list(MODEL.check(text))):
        text = text[: mark["start"]] + mark["offered"] + text[mark["end"] :]
    return text


class Check(unittest.TestCase):
    def test_real_words_in_the_wrong_place(self):
        for typed, meant in (
            ("حصل علي جائزة في عام 2010", "حصل على جائزة في عام 2010"),
            ("ذهب إلي المدينة", "ذهب إلى المدينة"),
            ("لا أستطيع لان الوقت متأخر", "لا أستطيع لأن الوقت متأخر"),
            ("هي المرة الأولي في التاريخ", "هي المرة الأولى في التاريخ"),
        ):
            self.assertEqual(fixed(typed), meant)

    def test_the_same_words_in_their_place(self):
        for text in (
            "كان محمد علي باشا واليا على مصر",
            "حصل على جائزة في عام 2010",
            "هذه مدرسة كبيرة في المدينة",
            "كأن شيئا لم يكن",
            "لدي كتاب جديد",
            "أدعي الثقة عند كل حاجز",
            "قال إنه سيعود، وقال أنه سيعود",
            "",
            "Vim 9 ١٢٣ !؟",
        ):
            self.assertEqual(list(MODEL.check(text)), [], text)

    def test_marks_do_not_matter(self):
        self.assertEqual(fixed("حَصَلَ علي جائزة"), "حَصَلَ على جائزة")
        self.assertEqual(bare("كِتَـــابٌ"), "كتاب")

    def test_places_are_those_of_the_text(self):
        text = "وقال: (حصل علي جائزة)، ثم Vim"
        mark = next(MODEL.check(text))
        self.assertEqual(text[mark["start"] : mark["end"]], "علي")
        for word, start, end in tokens(text):
            self.assertTrue(word.startswith("<") or bare(text[start:end]) == word)

    def test_every_offer_keeps_the_same_letters(self):
        for typed, offers in MODEL.pairs.items():
            for offered, _ in offers:
                self.assertEqual(fold(typed), fold(offered))
                self.assertIn(offered, MODEL.times)

    def test_both_languages_agree(self):
        texts = [line.split("\t")[0].replace("[", "").replace("]", "") for line in (HERE / "judged/sentences.tsv").read_text(encoding="utf-8").splitlines()[1:]]
        texts += ["", "علي", "کتاب علي الطاولة", "إلى\nعلي 5 kg", "و"]
        done = subprocess.run(["node", "--input-type=module", "-e", SCRIPT], input=json.dumps(texts), capture_output=True, text=True, cwd=HERE, check=True)
        for text, (words, marks) in zip(texts, json.loads(done.stdout)):
            self.assertEqual([list(word) for word in tokens(text)], words)
            mine = list(MODEL.check(text, 0.3))
            self.assertEqual([{**mark, "sure": 0} for mark in mine], [{**mark, "sure": 0} for mark in marks])
            for one, two in zip(mine, marks):
                self.assertAlmostEqual(one["sure"], two["sure"], delta=0.0011)


if __name__ == "__main__":
    unittest.main()
