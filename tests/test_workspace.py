import subprocess

import pytest

from walle import workspace


@pytest.fixture
def fake_tmux(monkeypatch):
    """tmux answering list-panes and list-windows from `state`, and recording every other command."""
    state = {"panes": [], "windows": []}
    calls = []

    def tmux(*args):
        if args[0] == "list-panes":
            out = "\n".join("\t".join(map(str, p)) for p in state["panes"])
        elif args[0] == "list-windows":
            out = "\n".join("\t".join(map(str, w)) for w in state["windows"])
        else:
            calls.append(args)
            out = ""
        return subprocess.CompletedProcess(args, 0, out, "")

    monkeypatch.setattr(workspace, "tmux", tmux)
    return state, calls


# pane: id, window, pid, width, session, role, height · window: id, active, attached, width, height, window-size, zoomed
LIST = ("%1", "@1", "1", 36, "", "sidebar", 50)
BESIDE = ("%2", "@1", "2", 128, "claude:a", "", 50)


def test_hidden_windows_get_the_size_beside_the_list(fake_tmux):
    state, calls = fake_tmux
    state["panes"] = [LIST, BESIDE, ("%3", "@2", "3", 165, "claude:b", "", 50), ("%4", "@3", "4", 128, "claude:c", "", 50)]
    state["windows"] = [("@1", 1, 1, 165, 50, "latest", 0), ("@2", 0, 1, 165, 50, "latest", 0),
                        ("@3", 0, 1, 128, 50, "manual", 0)]
    workspace.size_hidden_windows()
    assert calls == [("resize-window", "-t", "@2", "-x", "128", "-y", "50")]


def test_the_window_in_sight_follows_the_terminal_again(fake_tmux):
    state, calls = fake_tmux
    state["panes"] = [LIST, BESIDE, ("%3", "@2", "3", 128, "claude:b", "", 50)]
    state["windows"] = [("@1", 0, 1, 165, 50, "latest", 0), ("@2", 1, 1, 128, 50, "manual", 0)]
    workspace.size_hidden_windows()
    assert calls == [("set-option", "-w", "-u", "-t", "@2", "window-size")]


@pytest.mark.parametrize("panes, zoomed", [([LIST, BESIDE], 1), ([BESIDE], 0)], ids=["zoomed", "list hidden"])
def test_hidden_windows_keep_their_size_while_zoomed_or_without_the_list(fake_tmux, panes, zoomed):
    state, calls = fake_tmux
    state["panes"] = [*panes, ("%3", "@2", "3", 100, "claude:b", "", 50)]
    state["windows"] = [("@1", 1, 1, 165, 50, "latest", zoomed), ("@2", 0, 1, 100, 50, "manual", 0)]
    workspace.size_hidden_windows()
    assert calls == []
