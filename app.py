# Start reading here. These are the pages and buttons.
#
#   meeting -> (you check the text) -> tickets -> (you approve) -> GitHub issue
#   -> code suggestion -> (you read the diff and approve) -> draft pull request

import hmac
import json
import secrets
import time

from flask import Flask, abort, flash, redirect, render_template, request, session
from werkzeug.exceptions import RequestEntityTooLarge

import ai
import coder
import config
import database
import github
import tickets
from problems import Problem

app = Flask(__name__)
# The secret key stops people from faking a "logged in" cookie.
app.secret_key = config.get("SECRET_KEY") or secrets.token_hex(32)
app.config.update(
    MAX_CONTENT_LENGTH=25 * 1024 * 1024,  # biggest upload: 25 MB
    SESSION_COOKIE_SAMESITE="Lax",
    SESSION_COOKIE_SECURE=not config.running_on_my_computer(),
)
database.setup()


@app.before_request
def guard():
    """Runs before every page."""
    if request.endpoint in ["static", "health"]:
        return None

    # A secret token in every form, so other websites can't press our buttons.
    if "csrf" not in session:
        session["csrf"] = secrets.token_hex(16)
    if request.method == "POST":
        if not hmac.compare_digest(request.form.get("csrf", "").encode(), session["csrf"].encode()):
            abort(400)

    if request.endpoint != "login" and not session.get("in") and not config.running_on_my_computer():
        return redirect("/login")
    return None


@app.context_processor
def for_every_template():
    return {"csrf": session.get("csrf", ""), "has_ai": config.has_ai(),
            "has_github": config.has_github(), "repo": config.get("GITHUB_REPO")}


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        real = config.get("APP_PASSWORD")
        if real and hmac.compare_digest(request.form.get("password", "").encode(), real.encode()):
            session["in"] = True
            return redirect("/")
        time.sleep(1)  # slows down anyone guessing
        flash("Wrong password.")
    return render_template("login.html")


@app.route("/")
def home():
    return render_template("home.html", meetings=database.all_meetings())


@app.route("/meetings", methods=["POST"])
def new_meeting():
    title = request.form.get("title", "").strip()[:120] or "Untitled meeting"
    text = request.form.get("transcript", "").strip()
    recording = request.files.get("recording")
    try:
        if recording and recording.filename:
            text = ai.transcribe(recording.filename, recording.read())
        if not text:
            raise Problem("Upload a recording or paste a transcript.")
    except Problem as problem:
        flash(str(problem))
        return redirect("/")
    meeting_id = database.add_meeting(title, text[:100000])
    return redirect(f"/meetings/{meeting_id}")


@app.route("/meetings/<int:meeting_id>")
def meeting_page(meeting_id):
    meeting = database.get_meeting(meeting_id) or abort(404)
    return render_template("meeting.html", meeting=meeting,
                           tickets=database.tickets_for(meeting_id))


@app.route("/meetings/<int:meeting_id>/tickets", methods=["POST"])
def create_tickets(meeting_id):
    database.get_meeting(meeting_id) or abort(404)
    text = request.form.get("transcript", "").strip()[:100000]
    database.set_transcript(meeting_id, text)  # keeps your corrections
    try:
        database.add_tickets(meeting_id, tickets.make_tickets(text))
    except Problem as problem:
        flash(str(problem))
    return redirect(f"/meetings/{meeting_id}")


@app.route("/tickets/<int:ticket_id>")
def ticket_page(ticket_id):
    ticket = database.get_ticket(ticket_id) or abort(404)
    return render_template("ticket.html", ticket=ticket, draft=database.read_draft(ticket))


def do_job(ticket_id, expected, job):
    """Lock the ticket, do the slow job, unlock. Used by every big button."""
    database.get_ticket(ticket_id) or abort(404)
    if not database.claim(ticket_id, expected):
        flash("That ticket has moved on already, or is busy.")
        return redirect(f"/tickets/{ticket_id}")
    try:
        changes = job(database.get_ticket(ticket_id))
        database.update_ticket(ticket_id, **changes)
    except Exception as error:
        database.update_ticket(ticket_id, status=expected)  # put it back
        if not isinstance(error, Problem):
            app.logger.exception("Job failed")
        flash(str(error) if isinstance(error, Problem) else "Something went wrong. Check the logs.")
    return redirect(f"/tickets/{ticket_id}")


@app.route("/tickets/<int:ticket_id>/approve", methods=["POST"])
def approve(ticket_id):
    title = request.form.get("title", "").strip()[:150]
    body = request.form.get("body", "").strip()[:4000]
    simple = 1 if request.form.get("simple") else 0

    def job(ticket):
        if not title or not body:
            raise Problem("A ticket needs a title and a description.")
        changes = {"title": title, "body": body, "simple": simple, "status": "approved"}
        if config.has_github():
            number, url = github.create_issue(title, body)
            changes.update(issue_number=number, issue_url=url)
        else:
            changes["note"] = "Practice mode: no real GitHub issue was made."
        return changes

    return do_job(ticket_id, "new", job)


@app.route("/tickets/<int:ticket_id>/reject", methods=["POST"])
def reject(ticket_id):
    return do_job(ticket_id, "new", lambda ticket: {"status": "rejected"})


@app.route("/tickets/<int:ticket_id>/draft", methods=["POST"])
def draft(ticket_id):
    def job(ticket):
        if not (config.has_ai() and config.has_github()):
            raise Problem("Code drafting needs your Claude key and GitHub settings.")
        if not ticket["simple"]:
            raise Problem("This ticket is marked as too big for drafting.")
        change = coder.draft_change(ticket["title"], ticket["body"])
        change["id"] = secrets.token_hex(4)
        return {"draft": json.dumps(change), "status": "drafted"}

    return do_job(ticket_id, "approved", job)


@app.route("/tickets/<int:ticket_id>/discard", methods=["POST"])
def discard(ticket_id):
    return do_job(ticket_id, "drafted", lambda ticket: {"draft": None, "status": "approved"})


@app.route("/tickets/<int:ticket_id>/pull-request", methods=["POST"])
def pull_request(ticket_id):
    def job(ticket):
        change = database.read_draft(ticket)
        # You approve exactly what you read, not a newer version of it.
        if request.form.get("draft_id") != change["id"]:
            raise Problem("The draft changed. Please read it again.")
        body = change["summary"] + "\n\nWritten with AI help. Please review and test it."
        if ticket["issue_number"]:
            body += f"\n\nCloses #{ticket['issue_number']}"
        branch = f"meeting-to-code/ticket-{ticket['id']}-{change['id']}"
        url = github.open_pull_request(change, branch, ticket["title"], body)
        return {"pr_url": url, "status": "done"}

    return do_job(ticket_id, "drafted", job)


@app.errorhandler(RequestEntityTooLarge)
def too_big(error):
    return "That file is over 25 MB. Go back and use a smaller one.", 413


@app.route("/health")
def health():
    return "ok"


if __name__ == "__main__":
    app.run(port=int(config.get("PORT", "5000")))
