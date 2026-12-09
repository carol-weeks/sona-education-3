# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026  Sona Education 3 contributors
"""Taking one section of a practice test.

Practice tells the answer after every question. A test is like the real one:
you may go back, there may be a time limit, and answers come at the end.
"""

from gi.repository import Gdk, GLib, Gtk

from .common import (LessonView, alert_label, body_label, button_row, letter,
                     make_button, reading_view, set_a11y, set_group, shuffled)
from .model import Question


def clock(seconds):
    minutes, seconds = divmod(max(0, seconds), 60)
    words = []
    if minutes:
        words.append("%d minute%s" % (minutes, "" if minutes == 1 else "s"))
    if seconds or not words:
        words.append("%d second%s" % (seconds, "" if seconds == 1 else "s"))
    return " ".join(words)


class TestView(Gtk.Box):
    def __init__(self, section, part, timed):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        self.section = section
        self.ctx = section.ctx
        self.part = part
        self.timed = timed  # True for a test, False for practice
        self.name = part.saved_name(timed)
        saved = self.ctx.progress.unfinished.get(self.name)
        self.resumed = bool(saved)
        if saved:
            self.questions = [Question(*q) for q in saved["questions"]]
            self.answers = saved["answers"]
            self.index = saved["index"]
            self.left = saved["left"]
        else:
            self.questions = [shuffled(q) for q in part.questions]
            self.answers = [None] * len(self.questions)
            self.index = 0
            times = self.ctx.settings.get("time") if timed else 0
            self.left = int(part.minutes * 60 * times) or None
        self.done = False       # the whole section is finished
        self.answered = False   # this practice question is answered
        self.warned = False     # told about empty answers
        self.radios = []
        self.shown_passage = None

        self.progress_label = body_label()
        self.time_label = body_label()
        self.time_btn = make_button("_Time left", self.tell_time)
        self.passage_box = self.make_passage_box()
        self.question_label = body_label(focusable=True)
        self.choice_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL,
                                  spacing=6)
        self.feedback = alert_label()
        self.submit_btn = make_button("_Submit answer", self.on_submit)
        self.next_btn = make_button("_Next question", self.on_next)
        self.prev_btn = make_button("Pre_vious question", self.on_previous)
        self.leave_btn = make_button(
            "Save and _leave", lambda *_: self.leave(),
            "Your place is kept. Shortcut: Escape")
        self.restart_btn = make_button(
            "Start _over", self.on_restart, "Begin this section again")
        self.result_label = alert_label()
        self.review_btn = make_button(
            "Review the _answers", self.on_review,
            "Every question with your answer and the right answer")
        self.again_btn = make_button("Try _again", self.on_restart)
        self.exit_btn = make_button("Back to _menu",
                                    lambda *_: section.back())
        self.working = (self.progress_label, self.time_label, self.time_btn,
                        self.passage_box, self.question_label,
                        self.choice_box, self.feedback, self.submit_btn,
                        self.next_btn, self.prev_btn, self.leave_btn,
                        self.restart_btn)
        self.ending = (self.result_label, self.review_btn, self.again_btn,
                       self.exit_btn)
        for widget in self.working + self.ending:
            widget.show_all()
            widget.set_no_show_all(True)
            self.pack_start(widget, False, False, 0)
        for widget in self.ending:
            widget.hide()
        self.time_label.set_visible(self.left is not None)
        self.time_btn.set_visible(self.left is not None)
        self.connect("key-press-event", self.on_key)
        self.ticking = 0
        if self.left is not None:
            self.ticking = GLib.timeout_add_seconds(1, self.on_tick)
        self.show_question()

    def make_passage_box(self):
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        self.passage_view = reading_view("Passage")
        label = Gtk.Label.new_with_mnemonic("_Passage")
        label.set_xalign(0)
        label.set_mnemonic_widget(self.passage_view)
        scroller = Gtk.ScrolledWindow()
        scroller.set_shadow_type(Gtk.ShadowType.IN)
        scroller.set_min_content_height(170)
        scroller.add(self.passage_view)
        row = button_row()
        row.pack_start(make_button(
            "_Read passage aloud", lambda *_: self.ctx.speaker.say(
                self.question.passage, force=True)), False, False, 0)
        row.pack_start(make_button(
            "Stop rea_ding", lambda *_: self.ctx.speaker.stop()),
            False, False, 0)
        for widget in (label, scroller, row):
            box.pack_start(widget, False, False, 0)
        return box

    @property
    def question(self):
        return self.questions[self.index]

    def start_focus(self):
        return (self.passage_view if self.question.passage
                else self.question_label)

    # -- time -----------------------------------------------------------------
    def on_tick(self):
        if self.done or self.get_toplevel() is self or \
                not isinstance(self.get_toplevel(), Gtk.Window):
            self.ticking = 0
            return False
        if not self.get_mapped():  # left, so the clock stands still
            return True
        self.left -= 1
        if self.left <= 0:
            self.ticking = 0
            self.keep_choice()
            self.finish("Time is up. ")
            return False
        if self.left in (300, 60):
            self.ctx.tell("%s left." % clock(self.left))
        if self.left % 60 == 0:
            self.show_time()
        if self.left % 5 == 0:
            self.save()
        return True

    def show_time(self):
        minutes = -(-self.left // 60)
        self.time_label.set_text("About %d minute%s left" % (
            minutes, "" if minutes == 1 else "s"))

    def tell_time(self, *_):
        self.ctx.tell("%s left." % clock(self.left))

    # -- questions ------------------------------------------------------------
    def on_key(self, _widget, event):
        if event.state & (Gdk.ModifierType.CONTROL_MASK |
                          Gdk.ModifierType.MOD1_MASK):
            return False
        if self.done or self.answered:
            return False
        if event.keyval in (Gdk.KEY_Return, Gdk.KEY_KP_Enter):
            if any(r.is_focus() for r in self.radios):
                self.on_next() if self.timed else self.on_submit()
                return True
            return False
        char = chr(Gdk.keyval_to_unicode(event.keyval) or 0).lower()
        for keys in ("1234", "abcd"):
            i = keys.find(char)
            if 0 <= i < len(self.radios):
                self.radios[i].set_active(True)
                self.radios[i].grab_focus()
                return True
        return False

    def show_question(self):
        q, n = self.question, len(self.questions)
        self.answered = self.warned = False
        last = self.index == n - 1
        where = "Question %d of %d" % (self.index + 1, n)
        self.progress_label.set_text("%s. %s" % (self.part.title, where))
        if self.left is not None:
            self.show_time()
        new_passage = bool(q.passage) and q.passage != self.shown_passage
        if new_passage:
            buf = self.passage_view.get_buffer()
            buf.set_text(q.passage)
            buf.place_cursor(buf.get_start_iter())
        self.shown_passage = q.passage
        self.passage_box.set_visible(bool(q.passage))
        self.question_label.set_text(q.text)
        set_a11y(self.question_label, "%s. %s" % (where, q.text))
        set_group(self.choice_box, q.text)
        for child in self.choice_box.get_children():
            self.choice_box.remove(child)
        self.radios = []
        # A hidden first member, so no real answer starts out selected.
        group = self.unchosen = Gtk.RadioButton()
        for i, choice in enumerate(q.choices):
            radio = Gtk.RadioButton.new_with_label_from_widget(
                group, "%s. %s" % (letter(i), choice))
            radio.get_child().set_line_wrap(True)
            self.radios.append(radio)
            self.choice_box.pack_start(radio, False, False, 0)
        if self.timed and self.answers[self.index] is not None:
            self.radios[self.answers[self.index]].set_active(True)
        for radio in self.radios:
            radio.show_all()
        self.choice_box.set_sensitive(True)
        self.feedback.set_text("")
        self.submit_btn.set_visible(not self.timed)
        self.next_btn.set_visible(self.timed)
        self.next_btn.set_label("_Finish this section" if last
                                else "_Next question")
        self.next_btn.set_use_underline(True)
        self.prev_btn.set_visible(self.timed and self.index > 0)
        spoken = "%s. %s%s %s" % (
            where,
            "Passage: %s " % q.passage if new_passage else "", q.text,
            " ".join("%s: %s." % (letter(i), c)
                     for i, c in enumerate(q.choices)))
        if self.resumed:
            self.resumed = False
            text = "Continuing where you left off. "
            self.ctx.notify(text + where)
            spoken = text + spoken
        elif new_passage:
            self.ctx.notify("%s, with a new passage." % where)
        (self.passage_view if new_passage
         else self.question_label).grab_focus()
        self.ctx.say(spoken)

    def chosen(self):
        for i, radio in enumerate(self.radios):
            if radio.get_active():
                return i
        return None

    def keep_choice(self):
        if self.timed and not self.done:
            self.answers[self.index] = self.chosen()

    def save(self):
        if self.done:
            return
        self.keep_choice()
        self.ctx.progress.keep_place(
            self.name, self.questions, self.index, self.answers, self.left)

    def leave(self):
        if not self.done and not self.answered:
            self.save()
        self.section.back()

    def on_submit(self, *_):
        q, choice = self.question, self.chosen()
        if choice is None:
            self.feedback.set_text("Please choose an answer first.")
            self.ctx.tell("Please choose an answer first.")
            return
        self.answered = True
        self.answers[self.index] = choice
        right = q.choices[q.answer].rstrip(".")
        text = ("Correct! " if choice == q.answer else
                "Not quite. The correct answer is %s: %s. " % (
                    letter(q.answer), right)) + q.explanation
        last = self.index == len(self.questions) - 1
        # Saved now, so nothing is lost if the app closes suddenly.
        if last:
            self.ctx.progress.record(self.name, self.score(),
                                     len(self.questions))
        else:
            self.ctx.progress.keep_place(self.name, self.questions,
                                         self.index + 1, self.answers, None)
        self.feedback.set_text(text)
        self.choice_box.set_sensitive(False)
        self.submit_btn.hide()
        self.next_btn.set_label("See my _results" if last
                                else "_Next question")
        self.next_btn.set_use_underline(True)
        self.next_btn.show()
        self.next_btn.grab_focus()
        self.ctx.tell(text)

    def on_next(self, *_):
        last = self.index == len(self.questions) - 1
        self.keep_choice()
        if not last:
            self.index += 1
            self.show_question()
            if self.timed:
                self.save()
            return
        empty = [i + 1 for i, a in enumerate(self.answers) if a is None]
        if empty and not self.warned:
            self.warned = True
            text = ("You have not answered question%s %s. Go back, or press "
                    "Finish again to finish." % (
                        "" if len(empty) == 1 else "s",
                        ", ".join(map(str, empty))))
            self.feedback.set_text(text)
            self.ctx.tell(text)
            return
        self.finish()

    def on_previous(self, *_):
        self.keep_choice()
        self.index -= 1
        self.show_question()
        self.save()

    def on_restart(self, *_):
        self.done = True
        self.ctx.progress.forget_place(self.name)
        self.section.open_part(self.part, self.timed)

    # -- results --------------------------------------------------------------
    def score(self):
        return sum(a == q.answer
                   for a, q in zip(self.answers, self.questions))

    def finish(self, before=""):
        self.done = True
        score, total = self.score(), len(self.questions)
        if self.timed:
            self.ctx.progress.record(self.name, score, total)
        pct = round(100 * score / total)
        text = "%s%s finished. You scored %d out of %d, which is %d percent. " \
            "%s" % (before, self.part.title, score, total, pct,
                    "Excellent work!" if pct >= 90 else
                    "Good job! Keep practicing." if pct >= 70 else
                    "Keep practicing. You can do it!")
        for widget in self.working:
            widget.hide()
        self.result_label.set_text(text)
        for widget in self.ending:
            widget.show()
        self.result_label.grab_focus()
        self.ctx.say(text)

    def on_review(self, *_):
        lines = []
        for n, (q, a) in enumerate(zip(self.questions, self.answers), 1):
            lines.append("%d. %s\n%s. Your answer: %s.\nRight answer: %s. %s"
                         % (n, q.text,
                            "Right" if a == q.answer else "Missed",
                            "none" if a is None
                            else q.choices[a].rstrip("."),
                            q.choices[q.answer].rstrip("."), q.explanation))
        self.section.open_activity(LessonView(
            self.section, [(self.part.title + " answers",
                            "\n\n".join(lines))]))
