"""Paths and small helpers the other modules share."""

import os
import re
import time
from pathlib import Path


HOME = Path.home()
CLAUDE = HOME / ".claude"
CURSOR = HOME / ".cursor"
CURRENT = os.environ.get("CLAUDE_CODE_SESSION_ID")
WORKTREE_PATTERNS = [
    re.compile(r"^(?P<root>.+?)/\.claude/worktrees/(?P<wt>[^/]+)"),
    re.compile(r"^(?P<root>.+?)/\.worktrees/(?P<wt>[^/]+)"),
    re.compile(r"/\.cursor/worktrees/(?P<repo>[^/]+)/(?P<wt>[^/]+)"),
]


def where_of(cwd):
    """(project, worktree name, repo root, worktree folder) for a session's cwd; the last three can be None."""
    if not cwd:
        return "?", None, None, None
    for pattern in WORKTREE_PATTERNS:
        m = pattern.search(cwd)
        if m:
            root = m.groupdict().get("root")
            repo = m.groupdict().get("repo") or os.path.basename(root)
            return repo, m.group("wt"), root, cwd[:m.end()]
    return os.path.basename(cwd.rstrip("/")) or cwd, None, None, None


def dir_size(path):
    total = 0
    for root, _, files in os.walk(path):
        for f in files:
            try:
                total += os.lstat(os.path.join(root, f)).st_size
            except OSError:
                pass
    return total


def clean_prompt(text):
    text = re.sub(r"<(system-reminder|local-command-caveat|local-command-stdout|timestamp)>.*?</\1>", "", text, flags=re.S)
    m = re.search(r"<command-name>(.*?)</command-name>", text, re.S)
    if m:
        args = re.search(r"<command-args>(.*?)</command-args>", text, re.S)
        text = m.group(1) + (" " + args.group(1) if args and args.group(1).strip() else "")
    text = re.sub(r"</?user_query>", "", text)
    return " ".join(text.split())


def text_of(content):
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        if any(isinstance(p, dict) and p.get("type") == "tool_result" for p in content):
            return ""
        return " ".join(p.get("text", "") for p in content if isinstance(p, dict) and p.get("type") == "text")
    return ""


def iso_ms(text):
    from datetime import datetime
    try:
        return int(datetime.fromisoformat(text.replace("Z", "+00:00")).timestamp() * 1000)
    except (AttributeError, ValueError):
        return None


def age(ms):
    s = max(0, time.time() - ms / 1000)
    for unit, n in (("d", 86400), ("h", 3600), ("m", 60)):
        if s >= n:
            return f"{int(s // n)}{unit}"
    return "now"


def size(n):
    for unit in ("B", "K", "M", "G"):
        if n < 1024:
            return f"{n:.0f}{unit}"
        n /= 1024
    return f"{n:.0f}T"


def sh_quote(p):
    return "'" + p.replace("'", "'\\''") + "'"


def parse_duration(text):
    m = re.fullmatch(r"(\d+)([dhw])", text)
    if not m:
        raise SystemExit("walle: --older-than takes e.g. 30d, 12h or 2w")
    return int(m.group(1)) * {"h": 3600, "d": 86400, "w": 604800}[m.group(2)]


# ---------- worktrees ----------

class WalleError(Exception):
    pass
