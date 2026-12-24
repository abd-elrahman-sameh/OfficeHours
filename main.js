// App start-up: session, hash router, page shell (top dock on laptop/tablet, tab bar on phones), theme, unread badge.
import { api, h, icon, toast, confirmDialog, initials, variant } from "./lib.js";

export const state = { user: null, config: null, unread: 0 };
const app = document.getElementById("app");

// ---------- theme ----------
export function themeButton() {
  const dark = () => document.documentElement.getAttribute("data-theme") === "dark";
  const b = h("button", { class: "icon-btn", "aria-label": "Switch theme", onclick: () => {
    const next = dark() ? "light" : "dark";
    if (next === "dark") document.documentElement.setAttribute("data-theme", "dark"); else document.documentElement.removeAttribute("data-theme");
    try { localStorage.setItem("oh_theme", next); } catch {}
    paint();
  } });
  const paint = () => { b.replaceChildren(icon(dark() ? "sun" : "moon")); b.title = dark() ? "Light mode" : "Dark mode"; };
  paint();
  return b;
}

export const logoMark = () => {
  const s = h("a", { class: "logo", href: state.user ? "#/app" : "#/" });
  const m = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  m.setAttribute("viewBox", "0 0 40 40"); m.setAttribute("class", "mark"); m.setAttribute("aria-hidden", "true");
  m.innerHTML = '<defs><linearGradient id="lg" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#7C3AED"/><stop offset="1" stop-color="#5B21B6"/></linearGradient></defs><path d="M20 2c11 0 18 7 18 18 0 12-9 18-19 18C8 38 2 30 2 20 2 9 9 2 20 2z" fill="url(#lg)"/><circle cx="20" cy="20" r="9.5" fill="none" stroke="#fff" stroke-width="3"/><path d="M20 14v6.5l4 2.5" stroke="#fff" stroke-width="3" fill="none" stroke-linecap="round"/><circle cx="31" cy="9" r="3.2" fill="#A78BFA"/>';
  s.append(m, "OfficeHours");
  return s;
};

export const go = (path) => { location.hash = "#" + path; };
export function setUser(u) { state.user = u; if (u) startPolling(); else stopPolling(); }

// ---------- unread badge ----------
let poll = null;
const badges = () => document.querySelectorAll("[data-badge]");
export function paintBadges() { badges().forEach((b) => { b.textContent = state.unread > 99 ? "99+" : state.unread; b.classList.toggle("hide", !state.unread); }); }
export async function refreshUnread(quiet = true) {
  if (!state.user) return;
  try {
    const { count } = await api("/notifications/unread-count");
    const more = count > state.unread;
    if (!quiet && more) toast("You have a new notification.");
    state.unread = count; paintBadges();
    // New news arrived: redraw the page you're on so lists and buttons are up to date (not while a dialog is open).
    if (more && !quiet && !document.querySelector(".overlay") && location.hash.startsWith("#/app")) render();
  } catch {}
}
function startPolling() { stopPolling(); refreshUnread(); poll = setInterval(() => refreshUnread(false), 20000); }
function stopPolling() { clearInterval(poll); poll = null; state.unread = 0; }

// ---------- shell ----------
function links() {
  const s = state.user.role === "student";
  return [["/app", "Dashboard", "grid"], s ? ["/app/instructors", "Instructors", "search"] : ["/app/slots", "My slots", "calplus"], ["/app/appointments", "Appointments", "calendar"], ["/app/notifications", "Alerts", "bell"], ["/app/profile", "Profile", "user"]];
}
async function logout() {
  try { await api("/auth/logout", "POST"); } catch {}
  setUser(null); go("/");
}
function shell(content, here) {
  const u = state.user, L = links();
  const link = (l, cls) => h("a", { href: "#" + l[0], "aria-current": here === l[0] ? "page" : null }, icon(l[2]), h("span", { class: cls }, l[1]), l[0] === "/app/notifications" ? h("span", { class: "badge-dot hide", "data-badge": true }) : null);
  const pop = h("div", { class: "menu-pop hide" },
    h("div", { class: "who" }, h("b", {}, u.name), h("span", { class: "muted small" }, u.email), h("div", { class: "xs muted" }, u.role === "student" ? "Student" : "Instructor" + (u.department ? ", " + u.department : ""))),
    h("a", { href: "#/app/profile" }, icon("user"), "My profile"),
    h("button", { onclick: async () => { if (await confirmDialog("Log out?", "You'll need your password to come back in.", "Log out", "Stay")) logout(); } }, icon("out"), "Log out"));
  const av = h("button", { class: "avatar", "aria-label": "Account menu", "aria-haspopup": "true", onclick: (e) => { e.stopPropagation(); pop.classList.toggle("hide"); } }, initials(u.name));
  document.addEventListener("click", () => pop.classList.add("hide"), { once: true });
  const top = h("header", { class: "topbar" }, logoMark(),
    h("nav", { class: "dock", "aria-label": "Main" }, L.slice(0, 4).map((l) => link(l, "lbl"))),
    h("div", { class: "top-actions" }, themeButton(), h("div", { class: "menu" }, av, pop)));
  const tabs = h("nav", { class: "tabbar", "aria-label": "Main" }, L.map((l) => link(l, "")));
  return h("div", {}, top, h("main", { class: "page", id: "main" }, content), tabs);
}

// ---------- router ----------
const routes = [
  [/^\/$/, "public", async () => (await import("./auth.js")).landing()],
  [/^\/login$/, "public", async () => (await import("./auth.js")).login()],
  [/^\/register$/, "public", async () => (await import("./auth.js")).register()],
  [/^\/app$/, "app", async () => (await import("./shared.js")).dashboard(), "/app"],
  [/^\/app\/instructors$/, "student", async () => (await import("./student.js")).discover(), "/app/instructors"],
  [/^\/app\/instructors\/(\d+)$/, "student", async (m) => (await import("./student.js")).instructorPage(Number(m[1])), "/app/instructors"],
  [/^\/app\/slots$/, "instructor", async () => (await import("./instructor.js")).slotsPage(), "/app/slots"],
  [/^\/app\/appointments$/, "app", async () => (await import("./shared.js")).appointments(), "/app/appointments"],
  [/^\/app\/notifications$/, "app", async () => (await import("./shared.js")).notifications(), "/app/notifications"],
  [/^\/app\/profile$/, "app", async () => (await import("./shared.js")).profile(), "/app/profile"],
];
let seq = 0;
async function render() {
  const my = ++seq;
  const path = (location.hash.slice(1) || "/").split("?")[0];
  const hit = routes.map((r) => [r, path.match(r[0])]).find(([, m]) => m);
  if (!hit) return mount(my, notFound());
  const [[, kind, view, here], m] = hit;
  if (kind === "public") { if (state.user && path !== "/") return go("/app"); return mount(my, await view(m)); }
  if (!state.user) return go("/login");
  if ((kind === "student" || kind === "instructor") && state.user.role !== kind) return go("/app");
  const node = await view(m);
  if (my === seq) { mount(my, shell(node, here)); paintBadges(); }
}
function mount(my, node) { if (my !== seq) return; app.replaceChildren(node); window.scrollTo(0, 0); document.getElementById("main")?.focus?.(); }
function notFound() {
  return h("div", { class: "auth-form", style: "min-height:100vh;text-align:center" }, h("div", {}, h("h1", {}, "Page not found"), h("p", { class: "muted", style: "margin:.8rem 0 1.5rem" }, "That address doesn't lead anywhere."), h("a", { class: "btn btn-primary", href: "#/" }, "Back to OfficeHours")));
}

window.addEventListener("hashchange", render);
window.addEventListener("oh-logout", () => { if (state.user) { setUser(null); toast("Your session ended. Please log in again.", "err"); go("/login"); } });
document.addEventListener("visibilitychange", () => document.visibilityState === "visible" && refreshUnread());

(async function start() {
  try { state.config = await api("/config"); } catch { app.append(h("p", { style: "padding:2rem" }, "Can't reach the server. Start it with: python run.py")); return; }
  try { setUser((await api("/session")).user); } catch { state.user = null; }
  render();
})();
