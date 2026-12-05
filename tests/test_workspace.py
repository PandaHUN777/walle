import io
import json
import subprocess

import pytest

from walle import workspace


@pytest.fixture
def fake_tmux(monkeypatch):
    """tmux answering list-panes, list-windows and display-message from `state`, and recording every other command."""
    state = {"panes": [], "windows": [], "shown": ""}
    calls = []

    def tmux(*args):
        if args[0] == "display-message":
            out = state["shown"]
        elif args[0] == "list-panes":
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


def status_input(tmp_path, **extra):
    return json.dumps({"cwd": str(tmp_path), "workspace": {"project_dir": str(tmp_path)}, **extra})


@pytest.fixture
def statusline(fake_tmux, tmp_path, monkeypatch):
    """cmd_statusline in walle's tmux, with your settings in tmp_path/home and the project in tmp_path."""
    monkeypatch.setattr(workspace, "in_tmux", lambda: True)
    monkeypatch.setattr(workspace, "CLAUDE", tmp_path / "home")

    def run(text):
        monkeypatch.setattr("sys.stdin", io.StringIO(text))
        workspace.cmd_statusline()
    return run


def settings(folder, command):
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "settings.json").write_text(json.dumps({"statusLine": {"type": "command", "command": command}}))


def test_statusline_puts_the_plan_usage_on_tmux_options(statusline, fake_tmux, tmp_path):
    _, calls = fake_tmux
    statusline(status_input(tmp_path, rate_limits={"five_hour": {"used_percentage": 41.6, "resets_at": 1800000000},
                                                   "seven_day": {"used_percentage": 18, "resets_at": 1800500000}}))
    assert calls == [("set", "-g", "@walle_usage_5h", "42", ";", "set", "-g", "@walle_usage_5h_reset", "1800000000", ";",
                      "set", "-g", "@walle_usage_7d", "18", ";", "set", "-g", "@walle_usage_7d_reset", "1800500000")]


FIVE_HOURS = {"five_hour": {"used_percentage": 40, "resets_at": 1800000000}}


@pytest.mark.parametrize("shown, written", [
    ("55\t1800000000", False), ("30\t1800000030", True), ("90\t1799982000", True), ("10\t1800018000", False),
], ids=["lower in the same window", "higher in the same window", "a later window", "an older window"])
def test_statusline_keeps_newer_usage_from_another_claude(statusline, fake_tmux, tmp_path, shown, written):
    state, calls = fake_tmux
    state["shown"] = shown + "\n"
    statusline(status_input(tmp_path, rate_limits=FIVE_HOURS))
    assert bool(calls) == written


@pytest.mark.parametrize("limits", [None, {}, {"five_hour": {"used_percentage": 10}}, "nonsense"],
                         ids=["no plan limits", "empty", "no reset time", "not an object"])
def test_statusline_leaves_the_usage_alone_without_limits(statusline, fake_tmux, tmp_path, limits):
    _, calls = fake_tmux
    statusline(status_input(tmp_path, **({"rate_limits": limits} if limits is not None else {})))
    assert calls == []


def test_statusline_runs_your_own_status_line_with_claudes_input(statusline, tmp_path, capfd):
    settings(tmp_path / "home", "printf 'mine: '; cat")
    text = status_input(tmp_path)
    statusline(text)
    assert capfd.readouterr().out == "mine: " + text


def test_statusline_takes_the_projects_status_line_over_yours(statusline, tmp_path, capfd):
    settings(tmp_path / "home", "echo yours")
    settings(tmp_path / ".claude", "echo project")
    statusline(status_input(tmp_path))
    assert capfd.readouterr().out == "project\n"


def test_statusline_prints_nothing_without_a_status_line_of_yours(statusline, tmp_path, capfd, monkeypatch):
    monkeypatch.chdir(tmp_path)
    statusline("not json")
    assert capfd.readouterr().out == ""


def test_claude_gets_walles_status_line_with_its_hooks(monkeypatch):
    monkeypatch.setattr(workspace, "in_tmux", lambda: True)
    argv = workspace.with_hooks(["claude", "--resume", "x"])
    passed = json.loads(argv[argv.index("--settings") + 1])
    assert passed["statusLine"]["command"].endswith("_statusline") and "Stop" in passed["hooks"]


def test_reload_rereads_the_settings_and_restarts_only_the_list(fake_tmux, monkeypatch):
    state, calls = fake_tmux
    state["panes"] = [LIST, BESIDE]
    monkeypatch.setattr(workspace, "self_command", lambda: "walle sessions")
    assert workspace.reload_workspace()
    assert calls == [("has-session", "-t", "=walle"), ("source-file", str(workspace.TMUX_CONF)),
                     ("respawn-pane", "-k", "-t", "%1", "-c", str(workspace.HOME), "walle sessions")]


def test_reload_does_nothing_when_walle_isnt_running(monkeypatch):
    calls = []
    monkeypatch.setattr(workspace, "tmux", lambda *a: calls.append(a) or subprocess.CompletedProcess(a, 1, "", ""))
    assert not workspace.reload_workspace()
    assert calls == [("has-session", "-t", "=walle")]


@pytest.fixture
def tools(monkeypatch):
    """Which tools are on the PATH, and what `tmux -V` prints."""
    state = {"on_path": {"tmux", "claude"}, "version": "tmux 3.4"}
    monkeypatch.setattr(workspace.shutil, "which", lambda name: f"/bin/{name}" if name in state["on_path"] else None)
    monkeypatch.setattr(workspace.subprocess, "run", lambda argv, **kw: subprocess.CompletedProcess(argv, 0, state["version"] + "\n", ""))
    return state


@pytest.mark.parametrize("version", ["tmux 3.3", "tmux 3.3a", "tmux 3.10", "tmux next-3.4", "tmux master"])
def test_check_tools_accepts_tmux_3_3_or_a_build_without_a_version(tools, version):
    tools["version"] = version
    workspace.check_tools()


@pytest.mark.parametrize("version", ["tmux 3.2a", "tmux 2.9"])
def test_check_tools_refuses_tmux_older_than_3_3(tools, version):
    tools["version"] = version
    with pytest.raises(SystemExit, match=f"needs tmux 3.3 or newer, found {version}"):
        workspace.check_tools()


def test_check_tools_refuses_a_missing_tmux_or_claude(tools):
    tools["on_path"] = {"claude"}
    with pytest.raises(SystemExit, match="tmux isn't installed"):
        workspace.check_tools()
    tools["on_path"] = {"tmux"}
    with pytest.raises(SystemExit, match="Claude Code isn't on your PATH"):
        workspace.check_tools()
