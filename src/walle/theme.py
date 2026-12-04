"""Dark or light: which colours suit the terminal's background."""

import json
import os
import re
import select
import termios
import time
from pathlib import Path

from .common import HOME


DATA = Path(__file__).resolve().parent / "data"


def ask_terminal(timeout=1.0):
    """The terminal's answer to "what's your background colour?" (OSC 11), or b"" without one. The device
    attributes query after it gets an answer from every terminal, so one that ignores OSC 11 costs no wait."""
    try:
        fd = os.open("/dev/tty", os.O_RDWR | os.O_NOCTTY)
    except OSError:
        return b""
    buf = b""
    try:
        old = termios.tcgetattr(fd)
        raw = termios.tcgetattr(fd)
        raw[3] &= ~(termios.ICANON | termios.ECHO)
        termios.tcsetattr(fd, termios.TCSANOW, raw)
        try:
            os.write(fd, b"\033]11;?\033\\\033[c")
            end = time.time() + timeout
            while not re.search(rb"\033\[\?[\d;]*c", buf) and time.time() < end:
                if not select.select([fd], [], [], max(0, end - time.time()))[0]:
                    break
                buf += os.read(fd, 256)
        finally:
            termios.tcsetattr(fd, termios.TCSAFLUSH, old)
    except (OSError, termios.error):
        pass
    finally:
        os.close(fd)
    return buf


def theme_of(reply):
    """"light" or "dark" from an OSC 11 answer like rgb:ffff/ffff/ffff, or None without a colour in it."""
    m = re.search(rb"rgb:([0-9a-f]+)/([0-9a-f]+)/([0-9a-f]+)", reply, re.I)
    if not m:
        return None
    r, g, b = (int(x, 16) / (16 ** len(x) - 1) for x in m.groups())
    return "light" if 0.2126 * r + 0.7152 * g + 0.0722 * b > 0.5 else "dark"


def claude_theme():
    """Claude Code's own /theme choice, as a hint when the terminal doesn't say."""
    try:
        theme = json.loads((HOME / ".claude.json").read_text()).get("theme") or ""
    except (OSError, ValueError, AttributeError):
        return None
    return "light" if theme.startswith("light") else "dark" if theme else None


def detect():
    """$WALLE_THEME (dark or light), else the terminal's background, else Claude Code's theme, else dark."""
    want = os.environ.get("WALLE_THEME", "auto").lower()
    if want in ("dark", "light"):
        return want
    return theme_of(ask_terminal()) or claude_theme() or "dark"
