# Run with:  python -m pytest
# No real keys needed: we swap GitHub and Claude for pretend versions.

import re

import pytest

import coder
import database
import github
import tickets
from app import app
from problems import Problem


@pytest.fixture(autouse=True)
def fresh(monkeypatch, tmp_path):
    for name in ["ANTHROPIC_API_KEY", "GITHUB_TOKEN", "GITHUB_REPO", "OPENAI_API_KEY"]:
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("DATA_FOLDER", str(tmp_path))
    monkeypatch.setenv("ALLOW_LOCAL", "1")
    app.config["SESSION_COOKIE_SECURE"] = False
    database.setup()


def token(client):
    client.get("/")
    with client.session_transaction() as session:
        return session["csrf"]


def post(client, url, **form):
    form["csrf"] = token(client)
    return client.post(url, data=form, follow_redirects=True)


def test_forms_without_a_token_are_refused():
    assert app.test_client().post("/meetings", data={}).status_code == 400


def test_online_you_must_log_in(monkeypatch):
    monkeypatch.delenv("ALLOW_LOCAL")
    assert app.test_client().get("/").headers["Location"] == "/login"


def test_dangerous_paths_are_blocked():
    for path in [".github/workflows/x.yml", "../a.py", ".env", "app/Dockerfile", "/etc/x"]:
        assert not coder.allowed(path), path
    assert coder.allowed("src/signup.html")


def test_cannot_overwrite_an_unread_file():
    with pytest.raises(Problem):
        coder.check_changes([{"path": "a.py", "new": "x"}], {}, {"a.py": {"mode": "100644"}})


def test_bad_ai_tickets_are_dropped():
    assert tickets.clean(["hi", {"title": ""}, None]) == []


def test_the_whole_journey(monkeypatch):
    # pretend keys
    monkeypatch.setenv("GITHUB_TOKEN", "t")
    monkeypatch.setenv("GITHUB_REPO", "me/site")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "k")

    sent = []

    def fake_github(method, path, **options):
        sent.append((method, path))
        answers = {
            ("POST", "/issues"): {"number": 7, "html_url": "https://example.com/i/7"},
            ("GET", ""): {"default_branch": "main"},
            ("GET", "/git/ref/heads/main"): {"object": {"sha": "c1"}},
            ("GET", "/git/commits/c1"): {"tree": {"sha": "t1"}},
            ("GET", "/git/trees/t1?recursive=1"): {"tree": [
                {"path": "index.html", "type": "blob", "mode": "100644", "sha": "b1", "size": 6}]},
            ("GET", "/git/blobs/b1"): {"content": "U3VtYml0"},   # "Sumbit"
            ("POST", "/git/trees"): {"sha": "t2"},
            ("POST", "/git/commits"): {"sha": "c2"},
            ("POST", "/git/refs"): {},
            ("POST", "/pulls"): {"html_url": "https://example.com/pull/8"},
        }
        return answers[(method, path)]

    def fake_claude(instructions, material):
        if instructions == tickets.INSTRUCTIONS:
            return {"tickets": [{"title": "Fix typo", "body": "Sumbit -> Submit",
                                 "quote": "typo", "simple": True}]}
        if instructions == coder.PICK:
            return {"read": ["index.html"]}
        return {"summary": "Fixed it", "files": [{"path": "index.html", "new": "Submit"}]}

    monkeypatch.setattr(github, "call", fake_github)
    monkeypatch.setattr(tickets, "ask_claude", fake_claude)
    monkeypatch.setattr(coder, "ask_claude", fake_claude)

    client = app.test_client()
    post(client, "/meetings", title="Weekly", transcript="fix the typo")
    post(client, "/meetings/1/tickets", transcript="fix the typo")
    assert ("POST", "/issues") not in sent  # nothing goes out before approval

    post(client, "/tickets/1/approve", title="Fix typo", body="Sumbit -> Submit", simple="on")
    page = post(client, "/tickets/1/draft").text
    assert "+Submit" in page
    assert ("POST", "/pulls") not in sent

    draft_id = re.search(r'name="draft_id" value="(\w+)"', page).group(1)
    post(client, "/tickets/1/pull-request", draft_id="wrong")
    assert ("POST", "/pulls") not in sent
    post(client, "/tickets/1/pull-request", draft_id=draft_id)
    post(client, "/tickets/1/pull-request", draft_id=draft_id)  # double click
    assert sent.count(("POST", "/pulls")) == 1
    assert database.get_ticket(1)["status"] == "done"
