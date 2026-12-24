"""Searching instructors (students), notifications, dashboard numbers."""
from flask import Blueprint, request

from .appointments import BASE, appt_out, is_upcoming
from .common import ApiError, current_user, login_required, now_minute, ok, stamp, today
from .db import get_db, tx

bp = Blueprint("browse", __name__, url_prefix="/api")
OPEN_SLOTS = "(SELECT COUNT(*) FROM time_slots t WHERE t.instructor_id = u.id AND t.status = 'available' AND (t.slot_date || ' ' || t.start_time) >= ?)"


# ---------- Search / read instructors ----------
@bp.get("/instructors")
@login_required
def list_instructors():
    db = get_db()
    q = (request.args.get("q") or "").strip()
    dept = request.args.get("department_id", type=int)
    sort = request.args.get("sort", "name")
    if sort not in ("name", "slots"):
        raise ApiError(422, "Unknown sort.")
    page = max(1, request.args.get("page", 1, type=int))
    size = min(50, max(1, request.args.get("page_size", 12, type=int)))
    where, args = ["u.role = 'instructor'"], []
    if q:
        esc = q.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        where.append("(u.name LIKE ? ESCAPE '\\' OR d.name LIKE ? ESCAPE '\\')")
        args += [f"%{esc}%", f"%{esc}%"]
    if dept:
        where.append("u.department_id = ?")
        args.append(dept)
    w = " AND ".join(where)
    total = db.execute(f"SELECT COUNT(*) FROM users u LEFT JOIN departments d ON d.id = u.department_id WHERE {w}", args).fetchone()[0]
    order = "n DESC, u.name" if sort == "slots" else "u.name"
    rows = db.execute(f"SELECT u.id, u.name, d.name AS department, {OPEN_SLOTS} AS n FROM users u LEFT JOIN departments d ON d.id = u.department_id "
                      f"WHERE {w} ORDER BY {order} LIMIT ? OFFSET ?", [now_minute(), *args, size, (page - 1) * size]).fetchall()
    return ok({"items": [{"id": r["id"], "name": r["name"], "department": r["department"], "available_slots": r["n"]} for r in rows],
               "total": total, "page": page, "page_size": size})


def _instructor(db, iid: int):
    r = db.execute(f"SELECT u.id, u.name, d.name AS department, {OPEN_SLOTS} AS n FROM users u LEFT JOIN departments d ON d.id = u.department_id "
                   "WHERE u.id = ? AND u.role = 'instructor'", (now_minute(), iid)).fetchone()
    if not r:
        raise ApiError(404, "Instructor not found.")
    return r


@bp.get("/instructors/<int:iid>")
@login_required
def instructor_detail(iid):
    r = _instructor(get_db(), iid)
    return ok({"id": r["id"], "name": r["name"], "department": r["department"], "available_slots": r["n"]})


@bp.get("/instructors/<int:iid>/slots")
@login_required
def instructor_slots(iid):
    db = get_db()
    _instructor(db, iid)
    sql = "SELECT * FROM time_slots WHERE instructor_id = ? AND status = 'available' AND (slot_date || ' ' || start_time) >= ?"
    args = [iid, now_minute()]
    if request.args.get("date"):
        sql += " AND slot_date = ?"
        args.append(request.args["date"])
    rows = db.execute(sql + " ORDER BY slot_date, start_time", args).fetchall()
    return ok([{"id": s["id"], "instructor_id": iid, "slot_date": s["slot_date"], "start_time": s["start_time"], "end_time": s["end_time"], "status": s["status"]} for s in rows])


# ---------- Notifications ----------
def _note(n, appt):
    return {"id": n["id"], "kind": n["kind"], "title": n["title"], "body": n["body"], "read": n["read_at"] is not None,
            "created_at": n["created_at"], "appointment": appt}


@bp.get("/notifications")
@login_required
def list_notifications():
    u, db = current_user(), get_db()
    rows = db.execute("SELECT * FROM notifications WHERE user_id=? ORDER BY created_at DESC, id DESC LIMIT 100", (u["id"],)).fetchall()
    out = []
    for n in rows:
        appt = None
        if n["appointment_id"]:
            a = db.execute(BASE + " WHERE a.id=?", (n["appointment_id"],)).fetchone()
            appt = appt_out(a) if a else None
        out.append(_note(n, appt))
    return ok(out)


@bp.get("/notifications/unread-count")
@login_required
def unread_count():
    n = get_db().execute("SELECT COUNT(*) FROM notifications WHERE user_id=? AND read_at IS NULL", (current_user()["id"],)).fetchone()[0]
    return ok({"count": n})


@bp.post("/notifications/read-all")
@login_required
def read_all():
    db = get_db()
    with tx(db):
        db.execute("UPDATE notifications SET read_at=? WHERE user_id=? AND read_at IS NULL", (stamp(), current_user()["id"]))
    return ok({"count": 0})


@bp.patch("/notifications/<int:nid>/read")
@login_required
def mark_read(nid):
    db = get_db()
    with tx(db):
        r = db.execute("UPDATE notifications SET read_at=COALESCE(read_at, ?) WHERE id=? AND user_id=?", (stamp(), nid, current_user()["id"]))
    if r.rowcount != 1:
        raise ApiError(404, "Notification not found.")
    return ok()


@bp.delete("/notifications/<int:nid>")
@login_required
def delete_notification(nid):
    db = get_db()
    with tx(db):
        r = db.execute("DELETE FROM notifications WHERE id=? AND user_id=?", (nid, current_user()["id"]))
    if r.rowcount != 1:
        raise ApiError(404, "Notification not found.")
    return ok()


@bp.delete("/notifications")
@login_required
def clear_read_notifications():
    """Delete every notification you have already read."""
    db = get_db()
    with tx(db):
        r = db.execute("DELETE FROM notifications WHERE user_id=? AND read_at IS NOT NULL", (current_user()["id"],))
    return ok({"deleted": r.rowcount})


# ---------- Dashboard ----------
@bp.get("/stats")
@login_required
def stats():
    u, db = current_user(), get_db()
    mine, hidden = ("student_id", "student_hidden") if u["role"] == "student" else ("instructor_id", "instructor_hidden")
    appts = db.execute(f"{BASE} WHERE a.{mine}=? AND a.{hidden}=0 ORDER BY a.appt_date, a.start_time", (u["id"],)).fetchall()
    upcoming = [a for a in appts if is_upcoming(a)]
    count = lambda *s: sum(1 for a in appts if a["status"] in s)  # noqa: E731
    recent = [appt_out(a) for a in sorted(appts, key=lambda a: (a["created_at"], a["id"]), reverse=True)[:5]]
    if u["role"] == "student":
        return ok({"counts": {"total": len(appts), "pending": count("pending", "proposed"), "upcoming": len(upcoming), "completed": count("completed"), "cancelled": count("cancelled", "rejected")},
                   "next": appt_out(upcoming[0]) if upcoming else None, "action_items": [appt_out(a) for a in appts if a["status"] == "proposed"], "recent": recent})
    available = db.execute("SELECT COUNT(*) FROM time_slots WHERE instructor_id=? AND status='available' AND (slot_date || ' ' || start_time) >= ?", (u["id"], now_minute())).fetchone()[0]
    return ok({"counts": {"available": available, "pending": count("pending"), "upcoming": len(upcoming), "completed": count("completed"), "cancelled": count("cancelled", "rejected"), "total": len(appts)},
               "today": [appt_out(a) for a in upcoming if a["appt_date"] == today()],
               "action_items": [appt_out(a) for a in appts if a["status"] == "pending"][:10], "recent": recent})
