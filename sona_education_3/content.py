# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026  Sona Education 3 contributors
"""The ACT and SAT practice tests, read from the text files in exams.

  @ key | name | button label (the letter after _ is the Alt key) | description
  T tip title | text
  = Practice test name
  # Section name | minutes allowed
  P passage for the questions that follow (P - means no passage)
  question | right answer | wrong | wrong | wrong | explanation
"""

import os

from .model import Question

FOLDER = os.path.join(os.path.dirname(__file__), "exams")


class Part:
    """One section of a practice test."""

    def __init__(self, exam, test, title, minutes):
        self.title = title
        self.minutes = minutes
        self.questions = []
        self.name = "%s: %s: %s" % (exam.name, test.title, title)

    def saved_name(self, timed):
        return "%s: %s" % (self.name, "test" if timed else "practice")


class Test:
    def __init__(self, title):
        self.title = title
        self.parts = []


class Exam:
    def __init__(self, key, name, label, description):
        self.key = key
        self.name = name
        self.label = label
        self.description = description
        self.tips = []
        self.tests = []


def load(folder=FOLDER):
    exams = []
    for name in sorted(os.listdir(folder)):
        if not name.endswith(".txt"):
            continue
        exam = passage = None
        with open(os.path.join(folder, name), encoding="utf-8") as fh:
            for number, line in enumerate(fh, 1):
                line = line.strip()
                if not line:
                    continue
                mark, rest = line[:2], line[2:].strip()
                parts = [p.strip() for p in rest.split("|")]
                if mark == "@ ":
                    exam = Exam(*parts)
                    exams.append(exam)
                elif mark == "T ":
                    exam.tips.append((parts[0],
                                      parts[1].replace("\\n", "\n")))
                elif mark == "= ":
                    exam.tests.append(Test(rest))
                elif mark == "# ":
                    test = exam.tests[-1]
                    test.parts.append(Part(exam, test, parts[0],
                                           int(parts[1])))
                    passage = ""
                elif mark == "P ":
                    passage = "" if rest == "-" else rest.replace("\\n", "\n")
                else:
                    parts = [p.strip() for p in line.split("|")]
                    if len(parts) != 6 or not all(parts):
                        raise ValueError("%s line %d: %s" % (name, number,
                                                             line))
                    exam.tests[-1].parts[-1].questions.append(
                        Question(parts[0], parts[1:5], 0, parts[5], passage))
    return exams


EXAMS = load()
