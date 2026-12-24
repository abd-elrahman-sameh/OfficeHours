"""Shared helpers: errors, login checks, input cleaning, time helpers."""
import re
from datetime import date, datetime
from functools import wraps

from flask import g, jsonify, request, session

from . import config
from .db import get_db


class ApiError(Exception):
    def __init__(self, status: int, message: str, field: str | None = None):
        super().__init__(message)
        self.status, self.message, self.field = status, message, field


def now_dt() -> datetime:
    return datetime.now().replace(microsecond=0)


def stamp(dt: datetime | None = None) -> str:
    return (dt or now_dt()).strftime("%Y-%m-%d %H:%M:%S")


def now_minute() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M")


def today() -> str:
    return date.today().isoformat()


# ---------- input ----------
def json_body() -> dict:
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        raise ApiError(400, "Send the data as JSON.")
    return data


def text(data: dict, key: str, label: str, lo: int = 1, hi: int = 255, required: bool = True) -> str | None:
    v = data.get(key)
    if v is None or (isinstance(v, str) and not v.strip()):
        if required:
            raise ApiError(422, f"{label} is required.", key)
        return None
    if not isinstance(v, str):
        raise ApiError(422, f"{label} must be text.", key)
    v = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", "", v).strip()
    if len(v) < lo:
        raise ApiError(422, f"{label} must be at least {lo} characters.", key)
    if len(v) > hi:
        raise ApiError(422, f"{label} must be at most {hi} characters.", key)
    return v


def clean_name(data: dict) -> str:
    n = re.sub(r"\s+", " ", text(data, "name", "Full name", 2, 120))
    if not any(ch.isalpha() for ch in n):
        raise ApiError(422, "Full name must contain letters.", "name")
    return n


UNI_ID = re.compile(r"^[A-Za-z0-9-]{4,20}$")


def clean_university_id(data: dict) -> str:
    v = text(data, "university_id", "Student ID", 4, 20)
    if not UNI_ID.match(v):
        raise ApiError(422, "Student ID can only use letters, numbers and dashes (4 to 20 characters).", "university_id")
    return v


EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def clean_email(v) -> str:
    v = (v or "").strip().lower() if isinstance(v, str) else ""
    if not v or len(v) > 254 or not EMAIL.match(v):
        raise ApiError(422, "Enter a valid email address.", "email")
    return v


STUDENT_LOCAL = re.compile(r"^[a-z]+(?:[._-][a-z]+)*\.(\d{8})$")  # names, then the student ID at the end
INSTRUCTOR_LOCAL = re.compile(r"^[a-z]+(?:[._-][a-z]+)*$")           # names only, no numbers


def classify_email(email: str) -> tuple[str | None, str | None]:
    """Read the role (and the student ID) from the email itself. Returns (None, None) if it isn't a valid university email."""
    local, _, domain = email.lower().rpartition("@")
    if domain not in config.UNIVERSITY_DOMAINS:
        return None, None
    m = STUDENT_LOCAL.match(local)
    if m:
        return "student", m.group(1)
    if INSTRUCTOR_LOCAL.match(local):
        return "instructor", None
    return None, None


def role_for_email(email: str) -> str | None:
    return classify_email(email)[0]


EMAIL_HELP = ("Use your university email. Students: firstname.middlename.studentid@{d} (the student ID has 8 digits). Instructors: firstname.middlename@{d}.")


TIME_RE = re.compile(r"^([01]\d|2[0-3]):[0-5]\d$")


def clean_slot_times(data: dict) -> tuple[str, str, str]:
    d, s, e = data.get("slot_date"), data.get("start_time"), data.get("end_time")
    try:
        day = date.fromisoformat(d)
    except (TypeError, ValueError):
        raise ApiError(422, "Choose a valid date.", "slot_date")
    if not (isinstance(s, str) and TIME_RE.match(s)):
        raise ApiError(422, "Choose a valid start time.", "start_time")
    if not (isinstance(e, str) and TIME_RE.match(e)):
        raise ApiError(422, "Choose a valid end time.", "end_time")
    if e <= s:
        raise ApiError(422, "End time must be after the start time.", "end_time")
    minutes = (int(e[:2]) * 60 + int(e[3:])) - (int(s[:2]) * 60 + int(s[3:]))
    if minutes < 10 or minutes > 240:
        raise ApiError(422, "A slot must last between 10 minutes and 4 hours.", "end_time")
    if f"{day.isoformat()} {s}" < now_minute():
        raise ApiError(422, "The slot must start in the future.", "start_time")
    return day.isoformat(), s, e


def start_in_past(day: str, start: str) -> bool:
    return f"{day} {start}" < now_minute()


# ---------- login ----------
def current_user():
    if "user" in g:
        return g.user
    uid = session.get("uid")
    g.user = get_db().execute("SELECT * FROM users WHERE id = ?", (uid,)).fetchone() if uid else None
    return g.user


def login_required(fn):
    @wraps(fn)
    def wrap(*a, **k):
        if not current_user():
            session.clear()
            raise ApiError(401, "Please log in to continue.")
        return fn(*a, **k)
    return wrap


def role_required(role: str):
    def deco(fn):
        @wraps(fn)
        @login_required
        def wrap(*a, **k):
            if current_user()["role"] != role:
                raise ApiError(403, f"This action is only for {role}s.")
            return fn(*a, **k)
        return wrap
    return deco


student_only = role_required("student")
instructor_only = role_required("instructor")


def ok(data=None, status: int = 200):
    return jsonify(data if data is not None else {"ok": True}), status


def overlap_free(db, instructor_id: int, day: str, start: str, end: str, exclude: int | None = None) -> bool:
    row = db.execute("SELECT 1 FROM time_slots WHERE instructor_id=? AND slot_date=? AND start_time < ? AND end_time > ? AND id <> ? LIMIT 1",
                     (instructor_id, day, end, start, exclude or -1)).fetchone()
    return row is None
