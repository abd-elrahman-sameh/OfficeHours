"""In-app notifications + email. Emails go out only after the request succeeded."""
from datetime import datetime

from flask import g

from . import config, mailer
from .common import stamp


def when(date_s: str, start: str) -> str:
    d = datetime.strptime(f"{date_s} {start}", "%Y-%m-%d %H:%M")
    return f"{d.strftime('%a')} {d.day} {d.strftime('%b')} at {d.strftime('%H:%M')}"


def notify(db, to_user, kind: str, title: str, lines: list[str], appt_id: int | None, *, inapp=True, email=True) -> None:
    if inapp:
        db.execute("INSERT INTO notifications(user_id,kind,title,body,appointment_id,created_at) VALUES (?,?,?,?,?,?)",
                   (to_user["id"], kind, title, "\n".join(lines), appt_id, stamp()))
    if email:
        g.setdefault("outbox", []).append((to_user["email"], title, lines))


def flush_outbox() -> None:
    for to, title, lines in g.pop("outbox", []):
        page = mailer.layout(title, lines)
        mailer.send_later(to, title, page, "\n".join([title, "", *lines]))
