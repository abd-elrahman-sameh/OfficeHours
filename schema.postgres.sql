-- OfficeHours v2 - complete schema for PostgreSQL 14+ (a NEW, empty database).
-- Use this if you want the new website's database on PostgreSQL like the old one.
-- (The website itself runs on SQLite out of the box; see README.md.)
-- To upgrade an existing OLD database instead, use upgrade_old_postgres_to_v2.sql.

BEGIN;

CREATE TABLE departments (
  id    SERIAL PRIMARY KEY,
  name  VARCHAR(120) NOT NULL UNIQUE
);

CREATE TABLE users (
  id                 SERIAL PRIMARY KEY,
  name               VARCHAR(120) NOT NULL CHECK (char_length(name) >= 2),
  email              VARCHAR(255) NOT NULL,
  password_hash      VARCHAR(255) NOT NULL,
  role               VARCHAR(20)  NOT NULL CONSTRAINT ck_users_role CHECK (role IN ('student','instructor')),
  department_id      INTEGER REFERENCES departments(id) ON DELETE RESTRICT,
  university_id      VARCHAR(40),
  email_verified_at  TIMESTAMPTZ NOT NULL,
  created_at         TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_at         TIMESTAMPTZ NOT NULL DEFAULT now(),
  CONSTRAINT ck_users_role_fields CHECK (
       (role = 'instructor' AND department_id IS NOT NULL AND university_id IS NULL)
    OR (role = 'student'    AND university_id IS NOT NULL AND department_id IS NULL))
);
CREATE UNIQUE INDEX ix_users_email ON users (email);
CREATE UNIQUE INDEX uq_users_university_id ON users (university_id) WHERE university_id IS NOT NULL;

CREATE TABLE pending_signups (
  email          VARCHAR(255) PRIMARY KEY,
  name           VARCHAR(120) NOT NULL,
  password_hash  VARCHAR(255) NOT NULL,
  role           VARCHAR(20)  NOT NULL CHECK (role IN ('student','instructor')),
  department_id  INTEGER REFERENCES departments(id) ON DELETE CASCADE,
  university_id  VARCHAR(40),
  pin_hash       VARCHAR(64)  NOT NULL,
  owner_token    VARCHAR(64)  NOT NULL,
  attempts       INTEGER      NOT NULL DEFAULT 0,
  expires_at     TIMESTAMPTZ  NOT NULL,
  created_at     TIMESTAMPTZ  NOT NULL DEFAULT now()
);

CREATE TABLE time_slots (
  id             SERIAL PRIMARY KEY,
  instructor_id  INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  slot_date      DATE NOT NULL,
  start_time     TIME NOT NULL,
  end_time       TIME NOT NULL,
  status         VARCHAR(20) NOT NULL DEFAULT 'available' CONSTRAINT ck_slots_status CHECK (status IN ('available','booked','completed')),
  created_at     TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_at     TIMESTAMPTZ NOT NULL DEFAULT now(),
  CONSTRAINT ck_slots_time_order CHECK (end_time > start_time)
);
CREATE INDEX ix_slots_instructor_date ON time_slots (instructor_id, slot_date);
CREATE INDEX ix_slots_status ON time_slots (status);

CREATE TABLE appointments (
  id                  SERIAL PRIMARY KEY,
  slot_id             INTEGER REFERENCES time_slots(id) ON DELETE SET NULL,
  proposed_slot_id    INTEGER REFERENCES time_slots(id) ON DELETE SET NULL,
  student_id          INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  instructor_id       INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  appt_date           DATE NOT NULL,
  start_time          TIME NOT NULL,
  end_time            TIME NOT NULL,
  reason              TEXT NOT NULL CONSTRAINT ck_appt_reason CHECK (char_length(reason) BETWEEN 5 AND 1000),
  status              VARCHAR(20) NOT NULL DEFAULT 'pending'
                      CONSTRAINT ck_appt_status CHECK (status IN ('pending','proposed','confirmed','rejected','cancelled','completed')),
  instructor_message  TEXT,
  student_hidden      BOOLEAN NOT NULL DEFAULT false,
  instructor_hidden   BOOLEAN NOT NULL DEFAULT false,
  created_at          TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_at          TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE UNIQUE INDEX uq_appointments_active_slot ON appointments (slot_id)
  WHERE slot_id IS NOT NULL AND status IN ('pending','proposed','confirmed','completed');
CREATE INDEX ix_appointments_student ON appointments (student_id);
CREATE INDEX ix_appointments_instructor ON appointments (instructor_id);

CREATE TABLE notifications (
  id              SERIAL PRIMARY KEY,
  user_id         INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  kind            VARCHAR(40)  NOT NULL,
  title           VARCHAR(200) NOT NULL,
  body            TEXT NOT NULL,
  appointment_id  INTEGER REFERENCES appointments(id) ON DELETE SET NULL,
  read_at         TIMESTAMPTZ,
  created_at      TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX ix_notifications_user_read ON notifications (user_id, read_at);

INSERT INTO departments (name) VALUES
  ('Computer Science'), ('Information Systems'), ('Information Technology'), ('Artificial Intelligence'),
  ('Software Engineering'), ('Cybersecurity'), ('Data Science'), ('Electrical Engineering'),
  ('Mechanical Engineering'), ('Civil Engineering'), ('Mathematics'), ('Physics'), ('Chemistry'), ('Biology'),
  ('Business Administration'), ('Accounting'), ('Economics'), ('Law'), ('Medicine'), ('Pharmacy'),
  ('Arts and Humanities'), ('Languages and Translation');

COMMIT;
