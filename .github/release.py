"""Prepare a release in the current clone, for release.yml, which pushes it and creates the GitHub release.

  python3 .github/release.py bump patch|minor|major NOTES_FILE
      bump the last vX.Y.Z tag, write the version into pyproject.toml and src/walle/__init__.py, commit and tag it;
      the first release tags pyproject.toml's version as it is
  python3 .github/release.py notes TAG NOTES_FILE
      only the notes, for a tag a failed run left without its GitHub release
  python3 .github/release.py last
      the last vX.Y.Z tag, if there is one

The notes: $RELEASE_NOTES, then the commit subjects since the release before. bump and notes print the tag."""

import os
import re
import subprocess
import sys
from pathlib import Path

RELEASE = re.compile(r"^v(\d+)\.(\d+)\.(\d+)$")
FILES = {"pyproject.toml": re.compile(r'^(version = ")([^"]+)(")', re.M),
         "src/walle/__init__.py": re.compile(r'^(__version__ = ")([^"]+)(")', re.M)}


def git(*args):
    r = subprocess.run(["git", *args], capture_output=True, text=True)
    if r.returncode:
        sys.exit(f"git {' '.join(args)}: {(r.stderr or r.stdout).strip()}")
    return r.stdout.strip()


def versions():
    found = {}
    for name, pattern in FILES.items():
        m = pattern.search(Path(name).read_text())
        if not m:
            sys.exit(f"no version in {name}")
        found[name] = m.group(2)
    return found


def bumped(tag, part):
    major, minor, patch = (int(n) for n in RELEASE.match(tag).groups())
    return {"major": f"{major + 1}.0.0", "minor": f"{major}.{minor + 1}.0", "patch": f"{major}.{minor}.{patch + 1}"}[part]


def releases():
    return sorted((t for t in git("tag", "--list", "v*").split() if RELEASE.match(t)),
                  key=lambda t: tuple(int(n) for n in RELEASE.match(t).groups()))


def notes(last, tag, head="HEAD"):
    lines = [os.environ.get("RELEASE_NOTES", "").strip()]
    if last:
        subjects = git("log", "--format=%s", f"{last}..{head}").splitlines()
        lines.append("\n".join(f"- {s.removeprefix('[AI] ')}" for s in subjects if not s.startswith("Release ")))
        repo = os.environ.get("GITHUB_REPOSITORY")
        if repo:
            lines.append(f"All changes: https://github.com/{repo}/compare/{last}...{tag}")
    else:
        lines.append("The first release.")
    return "\n\n".join(line for line in lines if line) + "\n"


def notes_only(tag, notes_file):
    tags = releases()
    if tag not in tags:
        sys.exit(f"{tag} isn't a release tag")
    before = tags[tags.index(tag) - 1] if tags.index(tag) else None
    Path(notes_file).write_text(notes(before, tag, head=tag))
    print(tag)


def bump(part, notes_file):
    found = versions()
    last = (releases() or [None])[-1]
    if last:
        wrong = {name: v for name, v in found.items() if v != last[1:]}
        if wrong:
            sys.exit(f"the last release is {last}, but {', '.join(f'{n} says {v}' for n, v in wrong.items())}")
        version = bumped(last, part)
        for name, pattern in FILES.items():
            path = Path(name)
            path.write_text(pattern.sub(rf"\g<1>{version}\g<3>", path.read_text(), count=1))
    else:
        if len(set(found.values())) != 1:
            sys.exit(f"the versions disagree: {found}")
        version = found["pyproject.toml"]
    tag = f"v{version}"
    Path(notes_file).write_text(notes(last, tag))
    if last:
        git("commit", "--quiet", "-m", f"Release {version}", *FILES)
    git("tag", "-a", tag, "-m", f"walle {version}")
    print(tag)


def main():
    args = sys.argv[1:]
    if args[:1] == ["bump"] and len(args) == 3 and args[1] in ("patch", "minor", "major"):
        return bump(*args[1:])
    if args[:1] == ["notes"] and len(args) == 3:
        return notes_only(*args[1:])
    if args == ["last"]:
        return print((releases() or [""])[-1])
    sys.exit(__doc__)


if __name__ == "__main__":
    main()
