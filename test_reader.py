import json
import unittest
from unittest.mock import patch

import app
import qa
from reader import Paper, PAPERS, clean, chunk
from evaluate import read, grade, ROOT


class PaperTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.paper = Paper(PAPERS["bert"].read_bytes())

    def test_pdf(self):
        self.assertEqual(len(self.paper.pages), 16)
        self.assertTrue(app.preview(self.paper, 4).startswith(b"\x89PNG"))
        with self.assertRaises(ValueError):
            app.preview(self.paper, 0)

    def test_not_pdf(self):
        with self.assertRaises(ValueError):
            Paper(b"not a PDF")

    def test_hyphen(self):
        self.assertEqual(clean("ﬁne\ntun-\ning"), "fine tuning")
        self.assertTrue(all(0 < len(c) <= 600 for c in chunk("文字"*1000)))

    def test_retrieve(self):
        hits = self.paper.search("WordPiece 词表大小是多少？")
        self.assertEqual(hits[0]["page"], 4)
        self.assertTrue(all(h["text"] in self.paper.pages[h["page"]-1] for h in hits))
        self.assertEqual(self.paper.search("zzznomatch"), [])

    def test_no_backend_fallback(self):
        with patch("model.generate", side_effect=OSError("offline")):
            with self.assertRaises(OSError):
                qa.ask(self.paper, "WordPiece")
            self.assertIsNone(qa.ask(self.paper, "zzznomatch")["page"])

    def test_guards(self):
        hits = [{"page": 4, "text": "We use a 30,000 token vocabulary."}]
        raw = json.dumps({"source": 1, "quote": hits[0]["text"], "answer": "30,000"})
        self.assertEqual(qa.check(raw, hits)["page"], 4)
        for fake in [raw.replace("30,000", "40,000"), raw.replace('"30,000"', '"64"'),
                     raw.replace("1,", "5,"), "bad json", "{}"]:
            self.assertIsNone(qa.check(fake, hits)["page"])
        self.assertIsNone(qa.validate({"raw":raw}, hits, "词表多大")["page"])
        self.assertIsNone(qa.validate({"raw":raw,"review":'{"supported":false}'}, hits, "词表多大")["page"])

    def test_unit(self):
        self.assertTrue(qa.wrong_unit("需要多少次推理？", "约65小时"))
        self.assertFalse(qa.wrong_unit("需要多少次推理？", "5000万次"))
        self.assertFalse(qa.wrong_unit("总耗时是多少？", "约65小时"))
        self.assertFalse(qa.wrong_unit("次数和耗时？", "50次，2小时"))

    def test_labels(self):
        cases = read(ROOT/"cases.jsonl")
        self.assertEqual(len({x["id"] for x in cases}), 26)
        for case in cases:
            self.assertEqual(not case["pages"], case["group"] == "无依据")
            self.assertEqual(bool(case["pages"]), bool(case["pattern"]))


if __name__ == "__main__":
    unittest.main()
