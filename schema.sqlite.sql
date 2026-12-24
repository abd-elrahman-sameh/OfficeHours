-- OfficeHours v2 database (SQLite). The app creates this automatically on first start.
PRAGMA foreign_keys = ON;

-- Fixed list of departments. Instructors pick one; nobody types their own.
CREATE TABLE IF NOT EXISTS departments (
  id    INTEGER PRIMARY KEY AUTOINCREMENT,
  name  TEXT NOT NULL UNIQUE COLLATE NOCASE
);

CREATE TABLE IF NOT EXISTS users (
  id                 INTEGER PRIMARY KEY AUTOINCREMENT,
  name               TEXT NOT NULL CHECK (length(name) BETWEEN 2 AND 120),
  email              TEXT NOT NULL UNIQUE,
  password_hash      TEXT NOT NULL,
  role               TEXT NOT NULL CHECK (role IN ('student','instructor')),
  department_id      INTEGER REFERENCES departments(id) ON DELETE RESTRICT,
  university_id      TEXT,
  email_verified_at  TEXT NOT NULL,           -- set when the PIN was entered correctly
  created_at         TEXT NOT NULL,
  updated_at         TEXT NOT NULL,
  -- instructors have a department and no student ID; students have a student ID and no department
  CHECK ((role = 'instructor' AND department_id IS NOT NULL AND university_id IS NULL)
      OR (role = 'student'    AND university_id IS NOT NULL AND department_id IS NULL))
);
CREATE UNIQUE INDEX IF NOT EXISTS uq_users_university_id ON users(university_id) WHERE university_id IS NOT NULL;

-- Sign-ups waiting for their PIN. One row per email; the PIN is stored only as a hash and never changes.
CREATE TABLE IF NOT EXISTS pending_signups (
  email          TEXT PRIMARY KEY,
  name           TEXT NOT NULL,
  password_hash  TEXT NOT NULL,
  role           TEXT NOT NULL CHECK (role IN ('student','instructor')),
  department_id  INTEGER REFERENCES departments(id) ON DELETE CASCADE,
  university_id  TEXT,
  pin_hash       TEXT NOT NULL,
  owner_token    TEXT NOT NULL,                -- ties the PIN to the browser that started the sign-up
  attempts       INTEGER NOT NULL DEFAULT 0,
  expires_at     TEXT NOT NULL,
  created_at     TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS time_slots (
  id            INTEGER PRIMARY KEY AUTOINCREMENT,
  instructor_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  slot_date     TEXT NOT NULL,                 -- YYYY-MM-DD
  start_time    TEXT NOT NULL,                 -- HH:MM
  end_time      TEXT NOT NULL,
  status        TEXT NOT NULL DEFAULT 'available' CHECK (status IN ('available','booked','completed')),
  created_at    TEXT NOT NULL,
  updated_at    TEXT NOT NULL,
  CHECK (end_time > start_time)
);
CREATE INDEX IF NOT EXISTS ix_slots_instructor_date ON time_slots(instructor_id, slot_date);
CREATE INDEX IF NOT EXISTS ix_slots_status ON time_slots(status);

-- An appointment keeps its own copy of the date and time, so history survives if the slot is deleted later.
CREATE TABLE IF NOT EXISTS appointments (
  id                 INTEGER PRIMARY KEY AUTOINCREMENT,
  slot_id            INTEGER REFERENCES time_slots(id) ON DELETE SET NULL,
  proposed_slot_id   INTEGER REFERENCES time_slots(id) ON DELETE SET NULL,
  student_id         INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  instructor_id      INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  appt_date          TEXT NOT NULL,
  start_time         TEXT NOT NULL,
  end_time           TEXT NOT NULL,
  reason             TEXT NOT NULL CHECK (length(reason) BETWEEN 5 AND 1000),
  status             TEXT NOT NULL DEFAULT 'pending'
                     CHECK (status IN ('pending','proposed','confirmed','rejected','cancelled','completed')),
  instructor_message TEXT,
  student_hidden     INTEGER NOT NULL DEFAULT 0,   -- "remove from my history" (delete)
  instructor_hidden  INTEGER NOT NULL DEFAULT 0,
  created_at         TEXT NOT NULL,
  updated_at         TEXT NOT NULL
);
-- One live appointment per slot (rejected / cancelled ones do not count).
CREATE UNIQUE INDEX IF NOT EXISTS uq_appointments_live_slot ON appointments(slot_id)
  WHERE slot_id IS NOT NULL AND status IN ('pending','proposed','confirmed','completed');
CREATE INDEX IF NOT EXISTS ix_appointments_student ON appointments(student_id);
CREATE INDEX IF NOT EXISTS ix_appointments_instructor ON appointments(instructor_id);

CREATE TABLE IF NOT EXISTS notifications (
  id             INTEGER PRIMARY KEY AUTOINCREMENT,
  user_id        INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  kind           TEXT NOT NULL,
  title          TEXT NOT NULL,
  body           TEXT NOT NULL,
  appointment_id INTEGER REFERENCES appointments(id) ON DELETE SET NULL,
  read_at        TEXT,
  created_at     TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS ix_notifications_user ON notifications(user_id, read_at);
