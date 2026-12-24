// Small toolkit: element builder, icons, API calls, dialogs, toasts, formatting, password helpers.
// Everything that comes from the server is added as text (never as HTML), so it can't inject code.

export function h(tag, props, ...kids) {
  const el = document.createElement(tag);
  for (const [k, v] of Object.entries(props || {})) {
    if (v == null || v === false) continue;
    if (k === "class") el.className = v;
    else if (k.startsWith("on")) el.addEventListener(k.slice(2).toLowerCase(), v);
    else if (k === "value" || k === "checked" || k === "disabled" || k === "selected" || k === "min" || k === "max" || k === "minLength" || k === "maxLength") el[k] = v;
    else el.setAttribute(k, v === true ? "" : v);
  }
  add(el, kids);
  return el;
}
export function add(el, kids) {
  for (const k of kids.flat(Infinity)) {
    if (k == null || k === false) continue;
    el.append(k instanceof Node ? k : document.createTextNode(String(k)));
  }
  return el;
}
export const $ = (sel, root = document) => root.querySelector(sel);

// ---------- icons (24x24, drawn with strokes) ----------
const P = {
  home: "M3 11 12 3l9 8M5 10v10h14V10", grid: "M4 4h6v6H4zM14 4h6v6h-6zM4 14h6v6H4zM14 14h6v6h-6z",
  search: "M11 19a8 8 0 1 0 0-16 8 8 0 0 0 0 16zM21 21l-4.3-4.3", calendar: "M4 6h16v14H4zM4 10h16M8 3v4M16 3v4",
  calplus: "M4 6h16v14H4zM4 10h16M8 3v4M16 3v4M12 13v5M9.5 15.5h5", bell: "M6 16V11a6 6 0 1 1 12 0v5l2 2H4zM10 21h4",
  user: "M12 12a4 4 0 1 0 0-8 4 4 0 0 0 0 8zM4 21a8 8 0 0 1 16 0", plus: "M12 5v14M5 12h14", check: "m5 12 5 5 9-10",
  checks: "m2 13 4 4 7-9M12 16l1 1 9-11", x: "M6 6l12 12M18 6 6 18", clock: "M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18zM12 7v5l3 2",
  edit: "M4 20h4L19 9l-4-4L4 16zM13.5 6.5l4 4", trash: "M4 7h16M9 7V4h6v3M6 7l1 13h10l1-13M10 11v6M14 11v6",
  out: "M9 4H5v16h4M16 8l4 4-4 4M20 12H9", moon: "M20 14.5A8 8 0 1 1 9.5 4a6.5 6.5 0 0 0 10.5 10.5z",
  sun: "M12 16a4 4 0 1 0 0-8 4 4 0 0 0 0 8zM12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4",
  eye: "M2 12s4-7 10-7 10 7 10 7-4 7-10 7S2 12 2 12zM12 15a3 3 0 1 0 0-6 3 3 0 0 0 0 6z",
  eyeoff: "M3 3l18 18M10.6 6.1A9.7 9.7 0 0 1 12 6c6 0 10 6 10 6a17 17 0 0 1-3.2 3.7M6.6 6.7A17 17 0 0 0 2 12s4 7 10 7a9.6 9.6 0 0 0 4-.9M9.9 9.9a3 3 0 0 0 4.2 4.2",
  key: "M15 9a4 4 0 1 1-3.9 4.9L3 21v-3l2-1v-2h2l3.4-3.4A4 4 0 0 1 15 9z", wand: "M5 19 17 7l-2-2L3 17zM15 3v3M19 7h3M18 11l2 2M9 3l.7 1.8L11.5 5.5 9.7 6.2 9 8l-.7-1.8L6.5 5.5l1.8-.7z",
  mail: "M3 6h18v12H3zM3 7l9 6 9-6", shield: "M12 3l8 3v6c0 5-3.5 8-8 9-4.5-1-8-4-8-9V6z", left: "m15 5-7 7 7 7", right: "m9 5 7 7-7 7",
  list: "M8 6h13M8 12h13M8 18h13M3 6h.01M3 12h.01M3 18h.01", copy: "M9 9h11v11H9zM5 15V4h11", arrow: "M5 12h14M13 6l6 6-6 6",
  alert: "M12 8v5M12 17h.01M10.3 3.9 2.4 18a2 2 0 0 0 1.7 3h15.8a2 2 0 0 0 1.7-3L13.7 3.9a2 2 0 0 0-3.4 0z", info: "M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18zM12 11v5M12 8h.01",
  users: "M9 11a4 4 0 1 0 0-8 4 4 0 0 0 0 8zM2 21a7 7 0 0 1 14 0M17 4a4 4 0 0 1 0 7M22 21a7 7 0 0 0-4-6.3", more: "M5 12h.01M12 12h.01M19 12h.01",
};
export function icon(name, cls = "") {
  const s = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  s.setAttribute("viewBox", "0 0 24 24"); s.setAttribute("class", "i " + cls); s.setAttribute("aria-hidden", "true");
  const p = document.createElementNS("http://www.w3.org/2000/svg", "path");
  p.setAttribute("d", P[name] || P.info); s.append(p);
  return s;
}

// ---------- API ----------
export class ApiError extends Error { constructor(status, message, field) { super(message); this.status = status; this.field = field; } }
export async function api(path, method = "GET", body) {
  let res;
  try {
    res = await fetch("/api" + path, { method, credentials: "same-origin",
      headers: { "Content-Type": "application/json", "X-Requested-With": "officehours" }, body: body === undefined ? undefined : JSON.stringify(body) });
  } catch { throw new ApiError(0, "Can't reach the server. Is it still running in your terminal?"); }
  const data = await res.json().catch(() => null);
  if (!res.ok) {
    if (res.status === 401 && !path.startsWith("/auth/")) window.dispatchEvent(new Event("oh-logout"));
    throw new ApiError(res.status, data?.error || "Something went wrong. Try again.", data?.field);
  }
  return data;
}

// ---------- formatting ----------
export const hm = (t) => (t || "").slice(0, 5);
const D = (iso) => new Date(iso + "T00:00:00");
export const toIso = (d) => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
export const fmtDate = (iso) => D(iso).toLocaleDateString("en-GB", { weekday: "short", day: "numeric", month: "short" });
export const fmtLong = (iso) => D(iso).toLocaleDateString("en-GB", { weekday: "long", day: "numeric", month: "long" });
export const fmtStamp = (s) => new Date(s.replace(" ", "T")).toLocaleDateString("en-GB", { day: "numeric", month: "short", year: "numeric" });
export function dayName(iso) {
  const t = toIso(new Date()), tm = toIso(new Date(Date.now() + 864e5));
  return iso === t ? "Today" : iso === tm ? "Tomorrow" : fmtLong(iso);
}
export const initials = (n) => n.replace(/^(dr|eng|prof|mr|mrs|ms)\.?\s+/i, "").split(/\s+/).map((p) => p[0]).slice(0, 2).join("").toUpperCase();
export const variant = (id) => "v" + (id % 4);
export const greeting = () => { const hr = new Date().getHours(); return hr < 12 ? "Good morning" : hr < 18 ? "Good afternoon" : "Good evening"; };
export const STATUS_LABEL = { pending: "Awaiting reply", proposed: "New time proposed", confirmed: "Confirmed", completed: "Completed", rejected: "Rejected", cancelled: "Cancelled", available: "Open", booked: "Held" };
export const status = (s) => h("span", { class: "status", "data-s": s }, STATUS_LABEL[s] || s);

// ---------- toasts ----------
export function toast(msg, kind = "ok") {
  const t = h("div", { class: "toast" + (kind === "err" ? " bad" : ""), role: kind === "err" ? "alert" : "status" }, msg);
  $("#toasts").append(t);
  setTimeout(() => t.remove(), kind === "err" ? 6500 : 4200);
}

// ---------- dialogs ----------
export function modal(title, body, footer = [], { onClose } = {}) {
  const prev = document.activeElement;
  const close = () => { document.removeEventListener("keydown", esc); ov.remove(); onClose?.(); prev?.focus?.(); };
  const esc = (e) => e.key === "Escape" && close();
  const box = h("div", { class: "modal", role: "dialog", "aria-modal": "true", "aria-label": title },
    h("header", {}, h("h2", {}, title), h("button", { class: "icon-btn", "aria-label": "Close", onclick: close }, icon("x"))),
    body, footer.length ? h("footer", {}, footer) : null);
  const ov = h("div", { class: "overlay", onmousedown: (e) => e.target === ov && close() }, box);
  document.body.append(ov);
  document.addEventListener("keydown", esc);
  (box.querySelector("input,textarea,select") || box.querySelector("button"))?.focus();
  return { close, box };
}
export function confirmDialog(title, text, okLabel = "Confirm", cancelLabel = "Keep it") {
  return new Promise((res) => {
    let m;
    const done = (v) => () => { m.close(); res(v); };
    m = modal(title, h("p", { class: "muted" }, text), [h("button", { class: "btn btn-ghost", onclick: done(false) }, cancelLabel), h("button", { class: "btn btn-primary", onclick: done(true) }, okLabel)], { onClose: () => res(false) });
  });
}

// ---------- shared UI pieces ----------
export const skeleton = (n = 3) => h("div", { "aria-busy": "true" }, Array.from({ length: n }, () => h("div", { class: "skeleton" })));
export const empty = (title, hint, ...actions) => h("div", { class: "empty" }, h("div", { class: "ring" }, icon("clock")), h("h3", {}, title), hint && h("p", {}, hint), ...actions);
export const errorBox = (msg, retry) => h("div", { class: "empty" }, h("div", { class: "ring" }, icon("alert")), h("h3", {}, "That didn't load"), h("p", {}, msg), h("button", { class: "btn btn-ghost", onclick: retry }, "Try again"));

/** Fetch + render into a container; returns the reload function. */
export function live(root, fetcher, render, skel = 3) {
  let first = true;
  const run = async () => {
    if (first) root.replaceChildren(skeleton(skel));
    try {
      const data = await fetcher();
      if (!root.isConnected && !first) return;
      first = false;
      root.replaceChildren(render(data, run));
    } catch (e) { root.replaceChildren(errorBox(e.message, run)); }
  };
  run();
  return run;
}

export function field(label, input, { hint, name } = {}) {
  const err = h("div", { class: "err hide", role: "alert" });
  const w = h("label", { class: "field" }, h("span", { class: "lab" }, label, hint ? h("em", {}, hint) : null), input, err);
  w.setError = (m) => { err.textContent = m || ""; err.classList.toggle("hide", !m); input.setAttribute("aria-invalid", m ? "true" : "false"); };
  w.input = input; w.fname = name;
  return w;
}
/** Show a server error under the field it names, or as a toast. Returns true if it landed on a field. */
export function showFieldError(fields, e) {
  Object.values(fields).forEach((f) => f.setError(""));
  const f = e.field && fields[e.field];
  if (f) { f.setError(e.message); f.input.focus(); return true; }
  toast(e.message, "err");
  return false;
}
export const debounce = (fn, ms = 250) => { let t; return (...a) => { clearTimeout(t); t = setTimeout(() => fn(...a), ms); }; };

/** Group items by date, returning a timeline list with a heading per day. */
export function dayGroups(items, getDate, renderItem) {
  const out = []; let last = "";
  for (const it of items) {
    const d = getDate(it);
    if (d !== last) { out.push(h("li", { class: "day-label" }, h("h3", {}, dayName(d)), h("span", { class: "muted small" }, fmtDate(d)))); last = d; }
    out.push(renderItem(it));
  }
  return h("ul", { class: "rail" }, out);
}
export function railItem(start, end, state, ...body) {
  return h("li", { class: "rail-item", "data-s": state },
    h("div", { class: "rail-time num" }, h("b", {}, hm(start)), h("span", {}, "to " + hm(end))),
    h("div", { class: "rail-line" }),
    h("div", { class: "rail-body" }, ...body));
}

// ---------- password rules (the server runs the same checks) ----------
const COMMON = ["password", "passw0rd", "qwerty", "letmein", "welcome", "iloveyou", "admin", "123456", "abc123", "monkey", "dragon", "football", "university"];
const SEQ = ["0123", "1234", "2345", "3456", "4567", "5678", "6789", "abcd", "bcde", "cdef", "qwer", "asdf", "zxcv"];
export const RULES = [
  ["10 to 64 characters", (p) => p.length >= 10 && p.length <= 64],
  ["An uppercase letter", (p) => /[A-Z]/.test(p)],
  ["A lowercase letter", (p) => /[a-z]/.test(p)],
  ["A number", (p) => /\d/.test(p)],
  ["A symbol like ! @ # $", (p) => /[^A-Za-z0-9\s]/.test(p)],
  ["No spaces", (p) => !/\s/.test(p)],
  ["No easy patterns (1234, aaaa)", (p) => { const l = p.toLowerCase(); return !/(.)\1{3,}/.test(p) && !SEQ.some((s) => l.includes(s)) && !COMMON.some((c) => l.includes(c)); }],
  ["Nothing from your name or email", (p, c = {}) => {
    const l = p.toLowerCase();
    const parts = (c.name || "").toLowerCase().split(/[^a-z0-9]+/).filter((w) => w.length >= 3);
    const local = (c.email || "").split("@")[0].toLowerCase();
    if (local.length >= 3) parts.push(local);
    return !parts.some((w) => l.includes(w));
  }],
];
export const passwordOk = (p, ctx) => RULES.every(([, f]) => f(p, ctx));
function rnd(n) { const a = new Uint32Array(1), lim = Math.floor(2 ** 32 / n) * n; do crypto.getRandomValues(a); while (a[0] >= lim); return a[0] % n; }
export function suggestPassword(ctx) {
  const sets = ["ABCDEFGHJKLMNPQRSTUVWXYZ", "abcdefghijkmnopqrstuvwxyz", "23456789", "!@#$%&*?+="];
  const all = sets.join("");
  for (let t = 0; t < 200; t++) {
    const c = sets.map((s) => s[rnd(s.length)]);
    while (c.length < 16) c.push(all[rnd(all.length)]);
    for (let i = c.length - 1; i > 0; i--) { const j = rnd(i + 1); [c[i], c[j]] = [c[j], c[i]]; }
    const pw = c.join("");
    if (passwordOk(pw, ctx)) return pw;
  }
  return "Xk9!mQ4#vT7@pL2z";
}

/** Password input with show/hide, live checklist, strength bar and a "suggest" button. */
export function passwordField({ label = "Password", ctx = () => ({}), suggest = true, autocomplete = "new-password", name = "password" } = {}) {
  const input = h("input", { class: "input", type: "password", autocomplete, maxlength: "64", id: "pw-" + name, "aria-describedby": "rules-" + name });
  const eye = h("button", { type: "button", class: "eye", "aria-label": "Show password", onclick: () => { const s = input.type === "password"; input.type = s ? "text" : "password"; eye.replaceChildren(icon(s ? "eyeoff" : "eye")); eye.setAttribute("aria-label", s ? "Hide password" : "Show password"); } }, icon("eye"));
  const meter = h("div", { class: "meter", "data-level": "0", "aria-hidden": "true" }, h("i"), h("i"), h("i"), h("i"));
  const items = RULES.map(([t]) => h("li", {}, t));
  const rules = h("ul", { class: "rules", id: "rules-" + name }, items);
  const copyBtn = h("button", { type: "button", class: "btn btn-quiet btn-sm hide", onclick: async () => { try { await navigator.clipboard.writeText(input.value); toast("Password copied. Keep it somewhere safe."); } catch { input.select(); toast("Press Ctrl+C to copy it.", "ok"); } } }, icon("copy"), "Copy");
  const sug = suggest ? h("div", { class: "suggest" },
    h("button", { type: "button", class: "btn btn-ghost btn-sm", onclick: () => { input.value = suggestPassword(ctx()); input.type = "text"; eye.replaceChildren(icon("eyeoff")); update(); copyBtn.classList.remove("hide"); input.focus(); } }, icon("wand"), "Suggest a strong password"),
    copyBtn) : null;
  const update = () => {
    const p = input.value, c = ctx();
    let n = 0;
    RULES.forEach(([, f], i) => { const ok = p.length > 0 && f(p, c); items[i].classList.toggle("ok", ok); if (ok) n++; });
    meter.dataset.level = p.length === 0 ? 0 : n === RULES.length ? (p.length >= 14 ? 4 : 3) : n >= 6 ? 2 : 1;
  };
  input.addEventListener("input", update);
  const f = field(label, h("div", { class: "pw-wrap" }, input, eye));
  f.input = input;
  const node = h("div", {}, f, meter, rules, sug);
  node.setError = f.setError; node.input = input; node.update = update; node.ok = () => passwordOk(input.value, ctx());
  return node;
}

/** Six boxes for the PIN. Digits only, auto-advance, paste works. */
export function pinInput(onComplete) {
  const boxes = Array.from({ length: 6 }, (_, i) => h("input", { inputmode: "numeric", autocomplete: i === 0 ? "one-time-code" : "off", maxlength: "1", "aria-label": `Digit ${i + 1}` }));
  const wrap = h("div", { class: "pin" }, boxes);
  const value = () => boxes.map((b) => b.value).join("");
  const check = () => { if (value().length === 6) onComplete?.(value()); };
  boxes.forEach((b, i) => {
    b.addEventListener("input", () => { b.value = b.value.replace(/\D/g, "").slice(-1); if (b.value && boxes[i + 1]) boxes[i + 1].focus(); check(); });
    b.addEventListener("keydown", (e) => {
      if (e.key === "Backspace" && !b.value && boxes[i - 1]) { boxes[i - 1].focus(); boxes[i - 1].value = ""; }
      if (e.key === "ArrowLeft" && boxes[i - 1]) boxes[i - 1].focus();
      if (e.key === "ArrowRight" && boxes[i + 1]) boxes[i + 1].focus();
    });
    b.addEventListener("paste", (e) => {
      const d = (e.clipboardData.getData("text") || "").replace(/\D/g, "").slice(0, 6);
      if (!d) return;
      e.preventDefault();
      [...d].forEach((ch, k) => { boxes[k].value = ch; });
      boxes[Math.min(d.length, 5)].focus(); check();
    });
    b.addEventListener("focus", () => b.select());
  });
  wrap.value = value; wrap.focus = () => boxes[0].focus();
  wrap.clear = () => { boxes.forEach((b) => (b.value = "")); boxes[0].focus(); };
  wrap.shake = () => { wrap.classList.remove("shake"); void wrap.offsetWidth; wrap.classList.add("shake"); };
  return wrap;
}
