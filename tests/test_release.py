import subprocess
import sys
from pathlib import Path

import pytest

from conftest import commit, git

SCRIPT = Path(__file__).resolve().parents[1] / ".github" / "release.py"


@pytest.fixture
def project(tmp_path):
    """A repo with walle's two version files at 0.1.0."""
    root = tmp_path / "walle"
    root.mkdir()
    git(root, "init", "-q", "-b", "main")
    (root / "pyproject.toml").write_text('[project]\nname = "walle"\nversion = "0.1.0"\n')
    commit(root, "src/walle/__init__.py", '"""walle."""\n\n__version__ = "0.1.0"\n')
    return root


def run(root, *args, notes=""):
    return subprocess.run([sys.executable, str(SCRIPT), *args], cwd=root, capture_output=True, text=True,
                       env={"PATH": "/usr/bin:/bin:/usr/local/bin:/opt/homebrew/bin", "HOME": str(root.parent),
                            "GIT_CONFIG_GLOBAL": "/dev/null", "GIT_CONFIG_NOSYSTEM": "1", "RELEASE_NOTES": notes,
                            "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t",
                            "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@t"})


def release(root, part, notes=""):
    out = root.parent / "notes.md"
    r = run(root, "bump", part, str(out), notes=notes)
    return r, out.read_text() if out.exists() else ""


def test_first_release_tags_the_version_as_it_is(project):
    r, notes = release(project, "minor")
    assert r.stdout.strip() == "v0.1.0"
    assert git(project, "describe", "--tags") == "v0.1.0"
    assert git(project, "log", "--format=%s", "-1") == "add src/walle/__init__.py"
    assert "first release" in notes


@pytest.mark.parametrize("part, expected", [("patch", "0.1.1"), ("minor", "0.2.0"), ("major", "1.0.0")])
def test_release_bumps_commits_and_tags(project, part, expected):
    release(project, "patch")
    commit(project, "a.txt")
    r, _ = release(project, part)
    assert r.stdout.strip() == f"v{expected}"
    assert f'version = "{expected}"' in (project / "pyproject.toml").read_text()
    assert f'__version__ = "{expected}"' in (project / "src" / "walle" / "__init__.py").read_text()
    assert git(project, "log", "--format=%s", "-1") == f"Release {expected}"
    assert git(project, "describe", "--tags") == f"v{expected}"


def test_release_notes_list_the_commits_since_the_last_release(project):
    release(project, "patch")
    commit(project, "a.txt")
    git(project, "commit", "-q", "--allow-empty", "-m", "[AI] Add a key (Closes #3)")
    _, notes = release(project, "patch", notes="Breaks: the x key is now y.")
    assert notes.startswith("Breaks: the x key is now y.\n\n")
    assert "- Add a key (Closes #3)\n" in notes
    assert "- add a.txt\n" in notes


def test_release_fails_when_a_version_was_changed_by_hand(project):
    release(project, "patch")
    path = project / "pyproject.toml"
    path.write_text(path.read_text().replace("0.1.0", "0.3.0"))
    git(project, "commit", "-qam", "edit")
    r, _ = release(project, "patch")
    assert r.returncode != 0
    assert "pyproject.toml says 0.3.0" in r.stderr
    assert git(project, "tag", "--list") == "v0.1.0"


def test_release_fails_on_an_unknown_part(project):
    r, _ = release(project, "huge")
    assert r.returncode != 0
    assert git(project, "tag", "--list") == ""


def test_first_release_fails_when_the_versions_disagree(project):
    path = project / "src" / "walle" / "__init__.py"
    path.write_text(path.read_text().replace("0.1.0", "0.2.0"))
    git(project, "commit", "-qam", "edit")
    r, _ = release(project, "patch")
    assert r.returncode != 0
    assert git(project, "tag", "--list") == ""


def test_last_is_the_highest_release_by_number(project):
    for version in ("0.9.0", "0.10.0"):
        git(project, "tag", f"v{version}")
    git(project, "tag", "v1.0.0-rc1")
    assert run(project, "last").stdout.strip() == "v0.10.0"


def test_notes_for_an_existing_tag_cover_only_its_own_commits(project):
    release(project, "patch")
    git(project, "commit", "-q", "--allow-empty", "-m", "[AI] Add a key")
    release(project, "minor")
    git(project, "commit", "-q", "--allow-empty", "-m", "[AI] Something after")
    out = project.parent / "again.md"
    r = run(project, "notes", "v0.2.0", str(out))
    assert r.stdout.strip() == "v0.2.0"
    assert "- Add a key\n" in out.read_text()
    assert "Something after" not in out.read_text()
