# Review of the first version (OfficeHours222.zip)

Written the way I'd talk to a junior colleague: what is good first, then what must change.

## What you did well

* **Booking can't double-book.** `UPDATE ... WHERE status='available'` plus a unique index on live appointments is the right pattern. I kept it.
* **A clear appointment life-cycle** (pending, proposed, confirmed, rejected, cancelled, completed) with one function deciding which changes are allowed.
* **Good API habits:** the same error shape everywhere, 404 for other people's data, clean separation between routes, schemas and models, and real tests.
* **Careful UI details:** loading skeletons, empty states, keyboard focus, `aria` labels, reduced-motion support, a dark theme driven by variables.
* **Honest README.** Saying "this was never run" was the right thing to write.

## What must change

1. **Anyone could become an instructor.** The sign-up form sent `role` and the server trusted it. Any student could create an instructor account. The role must come from something the server controls (here: the email domain).
2. **Emails were never checked.** Any text that looks like an email was accepted, so typos and fake addresses created accounts. Send a PIN and require it.
3. **Departments were free text.** "CS", "Computer science" and "Computer Science" became three departments and broke the department filter. Use a table and a pick-list.
4. **Passwords: only "8 characters".** Add real rules and help people pick a good one. Also, bcrypt reads only the first 72 *bytes*, but the form counted 72 *characters*. Arabic letters use 2 bytes each, so a long password can pass the form and then fail or be cut, depending on the bcrypt version.
5. **The login token was in `localStorage`.** Any injected script can read it (you noted this yourself). Use an `HttpOnly` cookie.
6. **No limit on login tries.** Add one.
7. **Dev routes in production code** (`/api/dev/*` with a token). Easy to leave on by accident. Remove them; use a small admin script instead.
8. **Overlap check outside the transaction.** Two requests could both pass the check. Do the check inside the locked transaction.
9. **Not really CRUD.** Slots could only be "cancelled" (a status), never deleted; there was no way to change a password, edit a request, or delete an account or notification.
10. **Too many tools to run it:** Python + Node + Docker + PostgreSQL + (optionally) a mail provider. For a student project, fewer moving parts means it actually gets demonstrated. Live WebSockets also only work with one server process; a short refresh check is simpler and enough.
11. **Appointments depended on the slot row.** Deleting or moving a slot would break history. Let an appointment keep its own date and time.

## Habits to take with you

* Never trust a field the client sends if the server can know the answer itself.
* Run the code before you hand it over. A README that says "untested" is honest, but the next step is to test it.
* Put every rule in the server first, then copy it to the browser for friendliness. The browser is advice; the server is the law.
* When a design needs "pick one of these", make it a table, not a text box.

## Next steps I'd suggest

Weekly repeating slots, an admin role for the department list, email reminders the day before, and an ICS "add to calendar" link on confirmed appointments.
