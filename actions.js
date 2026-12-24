// What each person can do with an appointment, in one place: buttons, dialogs and the timeline card.
import { api, confirmDialog, field, fmtDate, fmtStamp, h, hm, icon, live, modal, railItem, showFieldError, status, toast } from "./lib.js";
import { refreshUnread } from "./main.js";

export function proposalNote(a, role) {
  if (a.status !== "proposed" || !a.proposed) return null;
  return h("div", { class: "note-box" },
    h("b", {}, (role === "student" ? "Your instructor suggests: " : "You suggested: ") + fmtDate(a.proposed.slot_date) + ", " + hm(a.proposed.start_time) + " to " + hm(a.proposed.end_time)),
    a.message ? h("div", { class: "muted" }, "\u201C" + a.message + "\u201D") : null,
    role === "student" ? h("div", { class: "muted small" }, "Your first time stays held for you until you answer.") : null);
}

export function apptButtons(a, role, reload) {
  const after = () => { reload(); refreshUnread(); };
  const call = async (verb, ok, body) => { try { await api(`/appointments/${a.id}/${verb}`, "PATCH", body); toast(ok); } catch (e) { toast(e.message, "err"); } after(); };
  const cancel = async (title, okLabel) => { if (await confirmDialog(title, "The time is released and the other person is told by email. This can't be undone.", okLabel)) call("cancel", "Appointment cancelled."); };
  const B = (label, cls, fn, ic) => h("button", { class: "btn btn-sm " + cls, onclick: fn }, ic ? icon(ic) : null, label);
  const out = [];
  if (role === "instructor") {
    if (a.status === "pending") out.push(B("Confirm", "btn-primary", () => call("confirm", "Confirmed. The student has been told."), "check"), B("Propose another time", "btn-ghost", () => proposeDialog(a, after)), B("Reject", "btn-danger", () => rejectDialog(a, after)));
    if (a.status === "proposed") out.push(B("Withdraw proposal", "btn-danger", () => cancel("Withdraw your proposal?", "Withdraw")));
    if (a.status === "confirmed") out.push(B("Mark completed", "btn-primary", () => call("complete", "Marked as completed."), "checks"), B("Cancel", "btn-danger", () => cancel("Cancel this appointment?", "Cancel appointment")));
  } else {
    if (a.status === "pending") out.push(B("Edit reason", "btn-ghost", () => editDialog(a, after), "edit"), B("Cancel request", "btn-danger", () => cancel("Cancel your request?", "Cancel request")));
    if (a.status === "proposed") out.push(B("Accept new time", "btn-primary", () => call("accept", "Appointment confirmed."), "check"),
      B("Decline", "btn-ghost", async () => { if (await confirmDialog("Decline the new time?", "Your request will close. You can ask for another time afterwards.", "Decline")) call("decline", "New time declined."); }),
      h("a", { class: "btn btn-sm btn-ghost", href: "#/app/instructors/" + a.instructor.id }, "Pick another time"));
    if (a.status === "confirmed") out.push(B("Cancel", "btn-danger", () => cancel("Cancel this appointment?", "Cancel appointment")));
  }
  if (["completed", "cancelled", "rejected"].includes(a.status)) out.push(B("Delete", "btn-quiet", async () => {
    if (!(await confirmDialog("Delete from your history?", "It disappears from your list. The other person keeps their own copy until they delete it too.", "Delete", "Keep it"))) return;
    try { await api(`/appointments/${a.id}`, "DELETE"); toast("Deleted."); } catch (e) { toast(e.message, "err"); }
    after();
  }, "trash"));
  return out;
}

export function apptCard(a, role, reload, { details } = {}) {
  const who = role === "student" ? a.instructor : a.student;
  const meta = role === "student" ? a.instructor.department : a.student.university_id ? "ID " + a.student.university_id : null;
  return railItem(a.start_time, a.end_time, a.status,
    h("div", { class: "rail-card" },
      h("div", { class: "title" }, h("b", {}, who.name), status(a.status)),
      h("p", { class: "muted small" }, [fmtDate(a.slot_date), meta].filter(Boolean).join(", ")),
      h("p", { class: "reason" }, a.reason),
      ["rejected", "cancelled"].includes(a.status) && a.message ? h("p", { class: "muted small", style: "margin-top:.3rem" }, "Reply: \u201C" + a.message + "\u201D") : null,
      proposalNote(a, role),
      h("p", { class: "xs muted", style: "margin-top:.45rem" }, "Requested " + fmtStamp(a.booked_at)),
      h("div", { class: "actions" }, details ? h("button", { class: "btn btn-sm btn-ghost", onclick: () => details(a) }, "Details") : null, apptButtons(a, role, reload))));
}

export function detailsDialog(a, role, reload) {
  const rows = [["Instructor", a.instructor.name + (a.instructor.department ? ", " + a.instructor.department : "")],
    ["Student", a.student.name + (a.student.university_id ? ", ID " + a.student.university_id : "")], ["Student email", a.student.email],
    ["Date", fmtDate(a.slot_date)], ["Time", hm(a.start_time) + " to " + hm(a.end_time)], ["Requested on", fmtStamp(a.booked_at)]];
  const m = modal("Appointment details", h("div", { class: "stack" },
    h("dl", { class: "kv" }, rows.flatMap(([k, v]) => [h("dt", {}, k), h("dd", {}, v)]), h("dt", {}, "Status"), h("dd", {}, status(a.status))),
    h("div", {}, h("p", { class: "muted small" }, "Reason"), h("p", { class: "quote" }, a.reason)),
    proposalNote(a, role),
    a.message && a.status !== "proposed" ? h("div", {}, h("p", { class: "muted small" }, "Instructor's message"), h("p", { class: "quote" }, a.message)) : null));
  return m;
}

function proposeDialog(a, done) {
  let pick = null;
  const list = h("div", { class: "stack", style: "margin-top:.2rem" });
  const msg = h("textarea", { class: "input", maxlength: "500", placeholder: "Optional note to the student" });
  const send = h("button", { class: "btn btn-primary", disabled: true }, "Send suggestion");
  const m = modal("Suggest another time", h("div", { class: "stack" }, h("p", { class: "muted small" }, `${a.student.name} asked for ${fmtDate(a.slot_date)}, ${hm(a.start_time)}. Pick one of your open slots. Nothing changes until the student accepts.`), list, field("Message", msg, { hint: "optional" })),
    [h("button", { class: "btn btn-ghost", onclick: () => m.close() }, "Close"), send]);
  live(list, () => api("/slots/mine?status=available"), (slots) => {
    const now = new Date();
    const opts = slots.filter((s) => s.id !== a.slot_id && new Date(`${s.slot_date}T${s.start_time}`) > now);
    if (!opts.length) return h("p", { class: "quote" }, "You have no other open slots. Add one on the My slots page first, then come back.");
    return h("div", { class: "stack", role: "radiogroup", style: "max-height:210px;overflow:auto" }, opts.map((s) => {
      const b = h("button", { type: "button", role: "radio", "aria-checked": "false", class: "time-btn", style: "width:100%;display:flex;justify-content:space-between", onclick: () => { pick = s.id; send.disabled = false; list.querySelectorAll("[role=radio]").forEach((x) => { x.setAttribute("aria-checked", "false"); x.style.borderColor = ""; }); b.setAttribute("aria-checked", "true"); b.style.borderColor = "var(--brand)"; } }, h("span", {}, fmtDate(s.slot_date)), h("b", {}, hm(s.start_time) + " to " + hm(s.end_time)));
      return b;
    }));
  }, 1);
  send.onclick = async () => {
    send.disabled = true;
    try { await api(`/appointments/${a.id}/propose`, "PATCH", { slot_id: pick, message: msg.value.trim() || null }); toast("Suggestion sent to the student."); m.close(); done(); }
    catch (e) { toast(e.message, "err"); send.disabled = false; }
  };
}

function rejectDialog(a, done) {
  const msg = h("textarea", { class: "input", maxlength: "500", placeholder: "For example: I'm travelling that day, please pick another slot." });
  const go = h("button", { class: "btn btn-primary" }, "Reject request");
  const m = modal("Reject this request?", h("div", { class: "stack" }, h("p", { class: "muted small" }, "The slot opens up again for other students."), field("Reason for the student", msg, { hint: "optional" })),
    [h("button", { class: "btn btn-ghost", onclick: () => m.close() }, "Keep request"), go]);
  go.onclick = async () => {
    go.disabled = true;
    try { await api(`/appointments/${a.id}/reject`, "PATCH", { message: msg.value.trim() || null }); toast("Request rejected. The student has been told."); m.close(); done(); }
    catch (e) { toast(e.message, "err"); m.close(); done(); }
  };
}

function editDialog(a, done) {
  const reason = h("textarea", { class: "input", maxlength: "1000", value: a.reason });
  const f = field("Reason for the visit", reason, { hint: "5 to 1000 characters" });
  const save = h("button", { class: "btn btn-primary" }, "Save changes");
  const m = modal("Edit your request", h("div", { class: "stack" }, h("p", { class: "muted small" }, "You can change this while the instructor hasn't answered yet."), f),
    [h("button", { class: "btn btn-ghost", onclick: () => m.close() }, "Close"), save]);
  save.onclick = async () => {
    save.disabled = true;
    try { await api(`/appointments/${a.id}`, "PUT", { reason: reason.value }); toast("Request updated."); m.close(); done(); }
    catch (e) { showFieldError({ reason: f }, e); save.disabled = false; }
  };
}
