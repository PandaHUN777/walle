"""Git worktrees per ticket: creating them and cleaning them up with their caches and sessions."""

import json
import os
import re
import shutil
import subprocess
from pathlib import Path

from .common import HOME, WalleError, size
from .sessions import move_to_trash


TICKET = re.compile(r"^[A-Z][A-Z0-9_]*-\d+$", re.I)


def git(cwd, *args, timeout=120):
    try:
        return subprocess.run(["git", "-C", str(cwd), *args], capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        return subprocess.CompletedProcess(args, 124, "", f"git {args[0]} timed out")


def repo_root(path):
    """Main checkout of the repo that path is in (from a worktree too), or None outside git."""
    if not path or not os.path.isdir(path):
        return None
    r = git(path, "rev-parse", "--path-format=absolute", "--git-common-dir", timeout=10)
    common = Path(r.stdout.strip()) if r.returncode == 0 else None
    return str(common.parent) if common and common.name == ".git" else None


def is_xcode(folder):
    return any(Path(folder).glob("*.xcworkspace")) or any(Path(folder).glob("*.xcodeproj"))


def derived_data_root():
    if os.environ.get("WALLE_DERIVED_DATA_ROOT"):
        return Path(os.environ["WALLE_DERIVED_DATA_ROOT"]).expanduser()
    try:
        r = subprocess.run(["defaults", "read", "com.apple.dt.Xcode", "IDECustomDerivedDataLocation"],
                           capture_output=True, text=True, timeout=5)
        if r.returncode == 0 and r.stdout.strip():
            return Path(r.stdout.strip()).expanduser()
    except (OSError, subprocess.TimeoutExpired):
        pass
    return HOME / "Library" / "Developer" / "Xcode" / "DerivedData"


def walle_derived_data(root, name):
    """The DerivedData folder walle points fastlane at for worktree `name` of `root`."""
    return derived_data_root() / f"walle-{Path(root).name}-{name}"


def inside(path, folder):
    if not path or not folder:
        return False
    for a, b in ((path, folder), (os.path.realpath(path), os.path.realpath(folder))):
        b = b.rstrip("/")
        if a == b or a.startswith(b + "/"):
            return True
    return False


def slug(text):
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:40].rstrip("-")


def parse_spec(spec):
    """"ABC-123 login screen" or "try new parser" -> folder name, ticket, branch name without prefix, session name."""
    words = spec.split()
    if not words:
        return None
    if TICKET.match(words[0]):
        ticket, title = words[0].upper(), slug(" ".join(words[1:]))
        return {"name": ticket, "ticket": ticket, "branch": f"{ticket}-{title}" if title else ticket,
                "label": " ".join([ticket] + words[1:])}
    name = slug(spec)
    if not name:
        return None
    return {"name": name, "ticket": None, "branch": name, "label": " ".join(words)}


def add_exclude(root, line):
    """Ignore `line` in this clone only (.git/info/exclude is shared by all its worktrees, never committed)."""
    common = git(root, "rev-parse", "--path-format=absolute", "--git-common-dir").stdout.strip()
    path = Path(common) / "info" / "exclude"
    text = path.read_text() if path.exists() else ""
    if line not in text.splitlines():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text + ("\n" if text and not text.endswith("\n") else "") + line + "\n")


def find_branch(root, spec, notes):
    """`git worktree add` arguments after the folder: an existing branch, origin's, or a new one."""
    branches = git(root, "for-each-ref", "--format=%(refname:short)", "refs/heads").stdout.split()
    prefix = os.environ.get("WALLE_BRANCH_PREFIX", "feature/")
    if spec["ticket"]:
        hit = re.compile(rf"(?<![A-Za-z0-9]){re.escape(spec['ticket'])}(?!\d)", re.I)
        match = lambda b: bool(hit.search(b))
    else:
        match = lambda b: b in (spec["branch"], prefix + spec["branch"])
    local = [b for b in branches if match(b)]
    if local:
        notes.append(f"Branch {local[0]} (it already existed).")
        return [local[0]]
    has_origin = "origin" in git(root, "remote").stdout.split()
    if has_origin:
        r = git(root, "fetch", "-q", "--prune", "origin", timeout=60)
        if r.returncode:
            notes.append("Couldn't fetch origin; the branch starts from what's here.")
        remote = [b for b in git(root, "for-each-ref", "--format=%(refname:short)", "refs/remotes/origin").stdout.split()
                  if b != "origin/HEAD" and b != "origin" and match(b.split("/", 1)[1])]
        if remote:
            name = remote[0].split("/", 1)[1]
            notes.append(f"Branch {name}, tracking {remote[0]}.")
            return ["--track", "-b", name, remote[0]]
    base = git(root, "symbolic-ref", "-q", "--short", "refs/remotes/origin/HEAD").stdout.strip() if has_origin else ""
    name = prefix + spec["branch"]
    notes.append(f"New branch {name} from {base or 'HEAD'}.")
    return ["--no-track", "-b", name, base or "HEAD"]


def copy_local_files(root, wt):
    """Bring over the gitignored files a worktree needs: Claude's local settings and whatever .worktreeinclude lists."""
    wanted = [".claude/settings.local.json"]
    include = Path(root) / ".worktreeinclude"
    if include.is_file():
        r = git(root, "ls-files", "--others", "--ignored", f"--exclude-from={include}")
        wanted += r.stdout.splitlines()
    copied = 0
    for rel in dict.fromkeys(wanted):
        src, dst = Path(root) / rel, Path(wt) / rel
        if src.is_file() and not dst.exists():
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)
            copied += 1
    return copied


def set_derived_data(root, wt, name):
    """Point fastlane (its env vars win over the Scanfile) and Claude's builds at this worktree's own DerivedData."""
    path = str(walle_derived_data(root, name))
    settings = Path(wt) / ".claude" / "settings.local.json"
    try:
        data = json.loads(settings.read_text()) if settings.exists() else {}
    except ValueError:
        raise WalleError(f"{settings} isn't valid JSON; DerivedData wasn't set up")
    data.setdefault("env", {}).update({"SCAN_DERIVED_DATA_PATH": path, "GYM_DERIVED_DATA_PATH": path, "WALLE_DERIVED_DATA": path})
    settings.parent.mkdir(parents=True, exist_ok=True)
    settings.write_text(json.dumps(data, indent=2) + "\n")
    if git(wt, "check-ignore", "-q", ".claude/settings.local.json").returncode != 0:
        add_exclude(root, "/.claude/settings.local.json")
    return path


def create_worktree(root, text):
    """Make (or reuse) <root>/.worktrees/<name>; returns (folder, session name, notes)."""
    spec = parse_spec(text)
    if not spec:
        raise WalleError("Give a ticket (ABC-123 [title]) or a name.")
    wt = Path(root) / ".worktrees" / spec["name"]
    if wt.is_dir():
        return str(wt), spec["label"], [f"Reusing .worktrees/{spec['name']}."]
    notes = []
    add_exclude(root, "/.worktrees/")
    args = find_branch(root, spec, notes)
    r = git(root, "worktree", "add", *args[:-1], str(wt), args[-1]) if len(args) > 1 else git(root, "worktree", "add", str(wt), args[0])
    if r.returncode:
        raise WalleError("git worktree add failed: " + (r.stderr or r.stdout).strip().splitlines()[-1][:200])
    if copy_local_files(root, wt):
        notes.append("Copied the local settings.")
    if is_xcode(wt):
        notes.append(f"DerivedData: {set_derived_data(root, wt, spec['name']).replace(str(HOME), '~')}.")
    return str(wt), spec["label"], notes


def branch_merged(root, branch):
    """Why `branch` can go ("merged into origin/develop", "gone upstream"), or None to keep it."""
    if not branch:
        return None
    track = git(root, "for-each-ref", "--format=%(upstream:track)", f"refs/heads/{branch}").stdout.strip()
    if track == "[gone]":
        return "gone upstream"
    default = git(root, "symbolic-ref", "-q", "--short", "refs/remotes/origin/HEAD").stdout.strip()
    if default and git(root, "merge-base", "--is-ancestor", branch, default).returncode == 0:
        return f"merged into {default}"
    return None


def xcode_derived_data_in(wt):
    """DerivedData folders Xcode made for workspaces inside wt (each records its WorkspacePath)."""
    import plistlib
    found = []
    for plist in derived_data_root().glob("*/info.plist"):
        try:
            workspace = plistlib.loads(plist.read_bytes()).get("WorkspacePath", "")
        except Exception:
            continue
        if inside(workspace, wt):
            found.append(plist.parent)
    return found


def du(paths):
    total = 0
    for p in paths:
        try:
            out = subprocess.run(["du", "-sk", str(p)], capture_output=True, text=True, timeout=120).stdout
            total += int(out.split()[0]) * 1024
        except (OSError, ValueError, IndexError, subprocess.TimeoutExpired):
            pass
    return total


def cleanup_plan(folder, sessions):
    """What removing the worktree at folder takes, or WalleError saying why it can't go."""
    if not folder or not os.path.isdir(folder):
        raise WalleError(f"No worktree at {folder}.")
    r = git(folder, "rev-parse", "--path-format=absolute", "--git-dir", "--git-common-dir", "--show-toplevel")
    if r.returncode:
        raise WalleError(f"{folder} isn't in a git repo.")
    git_dir, common, wt = r.stdout.splitlines()[:3]
    if git_dir == common:
        raise WalleError("That's the main checkout, not a worktree.")
    root = str(Path(common).parent)
    name = Path(wt).name
    mine = [s for s in sessions if inside(s.get("cwd"), wt)]
    running = [s for s in mine if s["isLive"] or s["isCurrent"]]
    if running:
        raise WalleError(f"{len(running)} session(s) still run in {name}; close them first (x).")
    g = git_state(wt, timeout=60)
    if g is None:
        raise WalleError(f"Couldn't read git status in {name}.")
    dirty = [f"{g[k]} {k}" for k in ("conflicts", "staged", "modified", "deleted", "untracked") if g[k]]
    if dirty:
        raise WalleError(f"{name} has uncommitted changes ({', '.join(dirty)}); commit or stash them first.")
    branch = None if g["branch"].startswith("detached") else g["branch"]
    if branch and g["upstream"]:
        git(root, "fetch", "-q", "--prune", "origin", timeout=60)
    why = branch_merged(root, branch)
    caches = xcode_derived_data_in(wt)
    own = walle_derived_data(root, name)
    if own.is_dir() and own not in caches:
        caches.append(own)
    parts = ["folder"]
    if caches:
        parts.append(f"DerivedData {size(du(caches))}" + (f" ({len(caches)})" if len(caches) > 1 else ""))
    if mine:
        parts.append(f"{len(mine)} session(s) to the Trash")
    if branch:
        parts.append(f"branch deleted ({why})" if why else "branch kept (not merged)")
    return {"root": root, "wt": wt, "name": name, "branch": branch, "delete_branch": bool(why),
            "caches": caches, "sessions": mine, "summary": f"Remove {name}: " + ", ".join(parts) + "?"}


def do_cleanup(plan):
    """Remove the worktree first (it's what can still refuse), then its caches, sessions and maybe its branch."""
    r = git(plan["root"], "worktree", "remove", plan["wt"])
    if r.returncode:
        raise WalleError("git worktree remove refused: " + (r.stderr or r.stdout).strip()[:200])
    git(plan["root"], "worktree", "prune")
    done = [f"Removed {plan['name']}"]
    for c in plan["caches"]:
        shutil.rmtree(c, ignore_errors=True)
    if plan["caches"]:
        done.append("its DerivedData")
    if plan["sessions"]:
        n, errors = move_to_trash(plan["sessions"])
        done.append(f"{n} session(s) to the Trash")
        for p in {os.path.dirname(x) for s in plan["sessions"] for x in s["paths"] if x.endswith(".jsonl")}:
            try:
                os.rmdir(p)
            except OSError:
                pass
        if errors:
            done.append(errors[0])
    if plan["branch"]:
        if plan["delete_branch"]:
            r = git(plan["root"], "branch", "-D", plan["branch"])
            done.append(f"branch {plan['branch']} deleted" if r.returncode == 0 else f"branch {plan['branch']} kept ({r.stderr.strip()[:80]})")
        else:
            done.append(f"branch {plan['branch']} kept")
    return ", ".join(done) + "."


def git_state(cwd, timeout=5):
    """Branch, ahead/behind and file counts of a folder's git checkout, or None if it isn't one."""
    if not cwd or not os.path.isdir(cwd):
        return None
    try:
        r = subprocess.run(["git", "-C", cwd, "status", "--porcelain=v2", "--branch", "--untracked-files=normal"],
                           capture_output=True, text=True, timeout=timeout)
    except (OSError, subprocess.TimeoutExpired):
        return None
    if r.returncode != 0:
        return None
    g = {"branch": "", "oid": "", "upstream": False, "ahead": 0, "behind": 0, "gone": False,
         "staged": 0, "modified": 0, "deleted": 0, "untracked": 0, "conflicts": 0}
    tracked = False
    for line in r.stdout.splitlines():
        if line.startswith("# branch.head "):
            g["branch"] = line[14:]
        elif line.startswith("# branch.oid "):
            g["oid"] = line[13:20]
        elif line.startswith("# branch.upstream "):
            g["upstream"] = True
        elif line.startswith("# branch.ab "):
            ahead, behind = line[12:].split()
            g["ahead"], g["behind"] = int(ahead), -int(behind)
            tracked = True
        elif line[:2] in ("1 ", "2 "):
            staged, work = line[2], line[3]
            g["staged"] += staged != "."
            g["deleted"] += work == "D"
            g["modified"] += work in "MT"
        elif line.startswith("u "):
            g["conflicts"] += 1
        elif line.startswith("? "):
            g["untracked"] += 1
    # Git names the upstream but prints no ahead/behind once the remote branch is deleted (usually: merged).
    g["gone"] = g["upstream"] and not tracked
    if g["branch"] == "(detached)":
        g["branch"] = f"detached at {g['oid']}" if g["oid"] not in ("", "(initial") else "detached"
    return g
