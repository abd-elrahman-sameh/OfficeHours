// Student pages: search instructors, see open times, request an appointment.
import { api, ApiError, debounce, empty, field, fmtDate, fmtLong, h, hm, icon, initials, live, modal, toast, toIso, variant } from "./lib.js";
import { go } from "./main.js";

export function discover() {
  let q = "", dept = "", sort = "name", page = 1;
  const PAGE = 12, list = h("div"), pager = h("div", { class: "pager" });
  const search = h("input", { class: "input", type: "search", placeholder: "Search instructors", "aria-label": "Search instructors by name or department", oninput: debounce((e) => { q = e.target.value; page = 1; load(); }) });
  const deptSel = h("select", { class: "input", style: "width:auto", "aria-label": "Department", onchange: (e) => { dept = e.target.value; page = 1; load(); } }, h("option", { value: "" }, "All departments"));
  api("/departments").then((ds) => ds.forEach((d) => deptSel.append(h("option", { value: d.id }, d.name)))).catch(() => {});
  const sortSel = h("select", { class: "input", style: "width:auto", "aria-label": "Sort", onchange: (e) => { sort = e.target.value; page = 1; load(); } }, h("option", { value: "name" }, "Sort by name"), h("option", { value: "slots" }, "Most availability"));
  const card = (i) => h("a", { class: "person", href: "#/app/instructors/" + i.id },
    h("span", { class: "blob " + variant(i.id) }, initials(i.name)),
    h("span", { class: "grow" }, h("b", { style: "display:block;overflow:hidden;text-overflow:ellipsis" }, i.name), h("span", { class: "muted small", style: "display:block" }, i.department || ""),
      h("span", { class: "dots" }, ...Array.from({ length: 5 }, (_, k) => h("i", { class: k < Math.min(5, i.available_slots) ? "" : "off" })), h("span", {}, i.available_slots ? `${i.available_slots} open` : "No open times"))));
  const load = () => live(list, () => api(`/instructors?${new URLSearchParams({ q, department_id: dept, sort, page, page_size: PAGE })}`), (r) => {
    const pages = Math.max(1, Math.ceil(r.total / PAGE));
    pager.replaceChildren(...(pages > 1 ? [h("button", { class: "btn btn-ghost btn-sm", disabled: page <= 1, onclick: () => { page--; load(); } }, icon("left"), "Previous"), h("span", { class: "small muted" }, `Page ${page} of ${pages}`), h("button", { class: "btn btn-ghost btn-sm", disabled: page >= pages, onclick: () => { page++; load(); } }, "Next", icon("right"))] : []));
    return r.items.length ? h("div", { class: "grid" }, r.items.map(card)) : empty("No instructors match", "Try another name or choose All departments.");
  });
  load();
  return h("div", {}, h("div", { class: "page-head" }, h("div", {}, h("h1", {}, "Find an instructor"), h("p", { class: "muted" }, "Choose someone to see their open times."))),
    h("div", { class: "toolbar" }, h("div", { class: "search" }, icon("search"), search), deptSel, sortSel), list, pager);
}

export function instructorPage(id) {
  let date = "";
  const head = h("div"), times = h("div"), strip = h("div");
  let inst = null, allSlots = [];
  live(head, () => api(`/instructors/${id}`), (i) => {
    inst = i;
    return h("div", {}, h("a", { class: "btn btn-quiet btn-sm", href: "#/app/instructors" }, icon("left"), "All instructors"),
      h("div", { class: "row", style: "margin-top:1rem;gap:1.2rem" }, h("span", { class: "blob xl " + variant(i.id) }, initials(i.name)), h("div", {}, h("h1", {}, i.name), h("p", { class: "muted", style: "margin-top:.4rem" }, i.department || ""))));
  }, 1);
  const paint = () => {
    const days = [...new Set(allSlots.map((s) => s.slot_date))];
    strip.replaceChildren(...(days.length ? [h("div", { class: "datestrip", role: "group", "aria-label": "Choose a day" },
      h("button", { "aria-pressed": String(!date), onclick: () => { date = ""; paint(); } }, h("small", {}, "Every"), h("b", {}, "day")),
      days.map((d) => { const dt = new Date(d + "T00:00:00"); return h("button", { "aria-pressed": String(date === d), onclick: () => { date = d; paint(); } }, h("small", {}, dt.toLocaleDateString("en-GB", { weekday: "short" })), h("b", {}, dt.getDate()), h("small", {}, dt.toLocaleDateString("en-GB", { month: "short" }))); }))] : []));
    const shown = allSlots.filter((s) => !date || s.slot_date === date);
    const byDay = {}; shown.forEach((s) => (byDay[s.slot_date] ||= []).push(s));
    times.replaceChildren(...(Object.keys(byDay).length ? Object.entries(byDay).map(([d, ss]) => h("section", { style: "margin-top:1.4rem" }, h("h3", { style: "margin-bottom:.7rem" }, fmtLong(d)),
      h("div", { class: "times" }, ss.map((s) => h("button", { class: "time-btn", onclick: () => book(s) }, hm(s.start_time), h("small", {}, "until " + hm(s.end_time))))))) : [empty("Nothing open", "This instructor hasn't opened any times yet. Check again soon.")]));
  };
  const reloadSlots = () => live(times, () => api(`/instructors/${id}/slots`), (s) => { allSlots = s; if (date && !s.some((x) => x.slot_date === date)) date = ""; queueMicrotask(paint); return h("div"); }, 2);
  reloadSlots();
  function book(slot) {
    let step = "reason", reason = "";
    const body = h("div", { class: "stack" });
    const ta = h("textarea", { class: "input", maxlength: "1000", placeholder: "For example: I'm stuck on question 3 of assignment 2." });
    const f = field("What do you need help with?", ta, { hint: "5 to 1000 characters" });
    const next = h("button", { class: "btn btn-primary" }, "Review request");
    const back = h("button", { class: "btn btn-ghost" }, "Cancel");
    const m = modal("Request an appointment", body, [back, next]);
    const when = h("p", { class: "quote" }, h("b", {}, inst?.name || ""), h("br"), fmtLong(slot.slot_date) + ", " + hm(slot.start_time) + " to " + hm(slot.end_time));
    const showReason = () => { step = "reason"; body.replaceChildren(when, f); back.textContent = "Cancel"; next.textContent = "Review request"; ta.value = reason; ta.focus(); };
    const showReview = () => { step = "review"; body.replaceChildren(when, h("p", { class: "muted small" }, "Your message"), h("p", { class: "quote" }, reason), h("p", { class: "muted small" }, "The slot is held for you while the instructor decides.")); back.textContent = "Edit reason"; next.textContent = "Send request"; };
    back.onclick = () => (step === "review" ? showReason() : m.close());
    next.onclick = async () => {
      if (step === "reason") { reason = ta.value.trim(); if (reason.length < 5) return f.setError("Write at least 5 characters."); f.setError(""); return showReview(); }
      next.disabled = true;
      try { await api("/appointments", "POST", { slot_id: slot.id, reason }); toast("Request sent. Waiting for the instructor."); m.close(); go("/app/appointments"); }
      catch (e) { toast(e.message, "err"); if (e instanceof ApiError && e.status === 409) { m.close(); reloadSlots(); } next.disabled = false; }
    };
    showReason();
  }
  return h("div", {}, head, h("h2", { style: "margin-top:2rem" }, "Open times"), strip, times);
}
