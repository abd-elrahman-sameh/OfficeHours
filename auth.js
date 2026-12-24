// Landing page, log in, and the two-step sign-up (details -> emailed PIN).
import { api, field, h, icon, passwordField, pinInput, showFieldError, toast, debounce } from "./lib.js";
import { state, go, logoMark, themeButton, setUser } from "./main.js";

const dial = () => {
  let ticks = "";
  for (let i = 0; i < 60; i++) {
    const a = (i * 6 * Math.PI) / 180, big = i % 5 === 0, r1 = big ? 206 : 214, r2 = 224;
    ticks += `<line x1="${250 + r1 * Math.sin(a)}" y1="${250 - r1 * Math.cos(a)}" x2="${250 + r2 * Math.sin(a)}" y2="${250 - r2 * Math.cos(a)}" stroke="var(--ink)" stroke-opacity="${big ? .8 : .25}" stroke-width="${big ? 3 : 1.5}" stroke-linecap="round"/>`;
  }
  const arc = (a0, a1, r) => { const p = (a) => [250 + r * Math.sin((a * Math.PI) / 180), 250 - r * Math.cos((a * Math.PI) / 180)]; const [x0, y0] = p(a0), [x1, y1] = p(a1); return `M${x0} ${y0} A${r} ${r} 0 ${a1 - a0 > 180 ? 1 : 0} 1 ${x1} ${y1}`; };
  const wrap = h("div", { class: "dial-wrap", "aria-hidden": "true" });
  wrap.innerHTML = `<svg viewBox="0 0 500 500"><defs><linearGradient id="g1" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#7C3AED"/><stop offset="1" stop-color="#A78BFA"/></linearGradient></defs>
    <circle cx="250" cy="250" r="244" fill="var(--surface)" stroke="var(--line)" stroke-width="2"/>${ticks}
    <path d="${arc(20, 112, 176)}" stroke="url(#g1)" stroke-width="30" stroke-linecap="round" fill="none"/>
    <path d="${arc(150, 205, 176)}" stroke="var(--ink)" stroke-width="30" stroke-linecap="round" fill="none"/>
    <path d="${arc(240, 285, 176)}" stroke="var(--soft)" stroke-opacity=".45" stroke-width="30" stroke-linecap="round" fill="none"/>
    <circle cx="250" cy="250" r="128" fill="none" stroke="var(--line)" stroke-dasharray="3 9" stroke-width="2"/>
    <g class="sweep"><line x1="250" y1="128" x2="250" y2="62" stroke="var(--brand)" stroke-width="4" stroke-linecap="round"/><circle cx="250" cy="58" r="9" fill="var(--brand)"/></g>
    <text x="250" y="262" text-anchor="middle" font-family="Bricolage Grotesque, Segoe UI, sans-serif" font-weight="800" font-size="64" letter-spacing="-3" fill="var(--ink)">10:00</text>
    <text x="250" y="292" text-anchor="middle" font-family="Instrument Sans, Segoe UI, sans-serif" font-size="17" fill="var(--muted)">until 10:45</text>
    <circle cx="250" cy="250" r="7" fill="var(--ink)"/></svg>`;
  const chip = (cls, title, sub, s) => h("div", { class: "float-chip " + cls }, h("span", { class: "status", "data-s": s }, ""), h("span", {}, title, h("small", {}, sub)));
  wrap.append(chip("a", "Dr. Layla Hassan", "Computer Science", "confirmed"), chip("b", "Request sent", "Waiting for a reply", "pending"), chip("c", "New time proposed", "Tue at 14:00", "proposed"));
  wrap.querySelectorAll(".float-chip .status").forEach((s) => { s.style.minWidth = "10px"; s.style.padding = "5px"; s.style.borderRadius = "50%"; });
  return wrap;
};

export function landing() {
  const u = state.user;
  return h("div", {},
    h("header", { class: "land-top" }, logoMark(),
      h("nav", { class: "row" }, themeButton(), u ? h("a", { class: "btn btn-primary", href: "#/app" }, "Open my dashboard") : [h("a", { class: "btn btn-ghost", href: "#/login" }, "Log in"), h("a", { class: "btn btn-primary", href: "#/register" }, "Create account")])),
    h("section", { class: "hero" },
      h("div", {}, h("h1", {}, "Office hours,", h("span", {}, "booked in a minute.")),
        h("p", { class: "lead" }, "Pick a time your instructor has opened, say what you need, and get a confirmed answer by email."),
        h("div", { class: "cta" }, u ? h("a", { class: "btn btn-primary", href: "#/app" }, "Open my dashboard") : [h("a", { class: "btn btn-primary", href: "#/register" }, "Create your account", icon("arrow")), h("a", { class: "btn btn-ghost", href: "#/login" }, "I already have one")])),
      dial()),
    h("section", { class: "steps" },
      h("div", {}, h("b", {}, "Instructors open time"), h("p", {}, "Add the hours you are free. Students only see slots that are really open.")),
      h("div", {}, h("b", {}, "Students ask for a slot"), h("p", {}, "Choose a time and write what you need help with. The slot is held for you.")),
      h("div", {}, h("b", {}, "A person decides"), h("p", {}, "The instructor confirms, suggests another time, or declines. Everyone gets an email."))));
}

function frame(title, sub, body, foot) {
  return h("div", { class: "auth" },
    h("aside", { class: "auth-art" }, logoMark(), h("div", {}, h("h2", {}, "Less waiting in hallways."), h("p", {}, "Open slots, clear answers, and a confirmation in your inbox.")), h("span")),
    h("main", { class: "auth-form" }, h("div", { class: "auth-card" },
      h("div", { class: "row between", style: "margin-bottom:1.4rem" }, h("a", { class: "btn btn-quiet btn-sm", href: "#/" }, icon("left"), "Home"), themeButton()),
      h("h1", {}, title), sub && h("p", { class: "muted", style: "margin-top:.5rem" }, sub), h("div", { style: "margin-top:1.5rem" }, body), h("p", { class: "muted small", style: "margin-top:1.5rem;text-align:center" }, foot))));
}

export function login() {
  const email = h("input", { class: "input", type: "email", autocomplete: "email", required: true, placeholder: "Your university email" });
  const pw = h("input", { class: "input", type: "password", autocomplete: "current-password", required: true });
  const fEmail = field("University email", email, { name: "email" }), fPw = field("Password", pw, { name: "password" });
  const btn = h("button", { class: "btn btn-primary btn-block" }, "Log in");
  const form = h("form", { class: "stack", novalidate: true, onsubmit: async (e) => {
    e.preventDefault(); fEmail.setError(""); fPw.setError("");
    btn.disabled = true; btn.textContent = "Logging in...";
    try { setUser(await api("/auth/login", "POST", { email: email.value, password: pw.value })); go("/app"); }
    catch (err) { showFieldError({ email: fEmail, password: fPw }, err.status === 401 ? Object.assign(err, { field: "password" }) : err); }
    finally { btn.disabled = false; btn.textContent = "Log in"; }
  } }, fEmail, fPw, btn);
  return frame("Welcome back", "Log in with your university email.", form, h("span", {}, "New here? ", h("a", { href: "#/register" }, "Create an account")));
}

export function register() {
  const cfg = state.config;
  let departments = [];
  api("/departments").then((d) => { departments = d; fillDepts(); }).catch(() => {});

  const root = h("div");
  const name = h("input", { class: "input", autocomplete: "name", required: true, maxlength: "120", placeholder: "Your full name" });
  const email = h("input", { class: "input", type: "email", autocomplete: "email", required: true, placeholder: "firstname.middlename@"+""+(state.config?.domains?.[0]||"") });
  const dept = h("select", { class: "input" });
  const chip = h("div", { style: "margin-top:.55rem;min-height:30px" });
  const fName = field("Full name", name, { name: "name" }), fEmail = field("University email", email, { name: "email" });
  const fDept = field("Department", dept, { name: "department_id" });
  const roleBox = h("div", { class: "stack" });
  const pw = passwordField({ ctx: () => ({ name: name.value, email: email.value }) });
  const fields = { name: fName, email: fEmail, department_id: fDept, password: pw };
  let role = null;

  function fillDepts() {
    dept.replaceChildren(h("option", { value: "" }, "Choose your department"), ...departments.map((d) => h("option", { value: d.id }, d.name)));
  }
  fillDepts();

  // Same rule as the server: same university domain; a name ending in the student ID = student, names only = instructor.
  function classify(v) {
    const at = v.lastIndexOf("@");
    if (at < 1) return { kind: null };
    const local = v.slice(0, at), dom = v.slice(at + 1);
    if (!dom) return { kind: null };
    if (!cfg.domains.includes(dom)) return { kind: "none" };
    const m = local.match(/^[a-z]+(?:[._-][a-z]+)*\.(\d{8})$/);
    if (m) return { kind: "student", id: m[1] };
    return /^[a-z]+(?:[._-][a-z]+)*$/.test(local) ? { kind: "instructor" } : { kind: "none" };
  }
  function detect() {
    const c = classify(email.value.trim().toLowerCase()), next = c.kind;
    const key = next + (c.id || "");
    if (key !== role) {
      role = key;
      const d = cfg.domains[0];
      chip.replaceChildren(next === "student" ? h("span", { class: "role-chip" }, h("span", { class: "dot" }, icon("check")), "Student account, ID " + c.id)
        : next === "instructor" ? h("span", { class: "role-chip" }, h("span", { class: "dot" }, icon("check")), "Instructor account")
        : next === "none" ? h("div", { class: "err" }, `Use your university email. Students: firstname.middlename.studentid@${d} (the student ID has 8 digits). Instructors: firstname.middlename@${d}.`) : "");
      roleBox.replaceChildren(...(next === "instructor" ? [fDept] : []));
    }
    pw.update();
  }
  email.addEventListener("input", detect);
  name.addEventListener("input", () => pw.update());

  const submit = h("button", { class: "btn btn-primary btn-block" }, "Send my PIN", icon("mail"));
  const step1 = h("form", { class: "stack", novalidate: true, onsubmit: async (e) => {
    e.preventDefault();
    Object.values(fields).forEach((f) => f.setError(""));
    detect();
    const kind = classify(email.value.trim().toLowerCase()).kind;
    if (kind === null || kind === "none") return fEmail.setError("Enter your university email address, like firstname.middlename@" + cfg.domains[0]);
    if (kind === "instructor" && !dept.value) return fDept.setError("Choose your department from the list.");
    if (!pw.ok()) { pw.setError("Your password doesn't meet all the rules yet."); return pw.input.focus(); }
    submit.disabled = true;
    const body = { name: name.value, email: email.value, password: pw.input.value, ...(kind === "instructor" ? { department_id: Number(dept.value) } : {}) };
    try { const r = await api("/auth/register/start", "POST", body); showPin(r, body.email.trim().toLowerCase()); }
    catch (err) { showFieldError(fields, err); }
    finally { submit.disabled = false; }
  } }, fName, h("div", {}, fEmail, chip), roleBox, pw, submit);

  function showPin(info, addr) {
    const msg = h("div", { class: "err hide", role: "alert" });
    const create = h("button", { class: "btn btn-primary btn-block" }, "Create my account");
    const verify = async (v) => {
      create.disabled = true; msg.classList.add("hide");
      try { setUser(await api("/auth/register/verify", "POST", { email: addr, pin: v })); toast("Welcome to OfficeHours!"); go("/app"); }
      catch (err) {
        if (err.field === "pin") { msg.textContent = err.message; msg.classList.remove("hide"); pins.shake(); pins.clear(); }
        else { toast(err.message, "err"); back(); }
      } finally { create.disabled = false; }
    };
    const pins = pinInput((v) => verify(v));
    create.addEventListener("click", () => (pins.value().length === 6 ? verify(pins.value()) : (msg.textContent = "Type all 6 digits.", msg.classList.remove("hide"))));
    const back = async () => { try { await api("/auth/register/cancel", "POST", { email: addr }); } catch {} root.replaceChildren(step1Frame); };
    const mins = cfg.pin_minutes;
    const view = h("div", { class: "stack" },
      h("div", { class: "steps-dots" }, h("i", { class: "on" }), h("i", { class: "on" })),
      h("p", {}, "We sent a 6-digit PIN to ", h("b", {}, addr), `. It works for ${mins} minutes and it will not change.`),
      info.already_sent ? h("p", { class: "pin-note" }, "You already have a PIN for this email, so we did not send another one. Use the one in your inbox.") : null,
      info.demo_mode ? h("p", { class: "pin-note" }, h("b", {}, "Demo mode: "), "no email server is set up yet, so the PIN is printed in the terminal window where you started the website.") : null,
      pins, msg, create,
      h("button", { class: "btn btn-quiet btn-block", onclick: back }, icon("left"), "Start over with a different email"));
    root.replaceChildren(frame("Check your email", null, view, h("span", {}, "Didn't get it? Look in spam, or start over.")));
    pins.focus();
  }
  const step1Frame = frame("Create your account", "Your university email tells us if you are a student or an instructor.", h("div", {}, h("div", { class: "steps-dots" }, h("i", { class: "on" }), h("i")), step1), h("span", {}, "Already registered? ", h("a", { href: "#/login" }, "Log in")));
  root.append(step1Frame);
  return root;
}
