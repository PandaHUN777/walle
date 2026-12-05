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
