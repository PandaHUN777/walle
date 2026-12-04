"""Claude Code and Cursor CLI sessions: finding, state, listing, resuming and trashing them."""

import json
import os
import re
import sqlite3
import subprocess
import sys
import time
from pathlib import Path

from .common import (
    CLAUDE, CURRENT, CURSOR, HOME, age, clean_prompt, dir_size, iso_ms, sh_quote, size, text_of, where_of
)


CACHE = HOME / ".cache" / "walle" / "claude-index.json"
CACHE_VERSION = 4
UUID = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$")
QUESTION_TOOLS = "AskUserQuestion|ExitPlanMode"
TURN_ENDS = ("turn_duration", "stop_hook_summary", "local_command")
# What a running session is doing, for its mark in the list and in the tmux window names.
STATES = {"working": "working", "permission": "needs your OK", "asking": "asks you", "idle": "waiting for you"}
SPINNER = "·✢✳✶✻✽✻✶✳✢"  # Claude's own, there and back


# ---------- Claude ----------

def turn_state(o):
    """What a transcript entry says Claude does next: 'working', 'tool' (a tool runs or waits for your OK),
    'asking' (a question or plan for you), 'idle', or None when it doesn't tell."""
    msg = o.get("message") or {}
    content = msg.get("content")
    parts = [p for p in content if isinstance(p, dict)] if isinstance(content, list) else [{"type": "text", "text": content or ""}]
    if o["type"] == "assistant":
        if msg.get("stop_reason") == "end_turn":
            return "idle"
        tools = [p.get("name") for p in parts if p.get("type") == "tool_use"]
        return ("asking" if set(tools) & set(QUESTION_TOOLS.split("|")) else "tool") if tools else "working"
    if o.get("isMeta"):
        return None
    text = " ".join(str(p.get("text") or "") for p in parts)
    if text.startswith("[Request interrupted") or "<local-command-stdout>" in text:
        return "idle"
    return None if text.startswith("<command-name>") else "working"


def last_turn(path, size=65536):
    """turn_state of the transcript's last entry that tells, read from the end of the file only."""
    try:
        with open(path, "rb") as f:
            f.seek(max(0, os.path.getsize(path) - size))
            lines = f.read().splitlines()
    except OSError:
        return None
    for raw in reversed(lines):
        try:
            o = json.loads(raw)
        except ValueError:
            continue
        if o.get("type") == "system" and o.get("subtype") in TURN_ENDS:
            return "idle"
        if o.get("type") in ("user", "assistant") and not o.get("isSidechain"):
            state = turn_state(o)
            if state:
                return state
    return None


def parse_claude(path):
    info = {"cwd": None, "branch": None, "firstPrompt": None, "aiTitle": None, "name": None, "custom": None,
            "messages": 0, "costUSD": None, "startedAt": None, "turn": None,
            "model": None, "effort": None, "context": None, "compactions": 0}
    with open(path, "rb") as f:
        for raw in f:
            try:
                o = json.loads(raw)
            except ValueError:
                continue
            t = o.get("type")
            if t in ("user", "assistant"):
                if o.get("isSidechain"):
                    continue
                info["cwd"] = info["cwd"] or o.get("cwd")
                info["branch"] = o.get("gitBranch") or info["branch"]
                info["startedAt"] = info["startedAt"] or o.get("timestamp")
                if t == "user" and not o.get("isMeta"):
                    text = clean_prompt(text_of((o.get("message") or {}).get("content")))
                    if text:
                        info["messages"] += 1
                        info["firstPrompt"] = info["firstPrompt"] or text[:300]
                elif t == "assistant":
                    info["messages"] += 1
                    msg = o.get("message") or {}
                    info["model"] = o.get("requestedModel") or msg.get("model") or info["model"]
                    info["effort"] = o.get("effort") or info["effort"]
                    u = msg.get("usage") or {}
                    if u:
                        info["context"] = sum(u.get(k) or 0 for k in ("input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens"))
                info["turn"] = turn_state(o) or info["turn"]
            elif t == "system" and o.get("subtype") in TURN_ENDS:
                info["turn"] = "idle"
            elif t == "system" and o.get("subtype") == "compact_boundary":
                info["compactions"] += 1
            elif t == "ai-title":
                info["aiTitle"] = o.get("aiTitle") or info["aiTitle"]
            elif t == "agent-name":
                info["name"] = o.get("agentName") or info["name"]
            elif t == "custom-title":
                info["custom"] = o.get("customTitle") or info["custom"]
            elif t == "cost-state":
                info["costUSD"] = o.get("totalCostUSD", info["costUSD"])
            elif t == "attachment" and not info["cwd"]:
                info["cwd"] = o.get("cwd")
    return info


def claude_live():
    """sessionId -> (status, pid, kind, waitingFor); status 'busy', 'waiting', 'idle', ... or 'exited' for finished background ones."""
    try:
        out = subprocess.run(["claude", "agents", "--json", "--all"], capture_output=True, text=True, timeout=20).stdout
        rows = json.loads(out or "[]")
    except (OSError, ValueError, subprocess.TimeoutExpired):
        return {}
    return {r["sessionId"]: (r.get("status") or "running", r.get("pid"), r.get("kind"), r.get("waitingFor"))
            for r in rows if r.get("sessionId")}


def claude_sessions():
    try:
        cache = json.loads(CACHE.read_text())
        if cache.get("version") != CACHE_VERSION:
            cache = {}
    except (OSError, ValueError):
        cache = {}
    entries = cache.get("entries", {})
    fresh = {}
    live = claude_live()
    sessions = []
    for path in (CLAUDE / "projects").glob("*/*.jsonl"):
        sid = path.stem
        if not UUID.match(sid):
            continue
        st = path.stat()
        key = f"{st.st_mtime_ns}:{st.st_size}"
        hit = entries.get(str(path))
        info = hit["info"] if hit and hit["key"] == key else parse_claude(path)
        fresh[str(path)] = {"key": key, "info": info}
        side = path.with_suffix("")
        extra = [p for p in (side, CLAUDE / "file-history" / sid, CLAUDE / "session-env" / sid) if p.exists()]
        project, worktree, root, wt_path = where_of(info["cwd"])
        if not info["cwd"]:
            # No folder in the transcript yet: Claude's folder name for the project still ends with it.
            slug = path.parent.name
            project = slug.rsplit("-Projects-", 1)[-1] if "-Projects-" in slug else slug.strip("-").rsplit("-", 1)[-1]
        status, pid, kind, waiting_for = live.get(sid, (None, None, None, None))
        sessions.append({
            "agent": "claude", "id": sid, "ref": f"claude:{sid}",
            "title": info.get("custom") or info["name"] or info["aiTitle"] or info["firstPrompt"] or "(no prompt)",
            "firstPrompt": info["firstPrompt"], "cwd": info["cwd"], "project": project,
            "worktree": worktree, "root": root, "worktreePath": wt_path, "branch": info["branch"],
            "startedAt": iso_ms(info["startedAt"]) or int(getattr(st, "st_birthtime", st.st_mtime) * 1000),
            "lastActivity": int(st.st_mtime * 1000), "sizeBytes": st.st_size + sum(dir_size(p) if p.is_dir() else p.stat().st_size for p in extra),
            "messageCount": info["messages"], "costUSD": info["costUSD"],
            "model": info["model"], "effort": info["effort"], "context": info["context"], "compactions": info["compactions"],
            "status": status, "pid": pid, "kind": kind, "isLive": status not in (None, "exited", "completed", "stopped", "done"),
            "waitingFor": waiting_for, "turn": info.get("turn"), "isCurrent": sid == CURRENT, "paths": [str(path)] + [str(p) for p in extra],
        })
    try:
        CACHE.parent.mkdir(parents=True, exist_ok=True)
        CACHE.write_text(json.dumps({"version": CACHE_VERSION, "entries": fresh}))
    except OSError:
        pass
    return sessions


def session_state(s, hook=None, since=0, checked=0):
    """A running session's key in STATES, or None when nothing tells. hook is the state walle's hooks left on its
    pane, first seen at since; checked is when Claude's own status was read."""
    if not s["isLive"]:
        return None
    turn, status = s.get("turn"), s.get("status")
    if hook in STATES:
        # No hook fires on Esc: the transcript's "[Request interrupted…]", or Claude going idle, ends the state.
        if hook != "idle" and turn == "idle" and s["lastActivity"] / 1000 > since:
            return "idle"
        if hook == "working" and status == "idle" and checked > since + 5:
            return "idle"
        return hook
    if status == "waiting" or s.get("waitingFor"):
        return "asking" if "input" in str(s.get("waitingFor")) else "permission"
    if turn == "asking":
        return "asking"
    if status == "busy":
        return "working"
    if status == "idle":
        # Idle in the middle of a tool call: the call waits for your OK.
        return "permission" if turn == "tool" else "idle"
    return {"working": "working", "tool": "working", "idle": "idle"}.get(turn)


# ---------- Cursor ----------

def cursor_processes():
    """List of (pid, args, cwd) for running Cursor agent CLI processes."""
    try:
        out = subprocess.run(["ps", "-axo", "pid=,args="], capture_output=True, text=True).stdout
    except OSError:
        return []
    procs = []
    for line in out.splitlines():
        pid, _, args = line.strip().partition(" ")
        if "worker-server" in args:
            continue
        if "cursor-agent" in args or re.search(r"/\.local/(share/cursor-agent|bin/agent)\b", args):
            cwd = None
            try:
                lsof = subprocess.run(["lsof", "-a", "-p", pid, "-d", "cwd", "-Fn"], capture_output=True, text=True).stdout
                cwd = next((l[1:] for l in lsof.splitlines() if l.startswith("n")), None)
            except OSError:
                pass
            procs.append((pid, args, cwd))
    return procs


def cursor_name(store):
    try:
        con = sqlite3.connect(f"file:{store}?mode=ro&immutable=1", uri=True)
        for (value,) in con.execute("select value from meta"):
            raw = bytes.fromhex(value) if isinstance(value, str) else value
            name = json.loads(raw).get("name")
            if name and name != "New Agent":
                return name
    except (sqlite3.Error, ValueError, OSError):
        pass
    return None


def cursor_sessions():
    procs = cursor_processes()
    sessions = []
    for meta_path in (CURSOR / "chats").glob("*/*/meta.json"):
        chat = meta_path.parent
        cid = chat.name
        try:
            meta = json.loads(meta_path.read_text())
        except (OSError, ValueError):
            meta = {}
        transcripts = [p for p in (CURSOR / "projects").glob(f"*/agent-transcripts/{cid}") if p.is_dir()]
        first, count = None, 0
        for t in transcripts:
            for f in t.glob("*.jsonl"):
                for raw in open(f, "rb"):
                    try:
                        o = json.loads(raw)
                    except ValueError:
                        continue
                    count += 1
                    if o.get("role") == "user" and not first:
                        first = clean_prompt(text_of((o.get("message") or {}).get("content")))[:300] or None
        cwd = meta.get("cwd")
        updated = meta.get("updatedAtMs") or int(meta_path.stat().st_mtime * 1000)
        is_live = any(cid in args or (cwd and pcwd == cwd and time.time() * 1000 - updated < 600_000)
                      for _, args, pcwd in procs)
        project, worktree, root, wt_path = where_of(cwd)
        sessions.append({
            "agent": "cursor", "id": cid, "ref": f"cursor:{cid}",
            "title": cursor_name(chat / "store.db") or first or "(no prompt)",
            "firstPrompt": first, "cwd": cwd, "project": project, "worktree": worktree,
            "root": root, "worktreePath": wt_path, "branch": None,
            "startedAt": meta.get("createdAtMs") or updated,
            "lastActivity": updated, "sizeBytes": dir_size(chat) + sum(dir_size(t) for t in transcripts),
            "messageCount": count, "costUSD": None, "status": "running" if is_live else None, "pid": None, "kind": None,
            "isLive": is_live, "isCurrent": False, "paths": [str(chat)] + [str(t) for t in transcripts],
        })
    return sessions


# ---------- commands ----------

def all_sessions(agent=None, project=None):
    sessions = []
    if agent in (None, "claude"):
        sessions += claude_sessions()
    if agent in (None, "cursor"):
        sessions += cursor_sessions()
    if project:
        p = project.lower()
        sessions = [s for s in sessions if p in (s["project"] or "").lower() or p in (s["cwd"] or "").lower()]
    return sorted(sessions, key=lambda s: s["lastActivity"], reverse=True)


def find(sessions, ref):
    agent, _, sid = ref.rpartition(":")
    hits = [s for s in sessions if s["id"].startswith(sid) and (not agent or s["agent"] == agent)]
    if len(hits) != 1:
        raise SystemExit(f"walle: {'no' if not hits else 'more than one'} session matches {ref!r}")
    return hits[0]


def resume_command(s):
    if s["agent"] == "claude":
        cmd = f"claude --resume {s['id']}"
    else:
        cmd = f"cursor-agent --resume {s['id']}"
    cwd = s["cwd"] if s["cwd"] and os.path.isdir(s["cwd"]) else None
    return (f"cd {sh_quote(cwd)} && {cmd}" if cwd else cmd), cwd


def cmd_resume(s, print_only=False, quiet=False):
    command, cwd = resume_command(s)
    if s["cwd"] and not cwd and not quiet:
        print(f"note: {s['cwd']} no longer exists; resuming from your home folder", file=sys.stderr)
    if print_only:
        print(command)
        return
    script = 'tell application "Terminal"\nactivate\ndo script "{}"\nend tell'.format(command.replace("\\", "\\\\").replace('"', '\\"'))
    subprocess.run(["osascript", "-e", script], check=True, capture_output=True)
    if not quiet:
        print(f"Opened a Terminal window: {command}")


def trash(sessions, yes=False):
    blocked = [s for s in sessions if s["isLive"] or s["isCurrent"]]
    for s in blocked:
        print(f"skip  {s['ref']}  ({'this session' if s['isCurrent'] else 'still running'}): {s['title'][:60]}")
    todo = [s for s in sessions if s not in blocked]
    if not todo:
        return 0
    for s in todo:
        print(f"trash {s['ref']}  {s['project']}  {age(s['lastActivity'])}  {size(s['sizeBytes'])}  {s['title'][:60]}")
    if not yes and input(f"Move {len(todo)} session(s) to the Trash? [y/N] ").strip().lower() != "y":
        print("Nothing trashed.")
        return 0
    done, errors = move_to_trash(todo)
    for e in errors:
        print(e)
    print(f"Moved {done} session(s) to the Trash.")
    return done


def move_to_trash(todo):
    """Trash sessions that are neither live nor current; returns (count, error lines)."""
    done, errors = 0, []
    for s in todo:
        if s["isLive"] or s["isCurrent"]:
            continue
        if s["agent"] == "claude" and s["status"]:
            # A finished background session: let Claude Code drop it from its list and remove its worktree safely.
            r = subprocess.run(["claude", "rm", s["id"]], capture_output=True, text=True)
            if r.returncode != 0:
                errors.append(f"kept {s['ref']}: claude rm refused: {(r.stderr or r.stdout).strip()[:200]}")
                continue
        paths = [p for p in s["paths"] if os.path.exists(p)]
        r = subprocess.run(["/usr/bin/trash", *paths], capture_output=True, text=True)
        if r.returncode == 0:
            done += 1
        else:
            errors.append(f"error {s['ref']}: {(r.stderr or r.stdout).strip()[:200]}")
    return done, errors


def project_roots(sessions):
    """project -> folder of its main checkout, where one is known from the sessions."""
    roots = {}
    for s in sessions:
        if s.get("root"):
            roots.setdefault(s["project"], s["root"])
    for s in sessions:
        cwd = s.get("cwd")
        if not s.get("worktreePath") and cwd and s["project"] not in roots and os.path.isdir(os.path.join(cwd, ".git")):
            roots[s["project"]] = cwd
    return roots


def listed_worktrees(roots):
    """project -> [(name, folder)] of every <root>/.worktrees/<name>, sessions or not."""
    out = {}
    for project, root in roots.items():
        d = Path(root) / ".worktrees"
        try:
            out[project] = [(p.name, str(p)) for p in sorted(d.iterdir()) if p.is_dir()]
        except OSError:
            pass
    return out


def tree(sessions, roots, worktrees):
    """Rows of the list: a project, its main-checkout sessions, then each worktree followed by its sessions."""
    projects = {}
    for s in sessions:
        p = projects.setdefault(s["project"] or "?", {"main": [], "wts": {}})
        if s.get("worktreePath"):
            p["wts"].setdefault(s["worktreePath"], {"name": s["worktree"], "root": s.get("root"), "sessions": []})["sessions"].append(s)
        else:
            p["main"].append(s)
    for project, listed in worktrees.items():
        if project in projects:
            for name, path in listed:
                projects[project]["wts"].setdefault(path, {"name": name, "root": roots.get(project), "sessions": []})
    order = lambda x: (x["title"].lower(), -x["startedAt"])
    rows = []
    for project in sorted(projects, key=str.lower):
        p = projects[project]
        root = roots.get(project)
        total = len(p["main"]) + sum(len(w["sessions"]) for w in p["wts"].values())
        rows.append({"row": "project", "ref": f"project:{project}", "project": project, "title": project, "root": root,
                     "cwd": root or next((s["cwd"] for s in p["main"] if s["cwd"]), None), "count": total})
        for s in sorted(p["main"], key=order):
            s["row"], s["depth"] = "session", 0
            rows.append(s)
        for path, w in sorted(p["wts"].items(), key=lambda kv: kv[1]["name"].lower()):
            rows.append({"row": "worktree", "ref": f"worktree:{path}", "project": project, "title": w["name"],
                         "worktree": w["name"], "cwd": path, "root": w["root"] or root, "count": len(w["sessions"])})
            for s in sorted(w["sessions"], key=order):
                s["row"], s["depth"] = "session", 1
                rows.append(s)
    return rows


def table(sessions, empty_worktrees=True):
    roots = project_roots(sessions)
    for r in tree(sessions, roots, listed_worktrees(roots) if empty_worktrees else {}):
        if r["row"] == "project":
            print(f"\n\033[1m{r['title']}\033[0m")
        elif r["row"] == "worktree":
            print(f"    ⑂ {r['title']}" + ("" if r["count"] else "  (no sessions)"))
        else:
            mark = {"working": "✻", "permission": "!", "asking": "!"}.get(session_state(r), "●" if r["isLive"] else " ")
            cost = f" ${r['costUSD']:.2f}" if r.get("costUSD") else ""
            pad = "  " * r["depth"]
            print(f"  {pad}{mark} {r['agent']:<6} {age(r['lastActivity']):>4} {size(r['sizeBytes']):>5}{cost}  {r['title'][:70]}")
