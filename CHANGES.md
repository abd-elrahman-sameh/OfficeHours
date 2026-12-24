# Everything that changed (version 1 to version 2)

## A. What you asked for

| You asked | What I did |
|---|---|
| Create account with **no student/instructor choice**; the email decides | The sign-up page has no role buttons. Both roles use the same domain (`UNIVERSITY_EMAIL_DOMAINS=iu.edu.eg`). The part **before** the `@` decides: `firstname.middlename.studentid@iu.edu.eg` is a student (and the student ID is read from the email), `firstname.middlename@iu.edu.eg` is an instructor. A chip shows *Student account, ID ...* or *Instructor account* while you type. Any other email is refused with an example. The **server** decides the role, so nobody can send a fake role (the old version let anyone register as an instructor). |
| **PIN code by email**, one email only, unchangeable | After the form, one email with a 6-digit PIN is sent. The PIN is random, stored only as a hash, valid 10 minutes, 5 tries, and **never changes**. Fixing a typo from the same browser re-uses the same PIN and sends **no second email**. The email field is locked on the PIN step. If the mail server can't send it, the sign-up stops with an error, so a dead email can't register. The PIN is tied to the browser that started the sign-up, so another person can't take over a pending sign-up. |
| Instructors **choose department from a list** | New `departments` table (22 departments). Instructors pick from a drop-down at sign-up and in their profile. The server rejects anything not in the list. You edit the list with `python manage.py departments ...`. Students filter instructors by the same list. |
| **Strong password rules** + **suggest a strong password** | Rules: 10-64 characters, upper, lower, number, symbol, no spaces, no easy patterns (1234, aaaa, qwerty, password), nothing from your name or email. A live checklist and strength bar show progress. **Suggest a strong password** makes a random 16-character one with the browser's secure random generator, shows it, and offers **Copy**. The server checks the same rules again. The same field is used when changing the password. |
| **CRUDS** | **C**reate: account, slot, appointment request. **R**ead: dashboards, instructors, slots, appointments, notifications. **U**pdate: profile, password, slot, appointment reason, appointment decisions. **D**elete: slot (really deleted), appointment (from your own history), notification, whole account. **S**earch: instructors (name or department + filters), appointments (name, ID, reason + tabs), slots (filters). |
| **Media queries** for laptop, phone, iPad/tablet | Three layouts in `static/css/app.css`: laptop 1024px and up (floating top menu), tablet 640-1023px (compact menu, 2-column grids), phone under 640px (bottom tab bar, bottom-sheet dialogs, 1 column). Tested at 1280, 820 and 390 pixels wide. |
| **Same colour palette** | Same purple / black / white values as version 1 (`#7C3AED`, `#5B21B6`, `#A78BFA`, `#F3E8FF`, `#111111`, `#F8F8FC`) and the same dark mode. |
| **Fancy, modern, not crowded, unique** | New look: a clock-dial hero, a floating pill menu instead of a sidebar, a dashboard "ledger" band instead of five boxes, and a **timeline** (time on the left, a line through the day) instead of ticket stubs. Fonts: Bricolage Grotesque + Instrument Sans (loaded from Google Fonts; the site still works offline with system fonts). |
| **Same features** | All kept: instructor slots, student search and booking with a reason, confirm / propose another time / reject, accept / decline, cancel, mark completed, notifications with unread badge and emails, dashboards, profile, light/dark mode, week view. |
| **Update the old database** | See section C. |

## B. Other changes I made (and why)

**Easier to run.** Version 1 needed Python + Node + Docker + PostgreSQL, and its own README said it was never run. Version 2 needs only Python. The database is SQLite (one file, created automatically). The front end has no build step.

**Security fixes**
* Role can't be chosen by the user (see above).
* Passwords hashed with scrypt (Werkzeug); login always takes the same time for unknown emails.
* Login limited to 8 tries per 10 minutes per email and network.
* Sign-in cookie is `HttpOnly` + `SameSite=Lax` (version 1 kept the token in `localStorage`, readable by any injected script). State-changing calls also need a custom header, which blocks cross-site requests.
* Content-Security-Policy and other safe headers; everything from the server is inserted as text, never as HTML.
* Removed the `/api/dev/*` inspection routes (they were a risk if left on).
* Other people's records answer "not found", not "forbidden", so nothing leaks.

**Booking safety (kept and strengthened).** Taking a slot is one atomic step inside a write lock, so two students can't get the same slot. Extra rules: a student can't hold two overlapping appointments; slot times are checked (future, 10 min to 4 h, no overlap), now inside the same locked step (version 1 checked overlap outside the database transaction).

**Appointment history survives.** An appointment keeps its own date, time and instructor, so deleting a slot or accepting a new time never breaks history.

**Smaller things:** live WebSocket replaced by a 20-second check that also redraws the page when news arrives (simpler, works on any network); the "Instructors" list counts only slots that haven't started; the student can edit the reason while waiting; delete-account releases held slots and tells the other side; the PIN email and notification emails use the same purple design.

## C. The database

Old: PostgreSQL, 4 tables (`users`, `time_slots`, `appointments`, `notifications`), department typed as free text.

New design (7 tables): `departments` (new), `users` (+ `department_id`, `email_verified_at`; role-specific fields enforced by a check), `pending_signups` (new, holds the hashed PIN), `time_slots` (status: available / booked / completed), `appointments` (+ own date/time, `instructor_id`, hide flags), `notifications`.

| File | Use |
|---|---|
| `database/schema.sqlite.sql` | The schema the website uses. Created automatically on first start. |
| `database/officehours.db` | Ready database: tables + the department list, no users. |
| `database/schema.postgres.sql` | The same design for a **new** PostgreSQL database. |
| `database/upgrade_old_postgres_to_v2.sql` | Turns your **old** PostgreSQL database into the new design and keeps the data (old departments are matched to the list, unmatched ones are added; old accounts count as verified; cancelled slots are removed; old appointments keep their times). Run it on a backup first. |

## D. What I tested, and what I could not

* 30 automatic tests pass (`python -m unittest`).
* I drove the real website in a headless Chrome at laptop, tablet and phone size: sign-up of a student and an instructor with the PIN (including a wrong PIN), adding slots, booking, confirm, propose / accept, reject, cancel, delete, edit and delete a slot, profile, password change, notifications, dark mode. No errors in the browser console.
* The email code was tested against a small local mail server, **not** against Gmail. Test it once with your own account (section 3 of the README).
* **I could not run the two PostgreSQL scripts** (my environment has no PostgreSQL). I wrote them carefully against your old Alembic migrations, but run the upgrade on a copy first and tell me if it prints an error.
* The Google Fonts need internet; without it the site uses your system font.
* Login limits and the PIN-start limit live in memory, so they reset when the server restarts (fine for a university project; a real launch would use a shared store).
* Your old diagrams (class, use-case, DFD) describe version 1. They need small updates (departments table, PIN sign-up, delete operations, notifications).
