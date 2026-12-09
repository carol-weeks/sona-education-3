#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Write mobile/www/content.js, so that the Android and Windows versions have
exactly the same tests as the Linux version. Run after changing a test."""
import json
import os
import sys

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, ROOT)
sys.dont_write_bytecode = True

from sona_education_3 import __version__  # noqa: E402
from sona_education_3.content import EXAMS  # noqa: E402

data = {"version": __version__, "exams": [
    {"name": e.name, "desc": e.description, "tips": e.tips, "tests": [
        {"title": t.title, "parts": [
            {"title": p.title, "minutes": p.minutes, "name": p.name, "qs": [
                {"q": q.text, "c": q.choices, "a": q.answer,
                 "e": q.explanation, "p": q.passage} for q in p.questions]}
            for p in t.parts]} for t in e.tests]} for e in EXAMS]}
with open(os.path.join(ROOT, "mobile", "www", "content.js"), "w",
          encoding="utf-8") as fh:
    fh.write("// Made by tools/export_content.py. GPL-3.0-or-later.\n")
    fh.write("const CONTENT = %s;\n" % json.dumps(data, ensure_ascii=False))
print("content.js written")
