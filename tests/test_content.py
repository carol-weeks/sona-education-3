# SPDX-License-Identifier: GPL-3.0-or-later
"""Checks every question. Run: python3 tests/test_content.py"""
import os
import sys
import unittest

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from sona_education_3.content import EXAMS  # noqa: E402


class ContentTests(unittest.TestCase):
    def test_everything(self):
        self.assertEqual([e.name for e in EXAMS], ["ACT", "SAT"])
        for e in EXAMS:
            self.assertEqual(len(e.tests), 2)
            for t in e.tests:
                self.assertEqual(len(t.parts), 4)
                for p in t.parts:
                    self.assertEqual(len(p.questions), 10, p.name)
                    self.assertEqual(len({(q.text, q.passage)
                                          for q in p.questions}), 10)
                    for q in p.questions:
                        self.assertEqual(len(set(q.choices)), 4, q.text)
                        if "Math" not in p.title:
                            self.assertTrue(q.passage, q.text)
                        else:
                            self.assertFalse(q.passage, q.text)


if __name__ == "__main__":
    unittest.main()
