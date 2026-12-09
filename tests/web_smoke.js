// SPDX-License-Identifier: GPL-3.0-or-later
// Takes every test in the Android and Windows app. Needs a (hidden) display:
//   electron tests/web_smoke.js
const { app, BrowserWindow, ipcMain } = require("electron");
const fs = require("fs"), os = require("os"), path = require("path"), W = path.join(__dirname, "..", "mobile", "www");
app.setPath("userData", fs.mkdtempSync(path.join(os.tmpdir(), "sona3-")));
ipcMain.on("reader", e => { e.returnValue = true; });
app.whenReady().then(async () => {
  const win = new BrowserWindow({ width: 400, height: 800, webPreferences: { preload: path.join(__dirname, "../windows/app/preload.js") } });
  const errors = [];
  win.webContents.on("console-message", e => { if (e.level === "error" || e.level === "warning") errors.push(e.message); });
  const helpers = `
      const btns = () => [...document.querySelectorAll("#main button")].filter(b => !b.hidden);
      const find = t => btns().find(b => b.firstChild.textContent === t);
      const go = t => { const b = find(t); if (!b) throw new Error("no button " + t + " on " + document.title); b.click(); };
      const ok = (c, m) => { if (!c) throw new Error(m); };
      const tick = ms => new Promise(r => setTimeout(r, ms));
      const until = async f => { for (let n = 0; n < 100 && !f(); n++) await tick(50); ok(f(), "waited too long on " + document.title); };
      const box = n => document.querySelectorAll("#main input")[n];
      const lum = c => { const v = c.match(/[\\d.]+/g).slice(0, 3).map(x => { x /= 255; return x <= .03928 ? x / 12.92 : ((x + .055) / 1.055) ** 2.4; }); return .2126 * v[0] + .7152 * v[1] + .0722 * v[2]; };
      const back = e => { for (; e; e = e.parentElement) { const c = getComputedStyle(e).backgroundColor; if (!/^rgba.*, 0\\)$/.test(c)) return c; } return "rgb(255,255,255)"; };
      const looks = () => { for (const e of document.querySelectorAll("#main button,#main p,#main h1,#main legend,#main label,#main input")) {
        if (!e.offsetParent) continue;
        const [x, y] = [lum(getComputedStyle(e).color), lum(back(e))].sort((m, n) => n - m);
        ok((x + .05) / (y + .05) >= 7, "low contrast " + document.title + " " + e.outerHTML.slice(0, 60));
        if (e.matches("button,label.opt,input[type=text],input[type=password]")) ok(e.getBoundingClientRect().height >= 48, "too small " + e.outerHTML.slice(0, 60));
      } };
      let pages = 0, quizzes = 0;
      const seen = () => { pages++; ok(["H1", "INPUT"].includes(document.activeElement.tagName), "focus " + document.title);
        ok(document.documentElement.scrollWidth <= innerWidth + 1, "too wide: " + document.title);
        for (const i of document.querySelectorAll("input")) ok(i.closest("label"), "no label"); looks(); };
      const all = CONTENT.exams.flatMap(e => e.tests.flatMap(t => t.parts.flatMap(p => p.qs)));
      const pickAnswer = right => { const lg = document.querySelector("legend").textContent, d = document.querySelector("details");
        const q = all.find(q => lg.endsWith(". " + q.q) && (!q.p || d && d.textContent.includes(q.p.split("\\n\\n")[0])) && !!q.p === !!d && q.c.every(c => [...document.querySelectorAll("label")].some(l => l.textContent.slice(3) === c)));
        const r = [...document.querySelectorAll("fieldset label")].findIndex(l => l.textContent.slice(3) === q.c[q.a]); box(right ? r : (r + 1) % 4).click(); };`;
  const run = code => win.webContents.executeJavaScript("(async () => {" + helpers + code + "})()");
  let out;
  try {
    await win.loadFile(path.join(W, "index.html"));
    await run(`seen(); go("Create a new profile"); box(0).value = "Sam"; box(1).value = box(2).value = "secret1"; go("Create profile"); await until(() => document.title.startsWith("Home")); seen();
      go("Settings"); document.querySelector("input[name=time][value='1.5']").click(); go("Back");
      go("ACT"); seen(); go("Practice test 1"); seen(); go("Section 1: English"); seen(); go("Take the test"); seen();
      ok(document.querySelector("details").open, "passage open"); pickAnswer(true); go("Next question"); ok(!document.querySelector("details").open, "passage closed"); go("Next question"); pickAnswer(true); go("Previous question"); go("Previous question"); ok(document.querySelector("input:checked"), "answer kept");
      go("Time left"); await tick(200); ok($("status").textContent.startsWith("10 minutes"), "clock " + $("status").textContent); await tick(6500); go("Next question");`);
    await win.loadFile(path.join(W, "index.html"));
    out = await run(`go("Sign in as Sam"); box(0).value = "secret1"; go("Sign in"); await until(() => document.title.startsWith("Home"));
      go("My progress"); ok(document.body.textContent.includes("English test: you are at question 2 of 10"), document.body.textContent); go("Back");
      go("ACT"); go("Practice test 1"); go("Section 1: English"); go("Take the test"); ok(document.querySelector("legend").textContent.startsWith("Question 2"), "resume");
      go("Time left"); await tick(200); ok(/^10 minutes 2/.test($("status").textContent), "kept time " + $("status").textContent);
      go("Next question"); ok(document.querySelector("input:checked"), "kept answer 3"); while (find("Next question")) go("Next question");
      go("Finish this section"); await tick(200); ok($("status").textContent.includes("not answered question"), "warn"); go("Finish this section"); ok(document.body.textContent.includes("2 out of 10"), "score"); seen(); go("Review the answers"); seen(); go("Back"); go("Back"); seen();
      // Run out of time.
      me.settings.time = 2 / 420; go("Back"); go("Section 1: English"); go("Take the test"); await until(() => document.body.textContent.includes("Time is up")); ok(find("Try again"), "time up"); go("Back"); go("Back"); go("Back"); go("Back");
      me.settings.time = 0;
      for (const e of CONTENT.exams) { go(e.name); for (const t of e.tests) { go(t.title); t.parts.forEach((p, n) => {
        go("Section " + (n + 1) + ": " + p.title);
        go("Practice"); seen(); while (find("Submit answer")) { go("Submit answer"); ok(find("Submit answer"), "unanswered"); pickAnswer(true); go("Submit answer"); (find("Next question") || find("See my results")).click(); } ok(document.body.textContent.includes("100 percent"), "practice end"); go("Back");
        ok(document.body.textContent.includes("Best score 100"), "best practice");
        go("Take the test"); for (;;) { pickAnswer(true); seen(); const f = find("Finish this section"); (f || find("Next question")).click(); if (f) break; } ok(document.body.textContent.includes("100 percent"), "test end"); go("Back"); go("Back"); quizzes += 2; });
        go("Back"); }
        go("About the test, and helpful tips"); seen(); while (find("Next")) { go("Next"); seen(); } go("Back"); go("Back"); }
      ok(!Object.keys(me.unfinished).length, "left over " + Object.keys(me.unfinished));
      go("My progress"); seen(); ok(document.querySelectorAll("li").length === 32, "lines"); go("Back");
      go("Settings"); document.querySelector("input[name=size][value=xlarge]").click(); for (const t of ["dark", "light", "", "yellow"]) { document.querySelector("input[name=theme][value='" + t + "']").click(); looks(); } go("Back");
      go("SAT"); seen(); go("Practice test 1"); seen(); go("Section 1: Reading and Writing, module 1"); seen(); go("Practice"); seen(); go("Save and leave"); go("Back"); go("Back"); go("Back"); go("Sign out"); ok(!document.querySelector("details"), "out");
      return "OK: " + pages + " pages, " + quizzes + " sections";`);
  } catch (e) { out = "FAIL " + e.message; }
  console.log(out, errors.filter(e => !/frame-ancestors/.test(e)));
  app.exit(out.startsWith("OK") ? 0 : 1);
});
