-- Upgrade the OLD OfficeHours PostgreSQL database (Alembic revision 0002) to the v2 design.
-- Your data is kept. Run it ONCE, on a copy first:
--     pg_dump -U officehours officehours > backup.sql
--     psql -U officehours -d officehours -f upgrade_old_postgres_to_v2.sql
-- Everything runs in one transaction: if any step fails, nothing changes.
--
-- What changes:
--   users         department (free text) -> department_id (pick-list), + email_verified_at; role fields enforced
--   departments   NEW table (the pick-list)
--   time_slots    'cancelled' status is gone: those slots are deleted (the website now really deletes slots)
--   appointments  now store their own date/time + instructor, + hide flags (delete-from-my-history), slot link may be empty
--   pending_signups NEW table (sign-ups waiting for their emailed PIN)

BEGIN;

-- 1. departments ---------------------------------------------------------------------------------
CREATE TABLE departments (
  id    SERIAL PRIMARY KEY,
  name  VARCHAR(120) NOT NULL UNIQUE
);
INSERT INTO departments (name) VALUES
  ('Computer Science'), ('Information Systems'), ('Information Technology'), ('Artificial Intelligence'),
  ('Software Engineering'), ('Cybersecurity'), ('Data Science'), ('Electrical Engineering'),
  ('Mechanical Engineering'), ('Civil Engineering'), ('Mathematics'), ('Physics'), ('Chemistry'), ('Biology'),
  ('Business Administration'), ('Accounting'), ('Economics'), ('Law'), ('Medicine'), ('Pharmacy'),
  ('Arts and Humanities'), ('Languages and Translation'),
  ('Unassigned');
-- keep any department that old instructors typed by hand and is not in the list above
INSERT INTO departments (name)
SELECT DISTINCT ON (lower(trim(u.department))) trim(u.department)
FROM users u
WHERE u.department IS NOT NULL AND trim(u.department) <> ''
  AND NOT EXISTS (SELECT 1 FROM departments d WHERE lower(d.name) = lower(trim(u.department)));

-- 2. users ---------------------------------------------------------------------------------------
ALTER TABLE users ADD COLUMN department_id INTEGER REFERENCES departments(id) ON DELETE RESTRICT;
ALTER TABLE users ADD COLUMN email_verified_at TIMESTAMPTZ;

UPDATE users u SET department_id = d.id
FROM departments d
WHERE u.role = 'instructor' AND lower(trim(u.department)) = lower(d.name);
UPDATE users SET department_id = (SELECT id FROM departments WHERE name = 'Unassigned')
WHERE role = 'instructor' AND department_id IS NULL;

-- students must have a student ID, and it must be unique
UPDATE users SET university_id = 'UNKNOWN-' || id WHERE role = 'student' AND (university_id IS NULL OR trim(university_id) = '');
UPDATE users u SET university_id = u.university_id || '-' || u.id
WHERE u.role = 'student'
  AND EXISTS (SELECT 1 FROM users o WHERE o.role = 'student' AND o.university_id = u.university_id AND o.id < u.id);
UPDATE users SET university_id = NULL WHERE role = 'instructor';

UPDATE users SET email = lower(trim(email));
-- the old accounts never confirmed their email with a PIN; treat them as verified so nobody is locked out
UPDATE users SET email_verified_at = created_at WHERE email_verified_at IS NULL;
ALTER TABLE users ALTER COLUMN email_verified_at SET NOT NULL;
ALTER TABLE users DROP COLUMN department;
ALTER TABLE users ADD CONSTRAINT ck_users_role_fields CHECK (
     (role = 'instructor' AND department_id IS NOT NULL AND university_id IS NULL)
  OR (role = 'student'    AND university_id IS NOT NULL AND department_id IS NULL));
CREATE UNIQUE INDEX uq_users_university_id ON users (university_id) WHERE university_id IS NOT NULL;

-- 3. appointments: keep their own copy of the time ----------------------------------------------
ALTER TABLE appointments
  ADD COLUMN instructor_id      INTEGER REFERENCES users(id) ON DELETE CASCADE,
  ADD COLUMN appt_date          DATE,
  ADD COLUMN start_time         TIME,
  ADD COLUMN end_time           TIME,
  ADD COLUMN student_hidden     BOOLEAN NOT NULL DEFAULT false,
  ADD COLUMN instructor_hidden  BOOLEAN NOT NULL DEFAULT false;
UPDATE appointments a
SET instructor_id = s.instructor_id, appt_date = s.slot_date, start_time = s.start_time, end_time = s.end_time
FROM time_slots s WHERE s.id = a.slot_id;
ALTER TABLE appointments
  ALTER COLUMN instructor_id SET NOT NULL, ALTER COLUMN appt_date SET NOT NULL,
  ALTER COLUMN start_time SET NOT NULL,   ALTER COLUMN end_time SET NOT NULL;

-- the slot link may now be empty (when a slot is deleted, the appointment history stays)
DO $$
DECLARE c text;
BEGIN
  FOR c IN
    SELECT conname FROM pg_constraint
    WHERE conrelid = 'appointments'::regclass AND contype = 'f' AND confrelid = 'time_slots'::regclass
      AND conkey = ARRAY[(SELECT attnum FROM pg_attribute WHERE attrelid = 'appointments'::regclass AND attname = 'slot_id')]
  LOOP
    EXECUTE format('ALTER TABLE appointments DROP CONSTRAINT %I', c);
  END LOOP;
END $$;
ALTER TABLE appointments ALTER COLUMN slot_id DROP NOT NULL;
ALTER TABLE appointments ADD CONSTRAINT appointments_slot_id_fkey FOREIGN KEY (slot_id) REFERENCES time_slots(id) ON DELETE SET NULL;
ALTER TABLE appointments ADD CONSTRAINT ck_appt_reason CHECK (char_length(reason) BETWEEN 5 AND 1000);
CREATE INDEX ix_appointments_instructor ON appointments (instructor_id);
-- the old partial index also guarded only "live" appointments; recreate it so NULL slot links are ignored
DROP INDEX IF EXISTS uq_appointments_active_slot;
CREATE UNIQUE INDEX uq_appointments_active_slot ON appointments (slot_id)
  WHERE slot_id IS NOT NULL AND status IN ('pending','proposed','confirmed','completed');

-- 4. time_slots: no more 'cancelled' status ------------------------------------------------------
DELETE FROM time_slots WHERE status = 'cancelled';      -- old history rows keep their own date/time (slot_id becomes NULL)
ALTER TABLE time_slots DROP CONSTRAINT IF EXISTS ck_slots_status;
ALTER TABLE time_slots ADD CONSTRAINT ck_slots_status CHECK (status IN ('available','booked','completed'));

-- 5. sign-ups waiting for their emailed PIN -------------------------------------------------------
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

-- 6. the new website no longer uses Alembic -------------------------------------------------------
DROP TABLE IF EXISTS alembic_version;

COMMIT;

-- Quick checks you can run afterwards (all should return 0 rows):
--   SELECT id, email FROM users WHERE role = 'instructor' AND department_id IS NULL;
--   SELECT id FROM appointments WHERE instructor_id IS NULL OR appt_date IS NULL;
--   SELECT id FROM time_slots WHERE status NOT IN ('available','booked','completed');
