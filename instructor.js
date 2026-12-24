// Instructor page: create, read, update and delete time slots.
import { api, confirmDialog, dayGroups, empty, field, fmtDate, h, hm, icon, live, modal, railItem, showFieldError, status, toast, toIso } from "./lib.js";

const FILTERS = [["all", "All"], ["available", "Open"], ["booked", "Held"], ["completed", "Completed"]];
const monday = (d) => { const x = new Date(d); x.setHours(0, 0, 0, 0); x.setDate(x.getDate() - ((x.getDay() + 6) % 7)); return x; };
const shown = (s) => s.appointment?.status || s.status;

export function slotsPage() {
  let filter = "all", view = "list", week = monday(new Date());
  const area = h("div"), chips = h("div", { class: "chips", role: "tablist" }), seg = h("div", { class: "seg" });
  let all = [], reload = () => {};

  const del = async (s) => {
    if (!(await confirmDialog("Delete this slot?", "Students will no longer see it. This can't be undone.", "Delete slot", "Keep it"))) return;
    try { await api(`/slots/${s.id}`, "DELETE"); toast("Slot deleted."); } catch (e) { toast(e.message, "err"); }
    reload();
  };
  const paintBar = () => {
    chips.replaceChildren(...FILTERS.map(([k, l]) => h("button", { class: "chip", role: "tab", "aria-selected": String(filter === k), onclick: () => { filter = k; paintBar(); paint(); } }, l)));
    seg.replaceChildren(...["list", "week"].map((v) => h("button", { "aria-pressed": String(view === v), onclick: () => { view = v; paintBar(); paint(); } }, v === "list" ? "List" : "Week")));
  };
  const card = (s) => railItem(s.start_time, s.end_time, shown(s) === "available" ? "available" : shown(s),
    h("div", { class: "rail-card" },
      h("div", { class: "title" }, h("b", {}, fmtDate(s.slot_date)), status(shown(s))),
      s.appointment ? h("p", { class: "small", style: "margin-top:.3rem" }, s.appointment.student_name + (s.appointment.student_university_id ? ", ID " + s.appointment.student_university_id : "")) : null,
      s.appointment ? h("p", { class: "reason muted small" }, s.appointment.reason) : null,
      h("div", { class: "actions" },
        s.status === "available" ? [h("button", { class: "btn btn-sm btn-ghost", onclick: () => slotDialog(s, reload) }, icon("edit"), "Edit"), h("button", { class: "btn btn-sm btn-danger", onclick: () => del(s) }, icon("trash"), "Delete")] : null,
        s.status === "completed" ? h("button", { class: "btn btn-sm btn-quiet", onclick: () => del(s) }, icon("trash"), "Delete") : null,
        s.appointment && s.status !== "completed" ? h("a", { class: "btn btn-sm btn-ghost", href: "#/app/appointments" }, "Manage appointment") : null)));
  const paint = () => {
    const rows = all.filter((s) => filter === "all" || s.status === filter);
    if (view === "list") {
      area.replaceChildren(rows.length ? dayGroups(rows, (s) => s.slot_date, card) : empty(filter === "all" ? "No slots yet" : "Nothing in this view", "Add a time and students can ask for it.", h("button", { class: "btn btn-primary", onclick: () => slotDialog(null, reload) }, icon("plus"), "Add your first slot")));
      return;
    }
    const days = Array.from({ length: 7 }, (_, i) => { const d = new Date(week); d.setDate(d.getDate() + i); return d; });
    const shift = (n) => { week = new Date(week.getTime() + n * 7 * 864e5); paint(); };
    area.replaceChildren(h("div", { class: "row between", style: "margin-bottom:.8rem" }, h("button", { class: "icon-btn", "aria-label": "Previous week", onclick: () => shift(-1) }, icon("left")), h("b", {}, fmtDate(toIso(days[0])) + " to " + fmtDate(toIso(days[6]))), h("button", { class: "icon-btn", "aria-label": "Next week", onclick: () => shift(1) }, icon("right"))),
      h("div", { class: "scroll-x" }, h("div", { class: "week" }, days.map((d) => { const iso = toIso(d); return h("div", { class: "col" + (iso === toIso(new Date()) ? " today" : "") }, h("h4", {}, d.toLocaleDateString("en-GB", { weekday: "short", day: "numeric" })),
        rows.filter((s) => s.slot_date === iso).map((s) => h("button", { class: "wchip", "data-s": shown(s), title: s.appointment?.student_name || "", onclick: () => s.status === "available" && slotDialog(s, reload) }, hm(s.start_time) + " to " + hm(s.end_time), h("br"), STATUS_SHORT[shown(s)] || shown(s)))); }))));
  };
  const STATUS_SHORT = { available: "Open", booked: "Held", pending: "Awaiting reply", proposed: "Proposed", confirmed: "Confirmed", completed: "Completed" };
  reload = live(area, () => api("/slots/mine"), (data) => { all = data; queueMicrotask(paint); return h("div"); });
  paintBar();
  return h("div", {}, h("div", { class: "page-head" }, h("div", {}, h("h1", {}, "My slots"), h("p", { class: "muted" }, "The times students can ask for.")),
    h("button", { class: "btn btn-primary", onclick: () => slotDialog(null, reload) }, icon("plus"), "Add slot")),
    h("div", { class: "toolbar between" }, chips, seg), area);
}

function slotDialog(slot, done) {
  const date = h("input", { class: "input", type: "date", min: toIso(new Date()), value: slot?.slot_date || "", required: true });
  const start = h("input", { class: "input", type: "time", value: slot ? hm(slot.start_time) : "", required: true });
  const end = h("input", { class: "input", type: "time", value: slot ? hm(slot.end_time) : "", required: true });
  const f = { slot_date: field("Date", date), start_time: field("Start", start), end_time: field("End", end) };
  const save = h("button", { class: "btn btn-primary" }, slot ? "Save changes" : "Add slot");
  const m = modal(slot ? "Edit slot" : "Add a slot", h("div", { class: "stack" }, f.slot_date, h("div", { style: "display:grid;grid-template-columns:1fr 1fr;gap:.8rem" }, f.start_time, f.end_time), h("p", { class: "muted small" }, "Slots last between 10 minutes and 4 hours. They can't overlap.")),
    [h("button", { class: "btn btn-ghost", onclick: () => m.close() }, "Close"), save]);
  save.onclick = async () => {
    save.disabled = true;
    try { await api(slot ? `/slots/${slot.id}` : "/slots", slot ? "PUT" : "POST", { slot_date: date.value, start_time: start.value, end_time: end.value }); toast(slot ? "Slot updated." : "Slot added."); m.close(); done(); }
    catch (e) { showFieldError(f, e); save.disabled = false; }
  };
}
