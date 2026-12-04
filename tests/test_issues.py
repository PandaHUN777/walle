import urllib.error

import pytest

from conftest import git
from walle import issues
from walle.worktrees import ticket_prompt


def linear_node(key, state="Todo", kind="unstarted", updated="2026-12-01T10:00:00Z", labels=(), priority=0):
    return {"identifier": key, "title": f"Title of {key}", "url": f"https://linear.app/x/issue/{key}",
            "updatedAt": updated, "priority": priority, "state": {"name": state, "type": kind}, "labels": {"nodes": [{"name": n} for n in labels]},
            "team": {"key": key.split("-")[0]}, "cycle": {"number": 3, "endsAt": "2026-12-16T00:00:00Z"}}


def github_issue(n, pr=False):
    issue = {"number": n, "title": f"Issue {n}", "html_url": f"https://github.com/me/app/issues/{n}",
             "updated_at": "2026-12-01T10:00:00Z", "labels": [{"name": "bug"}] if n == 2 else []}
    return {**issue, "pull_request": {}} if pr else issue


@pytest.fixture
def http(monkeypatch):
    """http_json answering from `answers` (url prefix -> value or exception), recording each request."""
    answers, calls = {}, []

    def fake(url, headers, body=None):
        calls.append((url, headers))
        hit = next(v for k, v in answers.items() if url.startswith(k))
        if isinstance(hit, Exception):
            raise hit
        return hit

    monkeypatch.setattr(issues, "http_json", fake)
    return answers, calls


def refused(code):
    return urllib.error.HTTPError("u", code, "no", {}, None)


def test_linear_issues_go_in_progress_first_then_newest(http):
    answers, _ = http
    answers["https://api.linear.app"] = {"data": {"viewer": {"assignedIssues": {"nodes": [
        linear_node("APP-1"), linear_node("APP-2", updated="2026-12-03T10:00:00Z"),
        linear_node("APP-3", "In Progress", "started")]}}}}
    found = issues.linear_issues("key")
    assert [i["key"] for i in found] == ["APP-3", "APP-2", "APP-1"]
    assert (found[0]["team"], found[0]["note"]) == ("APP", "Cycle 3")


def test_linear_issues_of_a_stage_go_by_priority_then_none_last(http):
    answers, _ = http
    answers["https://api.linear.app"] = {"data": {"viewer": {"assignedIssues": {"nodes": [
        linear_node("APP-1", updated="2026-12-03T10:00:00Z"), linear_node("APP-2", priority=4),
        linear_node("APP-3", priority=1), linear_node("APP-4", "In Progress", "started", priority=4)]}}}}
    found = issues.linear_issues("key")
    assert [(i["key"], i["priority"]) for i in found] == [("APP-4", 4), ("APP-3", 1), ("APP-2", 4), ("APP-1", 0)]


def test_a_refused_linear_key_says_so(http):
    http[0]["https://api.linear.app"] = refused(401)
    with pytest.raises(issues.SourceError, match="Linear key was refused"):
        issues.linear_issues("bad")


@pytest.mark.parametrize("login, query", [("me", "state=open&per_page=100"), ("someone", "assignee=someone")])
def test_github_lists_all_issues_of_your_own_repo_and_only_yours_elsewhere(http, monkeypatch, repo, login, query):
    git(repo, "remote", "set-url", "origin", "git@github.com:me/app.git")
    monkeypatch.setattr(issues, "github_tokens", lambda owner, name: iter(["t"]))
    answers, calls = http
    answers["https://api.github.com/user"] = {"login": login}
    answers["https://api.github.com/repos/me/app/issues"] = [github_issue(2), github_issue(1), github_issue(3, pr=True)]
    found = issues.github_issues(str(repo))
    assert [(i["key"], i["label"]) for i in found] == [("GH-1", "#1"), ("GH-2", "#2")]
    assert query in calls[-1][0] and (login == "someone") == ("assignee" in calls[-1][0])


def test_github_tries_the_next_credential_when_one_is_refused(http, monkeypatch, repo):
    git(repo, "remote", "set-url", "origin", "https://github.com/me/app.git")
    monkeypatch.setattr(issues, "github_tokens", lambda owner, name: iter(["work", "personal"]))
    answers, calls = http

    def user(url, headers, body=None):
        calls.append(headers["Authorization"])
        if headers["Authorization"] == "Bearer work":
            raise refused(404)
        return {"login": "me"} if url.endswith("/user") else [github_issue(1)]

    monkeypatch.setattr(issues, "http_json", user)
    assert [i["key"] for i in issues.github_issues(str(repo))] == ["GH-1"]
    assert calls[0] == "Bearer work" and calls[-1] == "Bearer personal"


def test_github_is_left_out_without_a_github_remote_or_credentials(monkeypatch, repo):
    assert issues.github_issues(str(repo)) is None
    git(repo, "remote", "set-url", "origin", "https://github.com/me/app.git")
    monkeypatch.setattr(issues, "github_tokens", lambda owner, name: iter([]))
    assert issues.github_issues(str(repo)) is None


def test_a_failed_refresh_keeps_the_cached_issues_with_the_error(monkeypatch):
    monkeypatch.setattr(issues, "keychain", lambda service: "key")
    monkeypatch.setattr(issues, "linear_issues", lambda key: [{"key": "APP-1"}])
    first = issues.refresh({}, {"sources": {}})
    assert first["sources"]["linear"]["items"] == [{"key": "APP-1"}] and issues.load_cache() == first
    assert issues.CACHE.stat().st_mode & 0o077 == 0

    def offline(key):
        raise urllib.error.URLError("no network")

    monkeypatch.setattr(issues, "linear_issues", offline)
    second = issues.refresh({}, first)["sources"]["linear"]
    assert second["items"] == [{"key": "APP-1"}] and second["at"] == first["sources"]["linear"]["at"]
    assert second["error"] == "offline"


def test_linear_is_left_out_without_a_key(monkeypatch):
    monkeypatch.setattr(issues, "keychain", lambda service: None)
    assert issues.refresh({}, {"sources": {"linear": {"items": [], "at": 1, "error": None}}}) == {"sources": {}}


def test_rows_put_linear_first_and_search_keys_titles_and_labels(http):
    http[0]["https://api.linear.app"] = {"data": {"viewer": {"assignedIssues": {"nodes": [linear_node("APP-1", labels=["Bug"])]}}}}
    cache = {"sources": {
        "github:/r/app": {"items": [{**github_issue(5), "key": "GH-5", "label": "#5", "title": "Fix login", "status": "open",
                                     "labels": [], "group": "github:/r/app", "heading": "app", "note": "GitHub"}],
                          "at": 1, "error": None},
        "linear": {"items": issues.linear_issues("key"), "at": 1, "error": None},
        "github:/r/gone": {"items": [], "at": None, "error": "offline"},
    }}
    assert [(r["row"], r.get("key") or r["title"]) for r in issues.rows(cache)] == [
        ("heading", "APP"), ("issue", "APP-1"), ("heading", "app"), ("issue", "GH-5"), ("heading", "gone")]
    assert [r.get("key") for r in issues.rows(cache, "bug")] == [None, "APP-1"]
    assert [r.get("key") for r in issues.rows(cache, "#5")] == [None, "GH-5"]


def test_the_form_gets_the_key_and_the_first_words_of_the_title():
    issue = {"key": "APP-7", "title": "🍎 Show the login screen again after the session runs out on a tablet", "labels": ["Bug"]}
    assert issues.worktree_name(issue) == "APP-7 Show the login screen again after"
    assert issues.worktree_name({"key": "GH-1", "title": "Diff pane: `d` shows the diff of the folder"}) == "GH-1 Diff pane d shows the diff of the folder"
    assert issues.branch_type(issue, ["feature", "bugfix"]) == "bugfix"
    assert issues.branch_type(issue, ["feat", "fix"]) == "feat"
    assert issues.branch_type({**issue, "labels": []}, ["feature", "bugfix"]) == "feature"


def test_a_linear_team_remembers_its_repo(repo):
    assert issues.team_roots({"app": str(repo)}) == {}
    issues.remember_team("APP", str(repo))
    assert issues.team_roots({"app": str(repo)}) == {"APP": str(repo)}


def test_an_issue_has_a_worktree_once_its_folder_exists(repo):
    issue = {"key": "GH-4"}
    assert issues.worktree_of(issue, str(repo)) is None
    (repo / ".worktrees" / "GH-4").mkdir(parents=True)
    assert issues.worktree_of(issue, str(repo)) == str(repo / ".worktrees" / "GH-4")


def test_a_github_issue_prompt_names_its_url_and_number():
    url = "https://github.com/me/app/issues/4"
    assert ticket_prompt(url, None, 4) == f"Read ticket {url} and sum up what it asks for. Don't change any code yet."
