"""SQLite helpers. One connection per request; writes use BEGIN IMMEDIATE so two people can never grab the same slot."""
import sqlite3
from contextlib import contextmanager
from pathlib import Path

from flask import g

from . import config

SCHEMA = Path(__file__).resolve().parent.parent / "database" / "schema.sqlite.sql"

DEPARTMENTS = [
    "Computer Science", "Information Systems", "Information Technology", "Artificial Intelligence",
    "Software Engineering", "Cybersecurity", "Data Science", "Electrical Engineering",
    "Mechanical Engineering", "Civil Engineering", "Mathematics", "Physics", "Chemistry", "Biology",
    "Business Administration", "Accounting", "Economics", "Law", "Medicine", "Pharmacy",
    "Arts and Humanities", "Languages and Translation",
]


def connect(path=None) -> sqlite3.Connection:
    p = Path(path or config.DB_PATH)
    p.parent.mkdir(parents=True, exist_ok=True)
    c = sqlite3.connect(p, isolation_level=None, timeout=10)  # autocommit; we open transactions ourselves
    c.row_factory = sqlite3.Row
    c.execute("PRAGMA foreign_keys = ON")
    c.execute("PRAGMA journal_mode = WAL")
    return c


def get_db() -> sqlite3.Connection:
    if "db" not in g:
        g.db = connect()
    return g.db


def close_db(_exc=None) -> None:
    c = g.pop("db", None)
    if c is not None:
        c.close()


@contextmanager
def tx(db: sqlite3.Connection):
    """All-or-nothing block that takes the write lock first."""
    db.execute("BEGIN IMMEDIATE")
    try:
        yield db
    except BaseException:
        db.execute("ROLLBACK")
        raise
    else:
        db.execute("COMMIT")


def init_db(path=None) -> None:
    c = connect(path)
    try:
        c.executescript(SCHEMA.read_text(encoding="utf-8"))
        if c.execute("SELECT COUNT(*) FROM departments").fetchone()[0] == 0:
            c.executemany("INSERT INTO departments(name) VALUES (?)", [(d,) for d in DEPARTMENTS])
    finally:
        c.close()
