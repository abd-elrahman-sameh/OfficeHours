// Pages both roles use: dashboard, appointments, notifications, profile.
import { api, confirmDialog, dayGroups, debounce, empty, field, fmtLong, fmtStamp, greeting, h, icon, live, modal, passwordField, showFieldError, status, toast } from "./lib.js";
import { state, go, setUser, refreshUnread, paintBadges } from "./main.js";
import { apptCard, apptButtons, detailsDialog, proposalNote } from "./actions.js";

const head = (title, sub, ...right) => h("div", { class: "page-head" }, h("div", {}, h("h1", {}, title), sub ? h("p", { class: "muted" }, sub) : null), h("div", { class: "row wrap" }, ...right));

export function dashboard() {
  const u = state.user, student = u.role === "student";
  const root = h("div");
  const page = h("div", {}, head(`${greeting()}, ${u.name.replace(/^(dr|eng|prof)\.?\s+/i, "").split(" ")[0]}`, fmtLong(new Date().toISOString().slice(0, 10)),
    student ? h("a", { class: "btn btn-primary", href: "#/app/instructors" }, icon("search"), "Find an instructor") : h("a", { class: "btn btn-primary", href: "#/app/slots" }, icon("plus"), "Add a slot")), root);
  live(root, () => api("/stats"), (s, reload) => {
    const labels = student ? [["total", "Appointments"], ["pending", "Awaiting reply"], ["upcoming", "Confirmed"], ["completed", "Completed"], ["cancelled", "Cancelled or rejected"]]
      : [["available", "Open slots"], ["pending", "New requests"], ["upcoming", "Confirmed"], ["completed", "Completed"], ["cancelled", "Cancelled or rejected"]];
    const hot = student ? "pending" : "pending";
    const list = (items) => dayGroups(items, (a) => a.slot_date, (a) => apptCard(a, u.role, reload));
    return h("div", {},
      h("div", { class: "ledger" }, labels.map(([k, l]) => h("div", { class: s.counts[k] && k === hot ? "hot" : "" }, h("b", { class: "num" }, s.counts[k]), h("span", {}, l)))),
      s.action_items.length ? h("section", { class: "section" }, h("h2", {}, student ? "Needs your answer" : "Requests waiting for you"), list(s.action_items)) : null,
      student ? h("section", { class: "section" }, h("h2", {}, "Next appointment"), s.next ? list([s.next]) : empty("Nothing confirmed yet", "When an instructor confirms a request, it shows up here.", h("a", { class: "btn btn-primary", href: "#/app/instructors" }, "Find an instructor")))
        : h("section", { class: "section" }, h("h2", {}, "Today"), s.today.length ? list(s.today) : empty("Nothing today", "Confirmed appointments for today will show up here.")),
      h("section", { class: "section" }, h("h2", {}, "Recent requests"), s.recent.length ? list(s.recent) : empty("No requests yet", student ? "Your requests will appear here." : "Requests show up as soon as a student asks for one of your slots.")));
  });
  return page;
}

const TABS = [["all", "All"], ["pending", "Awaiting reply"], ["upcoming", "Upcoming"], ["completed", "Completed"], ["cancelled", "Cancelled or rejected"]];
export function appointments() {
  const u = state.user, student = u.role === "student";
  let tab = "all", q = "", order = "desc";
  const list = h("div");
  const chips = h("div", { class: "chips", role: "tablist" });
  const paint = () => chips.replaceChildren(...TABS.map(([k, l]) => h("button", { class: "chip", role: "tab", "aria-selected": String(tab === k), onclick: () => { tab = k; paint(); load(); } }, l)));
  const search = h("input", { class: "input", type: "search", placeholder: student ? "Search by instructor or reason" : "Search by student, ID or reason", "aria-label": "Search appointments", oninput: debounce((e) => { q = e.target.value; load(); }) });
  const sort = h("select", { class: "input", style: "width:auto", "aria-label": "Sort order", onchange: (e) => { order = e.target.value; load(); } }, h("option", { value: "desc" }, "Latest first"), h("option", { value: "asc" }, "Soonest first"));
  let reload = () => {};
  const load = () => {
    reload = live(list, async () => {
      const rows = await api(`/appointments?filter=${tab}&q=${encodeURIComponent(q)}`);
      return rows.sort((a, b) => (order === "asc" ? 1 : -1) * `${a.slot_date}${a.start_time}`.localeCompare(`${b.slot_date}${b.start_time}`));
    }, (rows, rl) => {
      if (!rows.length) return empty(q ? "No matches" : tab === "all" ? "No appointments yet" : "Nothing here", q ? "Try a different word." : student ? "Request a time with an instructor to see it here." : "Requests from students will appear here.", student && tab === "all" && !q ? h("a", { class: "btn btn-primary", href: "#/app/instructors" }, "Find an instructor") : null);
      return dayGroups(rows, (a) => a.slot_date, (a) => apptCard(a, u.role, rl, { details: (x) => detailsDialog(x, u.role, rl) }));
    });
  };
  paint(); load();
  return h("div", {}, head(student ? "My appointments" : "Appointments", null, sort), h("div", { class: "toolbar" }, h("div", { class: "search" }, icon("search"), search)), h("div", { style: "margin-bottom:1.4rem;overflow-x:auto" }, chips), list);
}

export function notifications() {
  const u = state.user;
  const root = h("div");
  const refresh = () => { run(); refreshUnread(); };
  const readAll = h("button", { class: "btn btn-ghost btn-sm", onclick: async () => { try { await api("/notifications/read-all", "POST"); refresh(); } catch (e) { toast(e.message, "err"); } } }, icon("checks"), "Mark all read");
  const clear = h("button", { class: "btn btn-ghost btn-sm", onclick: async () => {
    if (!(await confirmDialog("Delete read notifications?", "Unread ones stay. This can't be undone.", "Delete"))) return;
    try { const r = await api("/notifications", "DELETE"); toast(r.deleted ? `Deleted ${r.deleted}.` : "Nothing to delete."); refresh(); } catch (e) { toast(e.message, "err"); }
  } }, icon("trash"), "Delete read");
  const run = live(root, () => api("/notifications"), (items, reload) => {
    if (!items.length) return empty("You're all caught up", "New requests and replies show up here, and in your email.");
    return h("div", {}, items.map((n) => h("article", { class: "note" + (n.read ? "" : " unread") },
      h("div", { class: "row between", style: "align-items:flex-start" }, h("h3", { class: "row", style: "gap:.5rem" }, icon("bell"), n.title), h("div", { class: "row", style: "gap:.2rem" }, h("time", { class: "xs muted" }, fmtStamp(n.created_at)),
        h("button", { class: "icon-btn", style: "width:32px;height:32px;border:0", "aria-label": "Delete notification", onclick: async () => { try { await api(`/notifications/${n.id}`, "DELETE"); } catch (e) { toast(e.message, "err"); } refresh(); } }, icon("trash")))),
      h("p", { class: "body" }, n.body),
      n.appointment ? h("div", { style: "margin-top:.7rem" }, h("div", { class: "row xs muted" }, "Now:", status(n.appointment.status)), proposalNote(n.appointment, u.role), h("div", { class: "actions row wrap", style: "margin-top:.6rem" }, apptButtons(n.appointment, u.role, refresh))) : null,
      !n.read ? h("button", { class: "btn btn-quiet btn-sm", style: "margin-top:.4rem", onclick: async () => { try { await api(`/notifications/${n.id}/read`, "PATCH"); } catch {} refresh(); } }, "Mark as read") : null)));
  });
  return h("div", {}, head("Notifications", "Updates about your appointments.", readAll, clear), root);
}

export function profile() {
  const u = state.user, student = u.role === "student";
  const name = h("input", { class: "input", value: u.name, maxlength: "120", required: true });
  const uid = h("input", { class: "input", value: u.university_id || "", disabled: true });
  const dept = h("select", { class: "input" });
  api("/departments").then((ds) => dept.replaceChildren(...ds.map((d) => h("option", { value: d.id, selected: d.id === u.department_id }, d.name)))).catch(() => {});
  const fName = field("Full name", name, { name: "name" }), fUid = field("Student ID", uid, { hint: "from your email, can't be changed" }), fDept = field("Department", dept, { name: "department_id" });
  const email = h("input", { class: "input", value: u.email, disabled: true });
  const save = h("button", { class: "btn btn-primary" }, "Save changes");
  const fields = { name: fName, university_id: fUid, department_id: fDept };
  const form = h("form", { class: "panel stack", novalidate: true, onsubmit: async (e) => {
    e.preventDefault(); save.disabled = true;
    try { setUser(await api("/auth/me", "PUT", { name: name.value, ...(student ? {} : { department_id: Number(dept.value) }) })); toast("Profile saved."); go("/app/profile"); location.reload(); }
    catch (err) { showFieldError(fields, err); } finally { save.disabled = false; }
  } }, h("h2", {}, "Your details"), fName,
    field("University email", email, { hint: "can't be changed" }), h("p", { class: "muted small" }, `Your email domain makes you ${student ? "a student" : "an instructor"}.`),
    student ? fUid : fDept, save);

  const cur = h("input", { class: "input", type: "password", autocomplete: "current-password" });
  const fCur = field("Current password", cur, { name: "current" });
  const pw = passwordField({ label: "New password", name: "newpw", ctx: () => ({ name: u.name, email: u.email }) });
  const change = h("button", { class: "btn btn-primary" }, "Change password");
  const pwForm = h("form", { class: "panel stack", novalidate: true, onsubmit: async (e) => {
    e.preventDefault();
    if (!pw.ok()) return pw.setError("Your new password doesn't meet all the rules yet.");
    change.disabled = true;
    try { await api("/auth/password", "POST", { current: cur.value, new: pw.input.value }); toast("Password changed."); cur.value = ""; pw.input.value = ""; pw.update(); }
    catch (err) { showFieldError({ current: fCur, new: pw }, err); } finally { change.disabled = false; }
  } }, h("h2", {}, "Password"), fCur, pw, change);

  const danger = h("div", { class: "panel danger-zone stack" }, h("h2", {}, "Delete account"),
    h("p", { class: "muted" }, student ? "This removes your account and cancels your open requests. The slots you held become free again." : "This removes your account and all your slots. Students with open requests are told they were cancelled."),
    h("div", {}, h("button", { class: "btn btn-danger", onclick: () => {
      const p = h("input", { class: "input", type: "password", autocomplete: "current-password" });
      const f = field("Type your password to confirm", p, { name: "password" });
      const ok = h("button", { class: "btn btn-primary" }, "Delete my account");
      const m = modal("Delete your account?", h("div", { class: "stack" }, h("p", { class: "muted" }, "This can't be undone."), f), [h("button", { class: "btn btn-ghost", onclick: () => m.close() }, "Keep my account"), ok]);
      ok.onclick = async () => { ok.disabled = true; try { await api("/auth/me", "DELETE", { password: p.value }); m.close(); setUser(null); toast("Your account was deleted."); go("/"); } catch (e) { showFieldError({ password: f }, e); ok.disabled = false; } };
    } }, icon("trash"), "Delete my account")));

  const logout = h("button", { class: "btn btn-ghost", onclick: async () => { try { await api("/auth/logout", "POST"); } catch {} setUser(null); go("/"); } }, icon("out"), "Log out");
  return h("div", {}, head("Profile", null, logout), h("div", { class: "stack", style: "max-width:620px" }, form, pwForm, danger));
}
