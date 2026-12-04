import pytest

from walle.tui import status_look


@pytest.mark.parametrize("status, stage, look", [
    ("Todo", "unstarted", ("○", "muted")), ("Refinement", "unstarted", ("○", "muted")), ("Backlog", "backlog", ("◌", "muted")),
    ("In Progress", "started", ("◐", "cost")), ("In Review", "started", ("◐", "success")),
    ("Ready for QA", "started", ("◐", "sync")), ("Testing", "started", ("◐", "sync")), ("Blocked", "started", ("◐", "error")),
    ("Done", "completed", ("◉", "done")), ("Canceled", "canceled", ("⊘", "muted")), ("open", "unstarted", ("○", "muted")),
])
def test_status_look_colours_a_status_by_the_words_in_its_name_else_its_stage(status, stage, look):
    assert status_look({"status": status, "stage": stage}) == look
