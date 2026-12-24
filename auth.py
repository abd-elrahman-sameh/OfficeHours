"""Accounts: sign-up with email PIN, login, profile (update), password change, delete account."""
import secrets
import sqlite3
from datetime import datetime, timedelta

from flask import Blueprint, g, request, session
from werkzeug.security import check_password_hash

from . import config, mailer, security
from .common import (EMAIL_HELP, ApiError, clean_email, clean_name, classify_email, current_user, json_body, login_required, ok,
                     stamp)
from .db import get_db, tx
from .notify import notify, when

bp = Blueprint("auth", __name__, url_prefix="/api")
DUMMY_HASH = security.hash_password("timing-equaliser-Pw0rd!")
LIVE = ("pending", "proposed", "confirmed")


def user_out(u) -> dict:
    dept = None
    if u["department_id"]:
        r = get_db().execute("SELECT name FROM departments WHERE id=?", (u["department_id"],)).fetchone()
        dept = r["name"] if r else None
    return {"id": u["id"], "name": u["name"], "email": u["email"], "role": u["role"], "department_id": u["department_id"],
            "department": dept, "university_id": u["university_id"], "created_at": u["created_at"]}


def _department_id(data: dict) -> int:
    try:
        did = int(data.get("department_id"))
    except (TypeError, ValueError):
        raise ApiError(422, "Choose your department from the list.", "department_id")
    if not get_db().execute("SELECT 1 FROM departments WHERE id=?", (did,)).fetchone():
        raise ApiError(422, "Choose your department from the list.", "department_id")
    return did


def _check_password(pw, name: str, email: str, field: str = "password") -> None:
    problems = security.password_problems(pw, name, email)
    if problems:
        raise ApiError(422, "Password is too weak: " + " ".join(problems), field)


# ---------- public info ----------
@bp.get("/config")
def public_config():
    return ok({"domains": config.UNIVERSITY_DOMAINS, "pin_minutes": config.PIN_MINUTES, "demo_mode": not config.SMTP_ENABLED})


@bp.get("/session")
def session_info():
    """Who is logged in (or null). Used when the page opens, so a logged-out visitor doesn't trigger an error."""
    u = current_user()
    return ok({"user": user_out(u) if u else None})


@bp.get("/departments")
def departments():
    rows = get_db().execute("SELECT id, name FROM departments ORDER BY name").fetchall()
    return ok([dict(r) for r in rows])


@bp.get("/auth/email-check")
def email_check():
    e = (request.args.get("email") or "").strip().lower()
    role, uid = classify_email(e) if "@" in e else (None, None)
    return ok({"role": role, "university_id": uid})


# ---------- sign-up: step 1 (details -> PIN email) ----------
@bp.post("/auth/register/start")
def register_start():
    d = json_body()
    email = clean_email(d.get("email"))
    role, uni_id = classify_email(email)  # the email decides the role, and gives the student ID
    if not role:
        raise ApiError(422, EMAIL_HELP.format(d=config.UNIVERSITY_DOMAINS[0]), "email")
    name = clean_name(d)
    _check_password(d.get("password"), name, email)
    db = get_db()
    dept_id = None
    if role == "instructor":
        dept_id = _department_id(d)
    elif db.execute("SELECT 1 FROM users WHERE university_id=?", (uni_id,)).fetchone():
        raise ApiError(409, "A student with this ID is already registered.", "email")
    if db.execute("SELECT 1 FROM users WHERE email=?", (email,)).fetchone():
        raise ApiError(409, "An account with this email already exists. Try logging in.", "email")

    pw_hash = security.hash_password(d["password"])
    pending = db.execute("SELECT * FROM pending_signups WHERE email=?", (email,)).fetchone()
    now = datetime.now()
    live = pending and datetime.fromisoformat(pending["expires_at"]) > now
    if live:
        if session.get("signup") != pending["owner_token"]:
            raise ApiError(409, "A PIN was already sent to this email. Enter it, or wait for it to expire and start again.", "email")
        # Same browser fixing a typo: update the details, keep the same PIN, send no second email.
        with tx(db):
            db.execute("UPDATE pending_signups SET name=?, password_hash=?, role=?, department_id=?, university_id=? WHERE email=?",
                       (name, pw_hash, role, dept_id, uni_id, email))
        return ok({"role": role, "email": email, "already_sent": True, "expires_at": pending["expires_at"], "demo_mode": not config.SMTP_ENABLED})

    if security.too_many(f"reg:{request.remote_addr}", 30, 3600):  # counts only sign-ups that would send an email
        raise ApiError(429, "Too many sign-ups from this network. Try again in an hour.")
    pin = security.new_pin()
    token = secrets.token_urlsafe(24)
    expires = stamp(now + timedelta(minutes=config.PIN_MINUTES))
    with tx(db):
        db.execute("DELETE FROM pending_signups WHERE email=?", (email,))
        db.execute("INSERT INTO pending_signups(email,name,password_hash,role,department_id,university_id,pin_hash,owner_token,attempts,expires_at,created_at)"
                   " VALUES (?,?,?,?,?,?,?,?,0,?,?)", (email, name, pw_hash, role, dept_id, uni_id, security.pin_hash(email, pin), token, expires, stamp()))
    try:
        mailer.send_pin(email, name, pin, config.PIN_MINUTES)  # exactly one email per sign-up
    except mailer.MailError:
        with tx(db):
            db.execute("DELETE FROM pending_signups WHERE email=?", (email,))
        raise ApiError(502, "We couldn't send an email to that address. Check that it is typed correctly and can receive email, then try again.", "email")
    session["signup"] = token
    return ok({"role": role, "email": email, "already_sent": False, "expires_at": expires, "demo_mode": not config.SMTP_ENABLED}, 201)


# ---------- sign-up: step 2 (PIN -> account) ----------
@bp.post("/auth/register/verify")
def register_verify():
    d = json_body()
    email = clean_email(d.get("email"))
    pin = str(d.get("pin") or "").strip()
    db = get_db()
    p = db.execute("SELECT * FROM pending_signups WHERE email=?", (email,)).fetchone()
    if not p or session.get("signup") != p["owner_token"]:
        raise ApiError(404, "No sign-up is waiting for this email. Start again.")
    if datetime.fromisoformat(p["expires_at"]) <= datetime.now():
        with tx(db):
            db.execute("DELETE FROM pending_signups WHERE email=?", (email,))
        raise ApiError(410, "This PIN has expired. Start again to get a new one.")
    if not (pin.isdigit() and len(pin) == 6):
        raise ApiError(422, "The PIN has 6 digits.", "pin")
    if not security.pin_matches(email, pin, p["pin_hash"]):
        left = config.PIN_MAX_ATTEMPTS - p["attempts"] - 1
        with tx(db):
            if left <= 0:
                db.execute("DELETE FROM pending_signups WHERE email=?", (email,))
            else:
                db.execute("UPDATE pending_signups SET attempts = attempts + 1 WHERE email=?", (email,))
        if left <= 0:
            raise ApiError(429, "Too many wrong PINs. Start again to get a new one.")
        raise ApiError(422, f"That PIN is not right. {left} {'try' if left == 1 else 'tries'} left.", "pin")
    now = stamp()
    try:
        with tx(db):
            cur = db.execute("INSERT INTO users(name,email,password_hash,role,department_id,university_id,email_verified_at,created_at,updated_at)"
                             " VALUES (?,?,?,?,?,?,?,?,?)", (p["name"], email, p["password_hash"], p["role"], p["department_id"], p["university_id"], now, now, now))
            db.execute("DELETE FROM pending_signups WHERE email=?", (email,))
    except sqlite3.IntegrityError:
        raise ApiError(409, "This email or student ID was just registered by someone else.")
    session.clear()
    session["uid"] = cur.lastrowid
    session.permanent = True
    g.pop("user", None)
    return ok(user_out(current_user()), 201)


@bp.post("/auth/register/cancel")
def register_cancel():
    """Throw away a sign-up that is waiting for its PIN (only from the browser that started it)."""
    d = json_body()
    email = clean_email(d.get("email"))
    db = get_db()
    with tx(db):
        db.execute("DELETE FROM pending_signups WHERE email=? AND owner_token=?", (email, session.get("signup", "-")))
    session.pop("signup", None)
    return ok()


# ---------- login / logout / me ----------
@bp.post("/auth/login")
def login():
    d = json_body()
    email = clean_email(d.get("email"))
    pw = d.get("password")
    key = f"login:{request.remote_addr}:{email}"
    if security.too_many(key, 8, 600):
        raise ApiError(429, "Too many tries. Wait 10 minutes and try again.")
    u = get_db().execute("SELECT * FROM users WHERE email=?", (email,)).fetchone()
    good = check_password_hash(u["password_hash"] if u else DUMMY_HASH, pw if isinstance(pw, str) else "")
    if not (u and good):
        raise ApiError(401, "Email or password is incorrect.")
    security.clear_hits(key)
    session.clear()
    session["uid"] = u["id"]
    session.permanent = True
    g.user = u
    return ok(user_out(u))


@bp.post("/auth/logout")
def logout():
    session.clear()
    return ok()


@bp.get("/auth/me")
@login_required
def me():
    return ok(user_out(current_user()))


@bp.put("/auth/me")
@login_required
def update_me():
    u, d, db = current_user(), json_body(), get_db()
    name = clean_name(d)
    dept, uid = u["department_id"], u["university_id"]  # the student ID comes from the email and can't be edited
    if u["role"] == "instructor":
        dept = _department_id(d)
    with tx(db):
        db.execute("UPDATE users SET name=?, department_id=?, university_id=?, updated_at=? WHERE id=?", (name, dept, uid, stamp(), u["id"]))
    g.pop("user", None)
    return ok(user_out(current_user()))


@bp.post("/auth/password")
@login_required
def change_password():
    u, d = current_user(), json_body()
    if not check_password_hash(u["password_hash"], d.get("current") if isinstance(d.get("current"), str) else ""):
        raise ApiError(403, "Your current password is not correct.", "current")
    _check_password(d.get("new"), u["name"], u["email"], "new")
    if check_password_hash(u["password_hash"], d["new"]):
        raise ApiError(422, "Choose a password you haven't used here before.", "new")
    db = get_db()
    with tx(db):
        db.execute("UPDATE users SET password_hash=?, updated_at=? WHERE id=?", (security.hash_password(d["new"]), stamp(), u["id"]))
    return ok()


@bp.delete("/auth/me")
@login_required
def delete_me():
    u, d, db = current_user(), json_body(), get_db()
    if not check_password_hash(u["password_hash"], d.get("password") if isinstance(d.get("password"), str) else ""):
        raise ApiError(403, "Password is not correct.", "password")
    col = "student_id" if u["role"] == "student" else "instructor_id"
    other = "instructor_id" if u["role"] == "student" else "student_id"
    with tx(db):
        live = db.execute(f"SELECT * FROM appointments WHERE {col}=? AND status IN ('pending','proposed','confirmed')", (u["id"],)).fetchall()
        for a in live:
            if u["role"] == "student":  # free the slots they were holding
                db.execute("UPDATE time_slots SET status='available', updated_at=? WHERE id IN (?,?) AND status='booked'", (stamp(), a["slot_id"], a["proposed_slot_id"]))
            who = db.execute("SELECT * FROM users WHERE id=?", (a[other],)).fetchone()
            notify(db, who, "cancelled", "Appointment Cancelled", [f"{u['name']} deleted their account, so the appointment on {when(a['appt_date'], a['start_time'])} was cancelled."], None)
        db.execute("DELETE FROM users WHERE id=?", (u["id"],))
    session.clear()
    return ok()
