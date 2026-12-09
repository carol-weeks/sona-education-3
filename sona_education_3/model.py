# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026  Sona Education 3 contributors
"""Plain data types. No GTK here, so the phone and Windows versions can use
the same tests."""


class Question:
    def __init__(self, text, choices, answer, explanation="", passage=""):
        self.text = text
        self.choices = list(choices)
        self.answer = answer  # index into choices
        self.explanation = explanation
        self.passage = passage
