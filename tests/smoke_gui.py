# SPDX-License-Identifier: GPL-3.0-or-later
"""Takes every test in the real window. Needs a (hidden) display, and
XDG_DATA_HOME set to an empty folder: python tests/smoke_gui.py"""
import os
import sys
import tempfile
import time
import traceback

os.environ["SONA_EDUCATION_SILENT"] = "1"
os.environ["XDG_DATA_HOME"] = tempfile.mkdtemp(prefix="sona3-smoke-")
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import gi  # noqa: E402

gi.require_version("Gtk", "3.0")
from gi.repository import Gtk  # noqa: E402

from sona_education_3 import app as sona  # noqa: E402
from sona_education_3.accounts import UserStore  # noqa: E402
from sona_education_3.common import Progress  # noqa: E402
from sona_education_3.content import EXAMS  # noqa: E402

failed = True


def pump():
    while Gtk.events_pending():
        Gtk.main_iteration()


def widgets(root):
    yield root
    if isinstance(root, Gtk.Container):
        for child in root.get_children():
            yield from widgets(child)


def unlabelled(win):
    """Every button, box and text field must have a name for readers."""
    for w in widgets(win):
        if w.get_mapped() and w.get_can_focus() and isinstance(
                w, (Gtk.Button, Gtk.Entry, Gtk.Scale, Gtk.TextView)):
            text = w.get_accessible().get_name()
            assert text, (w, w.get_toplevel().get_title())


def choose(view, right=True):
    pump()
    assert view.passage_box.get_mapped() == bool(view.question.passage)
    assert all(r.get_mapped() for r in view.radios)
    a = view.question.answer
    view.radios[a if right else (a + 1) % 4].set_active(True)


def run(application):
    win = sona.Window(application)
    win.present()
    pump()
    login = win.sections["login"]
    login.show_create()
    pump()
    unlabelled(win)
    assert win.store.validate_new("Sam", "abcd", "abce")
    win.create_profile("Sam", "secret1")
    pump()
    unlabelled(win)
    win.sign_out()
    login.choose("Sam")
    assert login.view == "pin"
    assert not win.store.verify("Sam", "wrong")
    win.sign_in("Sam")

    # Leave in the middle of a timed test, start afresh, and continue.
    act = win.sections["act"]
    part = act.exam.tests[0].parts[0]
    win.settings.set("time", 1.5)
    win.open_section("act")
    act.menu_box.get_children()[1].clicked()
    act.menu_box.get_children()[1].clicked()
    assert act.path == [act.exam.tests[0], part]
    act.menu_box.get_children()[2].clicked()
    pump()
    unlabelled(win)
    view = act._activity
    assert view.left == 630, view.left
    assert view.passage_view.is_focus()
    choose(view)
    view.on_next()
    pump()
    assert view.question_label.is_focus()
    view.on_next()  # skip one
    choose(view)
    view.on_previous()
    view.on_previous()
    assert view.chosen() == view.question.answer
    view.on_next()
    end = time.time() + 2.5
    while time.time() < end:
        pump()
    assert 625 <= view.left < 630, view.left
    act.back()
    pump()
    assert "In progress at question 2" in win.get_focus().get_label()
    left = view.left
    end = time.time() + 2
    while time.time() < end:
        pump()
    assert view.left == left, "the clock must stop when you leave"
    win.progress = Progress(UserStore().user_dir("Sam"))
    act.open_part(part, True)
    view = act._activity
    pump()
    assert view.index == 1 and view.left == left
    while view.index < 9:
        view.on_next()
    view.on_next()
    assert not view.done and "not answered" in view.feedback.get_text()
    view.on_next()
    assert "2 out of 10" in view.result_label.get_text()
    view.on_review()
    pump()
    unlabelled(win)
    act.open_part(part, True)
    act._activity.left = 1
    end = time.time() + 2.5
    while time.time() < end:
        pump()
    assert "Time is up" in act._activity.result_label.get_text()
    assert not win.progress.unfinished
    win.settings.set("time", 0)

    count = 0
    for exam in EXAMS:
        section = win.sections[exam.key]
        win.open_section(exam.key)
        pump()
        assert win.stack.get_visible_child() is section
        unlabelled(win)
        for t, test in enumerate(exam.tests):
            section.menu_box.get_children()[1 + t].clicked()
            for p, part in enumerate(test.parts):
                section.menu_box.get_children()[1 + p].clicked()
                section.menu_box.get_children()[1].clicked()
                view = section._activity
                while not view.done:
                    pump()
                    view.on_submit()
                    assert not view.answered
                    choose(view)
                    view.on_submit()
                    assert view.next_btn.is_focus()
                    view.on_next()
                assert "100 percent" in view.result_label.get_text()
                pump()
                unlabelled(win)
                section.back()
                section.menu_box.get_children()[2].clicked()
                view = section._activity
                while not view.done:
                    choose(view)
                    view.on_next()
                assert "100 percent" in view.result_label.get_text()
                section.back()
                section.back()
                pump()
                assert win.get_focus() is section.menu_box.get_children()[1 + p]
                assert "score 100" in win.get_focus().get_label()
                count += 2
            section.back()
        section.open_tips()
        pump()
        unlabelled(win)
        section.back()
        section.back()
        assert win.stack.get_visible_child_name() == "home"
    assert len(Progress(UserStore().user_dir("Sam")).quizzes) == 32
    for size in (1, 1):
        win.change_text_size(size)
    for theme in ("dark", "light", "yellow"):
        win.settings.set("theme", theme)
        win.apply_style()
        for page in ("progress", "settings"):
            win.open_section(page)
            pump()
            unlabelled(win)
    win.sections["settings"].on_reset()
    win.sign_out()
    win.sign_in(None)
    win.open_section("progress")
    if len(sys.argv) > 1:  # save pictures of some pages
        win.sign_in("Sam")
        for page in ("home", "act", "quiz", "progress", "settings"):
            if page == "home":
                win.go_home()
            elif page == "quiz":
                act.open_part(act.exam.tests[0].parts[0], True)
            else:
                win.open_section(page)
            end = time.time() + 1
            while time.time() < end:
                pump()
            w = win.get_window()
            from gi.repository import Gdk
            Gdk.pixbuf_get_from_window(w, 0, 0, w.get_width(), w.get_height()) \
                .savev(os.path.join(sys.argv[1], page + ".png"), "png", [], [])
    global failed
    failed = False
    print("ALL OK, %d sections taken" % count)


class TestApp(Gtk.Application):
    def __init__(self):
        super().__init__(application_id="org.sona.Education3.Smoke")

    def do_activate(self):
        try:
            run(self)
        except Exception:
            traceback.print_exc()
        self.quit()


TestApp().run([])
sys.exit(1 if failed else 0)
