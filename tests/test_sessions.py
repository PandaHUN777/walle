import subprocess

from walle import sessions


def agents(monkeypatch, code, out="", err=""):
    monkeypatch.setattr(sessions.subprocess, "run", lambda argv, **kw: subprocess.CompletedProcess(argv, code, out, err))
    return sessions.claude_live()


def test_claude_live_remembers_why_claude_agents_failed(monkeypatch):
    assert agents(monkeypatch, 1, err="error: unknown command 'agents'\nmore\n") == {}
    assert sessions.agents_error() == "error: unknown command 'agents'"
    assert agents(monkeypatch, 1) == {}
    assert sessions.agents_error() == "exit 1"


def test_claude_live_forgets_the_error_once_claude_agents_works(monkeypatch):
    agents(monkeypatch, 1, err="boom")
    live = agents(monkeypatch, 0, out='[{"sessionId": "a", "status": "busy", "pid": 7}]')
    assert live == {"a": ("busy", 7, None, None)}
    assert sessions.agents_error() is None
