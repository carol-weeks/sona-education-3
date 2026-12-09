// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (C) 2026 Sona Education 3 contributors
// Sona Education 3 for Android and Windows. Same tests as the Linux version.
"use strict";
const $ = id => document.getElementById(id);
const native = window.AppNative || null;
const TIMES = [[0, "No time limit"], [1, "Standard time"], [1.5, "Time and a half"], [2, "Double time"]];

// ---- Saving -------------------------------------------------------------
const store = {
  get(k, d) { try { const v = localStorage.getItem(k); return v === null ? d : JSON.parse(v); } catch (e) { return d; } },
  set(k, v) { try { localStorage.setItem(k, JSON.stringify(v)); } catch (e) { tell("Could not save. The storage for this app may be full."); } }
};
const readerOn = () => !!(native && native.isScreenReaderOn && native.isScreenReaderOn());
const newUser = () => ({ settings: { speech: null, rate: 1, size: "", theme: "", time: 0 }, quizzes: {}, unfinished: {} });
// users: [{ name, salt, hash }]. Without a password there is no salt or hash.
let users = store.get("users", []), user = null, me = newUser();
function loadUser(name) {
  user = name;
  const d = newUser(), s = name ? store.get("user:" + name, {}) : {};
  me = { ...d, ...s, settings: { ...d.settings, ...(s.settings || {}) } };
  if (name) store.set("last", name);
  applyLooks();
}
const save = () => { if (user) store.set("user:" + user, me); };
// Keep the best score, and forget the place in the section, which is now done.
function record(name, score, total) {
  const pct = Math.round(100 * score / total), old = me.quizzes[name], tries = (old ? old.tries || 0 : 0) + 1;
  me.quizzes[name] = !old || pct >= old.percent ? { score, total, percent: pct, tries } : { ...old, tries };
  delete me.unfinished[name]; save();
}
function applyLooks() {
  document.body.className = me.settings.theme;
  document.documentElement.className = me.settings.size;
}
// A convenience lock for shared devices: only a salted hash is stored.
const hex = b => [...new Uint8Array(b)].map(x => x.toString(16).padStart(2, "0")).join("");
async function hashOf(password, salt) {
  const enc = new TextEncoder(), key = await crypto.subtle.importKey("raw", enc.encode(password), "PBKDF2", false, ["deriveBits"]);
  return hex(await crypto.subtle.deriveBits({ name: "PBKDF2", hash: "SHA-256", salt: enc.encode(salt), iterations: 200000 }, key, 256));
}

// ---- Speaking -----------------------------------------------------------
const speechOn = () => me.settings.speech === null ? !readerOn() : me.settings.speech;
function voice(text) {
  if (native && native.speak) { native.speak(text, me.settings.rate, true); return; }
  if (!window.speechSynthesis) return;
  speechSynthesis.cancel();
  const u = new SpeechSynthesisUtterance(text); u.lang = "en-US"; u.rate = me.settings.rate; speechSynthesis.speak(u);
}
function hush() { if (native && native.stop) native.stop(); else if (window.speechSynthesis) speechSynthesis.cancel(); }
// say: the built-in voice only (a screen reader reads the page by itself).
function say(text) { if (speechOn()) voice(text); }
// tell: an important message, also put in the live region for screen readers.
let flip = false, tellTimer = 0;
function tell(text) {
  flip = !flip; clearTimeout(tellTimer);
  $("status").textContent = "";
  // A moment later, so it is heard after any change of focus.
  tellTimer = setTimeout(() => { $("status").textContent = text + (flip ? " " : ""); }, 120);
  say(text);
}

// ---- Building pages -----------------------------------------------------
function el(tag, props, ...kids) {
  const e = document.createElement(tag);
  for (const [k, v] of Object.entries(props || {})) {
    if (k.startsWith("on")) e.addEventListener(k.slice(2), v);
    else if (k.startsWith("aria-") || k === "role") e.setAttribute(k, v);
    else e[k] = v;
  }
  e.append(...kids); return e;
}
const para = t => el("p", { textContent: t });
function button(text, fn, hint) {
  const b = el("button", { type: "button", onclick: () => fn() }, text);
  if (hint) b.append(el("small", { textContent: hint }));
  return b;
}
let goBack = null, leaving = null;  // leaving: what to do when a page goes away
// Show a page. Focus goes to its heading, so screen readers start at the top.
function page(title, back, kids, spoken, backWord) {
  if (leaving) { const f = leaving; leaving = null; f(); }
  hush(); goBack = back; clearTimeout(tellTimer); $("status").textContent = "";
  const h = el("h1", { textContent: title, tabIndex: -1 }), m = $("main");
  m.textContent = "";
  m.append(h, ...kids);
  if (back) m.append(button(backWord || "Back", back));
  document.title = title + " - Sona Education 3";
  scrollTo(0, 0); h.focus();
  say(title + ". " + (spoken || ""));
}
window.appBack = () => { if (goBack) { goBack(); return true; } return false; };
window.appPause = () => { hush(); if (keepPlace) keepPlace(); };
let keepPlace = null;
addEventListener("keydown", e => { if (e.key === "Escape" && goBack) { e.preventDefault(); goBack(); } });
const shuffle = a => { a = [...a]; for (let i = a.length - 1; i > 0; i--) { const j = Math.floor(Math.random() * (i + 1)); [a[i], a[j]] = [a[j], a[i]]; } return a; };
const L = i => "ABCDEFGH"[i];
function mix(q) { const right = q.c[q.a], c = shuffle(q.c); return { ...q, c, a: c.indexOf(right) }; }
const sample = (pool, n) => shuffle(pool).slice(0, n).map(mix);
function options(legend, name, items, value, fn) {
  const f = el("fieldset", {}, el("legend", { textContent: legend }));
  for (const [v, t] of items)
    f.append(el("label", { className: "opt" }, el("input", { type: "radio", name, value: String(v), checked: v === value, onchange: () => fn(v) }), t));
  return f;
}

// ---- Taking a section ----------------------------------------------------
const clock = s => { const m = Math.floor(s / 60), r = s % 60, w = []; if (m) w.push(m + (m === 1 ? " minute" : " minutes")); if (r || !m) w.push(r + (r === 1 ? " second" : " seconds")); return w.join(" "); };
// timed false is practice: the answer is told after every question.
// timed true is a test: you may go back, and the answers come at the end.
function take(part, timed, back) {
  const name = saveName(part, timed), saved = me.unfinished[name], mine = me;
  const qs = saved ? saved.qs : part.qs.map(mix), answers = saved ? saved.answers : qs.map(() => null);
  let i = saved ? saved.index : 0, left = saved ? saved.left : timed && me.settings.time ? Math.round(part.minutes * 60 * me.settings.time) : null;
  let resumed = !!saved, done = false, lastPassage = null, last = Date.now();
  const keep = at => { if (done || me !== mine) return; me.unfinished[name] = { index: at, answers, left, qs }; save(); };
  const score = () => qs.filter((q, n) => answers[n] === q.a).length;
  const again = () => { stop(); delete me.unfinished[name]; save(); take(part, timed, back); };
  let at = i, timer = left === null ? 0 : setInterval(tick, 1000);
  function stop() { done = true; clearInterval(timer); document.removeEventListener("visibilitychange", seen); keepPlace = null; }
  function leave() { keep(at); stop(); }
  function seen() { last = Date.now(); if (document.hidden) keep(at); }  // the clock stands still while the app is hidden
  document.addEventListener("visibilitychange", seen);
  function tick() {
    const now = Date.now(); if (document.hidden) { last = now; return; }
    const gone = Math.floor((now - last) / 1000); if (gone < 1) return;
    last += gone * 1000;
    const before = left; left = Math.max(0, left - Math.min(gone, 5));
    for (const n of [300, 60]) if (before > n && left <= n) tell(clock(left) + " left.");
    if (left % 5 === 0) keep(at);
    if (left <= 0) finish("Time is up. ");
  }
  const go = n => { leaving = null; i = n; show(); };
  function show() {
    const q = qs[i], isLast = i + 1 === qs.length, where = "Question " + (i + 1) + " of " + qs.length;
    let chosen = timed ? answers[i] : null, told = false, warned = false;
    at = i; keepPlace = () => keep(at); keep(at);
    const fresh = q.p && q.p !== lastPassage; lastPassage = q.p;
    const f = options(where + ". " + q.q, "answer", q.c.map((c, n) => [n, L(n) + ". " + c]), chosen, n => choose(n));
    const choose = n => { chosen = n; if (timed) { answers[i] = n; keep(i); } };
    const result = para(""); result.hidden = true;
    const submit = button("Submit answer", check), next = button(timed ? isLast ? "Finish this section" : "Next question" : isLast ? "See my results" : "Next question", forward);
    if (timed) submit.hidden = true; else next.hidden = true;
    function check() {
      if (told) return;
      if (chosen === null) { tell("Please choose an answer first."); return; }
      told = true; answers[i] = chosen; at = i + 1;
      if (isLast) { record(name, score(), qs.length); done = true; } else keep(at);  // saved now, so nothing is lost
      const m = (chosen === q.a ? "Correct! " : "Not quite. The correct answer is " + L(q.a) + ": " + q.c[q.a].replace(/\.$/, "") + ". ") + q.e;
      f.disabled = true; submit.hidden = true; result.hidden = false; next.hidden = false;
      result.textContent = m; next.focus(); tell(m);
    }
    function forward() {
      if (!isLast) { go(i + 1); return; }
      const empty = answers.map((a, n) => a === null ? n + 1 : 0).filter(n => n);
      if (empty.length && !warned) { warned = true; tell("You have not answered question" + (empty.length > 1 ? "s " : " ") + empty.join(", ") + ". Go back, or press Finish again to finish."); return; }
      finish("");
    }
    f.addEventListener("keydown", e => {
      if (e.ctrlKey || e.altKey || e.metaKey || told) return;
      if (e.key === "Enter") { e.preventDefault(); timed ? forward() : check(); return; }
      let n = "1234".indexOf(e.key); if (n < 0) n = "abcd".indexOf(e.key.toLowerCase());
      if (e.key.length === 1 && n >= 0) { const r = f.querySelectorAll("input")[n]; r.checked = true; r.focus(); choose(n); }
    });
    const kids = [];
    if (resumed) kids.push(para("Continuing where you left off."));
    // A new passage is open; for later questions it is closed but at hand.
    if (q.p) kids.push(el("details", { open: !!fresh }, el("summary", { textContent: "Passage" }), ...q.p.split("\n\n").map(para), button("Read passage aloud", () => voice(q.p)), button("Stop reading", hush)));
    kids.push(f, submit, result, next);
    if (timed && i > 0) kids.push(button("Previous question", () => go(i - 1)));
    if (left !== null) kids.push(button("Time left", () => tell(clock(left) + " left.")));
    kids.push(button("Start over", () => { leaving = null; again(); }, "Begin this section again"));
    page(part.title, back, kids, (resumed ? "Continuing where you left off. " : "") + (fresh ? "Passage: " + q.p + " " : "") + where + ". " + q.q + " " + q.c.map((c, n) => L(n) + ": " + c + ".").join(" "), "Save and leave");
    resumed = false; leaving = leave;
  }
  function finish(before) {
    leaving = null; stop();
    const pct = Math.round(100 * score() / qs.length);
    if (timed) record(name, score(), qs.length);
    const t = before + "You scored " + score() + " out of " + qs.length + ", which is " + pct + " percent. " + (pct >= 90 ? "Excellent work!" : pct >= 70 ? "Good job! Keep practicing." : "Keep practicing. You can do it!");
    const results = () => page(part.title + " finished", back, [para(t), button("Review the answers", review), button("Try again", again)], t);
    const review = () => page(part.title + " answers", results, qs.flatMap((q, n) => [el("h2", { textContent: "Question " + (n + 1) + ": " + (answers[n] === q.a ? "right" : "missed") }), para(q.q),
      para("Your answer: " + (answers[n] === null ? "none" : q.c[answers[n]])), para("Right answer: " + q.c[q.a]), para(q.e)]));
    results();
  }
  show();
}
function pages(list, back) {
  let i = 0;
  (function show() {
    const [t, x] = list[i], kids = [para("Page " + (i + 1) + " of " + list.length), ...x.split("\n\n").map(para)];
    kids.push(button("Read aloud", () => voice(t + ". " + x)), button("Stop reading", hush));
    if (i + 1 < list.length) kids.push(button("Next", () => { i++; show(); }));
    if (i > 0) kids.push(button("Previous", () => { i--; show(); }));
    page(t, back, kids);
  })();
}

// ---- Sign in and home ---------------------------------------------------
const field = (text, type) => {
  const i = el("input", { type, maxLength: 30, autocomplete: "off", autocapitalize: type === "password" ? "off" : "words" });
  return [el("label", {}, text, i), i];
};
function signIn() {
  const last = store.get("last", null);
  loadUser(null);
  if (last) { const s = store.get("user:" + last, {}); if (s.settings) { Object.assign(me.settings, s.settings); applyLooks(); } }
  page("Sign in", null, [
    para("Welcome to Sona Education 3, with ACT and SAT practice for blind and sighted students. Sign in so your progress is saved."),
    ...users.map(u => button("Sign in as " + u.name, () => { if (u.hash) askPassword(u); else { loadUser(u.name); home(); } }, u.hash ? "Needs a password" : "")),
    button("Create a new profile", createProfile), button("Continue as guest", () => { loadUser(null); home(); }, "Progress is not saved")
  ], "Choose a profile, create a new profile, or continue as guest.");
}
function askPassword(u) {
  const [label, pw] = field("Password for " + u.name, "password");
  async function go() {
    const ok = await hashOf(pw.value, u.salt) === u.hash;
    if (!pw.isConnected) return;  // the learner has already left this page
    if (ok) { loadUser(u.name); home(); } else { pw.value = ""; pw.focus(); tell("That password is not correct. Please try again."); }
  }
  pw.addEventListener("keydown", e => { if (e.key === "Enter") go(); });
  page("Sign in as " + u.name, signIn, [label, button("Sign in", go)], "Type your password.");
  pw.focus();
}
function createProfile() {
  const [l1, name] = field("Your name", "text"), [l2, pw] = field("Password, optional", "password"), [l3, pw2] = field("Type the password again", "password");
  let busy = false;
  const wrong = (t, i) => { tell(t); i.focus(); };
  async function create() {
    const n = name.value.trim(), p = pw.value;
    if (busy) return;
    if (!/[\p{L}\p{N}]/u.test(n)) return wrong("Please type a name.", name);
    if (users.some(u => u.name.toLowerCase() === n.toLowerCase())) return wrong("A profile named " + n + " already exists.", name);
    if (p !== pw2.value) return wrong("The two passwords do not match. Please try again.", pw);
    if (p && p.length < 4) return wrong("A password needs at least 4 characters.", pw);
    busy = true;
    const u = { name: n };
    if (p) { u.salt = hex(crypto.getRandomValues(new Uint8Array(16))); u.hash = await hashOf(p, u.salt); }
    users.push(u); store.set("users", users); loadUser(n); save(); home();
  }
  for (const i of [name, pw, pw2]) i.addEventListener("keydown", e => { if (e.key === "Enter") create(); });
  page("Create a new profile", signIn, [para("The password is optional. Leave both password boxes empty for no password."), l1, l2, l3, button("Create profile", create)], "Type your name. The password is optional.");
}
function home() {
  page("Home", signIn, [
    para(user ? "Signed in as " + user + ". Your progress is saved after every answer." : "Guest. Your progress is not saved."),
    ...CONTENT.exams.map(e => button(e.name, () => exam(e), e.desc)),
    button("My progress", progress, "See your saved scores"), button("Settings", settings, "Test time, speech, text size, and colors"),
    para("Sona Education 3, version " + CONTENT.version + ". Free software under the GNU GPL, version 3 or later. It comes with no warranty. Source code: github.com/carol-weeks/sona-education-3")
  ], "Choose an app.", "Sign out");
}
const saveName = (part, timed) => part.name + ": " + (timed ? "test" : "practice");
function status(part, timed) {
  const w = [];
  for (const t of timed === undefined ? [false, true] : [timed]) {
    const u = me.unfinished[saveName(part, t)], b = me.quizzes[saveName(part, t)], kind = timed !== undefined ? "" : t ? "test " : "practice ";
    if (u) w.push(kind + "in progress at question " + (u.index + 1));
    if (b) w.push("best " + kind + "score " + b.percent + " percent");
  }
  const t = w.join(", ") || "not started"; return t[0].toUpperCase() + t.slice(1);
}
function exam(e) {
  const here = () => exam(e);
  page(e.name, home, [para(e.desc),
    ...e.tests.map(t => button(t.title, () => testPage(e, t), t.parts.filter(p => [true, false].some(x => me.quizzes[saveName(p, x)])).length + " of " + t.parts.length + " sections finished")),
    button("About the test, and helpful tips", () => pages(e.tips, here), "What is on the " + e.name + ", accommodations, and tips")
  ], "Choose a practice test.");
}
function testPage(e, t) {
  page(e.name + " " + t.title, () => exam(e), t.parts.map((p, n) => button("Section " + (n + 1) + ": " + p.title, () => partPage(e, t, p), p.qs.length + " questions. " + status(p))), "Choose a section.");
}
function partPage(e, t, p) {
  const here = () => partPage(e, t, p), k = me.settings.time;
  page(p.title, () => testPage(e, t), [para(p.qs.length + " questions."),
    button("Practice", () => take(p, false, here), "Hear the answer after every question. " + status(p, false)),
    button("Take the test", () => take(p, true, here), "Answers come at the end. " + (k ? p.minutes * k + " minutes. " : "No time limit. ") + status(p, true)),
    para("You can change the time limit in Settings.")
  ], "Choose practice, or take the test.");
}

// ---- Progress and settings ----------------------------------------------
function progress() {
  const kids = [];
  for (const e of CONTENT.exams) for (const t of e.tests) {
    const lines = [];
    for (const p of t.parts) for (const x of [false, true]) {
      const b = me.quizzes[saveName(p, x)], u = me.unfinished[saveName(p, x)], kind = p.title + (x ? " test: " : " practice: ");
      if (b) lines.push(kind + "best score " + b.score + " out of " + b.total + ", " + b.percent + " percent.");
      if (u) lines.push(kind + "you are at question " + (u.index + 1) + " of " + u.qs.length + ".");
    }
    if (lines.length) kids.push(el("h2", { textContent: e.name + " " + t.title }), el("ul", {}, ...lines.map(x => el("li", { textContent: x }))));
  }
  if (!kids.length) kids.push(para("Nothing here yet. Practice in either app and your score will appear here."));
  if (!user) kids.unshift(para("You are a guest, so progress is not saved."));
  page("My progress", home, kids, kids.map(k => k.textContent).join(" "));
}
function settings() {
  const s = me.settings, set = (k, v) => { s[k] = v; save(); applyLooks(); };
  const check = (k, t, on) => el("label", { className: "opt" }, el("input", { type: "checkbox", checked: on, onchange: e => { set(k, e.target.checked); if (!e.target.checked) hush(); } }), t);
  page("Settings", home, [
    options("Time limit for tests. Practice never has a time limit.", "time", TIMES, s.time, v => set("time", v)),
    el("fieldset", {}, el("legend", { textContent: "Sound and speech" }),
      check("speech", "Built-in voice. Turn this off if you use a screen reader.", speechOn())),
    options("Voice speed", "rate", [[0.7, "Slow"], [1, "Normal"], [1.5, "Fast"], [2, "Very fast"]], s.rate, v => { set("rate", v); voice("This is the voice speed."); }),
    options("Text size", "size", [["", "Normal"], ["large", "Large"], ["xlarge", "Extra large"]], s.size, v => set("size", v)),
    options("Colors", "theme", [["", "Standard"], ["dark", "White on black"], ["light", "Black on white"], ["yellow", "Yellow on black"]], s.theme, v => set("theme", v)),
    para("Changes are saved right away. In a test with a keyboard, press 1 to 4 to choose an answer and Enter to submit. Escape goes back.")
  ]);
}
signIn();
