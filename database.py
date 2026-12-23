# Saving things. We use SQLite: a whole database inside one file,
# and it comes with Python, so there's nothing to install.

import json
import sqlite3
from contextlib import contextmanager
from pathlib import Path

import config

TABLES = """
CREATE TABLE IF NOT EXISTS meetings (
    id INTEGER PRIMARY KEY,
    title TEXT NOT NULL,
    transcript TEXT NOT NULL,
    created TEXT DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS tickets (
    id INTEGER PRIMARY KEY,
    meeting_id INTEGER NOT NULL,
    title TEXT NOT NULL,
    body TEXT NOT NULL,
    quote TEXT NOT NULL,
    simple INTEGER NOT NULL,
    status TEXT NOT NULL DEFAULT 'new',
    was TEXT,
    issue_number INTEGER,
    issue_url TEXT,
    draft TEXT,
    pr_url TEXT,
    note TEXT
);
"""


@contextmanager
def connect():
    folder = Path(config.get("DATA_FOLDER", "data"))
    folder.mkdir(parents=True, exist_ok=True)

    db = sqlite3.connect(folder / "app.db", timeout=10)
    db.row_factory = sqlite3.Row  # lets us write row["title"]
    try:
        with db:  # saves if all went well, undoes if something broke
            yield db
    finally:
        db.close()


def setup():
    with connect() as db:
        db.executescript(TABLES)
        # If the app crashed halfway through a job, unlock that ticket again.
        db.execute("UPDATE tickets SET status = was WHERE status = 'working'")


# The ? marks matter. They keep what people type from being run as SQL.

def add_meeting(title, transcript):
    with connect() as db:
        cursor = db.execute("INSERT INTO meetings (title, transcript) VALUES (?, ?)",
                            (title, transcript))
        return cursor.lastrowid


def all_meetings():
    with connect() as db:
        return db.execute("SELECT * FROM meetings ORDER BY id DESC").fetchall()


def get_meeting(meeting_id):
    with connect() as db:
        return db.execute("SELECT * FROM meetings WHERE id = ?", (meeting_id,)).fetchone()


def set_transcript(meeting_id, transcript):
    with connect() as db:
        db.execute("UPDATE meetings SET transcript = ? WHERE id = ?", (transcript, meeting_id))


def add_tickets(meeting_id, tickets):
    with connect() as db:
        # Making tickets again replaces only the ones nobody has acted on.
        db.execute("DELETE FROM tickets WHERE meeting_id = ? AND status = 'new'", (meeting_id,))
        for ticket in tickets:
            db.execute(
                "INSERT INTO tickets (meeting_id, title, body, quote, simple) VALUES (?, ?, ?, ?, ?)",
                (meeting_id, ticket["title"], ticket["body"], ticket["quote"], int(ticket["simple"])))


def tickets_for(meeting_id):
    with connect() as db:
        return db.execute("SELECT * FROM tickets WHERE meeting_id = ? ORDER BY id",
                          (meeting_id,)).fetchall()


def get_ticket(ticket_id):
    with connect() as db:
        return db.execute("SELECT * FROM tickets WHERE id = ?", (ticket_id,)).fetchone()


def claim(ticket_id, expected):
    # "Is it still in the state I think? Then it's mine." All in one step,
    # so a double-click can't create two issues or two pull requests.
    with connect() as db:
        cursor = db.execute(
            "UPDATE tickets SET was = status, status = 'working' WHERE id = ? AND status = ?",
            (ticket_id, expected))
        return cursor.rowcount == 1


def update_ticket(ticket_id, **changes):
    # The column names come from our own code, never from a visitor.
    columns = ", ".join(f"{name} = ?" for name in changes)
    with connect() as db:
        db.execute(f"UPDATE tickets SET {columns} WHERE id = ?",
                   (*changes.values(), ticket_id))


def read_draft(ticket):
    return json.loads(ticket["draft"]) if ticket["draft"] else None
