import json
import os

import pytest

from conftest import commit, git
from walle import worktrees
from walle.common import WalleError
from walle.worktrees import cleanup_plan, create_worktree, do_cleanup


def branch_of(wt):
    return git(wt, "branch", "--show-current")


def session(cwd, live=False):
    return {"cwd": str(cwd), "isLive": live, "isCurrent": False, "ref": "claude:1", "title": "t", "paths": []}


# ---------- create ----------

def test_new_ticket_gets_a_feature_branch_from_origin_head(repo):
    wt, label, notes = create_worktree(str(repo), "abc-123 Login page")
    assert wt == str(repo / ".worktrees" / "ABC-123")
    assert label == "ABC-123 Login page"
    assert branch_of(wt) == "feature/ABC-123-login-page"
    assert notes == ["New branch feature/ABC-123-login-page from origin/main."]
    assert "/.worktrees/" in (repo / ".git" / "info" / "exclude").read_text().splitlines()
    assert git(repo, "status", "--porcelain") == ""


def test_branch_prefix_comes_from_the_environment(repo, monkeypatch):
    monkeypatch.setenv("WALLE_BRANCH_PREFIX", "me/")
    wt, _, _ = create_worktree(str(repo), "try new parser")
    assert wt.endswith("/.worktrees/try-new-parser")
    assert branch_of(wt) == "me/try-new-parser"


def test_ticket_reuses_a_local_branch_with_it_in_the_name(repo):
    git(repo, "branch", "bugfix/ABC-123-crash")
    git(repo, "branch", "feature/ABC-1234-other")
    wt, _, notes = create_worktree(str(repo), "ABC-123")
    assert branch_of(wt) == "bugfix/ABC-123-crash"
    assert notes == ["Branch bugfix/ABC-123-crash (it already existed)."]


def test_ticket_tracks_a_branch_only_origin_has(repo):
    git(repo, "checkout", "-qb", "someone/ABC-7-thing")
    commit(repo, "thing.txt")
    git(repo, "push", "-q", "origin", "someone/ABC-7-thing")
    git(repo, "checkout", "-q", "main")
    git(repo, "branch", "-qD", "someone/ABC-7-thing")
    wt, _, notes = create_worktree(str(repo), "ABC-7")
    assert branch_of(wt) == "someone/ABC-7-thing"
    assert git(wt, "rev-parse", "--abbrev-ref", "@{upstream}") == "origin/someone/ABC-7-thing"
    assert notes == ["Branch someone/ABC-7-thing, tracking origin/someone/ABC-7-thing."]


def test_running_it_again_reuses_the_worktree(repo):
    first, _, _ = create_worktree(str(repo), "ABC-1 one")
    again, label, notes = create_worktree(str(repo), "ABC-1 one")
    assert again == first
    assert label == "ABC-1 one"
    assert notes == ["Reusing .worktrees/ABC-1."]


def test_copies_local_settings_and_worktreeinclude_files(repo):
    commit(repo, ".gitignore", ".env\n.claude/settings.local.json\n")
    commit(repo, ".worktreeinclude", ".env\n")
    (repo / ".env").write_text("SECRET=1")
    (repo / ".claude").mkdir()
    (repo / ".claude" / "settings.local.json").write_text("{}")
    wt, _, notes = create_worktree(str(repo), "ABC-2")
    assert (repo / ".worktrees" / "ABC-2" / ".env").read_text() == "SECRET=1"
    assert (repo / ".worktrees" / "ABC-2" / ".claude" / "settings.local.json").read_text() == "{}"
    assert "Copied the local settings." in notes


def test_xcode_worktree_gets_its_own_derived_data(repo):
    commit(repo, "App.xcodeproj/project.pbxproj")
    git(repo, "push", "-q")
    wt, _, _ = create_worktree(str(repo), "ABC-3")
    env = json.loads((repo / ".worktrees" / "ABC-3" / ".claude" / "settings.local.json").read_text())["env"]
    expected = os.path.join(os.environ["WALLE_DERIVED_DATA_ROOT"], "walle-app-ABC-3")
    assert env == {"SCAN_DERIVED_DATA_PATH": expected, "GYM_DERIVED_DATA_PATH": expected, "WALLE_DERIVED_DATA": expected}
    assert git(wt, "status", "--porcelain") == ""


def test_needs_a_ticket_or_name(repo):
    with pytest.raises(WalleError):
        create_worktree(str(repo), "  ")


# ---------- clean ----------

def test_clean_refuses_the_main_checkout(repo):
    with pytest.raises(WalleError, match="main checkout"):
        cleanup_plan(str(repo), [])


def test_clean_refuses_uncommitted_changes(repo):
    wt, _, _ = create_worktree(str(repo), "ABC-4")
    (repo / ".worktrees" / "ABC-4" / "new.txt").write_text("x")
    with pytest.raises(WalleError, match="1 untracked"):
        cleanup_plan(wt, [])


def test_clean_refuses_while_a_session_runs_there(repo):
    wt, _, _ = create_worktree(str(repo), "ABC-5")
    with pytest.raises(WalleError, match="still run"):
        cleanup_plan(wt, [session(wt, live=True)])


def test_clean_deletes_a_merged_branch_with_caches_and_sessions(repo, monkeypatch):
    wt, _, _ = create_worktree(str(repo), "ABC-6")
    cache = worktrees.walle_derived_data(str(repo), "ABC-6")
    cache.mkdir(parents=True)
    trashed = []
    monkeypatch.setattr(worktrees, "move_to_trash", lambda todo: (trashed.extend(todo) or len(todo), []))
    other = session(repo)
    plan = cleanup_plan(wt, [session(wt), other])
    assert plan["summary"] == "Remove ABC-6: folder, DerivedData 0B, 1 session(s) to the Trash, branch deleted (merged into origin/main)?"
    assert do_cleanup(plan) == "Removed ABC-6, its DerivedData, 1 session(s) to the Trash, branch feature/ABC-6 deleted."
    assert not os.path.exists(wt) and not cache.exists()
    assert [s["cwd"] for s in trashed] == [wt]
    assert git(repo, "branch", "--list", "feature/ABC-6") == ""


def test_clean_keeps_an_unmerged_branch(repo):
    wt, _, _ = create_worktree(str(repo), "ABC-8")
    commit(repo / ".worktrees" / "ABC-8", "work.txt")
    plan = cleanup_plan(wt, [])
    assert plan["summary"].endswith("branch kept (not merged)?")
    assert do_cleanup(plan) == "Removed ABC-8, branch feature/ABC-8 kept."
    assert not os.path.exists(wt)
    assert git(repo, "branch", "--list", "feature/ABC-8") != ""


def test_clean_deletes_a_branch_gone_upstream(repo):
    wt, _, _ = create_worktree(str(repo), "ABC-9")
    wtp = repo / ".worktrees" / "ABC-9"
    commit(wtp, "work.txt")
    git(wtp, "push", "-q", "-u", "origin", "feature/ABC-9")
    git(repo, "push", "-q", "origin", "--delete", "feature/ABC-9")
    plan = cleanup_plan(wt, [])
    assert plan["delete_branch"] and plan["summary"].endswith("branch deleted (gone upstream)?")
