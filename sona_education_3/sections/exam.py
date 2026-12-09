# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026  Sona Education 3 contributors
"""The ACT app and the SAT app: choose a test, a section, and how to take it."""

from ..common import LessonView, Section
from ..testing import TestView

TIMES = [(0, "No time limit"), (1, "Standard time"),
         (1.5, "Time and a half"), (2, "Double time")]


class ExamSection(Section):
    def __init__(self, ctx, exam):
        self.exam = exam
        self.key = exam.key
        self.title = exam.name
        self.intro = exam.description
        super().__init__(ctx)
        self.path = []   # [test] or [test, part]
        self.spots = [0, 0, 0]  # the button last used at each depth

    # -- how the learner is doing, in words ---------------------------------
    def status(self, part, timed=None):
        progress, words = self.ctx.progress, []
        for mode in ((False, True) if timed is None else (timed,)):
            name = part.saved_name(mode)
            kind = "" if timed is not None else (
                "test " if mode else "practice ")
            best = progress.quizzes.get(name)
            saved = progress.unfinished.get(name)
            if saved:
                words.append("%sin progress at question %d" % (
                    kind, saved["index"] + 1))
            if best:
                words.append("best %sscore %d percent" % (
                    kind, best["percent"]))
        return (", ".join(words) or "not started").capitalize()

    # -- menus --------------------------------------------------------------
    def build_menu(self):
        depth = len(self.path)
        if depth == 0:
            intro = self.intro + "."
            items = []
            for n, test in enumerate(self.exam.tests, 1):
                done = sum(any(p.saved_name(t) in self.ctx.progress.quizzes
                               for t in (False, True)) for p in test.parts)
                items.append(("Practice test _%d. %d of %d sections finished."
                              % (n, done, len(test.parts)),
                              lambda t=test: self.go([t]),
                              ", ".join(p.title for p in test.parts)))
            items.append(("About the test, and _helpful tips", self.open_tips,
                          "What is on the %s, accommodations, and tips"
                          % self.exam.name))
        elif depth == 1:
            test = self.path[0]
            intro = "%s %s. Choose a section." % (self.exam.name, test.title)
            items = [("Section _%d: %s. %s." % (n, p.title, self.status(p)),
                      lambda p=p: self.go([test, p]),
                      "%d questions" % len(p.questions))
                     for n, p in enumerate(test.parts, 1)]
        else:
            part = self.path[1]
            times = self.ctx.settings.get("time")
            limit = ("no time limit" if not times else
                     "%g minutes" % (part.minutes * times))
            intro = "%s. %d questions." % (part.title, len(part.questions))
            items = [
                ("_Practice. %s." % self.status(part, False),
                 lambda: self.open_part(part, False),
                 "Hear the answer after every question"),
                ("Take the _test, %s. %s." % (limit, self.status(part, True)),
                 lambda: self.open_part(part, True),
                 "Answers come at the end. Change the time limit in "
                 "Settings."),
            ]
        wrapped = [(label, lambda i=i, cb=cb: self.use(i, cb), tip)
                   for i, (label, cb, tip) in enumerate(items)]
        self.set_menu(intro, wrapped)
        self._first = self.menu_box.get_children()[1 + self.spots[depth]]

    def use(self, position, callback):
        depth = len(self.path)
        self.spots[depth] = position
        self.spots[depth + 1:] = [0] * (2 - depth)
        callback()

    def go(self, path):
        self.path = path
        self.show_menu()

    def show_menu(self):
        self.build_menu()
        super().show_menu()

    def on_show(self):
        self.path = []
        self.spots = [0, 0, 0]
        super().on_show()

    def open_part(self, part, timed):
        self.open_activity(TestView(self, part, timed))

    def open_tips(self):
        self.open_activity(LessonView(self, self.exam.tips))

    def back(self):
        if self.stack.get_visible_child_name() == "activity":
            view = self._activity
            if isinstance(view, TestView) and not view.done \
                    and not view.answered:
                view.save()
            super().back()
        elif self.path:
            self.ctx.speaker.stop()
            self.go(self.path[:-1])
        else:
            super().back()
