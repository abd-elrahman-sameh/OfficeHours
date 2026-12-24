"""Instructor time slots: create, read, update, delete."""
import sqlite3

from flask import Blueprint, request

from .common import ApiError, clean_slot_times, current_user, instructor_only, json_body, ok, overlap_free, stamp
from .db import get_db, tx

bp = Blueprint("slots", __name__, url_prefix="/api")
STATUSES = ("available", "booked", "completed")


def slot_out(s, appt=None) -> dict:
    d = {"id": s["id"], "instructor_id": s["instructor_id"], "slot_date": s["slot_date"], "start_time": s["start_time"],
         "end_time": s["end_time"], "status": s["status"]}
    if appt is not None or "appt_id" in s.keys():
        d["appointment"] = ({"id": s["appt_id"], "status": s["appt_status"], "student_name": s["student_name"],
                             "student_university_id": s["student_uid"], "reason": s["appt_reason"]} if s["appt_id"] else None)
    return d


def own_slot(db, slot_id: int, user):
    s = db.execute("SELECT * FROM time_slots WHERE id=? AND instructor_id=?", (slot_id, user["id"])).fetchone()
    if not s:
        raise ApiError(404, "Slot not found.")  # 404, not 403: never reveal other people's data
    return s


@bp.post("/slots")
@instructor_only
def create_slot():
    u, d, db = current_user(), json_body(), get_db()
    day, start, end = clean_slot_times(d)
    with tx(db):
        if not overlap_free(db, u["id"], day, start, end):
            raise ApiError(409, "This overlaps another slot on your schedule.")
        now = stamp()
        cur = db.execute("INSERT INTO time_slots(instructor_id,slot_date,start_time,end_time,status,created_at,updated_at) VALUES (?,?,?,?,'available',?,?)",
                         (u["id"], day, start, end, now, now))
    return ok(slot_out(db.execute("SELECT * FROM time_slots WHERE id=?", (cur.lastrowid,)).fetchone()), 201)


@bp.get("/slots/mine")
@instructor_only
def my_slots():
    u, db = current_user(), get_db()
    status = request.args.get("status")
    if status and status not in STATUSES:
        raise ApiError(422, "Unknown status.")
    sql = """SELECT t.*, a.id AS appt_id, a.status AS appt_status, a.reason AS appt_reason,
                    s.name AS student_name, s.university_id AS student_uid
             FROM time_slots t
             LEFT JOIN appointments a ON a.slot_id = t.id AND a.status IN ('pending','proposed','confirmed','completed')
             LEFT JOIN users s ON s.id = a.student_id
             WHERE t.instructor_id = ?"""
    args = [u["id"]]
    if status:
        sql += " AND t.status = ?"
        args.append(status)
    rows = db.execute(sql + " ORDER BY t.slot_date, t.start_time", args).fetchall()
    return ok([slot_out(r) for r in rows])


@bp.put("/slots/<int:slot_id>")
@instructor_only
def edit_slot(slot_id):
    u, d, db = current_user(), json_body(), get_db()
    day, start, end = clean_slot_times(d)
    with tx(db):
        s = own_slot(db, slot_id, u)
        if s["status"] != "available":
            raise ApiError(409, "Only open slots can be edited. Someone has already asked for this one.")
        if not overlap_free(db, u["id"], day, start, end, exclude=slot_id):
            raise ApiError(409, "This overlaps another slot on your schedule.")
        db.execute("UPDATE time_slots SET slot_date=?, start_time=?, end_time=?, updated_at=? WHERE id=?", (day, start, end, stamp(), slot_id))
    return ok(slot_out(db.execute("SELECT * FROM time_slots WHERE id=?", (slot_id,)).fetchone()))


@bp.delete("/slots/<int:slot_id>")
@instructor_only
def delete_slot(slot_id):
    u, db = current_user(), get_db()
    with tx(db):
        s = own_slot(db, slot_id, u)
        if s["status"] == "booked":
            raise ApiError(409, "This slot is held by a student. Cancel or reject the appointment first.")
        db.execute("DELETE FROM time_slots WHERE id=?", (slot_id,))  # appointment history keeps its own date and time
    return ok()
