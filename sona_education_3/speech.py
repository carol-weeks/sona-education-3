# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026  Sona Education 3 contributors
"""Built-in speech output using speech-dispatcher or espeak-ng.

Screen readers share speech-dispatcher with us, so we must only ever cancel
our own speech. ("spd-say -C" cancels everyone's, which silences the reader.)
"""

import os
import shutil
import socket
import subprocess


class _Dispatcher:
    """A very small speech-dispatcher (SSIP) client with its own connection."""

    def __init__(self):
        path = os.environ.get("SPEECHD_ADDRESS", "")
        if path.startswith("unix_socket:"):
            path = path.split(":", 1)[1]
        else:
            path = os.path.join(os.environ.get("XDG_RUNTIME_DIR", ""),
                                "speech-dispatcher", "speechd.sock")
        self.sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        try:
            self.sock.settimeout(1.0)
            self.sock.connect(path)
            self.reader = self.sock.makefile("rb")
            self.command("SET SELF CLIENT_NAME user:sona-education-3:main")
        except OSError:
            self.sock.close()
            raise

    def command(self, text):
        self.sock.sendall(text.encode("utf-8", "replace") + b"\r\n")
        while True:
            line = self.reader.readline()
            if not line:
                raise OSError("speech-dispatcher closed the connection")
            if line[3:4] != b"-":
                if not line.startswith(b"2"):
                    raise OSError(line.decode("utf-8", "replace").strip())
                return

    def speak(self, text, rate):
        self.command("SET SELF RATE %d" % rate)
        self.command("SPEAK")
        lines = [("." + s) if s.startswith(".") else s
                 for s in text.splitlines()]
        self.command("\r\n".join(lines) + "\r\n.")

    def char(self, char, rate):
        self.command("SET SELF RATE %d" % rate)
        self.command("CHAR %s" % ("space" if char == " " else char))

    def cancel(self):
        self.command("CANCEL SELF")

    def close(self):
        self.sock.close()


class Speaker:
    """Speaks text aloud. Falls back silently when no speech engine exists."""

    def __init__(self):
        self.enabled = True
        self.rate = 0  # -100 (slow) .. 100 (fast)
        if os.environ.get("SONA_EDUCATION_SILENT"):
            self._engine = None  # used by the tests
        elif shutil.which("spd-say"):
            self._engine = "spd"
        elif shutil.which("espeak-ng"):
            self._engine = "espeak"
        else:
            self._engine = None
        self._proc = None
        self._conn = None

    @property
    def available(self):
        return self._engine is not None

    def _drop(self):
        if self._conn is not None:
            self._conn.close()
            self._conn = None

    def _dispatch(self, method, *args):
        """Call the dispatcher, reconnecting once. True when it worked."""
        for _attempt in range(2):
            try:
                if self._conn is None:
                    self._conn = _Dispatcher()
                getattr(self._conn, method)(*args)
                return True
            except OSError:
                self._drop()
        return False

    def say(self, text, interrupt=True, force=False):
        """Speak text. `force` speaks even if spoken feedback is switched off
        (used when the learner explicitly presses a "Read aloud" button)."""
        if not text or not self._engine or not (self.enabled or force):
            return
        if interrupt:
            self.stop()
        try:
            if self._engine == "spd":
                if not self._dispatch("speak", text, int(self.rate)):
                    # Starts speech-dispatcher if it is not running yet.
                    subprocess.Popen(
                        ["spd-say", "-r", str(int(self.rate)), "--", text],
                        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            else:
                self._proc = subprocess.Popen(
                    ["espeak-ng", "-s", str(175 + int(self.rate)), "--", text],
                    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except OSError:
            pass

    def say_char(self, name, char_mode=True):
        """Speak a single keystroke (letter echo for the typing tutor)."""
        if not self._engine or not self.enabled:
            return
        self.stop()
        if self._engine == "spd" and char_mode and len(name) == 1 and \
                self._dispatch("char", name, int(self.rate)):
            return
        self.say(name, interrupt=False)

    def stop(self):
        """Stop only what this program is saying."""
        if self._conn is not None:
            try:
                self._conn.cancel()
            except OSError:
                self._drop()
        if self._proc and self._proc.poll() is None:
            self._proc.terminate()
