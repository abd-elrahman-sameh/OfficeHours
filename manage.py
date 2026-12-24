"""Small admin tool.   python manage.py help

  python manage.py seed                      add demo instructors, students and slots
  python manage.py departments list          show the department list
  python manage.py departments add "Name"    add a department
  python manage.py departments rename "Old" "New"
  python manage.py departments delete "Name" (only if nobody uses it)
  python manage.py users                     list accounts
"""
import sqlite3
import sys
from datetime import date, datetime, timedelta

from officehours import config
from officehours.db import connect, init_db
from officehours.security import hash_password

DEMO_PASSWORD = "Demo#Pass2026!"


def stamp() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def seed() -> None:
    init_db()
    db = connect()
    if db.execute("SELECT 1 FROM users LIMIT 1").fetchone():
        sys.exit("The database already has accounts. Delete database/officehours.db first if you want a fresh demo.")
    dept = {r["name"]: r["id"] for r in db.execute("SELECT id, name FROM departments")}
    domain = config.UNIVERSITY_DOMAINS[0]
    pw, now = hash_password(DEMO_PASSWORD), stamp()
    instructors = [("Dr. Layla Hassan", "layla.hassan", "Computer Science"), ("Dr. Omar Farouk", "omar.farouk", "Mathematics"),
                   ("Eng. Nour Adel", "nour.adel", "Software Engineering"), ("Dr. Salma Youssef", "salma.youssef", "Physics")]
    students = [("Demo Student One", "student.one", "20250001"), ("Demo Student Two", "student.two", "20250002")]
    ids = []
    for name, local, d in instructors:
        cur = db.execute("INSERT INTO users(name,email,password_hash,role,department_id,email_verified_at,created_at,updated_at) VALUES (?,?,?,?,?,?,?,?)",
                         (name, f"{local}@{domain}", pw, "instructor", dept[d], now, now, now))
        ids.append(cur.lastrowid)
    for name, local, uid in students:
        db.execute("INSERT INTO users(name,email,password_hash,role,university_id,email_verified_at,created_at,updated_at) VALUES (?,?,?,?,?,?,?,?)",
                   (name, f"{local}.{uid}@{domain}", pw, "student", uid, now, now, now))
    for iid in ids:
        for day in range(1, 6):
            for hour in (10, 11, 14):
                d = (date.today() + timedelta(days=day)).isoformat()
                db.execute("INSERT INTO time_slots(instructor_id,slot_date,start_time,end_time,status,created_at,updated_at) VALUES (?,?,?,?,'available',?,?)",
                           (iid, d, f"{hour:02d}:00", f"{hour:02d}:45", now, now))
    print(f"Demo data added. Password for every demo account: {DEMO_PASSWORD}")
    for _, local, _ in instructors[:2]:
        print(f"  instructor: {local}@{domain}")
    for _, local, uid in students:
        print(f"  student:    {local}.{uid}@{domain}")


def departments(args: list[str]) -> None:
    init_db()
    db = connect()
    cmd = args[0] if args else "list"
    try:
        if cmd == "list":
            for r in db.execute("SELECT d.id, d.name, (SELECT COUNT(*) FROM users u WHERE u.department_id=d.id) AS n FROM departments d ORDER BY d.name"):
                print(f"{r['id']:>3}  {r['name']}  ({r['n']} instructors)")
        elif cmd == "add" and len(args) == 2:
            db.execute("INSERT INTO departments(name) VALUES (?)", (args[1].strip(),))
            print("Added.")
        elif cmd == "rename" and len(args) == 3:
            n = db.execute("UPDATE departments SET name=? WHERE name=?", (args[2].strip(), args[1])).rowcount
            print("Renamed." if n else "No department with that name.")
        elif cmd == "delete" and len(args) == 2:
            n = db.execute("DELETE FROM departments WHERE name=?", (args[1],)).rowcount
            print("Deleted." if n else "No department with that name.")
        else:
            print(__doc__)
    except sqlite3.IntegrityError as e:
        sys.exit(f"Not possible: {e} (a duplicate name, or instructors still use this department).")


def users() -> None:
    init_db()
    for r in connect().execute("SELECT u.id, u.name, u.email, u.role, d.name AS dept FROM users u LEFT JOIN departments d ON d.id=u.department_id ORDER BY u.id"):
        print(f"{r['id']:>3}  {r['role']:<10} {r['email']:<40} {r['name']}  {r['dept'] or ''}")


if __name__ == "__main__":
    a = sys.argv[1:]
    if not a or a[0] in ("help", "-h", "--help"):
        print(__doc__)
    elif a[0] == "seed":
        seed()
    elif a[0] == "departments":
        departments(a[1:])
    elif a[0] == "users":
        users()
    else:
        print(__doc__)
