"""Appointments: request -> instructor decision -> confirmed -> completed, plus cancel, edit and remove-from-history."""
from flask import Blueprint, request

from .common import (ApiError, current_user, instructor_only, json_body, login_required, now_minute, ok, stamp, start_in_past,
                     student_only, text)
from .db import get_db, tx
from .notify import notify, when

bp = Blueprint("appointments", __name__, url_prefix="/api")
LIVE = ("pending", "proposed", "confirmed", "completed")
FINAL = ("rejected", "cancelled", "completed")

BASE = """SELECT a.*, s.name AS student_name, s.email AS student_email, s.university_id AS student_uid,
                i.name AS instructor_name, d.name AS instructor_department,
                p.slot_date AS p_date, p.start_time AS p_start, p.end_time AS p_end
         FROM appointments a
         JOIN users s ON s.id = a.student_id
         JOIN users i ON i.id = a.instructor_id
         LEFT JOIN departments d ON d.id = i.department_id
         LEFT JOIN time_slots p ON p.id = a.proposed_slot_id"""


def appt_out(a) -> dict:
    prop = None
    if a["status"] == "proposed" and a["proposed_slot_id"] and a["p_date"]:
        prop = {"slot_id": a["proposed_slot_id"], "slot_date": a["p_date"], "start_time": a["p_start"], "end_time": a["p_end"]}
    return {"id": a["id"], "reason": a["reason"], "status": a["status"], "booked_at": a["created_at"], "slot_id": a["slot_id"],
            "slot_date": a["appt_date"], "start_time": a["start_time"], "end_time": a["end_time"], "message": a["instructor_message"],
            "proposed": prop,
            "instructor": {"id": a["instructor_id"], "name": a["instructor_name"], "department": a["instructor_department"]},
            "student": {"id": a["student_id"], "name": a["student_name"], "email": a["student_email"], "university_id": a["student_uid"]}}


def fetch(db, appt_id: int, user):
    a = db.execute(BASE + " WHERE a.id=?", (appt_id,)).fetchone()
    if not a or user["id"] not in (a["student_id"], a["instructor_id"]):
        raise ApiError(404, "Appointment not found.")
    return a


def is_upcoming(a) -> bool:
    return a["status"] == "confirmed" and f"{a['appt_date']} {a['end_time']}" >= now_minute()


def release(db, *slot_ids) -> None:
    for sid in {i for i in slot_ids if i}:
        db.execute("UPDATE time_slots SET status='available', updated_at=? WHERE id=? AND status='booked'", (stamp(), sid))


def get_user(db, uid: int):
    return db.execute("SELECT * FROM users WHERE id=?", (uid,)).fetchone()


def settle(db, a, allowed: tuple, new: str, **fields) -> None:
    if a["status"] not in allowed:
        raise ApiError(409, f"This appointment is already {a['status']} and can't be changed that way.")
    sets = ", ".join(f"{k}=?" for k in fields)
    db.execute(f"UPDATE appointments SET status=?, updated_at=?{', ' + sets if sets else ''} WHERE id=?", (new, stamp(), *fields.values(), a["id"]))


def done(db, appt_id: int, user):
    return ok(appt_out(fetch(db, appt_id, user)))


# ---------- Create ----------
@bp.post("/appointments")
@student_only
def request_appointment():
    u, d, db = current_user(), json_body(), get_db()
    try:
        slot_id = int(d.get("slot_id"))
    except (TypeError, ValueError):
        raise ApiError(422, "Choose a time slot.", "slot_id")
    reason = text(d, "reason", "Reason", 5, 1000)
    with tx(db):
        slot = db.execute("SELECT * FROM time_slots WHERE id=?", (slot_id,)).fetchone()
        if not slot:
            raise ApiError(404, "Slot not found.")
        if start_in_past(slot["slot_date"], slot["start_time"]):
            raise ApiError(409, "This slot has already started.")
        clash = db.execute("SELECT 1 FROM appointments WHERE student_id=? AND status IN ('pending','proposed','confirmed') AND appt_date=? AND start_time < ? AND end_time > ? LIMIT 1",
                           (u["id"], slot["slot_date"], slot["end_time"], slot["start_time"])).fetchone()
        if clash:
            raise ApiError(409, "You already have an appointment at that time.")
        # Atomic compare-and-set: only one student can take the slot.
        got = db.execute("UPDATE time_slots SET status='booked', updated_at=? WHERE id=? AND status='available'", (stamp(), slot_id))
        if got.rowcount != 1:
            raise ApiError(409, "Sorry, someone else just requested this slot. Please pick another time.")
        now = stamp()
        cur = db.execute("INSERT INTO appointments(slot_id,student_id,instructor_id,appt_date,start_time,end_time,reason,status,created_at,updated_at) VALUES (?,?,?,?,?,?,?,'pending',?,?)",
                         (slot_id, u["id"], slot["instructor_id"], slot["slot_date"], slot["start_time"], slot["end_time"], reason, now, now))
        notify(db, get_user(db, slot["instructor_id"]), "request_new", "New Appointment Request",
               [f"{u['name']} requested an appointment on {when(slot['slot_date'], slot['start_time'])}.", f"Student ID: {u['university_id']}",
                f"Student email: {u['email']}", f"Reason: {reason}"], cur.lastrowid)
    return ok(appt_out(fetch(db, cur.lastrowid, u)), 201)


# ---------- Read ----------
@bp.get("/appointments")
@login_required
def my_appointments():
    u, db = current_user(), get_db()
    flt = request.args.get("filter", "all")
    if flt not in ("all", "pending", "upcoming", "completed", "cancelled"):
        raise ApiError(422, "Unknown filter.")
    q = (request.args.get("q") or "").strip().lower()
    mine, hidden = ("student_id", "student_hidden") if u["role"] == "student" else ("instructor_id", "instructor_hidden")
    rows = db.execute(f"{BASE} WHERE a.{mine}=? AND a.{hidden}=0 ORDER BY a.appt_date DESC, a.start_time DESC", (u["id"],)).fetchall()
    if flt == "pending":
        rows = [a for a in rows if a["status"] in ("pending", "proposed")]
    elif flt == "upcoming":
        rows = sorted([a for a in rows if is_upcoming(a)], key=lambda a: (a["appt_date"], a["start_time"]))
    elif flt == "completed":
        rows = [a for a in rows if a["status"] == "completed"]
    elif flt == "cancelled":
        rows = [a for a in rows if a["status"] in ("cancelled", "rejected")]
    if q:
        rows = [a for a in rows if q in " ".join([a["reason"], a["student_name"], a["instructor_name"], a["student_uid"] or "", a["instructor_department"] or ""]).lower()]
    return ok([appt_out(a) for a in rows])


@bp.get("/appointments/<int:appt_id>")
@login_required
def appointment_detail(appt_id):
    return done(get_db(), appt_id, current_user())


# ---------- Update ----------
@bp.put("/appointments/<int:appt_id>")
@student_only
def edit_reason(appt_id):
    """A student can reword the reason while the request is still waiting for an answer."""
    u, d, db = current_user(), json_body(), get_db()
    reason = text(d, "reason", "Reason", 5, 1000)
    with tx(db):
        a = fetch(db, appt_id, u)
        if a["student_id"] != u["id"] or a["status"] != "pending":
            raise ApiError(409, "You can only edit a request that is still waiting for an answer.")
        db.execute("UPDATE appointments SET reason=?, updated_at=? WHERE id=?", (reason, stamp(), appt_id))
        notify(db, get_user(db, a["instructor_id"]), "request_edited", "Request Updated",
               [f"{u['name']} changed the reason for the appointment on {when(a['appt_date'], a['start_time'])}.", f"New reason: {reason}"], appt_id, email=False)
    return done(db, appt_id, u)


@bp.patch("/appointments/<int:appt_id>/confirm")
@instructor_only
def confirm(appt_id):
    u, db = current_user(), get_db()
    with tx(db):
        a = fetch(db, appt_id, u)
        settle(db, a, ("pending",), "confirmed", instructor_message=None)
        notify(db, get_user(db, a["student_id"]), "confirmed", "Appointment Confirmed",
               [f"{u['name']} confirmed your appointment on {when(a['appt_date'], a['start_time'])}.", f"Reason: {a['reason']}"], appt_id)
    return done(db, appt_id, u)


@bp.patch("/appointments/<int:appt_id>/propose")
@instructor_only
def propose(appt_id):
    u, d, db = current_user(), json_body(), get_db()
    msg = text(d, "message", "Message", 1, 500, required=False)
    try:
        new_id = int(d.get("slot_id"))
    except (TypeError, ValueError):
        raise ApiError(422, "Choose one of your open slots.", "slot_id")
    with tx(db):
        a = fetch(db, appt_id, u)
        new = db.execute("SELECT * FROM time_slots WHERE id=? AND instructor_id=?", (new_id, u["id"])).fetchone()
        if not new:
            raise ApiError(404, "Slot not found.")
        if new["id"] == a["slot_id"]:
            raise ApiError(422, "Pick a different time from the one the student asked for.", "slot_id")
        if start_in_past(new["slot_date"], new["start_time"]):
            raise ApiError(409, "That time has already passed.")
        if a["status"] != "pending":
            raise ApiError(409, f"This appointment is already {a['status']} and can't be changed that way.")
        held = db.execute("UPDATE time_slots SET status='booked', updated_at=? WHERE id=? AND status='available'", (stamp(), new_id))
        if held.rowcount != 1:
            raise ApiError(409, "That slot is no longer open.")
        settle(db, a, ("pending",), "proposed", proposed_slot_id=new_id, instructor_message=msg)
        lines = [f"{u['name']} can't meet on {when(a['appt_date'], a['start_time'])} and suggested {when(new['slot_date'], new['start_time'])} instead.", "Nothing changes unless you accept."]
        if msg:
            lines.append(f"Message: {msg}")
        notify(db, get_user(db, a["student_id"]), "proposed", "Alternative Time Proposed", lines, appt_id)
    return done(db, appt_id, u)


@bp.patch("/appointments/<int:appt_id>/reject")
@instructor_only
def reject(appt_id):
    u, db = current_user(), get_db()
    d = request.get_json(silent=True) or {}
    msg = text(d, "message", "Message", 1, 500, required=False) if isinstance(d, dict) else None
    with tx(db):
        a = fetch(db, appt_id, u)
        settle(db, a, ("pending",), "rejected", instructor_message=msg)
        release(db, a["slot_id"])
        lines = [f"{u['name']} couldn't accept your request for {when(a['appt_date'], a['start_time'])}."]
        if msg:
            lines.append(f"Message: {msg}")
        lines.append("You can choose another time from their open slots.")
        notify(db, get_user(db, a["student_id"]), "rejected", "Appointment Request Rejected", lines, appt_id)
    return done(db, appt_id, u)


@bp.patch("/appointments/<int:appt_id>/accept")
@student_only
def accept(appt_id):
    u, db = current_user(), get_db()
    with tx(db):
        a = fetch(db, appt_id, u)
        if a["student_id"] != u["id"]:
            raise ApiError(404, "Appointment not found.")
        if a["status"] == "proposed" and (not a["p_date"] or start_in_past(a["p_date"], a["p_start"])):
            raise ApiError(409, "That proposed time has passed. Decline it and ask for another time.")
        old = a["slot_id"]
        settle(db, a, ("proposed",), "confirmed", slot_id=a["proposed_slot_id"], proposed_slot_id=None,
               appt_date=a["p_date"], start_time=a["p_start"], end_time=a["p_end"])
        release(db, old)
        when_new = when(a["p_date"], a["p_start"])
        notify(db, get_user(db, a["instructor_id"]), "alt_accepted", "Alternative Time Accepted",
               [f"{u['name']} accepted your proposed time: {when_new}.", f"Student ID: {u['university_id']}", f"Reason: {a['reason']}"], appt_id)
        notify(db, u, "confirmed", "Appointment Confirmed", [f"Your appointment with {a['instructor_name']} is confirmed for {when_new}."], appt_id, inapp=False)
    return done(db, appt_id, u)


@bp.patch("/appointments/<int:appt_id>/decline")
@student_only
def decline(appt_id):
    u, db = current_user(), get_db()
    with tx(db):
        a = fetch(db, appt_id, u)
        if a["student_id"] != u["id"]:
            raise ApiError(404, "Appointment not found.")
        shown = when(a["p_date"], a["p_start"]) if a["p_date"] else "the proposed time"
        settle(db, a, ("proposed",), "rejected", proposed_slot_id=None)
        release(db, a["slot_id"], a["proposed_slot_id"])
        notify(db, get_user(db, a["instructor_id"]), "alt_declined", "Alternative Time Declined",
               [f"{u['name']} declined your proposed time ({shown}).", "Both slots are open again."], appt_id)
    return done(db, appt_id, u)


@bp.patch("/appointments/<int:appt_id>/cancel")
@login_required
def cancel(appt_id):
    u, db = current_user(), get_db()
    with tx(db):
        a = fetch(db, appt_id, u)
        by_student = u["id"] == a["student_id"]
        if not by_student and a["status"] == "pending":
            raise ApiError(409, "Reject a new request instead of cancelling it.")
        settle(db, a, ("pending", "proposed", "confirmed") if by_student else ("proposed", "confirmed"), "cancelled", proposed_slot_id=None)
        release(db, a["slot_id"], a["proposed_slot_id"])
        shown = when(a["appt_date"], a["start_time"])
        if by_student:
            notify(db, get_user(db, a["instructor_id"]), "cancelled", "Appointment Cancelled", [f"{u['name']} cancelled the appointment on {shown}.", f"Student ID: {u['university_id']}"], appt_id)
        else:
            notify(db, get_user(db, a["student_id"]), "cancelled", "Appointment Cancelled", [f"{u['name']} cancelled your appointment on {shown}.", "You can request another time from their open slots."], appt_id)
    return done(db, appt_id, u)


@bp.patch("/appointments/<int:appt_id>/complete")
@instructor_only
def complete(appt_id):
    u, db = current_user(), get_db()
    with tx(db):
        a = fetch(db, appt_id, u)
        settle(db, a, ("confirmed",), "completed")
        db.execute("UPDATE time_slots SET status='completed', updated_at=? WHERE id=? AND status='booked'", (stamp(), a["slot_id"]))
        notify(db, get_user(db, a["student_id"]), "completed", "Appointment Completed", [f"{u['name']} marked your appointment on {when(a['appt_date'], a['start_time'])} as completed."], appt_id, email=False)
    return done(db, appt_id, u)


# ---------- Delete ----------
@bp.delete("/appointments/<int:appt_id>")
@login_required
def remove_from_history(appt_id):
    """Finished appointments (completed, cancelled, rejected) can be removed from your own list. Gone for good once both sides removed it."""
    u, db = current_user(), get_db()
    with tx(db):
        a = fetch(db, appt_id, u)
        if a["status"] not in FINAL:
            raise ApiError(409, "Only finished appointments can be deleted. Cancel it first.")
        col = "student_hidden" if u["id"] == a["student_id"] else "instructor_hidden"
        db.execute(f"UPDATE appointments SET {col}=1, updated_at=? WHERE id=?", (stamp(), appt_id))
        row = db.execute("SELECT student_hidden, instructor_hidden FROM appointments WHERE id=?", (appt_id,)).fetchone()
        if row["student_hidden"] and row["instructor_hidden"]:
            db.execute("DELETE FROM appointments WHERE id=?", (appt_id,))
    return ok()
