"""Run with:  python -m unittest -v     (from the project folder)"""
import os
import re
import tempfile
import threading
import unittest
from datetime import date, datetime, timedelta
from unittest import mock

from officehours import config, create_app, mailer, security

H = {"X-Requested-With": "officehours"}
PW = "Blue!Horizon7xQ"
SENT: list[tuple[str, str, str]] = []


def fake_send(to, subject, html, plain):
    SENT.append((to, subject, plain))
    return "console"


class Base(unittest.TestCase):
    def setUp(self):
        fd, self.path = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        os.unlink(self.path)
        self.app = create_app(self.path)
        SENT.clear()
        self.patches = [mock.patch.object(mailer, "send", fake_send), mock.patch.object(mailer, "send_later", lambda *a: SENT.append((a[0], a[1], a[3])))]
        for p in self.patches:
            p.start()
        security._hits.clear()
        self.D = config.UNIVERSITY_DOMAINS[0]

    def tearDown(self):
        for p in self.patches:
            p.stop()
        for ext in ("", "-wal", "-shm"):
            try:
                os.unlink(self.path + ext)
            except OSError:
                pass

    # --- helpers
    def se(self, local, uid="20250001"):
        """A student email: names, then the student ID."""
        return f"{local}.{uid}@{self.D}"

    def ie(self, local):
        """An instructor email: names only."""
        return f"{local}@{self.D}"

    def req(self, c, method, url, body=None, **kw):
        return getattr(c, method)(url, json=body, headers=H, **kw)

    def pin_for(self, email):
        for to, _s, plain in reversed(SENT):
            if to == email:
                return re.search(r"\b(\d{6})\b", plain).group(1)

    def dept(self, name="Computer Science"):
        c = self.app.test_client()
        return next(d["id"] for d in c.get("/api/departments").json if d["name"] == name)

    def signup(self, local, name, kind, pw=PW, uid="20250001"):
        c = self.app.test_client()
        email = self.se(local, uid) if kind == "student" else self.ie(local)
        body = {"name": name, "email": email, "password": pw}
        if kind == "instructor":
            body["department_id"] = self.dept()
        r = self.req(c, "post", "/api/auth/register/start", body)
        self.assertEqual(r.status_code, 201, r.json)
        r = self.req(c, "post", "/api/auth/register/verify", {"email": email, "pin": self.pin_for(email)})
        self.assertEqual(r.status_code, 201, r.json)
        return c, r.json

    def slot_body(self, days=1, start="10:00", end="10:45"):
        return {"slot_date": (date.today() + timedelta(days=days)).isoformat(), "start_time": start, "end_time": end}

    def add_slot(self, inst, **kw):
        r = self.req(inst, "post", "/api/slots", self.slot_body(**kw))
        self.assertEqual(r.status_code, 201, r.json)
        return r.json["id"]


class SignUp(Base):
    def test_role_comes_from_email(self):
        _, s = self.signup("sara", "Sara Ali", "student")
        _, i = self.signup("dr.omar", "Dr Omar Farouk", "instructor")
        self.assertEqual((s["role"], i["role"]), ("student", "instructor"))
        self.assertEqual(i["department"], "Computer Science")
        self.assertEqual(s["university_id"], "20250001")  # taken from the email
        c = self.app.test_client()
        chk = lambda e: c.get("/api/auth/email-check?email=" + e).json
        self.assertEqual(chk(f"ahmed.mohamed.20251234@{self.D}"), {"role": "student", "university_id": "20251234"})
        self.assertEqual(chk(f"ahmed.20251234@{self.D}")["role"], "student")
        self.assertEqual(chk(f"ahmed.mohamed@{self.D}"), {"role": "instructor", "university_id": None})
        self.assertEqual(chk(f"AHMED.Mohamed@{self.D.upper()}")["role"], "instructor")
        for bad in (f"ahmed1@{self.D}", f"ahmed.mohamed.12@{self.D}", f"ahmed.mohamed.2025123@{self.D}", f"ahmed.mohamed.202512345@{self.D}", f"20251234@{self.D}", f".ahmed@{self.D}", f"ahmed..ali@{self.D}",
                    "ahmed.mohamed.20251234@gmail.com", "ahmed.mohamed@gmail.com", f"ahmed.mohamed.2025x@{self.D}", f"ahmed@sub.{self.D}"):
            self.assertEqual(chk(bad)["role"], None, bad)

    def test_unknown_domain_rejected(self):
        r = self.req(self.app.test_client(), "post", "/api/auth/register/start", {"name": "Bad Mail", "email": "a.b.20250009@gmail.com", "password": PW})
        self.assertEqual(r.status_code, 422)
        self.assertEqual(r.json["field"], "email")
        self.assertEqual(SENT, [])

    def test_role_field_is_ignored(self):
        # Someone with a student email cannot claim to be an instructor.
        c = self.app.test_client()
        email = self.se("mallory")
        self.req(c, "post", "/api/auth/register/start", {"name": "Mallory X", "email": email, "password": PW, "university_id": "11111111", "role": "instructor", "department_id": self.dept()})
        r = self.req(c, "post", "/api/auth/register/verify", {"email": email, "pin": self.pin_for(email)})
        self.assertEqual((r.json["role"], r.json["university_id"]), ("student", "20250001"))  # role and ID come from the email, not the form

    def test_weak_passwords_rejected(self):
        for pw in ["short1!A", "alllowercase1!", "ALLUPPERCASE1!", "NoDigitsHere!!", "NoSymbolsHere12", "Has Space1!aaa", "Passw0rd!!!!x", "Aaaa1111!bcdE"]:
            r = self.req(self.app.test_client(), "post", "/api/auth/register/start", {"name": "Sara Ali", "email": self.se("sara"), "password": pw })
            self.assertEqual((r.status_code, r.json.get("field")), (422, "password"), pw)
        r = self.req(self.app.test_client(), "post", "/api/auth/register/start", {"name": "Sara Ali", "email": self.se("sara"), "password": "Sara!Ali#2026x" })
        self.assertEqual(r.status_code, 422)  # contains her name
        self.assertEqual(SENT, [])

    def test_role_specific_fields(self):
        c = self.app.test_client()
        r = self.req(c, "post", "/api/auth/register/start", {"name": "No Dept", "email": self.ie("x"), "password": PW})
        self.assertEqual(r.json["field"], "department_id")
        r = self.req(c, "post", "/api/auth/register/start", {"name": "No Dept", "email": self.ie("x"), "password": PW, "department_id": 9999})
        self.assertEqual(r.json["field"], "department_id")
        # a student needs no extra fields: the ID comes from the email
        r = self.req(c, "post", "/api/auth/register/start", {"name": "No Id", "email": self.se("x"), "password": PW})
        self.assertEqual(r.status_code, 201)
        # a wrong-looking email is explained
        r = self.req(c, "post", "/api/auth/register/start", {"name": "Bad Mail", "email": f"x1@{self.D}", "password": PW})
        self.assertEqual((r.status_code, r.json["field"]), (422, "email"))
        self.assertIn("firstname.middlename.studentid", r.json["error"])

    def test_exactly_one_email_and_pin_never_changes(self):
        c = self.app.test_client()
        email = self.se("kim")
        body = {"name": "Kim Lee", "email": email, "password": PW}
        self.assertEqual(self.req(c, "post", "/api/auth/register/start", body).status_code, 201)
        pin = self.pin_for(email)
        r = self.req(c, "post", "/api/auth/register/start", {**body, "name": "Kim Leeds"})  # same browser fixes a typo
        self.assertEqual((r.status_code, r.json["already_sent"]), (200, True))
        self.assertEqual(len([s for s in SENT if s[0] == email]), 1)
        # another browser cannot overwrite the pending sign-up
        r = self.req(self.app.test_client(), "post", "/api/auth/register/start", {**body, "password": "Evil!Pass9876z"})
        self.assertEqual(r.status_code, 409)
        # nor use the PIN
        r = self.req(self.app.test_client(), "post", "/api/auth/register/verify", {"email": email, "pin": pin})
        self.assertEqual(r.status_code, 404)
        r = self.req(c, "post", "/api/auth/register/verify", {"email": email, "pin": pin})
        self.assertEqual(r.status_code, 201)
        self.assertEqual(r.json["name"], "Kim Leeds")
        self.assertEqual(len([s for s in SENT if s[0] == email]), 1)

    def test_wrong_pin_attempts_then_locked(self):
        c = self.app.test_client()
        email = self.se("lee")
        self.req(c, "post", "/api/auth/register/start", {"name": "Lee Min", "email": email, "password": PW})
        pin = self.pin_for(email)
        wrong = "000000" if pin != "000000" else "111111"
        for left in (4, 3, 2, 1):
            r = self.req(c, "post", "/api/auth/register/verify", {"email": email, "pin": wrong})
            self.assertEqual(r.status_code, 422)
            self.assertIn(f"{left} ", r.json["error"])
        r = self.req(c, "post", "/api/auth/register/verify", {"email": email, "pin": wrong})
        self.assertEqual(r.status_code, 429)
        r = self.req(c, "post", "/api/auth/register/verify", {"email": email, "pin": pin})  # even the right PIN is dead now
        self.assertEqual(r.status_code, 404)

    def test_expired_pin(self):
        c = self.app.test_client()
        email = self.se("old")
        self.req(c, "post", "/api/auth/register/start", {"name": "Old Timer", "email": email, "password": PW})
        import sqlite3
        db = sqlite3.connect(self.path)
        db.execute("UPDATE pending_signups SET expires_at='2000-01-01 00:00:00'")
        db.commit()
        r = self.req(c, "post", "/api/auth/register/verify", {"email": email, "pin": self.pin_for(email)})
        self.assertEqual(r.status_code, 410)

    def test_email_that_cannot_receive_mail(self):
        def boom(*a):
            raise mailer.MailError("550 no such user")
        with mock.patch.object(mailer, "send", boom):
            c = self.app.test_client()
            r = self.req(c, "post", "/api/auth/register/start", {"name": "Ghost One", "email": self.se("ghost"), "password": PW})
        self.assertEqual((r.status_code, r.json["field"]), (502, "email"))
        # nothing left behind, so a retry works
        r = self.req(c, "post", "/api/auth/register/start", {"name": "Ghost One", "email": self.se("ghost"), "password": PW})
        self.assertEqual(r.status_code, 201)

    def test_duplicates(self):
        self.signup("dup", "Dup Licate", "student", uid="20250006")
        c = self.app.test_client()
        r = self.req(c, "post", "/api/auth/register/start", {"name": "Dup Two", "email": self.se("dup", "20250006"), "password": PW})
        self.assertEqual(r.status_code, 409)
        r = self.req(c, "post", "/api/auth/register/start", {"name": "Dup Two", "email": self.se("dup.two", "20250006"), "password": PW})
        self.assertEqual((r.status_code, r.json["field"]), (409, "email"))  # same student ID, different name

    def test_login_logout_and_rate_limit(self):
        self.signup("lg", "Lo Gin", "student")
        c = self.app.test_client()
        r = self.req(c, "post", "/api/auth/login", {"email": self.se("lg"), "password": "wrong"})
        self.assertEqual(r.status_code, 401)
        r = self.req(c, "post", "/api/auth/login", {"email": self.se("LG").upper(), "password": PW})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(c.get("/api/auth/me").json["email"], self.se("lg"))
        self.req(c, "post", "/api/auth/logout")
        self.assertEqual(c.get("/api/auth/me").status_code, 401)
        for _ in range(8):
            self.req(c, "post", "/api/auth/login", {"email": self.se("lg"), "password": "nope"})
        self.assertEqual(self.req(c, "post", "/api/auth/login", {"email": self.se("lg"), "password": PW}).status_code, 429)

    def test_csrf_header_required(self):
        r = self.app.test_client().post("/api/auth/login", json={"email": "a@b.co", "password": "x"})
        self.assertEqual(r.status_code, 403)


class Profile(Base):
    def test_update_password_delete(self):
        c, _ = self.signup("pro", "Pro File", "instructor")
        other = self.dept("Mathematics")
        r = self.req(c, "put", "/api/auth/me", {"name": "Pro Fessor", "department_id": other})
        self.assertEqual((r.json["name"], r.json["department"]), ("Pro Fessor", "Mathematics"))
        self.assertEqual(self.req(c, "put", "/api/auth/me", {"name": "Pro Fessor", "department_id": 9999}).status_code, 422)
        r = self.req(c, "post", "/api/auth/password", {"current": "bad", "new": "Another!Pass42q"})
        self.assertEqual(r.status_code, 403)
        r = self.req(c, "post", "/api/auth/password", {"current": PW, "new": "weak"})
        self.assertEqual(r.status_code, 422)
        self.assertEqual(self.req(c, "post", "/api/auth/password", {"current": PW, "new": "Another!Pass42q"}).status_code, 200)
        c2 = self.app.test_client()
        self.assertEqual(self.req(c2, "post", "/api/auth/login", {"email": self.ie("pro"), "password": "Another!Pass42q"}).status_code, 200)
        self.assertEqual(self.req(c, "delete", "/api/auth/me", {"password": "wrong"}).status_code, 403)
        self.assertEqual(self.req(c, "delete", "/api/auth/me", {"password": "Another!Pass42q"}).status_code, 200)
        self.assertEqual(self.req(c2, "post", "/api/auth/login", {"email": self.ie("pro"), "password": "Another!Pass42q"}).status_code, 401)


class Slots(Base):
    def test_crud(self):
        inst, _ = self.signup("dr.a", "Dr Alpha", "instructor")
        sid = self.add_slot(inst)
        self.assertEqual(self.req(inst, "post", "/api/slots", self.slot_body(start="10:30", end="11:00")).status_code, 409)  # overlap
        self.assertEqual(self.req(inst, "post", "/api/slots", self.slot_body(start="10:45", end="11:30")).status_code, 201)    # touching is fine
        self.assertEqual(self.req(inst, "post", "/api/slots", {**self.slot_body(), "slot_date": "2000-01-01"}).status_code, 422)
        self.assertEqual(self.req(inst, "post", "/api/slots", self.slot_body(start="12:00", end="12:05")).status_code, 422)  # too short
        self.assertEqual(self.req(inst, "post", "/api/slots", self.slot_body(start="13:00", end="12:00")).status_code, 422)
        self.assertEqual(len(inst.get("/api/slots/mine").json), 2)
        r = self.req(inst, "put", f"/api/slots/{sid}", self.slot_body(start="09:00", end="09:30"))
        self.assertEqual((r.status_code, r.json["start_time"]), (200, "09:00"))
        self.assertEqual(self.req(inst, "delete", f"/api/slots/{sid}").status_code, 200)
        self.assertEqual(len(inst.get("/api/slots/mine").json), 1)

    def test_students_and_strangers_are_blocked(self):
        inst, _ = self.signup("dr.b", "Dr Bravo", "instructor")
        stu, _ = self.signup("stu", "Stu Dent", "student")
        other, _ = self.signup("dr.c", "Dr Charlie", "instructor")
        sid = self.add_slot(inst)
        self.assertEqual(self.req(stu, "post", "/api/slots", self.slot_body()).status_code, 403)
        self.assertEqual(self.req(other, "put", f"/api/slots/{sid}", self.slot_body(start="08:00", end="08:30")).status_code, 404)
        self.assertEqual(self.req(other, "delete", f"/api/slots/{sid}").status_code, 404)
        self.assertEqual(self.app.test_client().get("/api/slots/mine").status_code, 401)


class Appointments(Base):
    def setUp(self):
        super().setUp()
        self.inst, self.iu = self.signup("dr.layla", "Dr Layla Hassan", "instructor")
        self.stu, self.su = self.signup("ahmed", "Ahmed Samir", "student", uid="20251111")
        self.stu2, self.su2 = self.signup("mona", "Mona Zaki", "student", uid="20252222")

    def book(self, c, sid, reason="Need help with assignment 2"):
        return self.req(c, "post", "/api/appointments", {"slot_id": sid, "reason": reason})

    def test_full_happy_path(self):
        sid = self.add_slot(self.inst)
        r = self.book(self.stu, sid)
        self.assertEqual((r.status_code, r.json["status"]), (201, "pending"))
        aid = r.json["id"]
        self.assertEqual(self.inst.get("/api/notifications/unread-count").json["count"], 1)
        self.assertTrue(any(s[0] == self.ie("dr.layla") for s in SENT))
        # slot no longer offered to other students
        self.assertEqual(self.stu2.get(f"/api/instructors/{self.iu['id']}/slots").json, [])
        # student edits reason while pending
        self.assertEqual(self.req(self.stu, "put", f"/api/appointments/{aid}", {"reason": "Actually question 3 of assignment 2"}).json["reason"][:8], "Actually")
        self.assertEqual(self.req(self.stu, "put", f"/api/appointments/{aid}", {"reason": "no"}).status_code, 422)
        self.assertEqual(self.req(self.inst, "patch", f"/api/appointments/{aid}/confirm").json["status"], "confirmed")
        self.assertEqual(self.req(self.stu, "put", f"/api/appointments/{aid}", {"reason": "too late to edit this"}).status_code, 409)
        self.assertEqual(self.req(self.inst, "patch", f"/api/appointments/{aid}/confirm").status_code, 409)
        st = self.stu.get("/api/stats").json
        self.assertEqual((st["counts"]["upcoming"], st["next"]["id"]), (1, aid))
        self.assertEqual(self.req(self.inst, "patch", f"/api/appointments/{aid}/complete").json["status"], "completed")
        self.assertEqual(self.inst.get("/api/slots/mine").json[0]["status"], "completed")
        self.assertEqual(self.req(self.stu, "patch", f"/api/appointments/{aid}/cancel").status_code, 409)
        # delete (remove from history): hidden for the student first, gone once both removed it
        self.assertEqual(self.req(self.stu, "delete", f"/api/appointments/{aid}").status_code, 200)
        self.assertEqual(self.stu.get("/api/appointments").json, [])
        self.assertEqual(len(self.inst.get("/api/appointments").json), 1)
        self.assertEqual(self.req(self.inst, "delete", f"/api/appointments/{aid}").status_code, 200)
        self.assertEqual(self.inst.get("/api/appointments").json, [])
        self.assertEqual(self.req(self.inst, "get", f"/api/appointments/{aid}").status_code, 404)

    def test_cannot_delete_live_appointment(self):
        aid = self.book(self.stu, self.add_slot(self.inst)).json["id"]
        self.assertEqual(self.req(self.stu, "delete", f"/api/appointments/{aid}").status_code, 409)

    def test_double_booking_blocked(self):
        sid = self.add_slot(self.inst)
        self.assertEqual(self.book(self.stu, sid).status_code, 201)
        r = self.book(self.stu2, sid)
        self.assertEqual(r.status_code, 409)

    def test_parallel_requests_only_one_wins(self):
        sid = self.add_slot(self.inst)
        clients = [self.signup(f"par{chr(97 + i)}", f"Parallel Student{chr(65 + i)}", "student", uid=f"2026{i:04d}")[0] for i in range(6)]
        results = []
        barrier = threading.Barrier(len(clients))

        def go(c):
            barrier.wait()
            results.append(self.book(c, sid).status_code)
        ts = [threading.Thread(target=go, args=(c,)) for c in clients]
        [t.start() for t in ts]
        [t.join() for t in ts]
        self.assertEqual(sorted(results), [201] + [409] * 5)

    def test_student_cannot_hold_two_overlapping(self):
        a = self.add_slot(self.inst)
        inst2, _ = self.signup("dr.two", "Dr Two Faced", "instructor")
        b = self.add_slot(inst2, start="10:15", end="11:00")
        self.assertEqual(self.book(self.stu, a).status_code, 201)
        self.assertEqual(self.book(self.stu, b).status_code, 409)

    def test_reject_releases_slot(self):
        sid = self.add_slot(self.inst)
        aid = self.book(self.stu, sid).json["id"]
        r = self.req(self.inst, "patch", f"/api/appointments/{aid}/reject", {"message": "Sorry, I am travelling"})
        self.assertEqual((r.json["status"], r.json["message"]), ("rejected", "Sorry, I am travelling"))
        self.assertEqual(self.book(self.stu2, sid).status_code, 201)  # slot is open again
        n = self.stu.get("/api/notifications").json[0]
        self.assertEqual(n["title"], "Appointment Request Rejected")

    def test_propose_accept(self):
        s1, s2 = self.add_slot(self.inst, start="10:00", end="10:45"), self.add_slot(self.inst, start="14:00", end="14:45")
        aid = self.book(self.stu, s1).json["id"]
        self.assertEqual(self.req(self.inst, "patch", f"/api/appointments/{aid}/propose", {"slot_id": s1}).status_code, 422)
        r = self.req(self.inst, "patch", f"/api/appointments/{aid}/propose", {"slot_id": s2, "message": "Afternoon works better"})
        self.assertEqual((r.json["status"], r.json["proposed"]["start_time"]), ("proposed", "14:00"))
        self.assertEqual(self.book(self.stu2, s2).status_code, 409)  # proposed slot is held
        r = self.req(self.stu, "patch", f"/api/appointments/{aid}/accept")
        self.assertEqual((r.json["status"], r.json["start_time"]), ("confirmed", "14:00"))
        self.assertEqual(self.book(self.stu2, s1).status_code, 201)  # the old slot was released

    def test_propose_decline(self):
        s1, s2 = self.add_slot(self.inst, start="10:00", end="10:45"), self.add_slot(self.inst, start="14:00", end="14:45")
        aid = self.book(self.stu, s1).json["id"]
        self.req(self.inst, "patch", f"/api/appointments/{aid}/propose", {"slot_id": s2})
        self.assertEqual(self.req(self.stu, "patch", f"/api/appointments/{aid}/decline").json["status"], "rejected")
        self.assertEqual(self.book(self.stu2, s1).status_code, 201)
        self.assertEqual(self.book(self.stu, s2).status_code, 201)

    def test_cancel_rules(self):
        sid = self.add_slot(self.inst)
        aid = self.book(self.stu, sid).json["id"]
        self.assertEqual(self.req(self.inst, "patch", f"/api/appointments/{aid}/cancel").status_code, 409)  # must reject, not cancel
        self.assertEqual(self.req(self.stu2, "patch", f"/api/appointments/{aid}/cancel").status_code, 404)  # not theirs
        self.req(self.inst, "patch", f"/api/appointments/{aid}/confirm")
        self.assertEqual(self.req(self.inst, "patch", f"/api/appointments/{aid}/cancel").json["status"], "cancelled")
        self.assertEqual(self.book(self.stu2, sid).status_code, 201)

    def test_role_and_ownership(self):
        aid = self.book(self.stu, self.add_slot(self.inst)).json["id"]
        other, _ = self.signup("dr.x", "Dr Xavier", "instructor")
        self.assertEqual(self.req(self.stu, "patch", f"/api/appointments/{aid}/confirm").status_code, 403)
        self.assertEqual(self.req(other, "patch", f"/api/appointments/{aid}/confirm").status_code, 404)
        self.assertEqual(self.req(self.stu2, "get", f"/api/appointments/{aid}").status_code, 404)
        self.assertEqual(self.req(self.inst, "post", "/api/appointments", {"slot_id": 1, "reason": "hello there"}).status_code, 403)

    def test_deleting_slot_keeps_history(self):
        sid = self.add_slot(self.inst)
        aid = self.book(self.stu, sid).json["id"]
        self.assertEqual(self.req(self.inst, "delete", f"/api/slots/{sid}").status_code, 409)  # held
        self.req(self.inst, "patch", f"/api/appointments/{aid}/reject")
        self.assertEqual(self.req(self.inst, "delete", f"/api/slots/{sid}").status_code, 200)
        a = self.stu.get(f"/api/appointments/{aid}").json
        self.assertEqual((a["status"], a["start_time"], a["slot_id"]), ("rejected", "10:00", None))

    def test_deleting_student_account_frees_slot(self):
        sid = self.add_slot(self.inst)
        self.book(self.stu, sid)
        self.assertEqual(self.req(self.stu, "delete", "/api/auth/me", {"password": PW}).status_code, 200)
        self.assertEqual(self.book(self.stu2, sid).status_code, 201)
        self.assertTrue(any("deleted their account" in n["body"] for n in self.inst.get("/api/notifications").json))

    def test_notifications_crud(self):
        self.book(self.stu, self.add_slot(self.inst))
        notes = self.inst.get("/api/notifications").json
        self.assertEqual(len(notes), 1)
        nid = notes[0]["id"]
        self.assertEqual(self.req(self.stu, "patch", f"/api/notifications/{nid}/read").status_code, 404)
        self.assertEqual(self.req(self.inst, "patch", f"/api/notifications/{nid}/read").status_code, 200)
        self.assertEqual(self.inst.get("/api/notifications/unread-count").json["count"], 0)
        self.assertEqual(self.req(self.inst, "delete", "/api/notifications").json["deleted"], 1)
        self.assertEqual(self.inst.get("/api/notifications").json, [])

    def test_search_and_filters(self):
        self.add_slot(self.inst)
        r = self.stu.get("/api/instructors?q=layla").json
        self.assertEqual((r["total"], r["items"][0]["available_slots"]), (1, 1))
        self.assertEqual(self.stu.get("/api/instructors?q=zzz").json["total"], 0)
        self.assertEqual(self.stu.get(f"/api/instructors?department_id={self.dept('Physics')}").json["total"], 0)
        self.assertEqual(self.stu.get("/api/instructors?q=%25").json["total"], 0)  # % is not a wildcard
        aid = self.book(self.stu, self.add_slot(self.inst, start="12:00", end="12:30"), "Thesis topic discussion").json["id"]
        self.assertEqual([a["id"] for a in self.stu.get("/api/appointments?q=thesis").json], [aid])
        self.assertEqual(self.stu.get("/api/appointments?q=nothing").json, [])
        self.assertEqual(len(self.stu.get("/api/appointments?filter=pending").json), 1)
        self.assertEqual(self.stu.get("/api/appointments?filter=upcoming").json, [])


class RealSmtp(unittest.TestCase):
    """Runs the real SMTP code against a tiny local mail server, so we know the email path works."""

    def test_pin_email_is_delivered_over_smtp(self):
        import socketserver
        got = {}

        class Handler(socketserver.StreamRequestHandler):
            def handle(self):
                w = lambda t: (self.wfile.write((t + "\r\n").encode()), self.wfile.flush())
                w("220 test ESMTP")
                data, in_data = [], False
                for raw in self.rfile:
                    line = raw.decode(errors="replace").rstrip("\r\n")
                    if in_data:
                        if line == ".":
                            in_data = False
                            got["body"] = "\n".join(data)
                            w("250 queued")
                        else:
                            data.append(line)
                        continue
                    cmd = line.upper()
                    if cmd.startswith("EHLO") or cmd.startswith("HELO"):
                        w("250 test")
                    elif cmd.startswith("MAIL FROM"):
                        got["from"] = line
                        w("250 ok")
                    elif cmd.startswith("RCPT TO"):
                        got["to"] = line
                        w("250 ok")
                    elif cmd == "DATA":
                        in_data = True
                        w("354 go")
                    elif cmd == "QUIT":
                        w("221 bye")
                        return
                    else:
                        w("250 ok")

        srv = socketserver.ThreadingTCPServer(("127.0.0.1", 0), Handler)
        srv.daemon_threads = True
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        try:
            with mock.patch.object(config, "SMTP_ENABLED", True), mock.patch.object(config, "SMTP_HOST", "127.0.0.1"), \
                    mock.patch.object(config, "SMTP_PORT", srv.server_address[1]), mock.patch.object(config, "SMTP_USER", ""), \
                    mock.patch.object(config, "EMAIL_FROM", "OfficeHours <office@example.com>"):
                self.assertEqual(mailer.send_pin("kim.lee.20250002@iu.edu.eg", "Kim Lee", "123456", 10), "smtp")
            self.assertIn("kim.lee.20250002@iu.edu.eg", got["to"])
            self.assertIn("office@example.com", got["from"])
            self.assertIn("123456", got["body"])
            # a server that is down gives a clean MailError, not a crash
            with mock.patch.object(config, "SMTP_ENABLED", True), mock.patch.object(config, "SMTP_HOST", "127.0.0.1"), mock.patch.object(config, "SMTP_PORT", 1):
                with self.assertRaises(mailer.MailError):
                    mailer.send_pin("kim.lee.20250002@iu.edu.eg", "Kim Lee", "123456", 10)
        finally:
            srv.shutdown()
            srv.server_close()


if __name__ == "__main__":
    unittest.main()
