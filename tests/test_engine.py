import shutil
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HERE))

from siyaq import Siyaq
from siyaq.engine import Engine, open_best


def marks(checker, text):
    return [(mark["typed"], mark["offered"]) for mark in checker.check(text)]


@unittest.skipUnless((HERE / "siyaq/libsiyaq.so").exists(), "run engine/build.sh first")
class TestEngine(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.engine = Engine()

    def test_marks(self):
        self.assertEqual(marks(self.engine, "حصل الطالب علي جائزة كبيرة من الجامعة في نهاية العام."), [("علي", "على")])
        self.assertEqual(marks(self.engine, "وقال المصدر أن الاجتماع سيعقد غدا في المدينة."), [("أن", "إن")])

    def test_after_said(self):
        text = "وقال لافروف انه ينبغي ان يشارك الجميع في التصدي للازمة المالية العالمية لان هذا سيساعد في إعادة بناء الثقة الدولية."
        self.assertIn(("انه", "إنه"), marks(self.engine, text))

    def test_right_sentences(self):
        for text in ("يجب علي أن أذهب الآن.", "انكسرت المرآة أمس.", "بدا سامي مستاء.", "أكد المصدر أن الاجتماع سيعقد غدا."):
            self.assertEqual(marks(self.engine, text), [], text)

    def test_places(self):
        text = "😀 حصل الطالب علي جائزة كبيرة من الجامعة في نهاية العام."
        found = list(self.engine.check(text))
        self.assertEqual([text[mark["start"] : mark["end"]] for mark in found], ["علي"])

    def test_odd_text(self):
        for text in ("", " ", "\0", "\ud800", "ـــ", "ً", "ا" * 5000, "علي " * 3000, "<s>\t\n|"):
            list(self.engine.check(text))

    def test_bad_file(self):
        with tempfile.TemporaryDirectory() as folder:
            for content in (b"", b"\x1f\x8b\x08", (HERE / "siyaq/sentences.gz").read_bytes()[:5000]):
                (Path(folder) / "bad.gz").write_bytes(content)
                with self.assertRaises(ValueError):
                    Engine(Path(folder) / "bad.gz")

    def test_without_library(self):
        with tempfile.TemporaryDirectory() as folder:
            shutil.copy(HERE / "siyaq/sentences.gz", folder)
            checker = open_best(Path(folder))
            self.assertIsInstance(checker, Siyaq)
            self.assertEqual(marks(checker, "حصل علي جائزة"), marks(Siyaq(), "حصل علي جائزة"))


if __name__ == "__main__":
    unittest.main()
