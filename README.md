# OfficeHours (version 2)

A website where university students book office hours with instructors.
Instructors open time slots. Students ask for one and say why. The instructor confirms, suggests another time, or says no. Everyone gets an email.

It runs on your laptop with **Python only**. No Docker, no Node, no database server to install.

---

## 1. Open the website on your laptop (Windows)

**Once, to set up**

1. Install Python 3.10 or newer from https://www.python.org/downloads/ . On the first screen, tick **"Add python.exe to PATH"**.
2. Unzip this folder. Open it, click the address bar of the File Explorer window, type `cmd` and press Enter. A black window opens in the right folder.
3. Type these three lines, one at a time (press Enter after each):

```
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

**Every time you want to use the website**

```
.venv\Scripts\activate
python run.py
```

Now open your browser at **http://localhost:5000**. Keep the black window open while you use the site. Press `Ctrl+C` in it to stop.

(Mac / Linux: use `python3 -m venv .venv`, `source .venv/bin/activate`, and `python3 run.py`.)

**Add demo accounts (optional, good for showing the project)**

```
python manage.py seed
```

This creates 4 instructors, 2 students and open slots for the next 5 days. Password for all demo accounts: `Demo#Pass2026!`

**Open it on your phone or tablet**

1. Connect the phone to the same Wi-Fi as the laptop.
2. In the black window, run `set HOST=0.0.0.0` and then `python run.py` (Mac/Linux: `HOST=0.0.0.0 python3 run.py`).
3. The window prints a line like `On your phone: http://192.168.1.20:5000`. Type that address in the phone browser. If it doesn't load, allow Python through the Windows Firewall when Windows asks.

You can also test phone and tablet sizes on the laptop: press `F12` in Chrome, then `Ctrl+Shift+M`.

---

## 2. How the website knows student or instructor

Everyone uses the **same domain** (`iu.edu.eg`). The part **before the @** decides:

| Role | Email looks like | Example |
|---|---|---|
| Student | `firstname.middlename.studentid@iu.edu.eg` (ends with the 8-digit student ID) | `ahmed.samir.20250001@iu.edu.eg` |
| Instructor | `firstname.middlename@iu.edu.eg` (names only, no numbers) | `layla.hassan@iu.edu.eg` |

The **student ID is taken from the email automatically**. Students never type it, and it can't be changed later.
Any other email (another domain, or a name with numbers that is not an ID) is refused with a message that shows these two formats.

If your domain is different, copy `.env.example` to `.env` and change this line, then restart the website:

```
UNIVERSITY_EMAIL_DOMAINS=iu.edu.eg
```

## 3. Real emails or demo mode

The PIN code and the appointment news are sent by email.

* **Demo mode (default):** if you don't set an email server, the email is **printed in the black window** instead. Sign-up still works: copy the 6-digit PIN from the window. The sign-up page tells you this too.
* **Real emails with Gmail:** turn on 2-Step Verification for the Gmail account, create an "App password" (Google Account > Security > App passwords), then put this in `.env`:

```
SMTP_HOST=smtp.gmail.com
SMTP_PORT=587
SMTP_USER=your.address@gmail.com
SMTP_PASSWORD=the-16-letter-app-password
EMAIL_FROM=OfficeHours <your.address@gmail.com>
```

If the server can't deliver the PIN email, the sign-up stops with a clear message, so nobody can register with an email that doesn't work.

---

## 4. How to use the website

### Create an account (everyone)

1. Click **Create account**. There is no student/instructor button. Type your **university email** and a chip appears: *Student account, ID 20250001* or *Instructor account*.
2. Students have nothing more to fill in (the ID comes from the email). Instructors **choose their department** from a list.
3. Type a password. The list under the box shows which rules are done. Not sure what to use? Click **Suggest a strong password**. It fills a random strong one and shows it. Click **Copy** and save it somewhere safe.
4. Click **Send my PIN**. One email with a 6-digit PIN is sent. The PIN never changes and works for 10 minutes. You have 5 tries.
5. Type the PIN. Your account is created and you are logged in.

If you made a typo in your name or password, go back from the same browser and send again: the **same PIN stays valid** and **no second email is sent**. To use a different email, click *Start over*.

### Instructors

* **My slots**: **Add slot** (date, start, end). **Edit** or **Delete** a slot while it is open. Use *List* or *Week* view and the filters.
* **Dashboard / Appointments**: for each new request you can **Confirm**, **Propose another time** (pick one of your other open slots, add a note), or **Reject** (add a reason). After the meeting, click **Mark completed**. You can **Cancel** a confirmed appointment.
* Use the search box and tabs to find an appointment. **Delete** removes a finished appointment from your own list.

### Students

* **Instructors**: search by name or department, sort, then open a person. Pick a day, pick a time, write what you need, review, and **Send request**. The slot is held for you.
* **Appointments**: see the status of each request. While it is waiting you can **Edit reason** or **Cancel request**. If the instructor proposes another time you can **Accept**, **Decline**, or pick another time yourself.
* **Alerts** (bell): every update is listed here and sent by email. Mark as read or delete them.

### Everyone

* **Profile**: change your name (instructors also their department), change your password, or **Delete account** (needs your password).
* The moon button switches light and dark mode. The site works on phone, tablet and laptop.

---

## 5. Managing the department list

Instructors can only pick from the list. You manage it from the black window:

```
python manage.py departments list
python manage.py departments add "Dentistry"
python manage.py departments rename "Dentistry" "Dental Medicine"
python manage.py departments delete "Dentistry"     (only if no instructor uses it)
python manage.py users                              (list all accounts)
```

## 6. Check that everything works

```
python -m unittest -v
```

30 automatic tests cover sign-up, PIN rules, roles, slot rules, double-booking (including 6 students clicking the same slot at once), the whole appointment flow, deleting, searching and email sending.

---

## What is inside

```
run.py                  start the website
manage.py               demo data, department list, user list
.env.example            settings (copy to .env)
officehours/            the server (Flask)
   auth.py              sign-up with PIN, login, profile, password, delete account
   slots.py             slot CRUD
   appointments.py      request, confirm, propose, accept, reject, cancel, complete, delete
   browse.py            instructor search, notifications, dashboard numbers
   security.py          password rules, PIN, login limits
   mailer.py notify.py  email and in-app notifications
static/css/app.css      all styles (laptop, tablet, phone)
static/js/*.js          the pages (no build step, no npm)
templates/index.html    the single page the browser loads
database/               schema.sqlite.sql (used by the site), officehours.db,
                        schema.postgres.sql + upgrade_old_postgres_to_v2.sql (see CHANGES.md)
tests/test_api.py       automatic tests
```

More: `CHANGES.md` (everything that changed and why) and `FEEDBACK.md` (review of the first version).
