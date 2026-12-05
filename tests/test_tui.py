import pytest

from walle.tui import context_role, status_look


@pytest.mark.parametrize("status, stage, look", [
    ("Todo", "unstarted", ("○", "muted")), ("Refinement", "unstarted", ("○", "muted")), ("Backlog", "backlog", ("◌", "muted")),
    ("In Progress", "started", ("◐", "cost")), ("In Review", "started", ("◐", "success")),
    ("Ready for QA", "started", ("◐", "sync")), ("Testing", "started", ("◐", "sync")), ("Blocked", "started", ("◐", "error")),
    ("Done", "completed", ("◉", "done")), ("Canceled", "canceled", ("⊘", "muted")), ("open", "unstarted", ("○", "muted")),
])
def test_status_look_colours_a_status_by_the_words_in_its_name_else_its_stage(status, stage, look):
    assert status_look({"status": status, "stage": stage}) == look


@pytest.mark.parametrize("tokens, share, model, role", [
    (400_000, 0.49, "claude-opus-5-5", "muted"), (400_000, 0.5, "claude-opus-5-5", "cost"),
    (10_000, 0.75, "claude-opus-5-5", "costly"), (99_000, None, "claude-opus-5-5", "muted"),
    (100_000, None, "claude-opus-5-5", "cost"), (150_000, None, None, "costly"),
    (400_000, None, "claude-opus-5-5[1m]", "muted"), (500_000, None, "claude-opus-5-5[1m]", "cost"),
])
def test_context_role_colours_the_context_by_its_share_of_the_window_claude_compacts_at(tokens, share, model, role):
    assert context_role(tokens, share, model) == role


@pytest.mark.parametrize("width", [32, 90])
def test_branch_symbol_shares_the_first_line_of_the_branch_name(monkeypatch, repo, width):
    import curses
    from types import SimpleNamespace
    from unittest.mock import Mock

    import walle.tui as panel
    from conftest import git

    branch = "feature/explain-project-settings-in-the-workspace"
    git(repo, "checkout", "-qb", branch)
    screen = Mock()
    screen.getmaxyx.return_value = (30, width)
    screen.get_wch.side_effect = [curses.error, "q"]

    monkeypatch.setattr(curses, "wrapper", lambda run: run(screen))
    monkeypatch.setattr(curses, "curs_set", lambda _: None)
    monkeypatch.setattr(curses, "has_colors", lambda: False)
    monkeypatch.setattr(panel, "in_tmux", lambda: False)
    monkeypatch.setattr(panel, "prefix_label", lambda: "^A")
    monkeypatch.setattr(panel, "detect", lambda: "dark")
    monkeypatch.setattr(panel, "all_sessions", lambda: [])
    monkeypatch.setattr(panel, "agents_error", lambda: None)
    monkeypatch.setattr(panel, "load_cache", lambda: {"sources": {}})
    monkeypatch.setattr(panel, "known_repos", lambda _: {})
    monkeypatch.setattr(panel, "refresh_issues", lambda _, cached: cached)
    monkeypatch.setattr(panel, "team_roots", lambda _: {})
    monkeypatch.setattr(panel, "tree", lambda *_: [{
        "row": "project", "title": "demo", "ref": "project:demo", "project": "demo", "cwd": str(repo),
    }])
    monkeypatch.setattr(panel, "log_error", lambda: pytest.fail("The test panel raised an error"))
    monkeypatch.setattr(panel.threading, "Thread", lambda target, daemon: SimpleNamespace(start=target))

    assert panel.tui() is None

    painted = {}
    for y, x, text, n, _ in (call.args for call in screen.addnstr.call_args_list):
        if text.startswith("⎇") or y in painted:
            painted[y] = painted.get(y, "") + text[:n]
    first = ("⎇ " + branch)[:width - 2]
    assert any(line.startswith(first) for line in painted.values())
