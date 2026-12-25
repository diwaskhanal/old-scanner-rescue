"use strict";
// The whole page. No libraries. Everything it asks for stays on this computer.

const $ = s => document.querySelector(s);
let S = {}, tab = "scan", editing = null, words = "", picked = new Set(), picking = false, scanners = null;
let glassSays = "", sameGroups = null, draft = {}, fresh = null, kind = "photos";

function el(tag, props = {}, ...kids) {
  const e = document.createElement(tag);
  for (const [k, v] of Object.entries(props || {})) {
    if (v == null || v === false) continue;
    if (k.startsWith("on")) e.addEventListener(k.slice(2), v);
    else if (k in e && k !== "list") e[k] = v;
    else e.setAttribute(k, v === true ? "" : v);
  }
  for (const c of kids.flat()) if (c != null && c !== false) e.append(c);
  return e;
}
const btn = (text, onclick, className = "") => el("button", { type: "button", className, onclick: safely(onclick) }, text);
const plural = (n, w = "photo") => `${n} ${w}${n === 1 ? "" : "s"}`;

let toastTimer;
function toast(text) {
  $("#toast").textContent = text;
  $("#toast").hidden = false;
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => { if ($("#toast")) $("#toast").hidden = true; }, 4000 + text.length * 50);
}
const safely = f => async (...a) => { try { return await f(...a); } catch (e) { toast(e.message); } };

async function ask(what, body = {}, type) {
  let r;
  try {
    r = await fetch("/" + what, { method: "POST", headers: { "X-Rescue": "1", "Content-Type": type || "application/json" },
      body: type ? body : JSON.stringify(body) });
  } catch { throw new Error("The app has stopped. Open it again from the Terminal or its icon."); }
  const out = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(out.error || "That did not work. Close this page and open the app again.");
  return out;
}

let asked = 0, shown = 0;
async function refresh() {                    // two jobs may ask at once, so never go back to older news
  const mine = ++asked, s = await ask("state");
  s.desk = s.desk || s.work;                  // the app was updated but not started again yet
  if (mine > shown) { shown = mine; S = s; }
  return s;
}

function showWork() {
  const here = $("#scanning"), spin = w => [el("span", { className: "spin" }), el("span", {}, w.message)];
  if (here && S.work.busy) here.replaceChildren(...spin(S.work));       // on the Scan page the button itself shows it
  const top = [!here && S.work, S.desk].filter(w => w && w.busy);
  $("#work").hidden = !top.length;
  $("#work").replaceChildren(...top.flatMap(spin));
}

// After a job: show the news, but do not disturb somebody who is typing or moving boxes.
function redraw() {
  const a = document.activeElement;
  if (editing && tab === "scan" || a && $("#main").contains(a) && a.matches("input, select, textarea")) showWork();
  else draw();
}

// Start a long job and wait for it.
let jobs = 0;                                 // how many this page is waiting for
async function job(what, body) {
  jobs++;
  try { return await waitFor(what, body); } finally { jobs--; }
}
async function waitFor(what, body) {
  const { id } = await ask(what, body);
  await refresh();
  draw();
  for (;;) {
    const s = await refresh(), w = [s.work, s.desk].find(x => x.id === id);
    showWork();
    if (!w) throw new Error("Something else was started. Please try again.");
    if (!w.busy) { if (w.error) { redraw(); throw new Error(w.error); } return w.result; }
    await new Promise(r => setTimeout(r, 600));
  }
}

// ---------------------------------------------------------------- the four pages

function draw() {
  document.querySelectorAll("nav button").forEach(b => {
    if (b.dataset.tab === tab) b.setAttribute("aria-current", "page"); else b.removeAttribute("aria-current");
  });
  const page = !S.ready ? settingsPage : { scan: scanPage, photos: photosPage, documents: documentsPage, tools: C ? chooser : toolsPage, settings: settingsPage }[tab];
  $("#main").replaceChildren(...[page()].flat().filter(Boolean));
  showWork();
}

function go(where) { if (where === "documents" && tab === where) openDoc = null; tab = where; if (where !== "photos") { picking = false; picked.clear(); } draw(); window.scrollTo(0, 0); }

function meter() {
  const p = S.progress;
  return el("div", { className: "card" }, el("h2", {}, p.text),
    p.total > 0 && el("div", { className: "meter", role: "img", "aria-label": p.text }, bar(p.done / p.total)),
    el("p", { className: "hint" }, p.total ? `${p.total} is the number of photos you said you have. ` : "Say how many photos you have, to see how long the rest may take. ",
      btn(p.total ? "Change it in Settings" : "Set it in Settings", () => { go("settings"); $("#total").focus(); $("#total").select(); }, "link")));
}
function bar(part) { const i = el("i"); i.style.width = Math.min(100, part * 100) + "%"; return i; }

// The newest photos, big enough to compare with the paper ones
function justScanned() {
  const last = fresh || S.scans.find(x => x.saved.length);
  const list = last ? last.saved.map(n => S.photos.find(p => p.number === n)).filter(Boolean) : [];
  if (!list.length) return el("div", { className: "card" }, el("h2", {}, "Your new photos"), el("p", { className: "muted" }, "They show here after each scan, so you can check them straight away."));
  const again = async () => { await refresh(); redraw(); };
  return el("div", { className: "card" },
    el("h2", {}, `Just scanned: ${list.map(p => p.number).join(", ")}`),
    el("p", { className: "muted" }, "Compare them with the photos in your hand. Click one to see it bigger."),
    el("div", { className: "fresh" }, list.map(p => el("div", {},
      el("button", { type: "button", className: "photo" + (p.check.length ? " check" : ""), onclick: safely(() => { words = ""; openPhoto(p.number); }) },
        el("img", { src: `/photo/${p.number}?${p.changed}`, alt: `Photo ${p.number}` })),
      el("div", { className: "row" }, el("b", {}, p.number),
        btn("Turn left", async () => { await ask("turn", { number: p.number, degrees: 270 }); await again(); }),
        btn("Turn right", async () => { await ask("turn", { number: p.number, degrees: 90 }); await again(); }),
        btn("Remove", async () => {
          if (!confirm(`Take out photo ${p.number}? It moves to the folder "Removed photos", and you can scan it again.`)) return;
          await ask("remove", { number: p.number }); await again(); }))))),
    last.name && el("p", { className: "hint" }, "Is a photo missing or cut badly? ", btn("Open the whole scan", () => openScan(last.name), "link")));
}

function scanPage() {
  if (editing) return editor();
  const s = S.settings, cm = s.height ? (s.height / 10).toFixed(1) : null;
  const swap = el("div", { className: "swap", role: "group", "aria-label": "What are you scanning?" }, [["photos", "Photos"], ["paper", "Documents"]].map(([k, text]) =>
    el("button", { type: "button", "aria-pressed": String(kind === k), onclick: () => { kind = k; draw(); } }, text)));
  if (kind === "paper") return [el("h1", {}, "Scan a document"), swap, el("div", { className: "narrow" }, paperCard())];
  const go1 = btn("Scan", async () => {
    go1.disabled = true; go1.textContent = "Starting...";
    setTimeout(() => { if (go1.isConnected && !S.work.busy) { go1.disabled = false; go1.textContent = "Scan"; } }, 5000);
    const r = await job("scan");
    if (r.saved && r.saved.length) fresh = { name: r.scan, saved: r.saved };
    if (r.boxes && editing) toast("The new scan is ready. Finish this one first, then open it under Scans.");
    else if (r.boxes && tab !== "scan") { startEditing(r, false); toast("The scan is ready. Go to the Scan page to save it."); }
    else if (r.boxes) startEditing(r);
    else { toast(`Saved ${plural(r.saved.length)}. If that is not how many you put in, spread them out and scan again.`); redraw(); }
  }, "main big");
  const open = S.scans.filter(x => !x.saved.length);
  return [
    el("h1", {}, "Scan your photos"), swap,
    !s.tested && el("p", { className: "note" }, "You have not tested the glass yet. Old scanners can get stuck partway, and photos past that point are lost. Test it in Settings."),
    el("div", { className: "scan" }, el("div", {},
      el("div", { className: "card" },
        el("ol", {},
          el("li", {}, "Lay photos face down at the end where scanning starts. Leave small gaps."),
          cm && el("li", {}, `Only the first ${cm} cm of the glass is scanned.`),
          el("li", {}, "Close the lid and press Scan, or the Return key."),
          el("li", {}, "Wait for the horn before you open the lid. A siren means it went wrong.")),
        S.work.busy ? el("div", { id: "scanning", role: "status" }) : go1,
        el("p"),
        el("label", {}, el("input", { type: "checkbox", checked: s.choose, onchange: safely(async e => {
          await ask("settings", { choose: e.target.checked }); await refresh(); }) }),
        "Show me each scan first, so I can choose how it is saved")),
      meter(),
      el("p", { className: "muted" }, `${s.vendor} ${s.model}, ${s.dpi} dpi`)), justScanned()),
    S.scans.length > 0 && el("div", { className: "card" },
      el("h2", {}, open.length ? "Scans" : "Earlier scans"),
      el("p", { className: "muted" }, "Open a scan again to cut it differently. The photos you already saved are kept."),
      el("div", { className: "grid" }, S.scans.slice(0, 12).map(x => el("button", { type: "button",
        className: "photo", onclick: safely(() => openScan(x.name)) },
        el("img", { src: "/scan/" + encodeURIComponent(x.name), alt: "", loading: "lazy" }),
        el("b", {}, x.name.replace(".png", "").replace(/^(\S+) (\d+)\.(\d+)\.\d+$/, "$1, $2:$3")),
        el("span", {}, x.saved.length ? `Saved as ${x.saved.map(Number).join(", ")}` : "Nothing saved yet")))))];
}

// Return starts the next scan, so nobody has to reach for the mouse
document.addEventListener("keydown", ev => {
  if (ev.key !== "Enter" || ev.repeat || ev.metaKey || ev.ctrlKey || ev.altKey) return;
  if (tab !== "scan" || editing || document.querySelector("dialog[open]") || ev.target.closest("button, input, select, textarea, a")) return;
  const b = $("main button.big");
  if (b && !b.disabled) { ev.preventDefault(); b.click(); }
});

async function openScan(name) { toast("Opening the scan..."); startEditing(await ask("boxes", { scan: name })); $("#toast").hidden = true; }

// ---------------------------------------------------------------- the editor

function startEditing(r, now = true) {
  editing = { ...r, boxes: r.boxes.map(b => ({ ...b, turn: null })), on: new Set(), past: [] };
  if (now) { tab = "scan"; draw(); window.scrollTo(0, 0); } else redraw();
}
const copyBoxes = () => editing.boxes.map(b => ({ ...b }));
function remember() { editing.past.push(copyBoxes()); if (editing.past.length > 60) editing.past.shift(); }
const mm = () => editing.dpi / 25.4;

function editor() {
  const E = editing, some = E.on.size, saved = (S.scans.find(x => x.name === E.scan) || {}).saved || [];
  const tool = (text, ok, f) => { const b = btn(text, async () => { remember(); await f(); draw(); }); b.disabled = !ok; return b; };
  const undo = btn("Undo", () => { E.boxes = E.past.pop(); E.on.clear(); draw(); });
  undo.disabled = !E.past.length;
  const save = btn(E.boxes.length ? `Save ${plural(E.boxes.length, E.paper ? "page" : "picture")}` : "Nothing to save", async () => {
    if (E.paper) return savePaper(E);
    const r = await job("save", { scan: E.scan, boxes: E.boxes });
    fresh = { name: E.scan, saved: r.saved };
    editing = null; draw();
    toast(`Saved as ${r.saved.map(Number).join(", ")}.`);
  }, "main");
  save.disabled = !E.boxes.length || S.desk.busy;
  const stage = el("div", { className: "stage" }, el("img", { src: E.paper ? paper(E.scan, E) : "/scan/" + encodeURIComponent(E.scan), alt: "Your scan" }));
  stage.style.aspectRatio = `${E.width} / ${E.height}`;
  stage.style.maxWidth = `calc(max(320px, 100vh - 370px) * ${E.width / E.height})`;
  E.boxes.forEach((b, n) => stage.append(boxOn(stage, b, n)));
  stage.addEventListener("pointerdown", e => { if (e.target === stage && E.on.size) { E.on.clear(); draw(); } });
  return [
    el("h1", {}, E.paper ? "Your page" : "How should this be saved?"),
    el("p", { className: "muted" }, E.paper ? "The box is what will be saved. Click it, then drag a corner to cut off the edges." : E.boxes.length ? "Each box becomes one picture. Click a box to pick it. Drag it to move it, a corner to change its size, or the round handle to tilt it."
      : "No photos were found. Add a box and place it over a photo."),
    saved.length > 0 && el("p", { className: "note" }, `This scan is already saved as ${saved.map(Number).join(", ")}. Saving again makes new pictures and keeps the old ones.`),
    el("div", { className: "row" },
      tool("Join into one picture", some > 1, async () => {
        const list = [...E.on].sort((a, b) => a - b), b = await ask("join", { boxes: list.map(n => E.boxes[n]) });
        E.boxes = E.boxes.filter((_, n) => !E.on.has(n));
        E.boxes.splice(list[0], 0, { ...b, turn: null });
        E.on = new Set([list[0]]);
      }),
      tool("Turn", some, () => E.on.forEach(n => { const b = E.boxes[n]; b.turn = b.turn == null ? 0 : (b.turn + 90) % 360; })),
      E.paper && tool("Make it one page", true, () => { E.boxes = [{ cx: E.width / 2, cy: E.height / 2, w: E.width, h: E.height, angle: 0, turn: null }]; E.on.clear(); }),
      tool("Leave out", some, () => { E.boxes = E.boxes.filter((_, n) => !E.on.has(n)); E.on.clear(); }),
      tool("Add a box", true, () => {
        E.boxes.push({ cx: E.width / 2, cy: E.height / 2, w: Math.min(127 * mm(), E.width * .8), h: Math.min(89 * mm(), E.height * .8), angle: 0, turn: null });
        E.on = new Set([E.boxes.length - 1]);
      }),
      undo),
    stage, E.paper && paperTools(E),
    el("div", { className: "row" }, save, btn("Close without saving", () => { editing = null; draw(); }),
      el("small", {}, E.paper ? "An arrow shows which side will be at the top. Without one, the writing is used to work it out." : "An arrow shows which side will be at the top. Without one, faces are used to work it out.")),
  ];
}

function place(e, b) {
  const E = editing;
  e.style.left = (b.cx - b.w / 2) / E.width * 100 + "%";
  e.style.top = (b.cy - b.h / 2) / E.height * 100 + "%";
  e.style.width = b.w / E.width * 100 + "%";
  e.style.height = b.h / E.height * 100 + "%";
  e.style.transform = `rotate(${b.angle}rad)`;
}

function boxOn(stage, b, n) {
  const E = editing, on = E.on.has(n);
  const e = el("div", { className: "box" + (on ? " on" : ""), tabIndex: 0, role: "button", "aria-pressed": String(on),
    "aria-label": `Picture ${n + 1}. Enter picks it, arrows move it, Shift and arrows change its size, brackets tilt it, Delete leaves it out.` },
    el("span", { className: "n" }, String(n + 1)), ["nw", "ne", "sw", "se", "spin"].map(h => el("i", { "data-h": h })));
  if (b.turn != null) {
    const up = el("span", { className: "up", "aria-hidden": "true" }, "▲");
    const [x, y, r] = { 0: ["50%", "14px", 0], 90: ["14px", "50%", -90], 180: ["50%", "calc(100% - 14px)", 180], 270: ["calc(100% - 14px)", "50%", 90] }[b.turn];
    Object.assign(up.style, { left: x, top: y, margin: "-10px 0 0 -12px", transform: `rotate(${r}deg)` });
    e.append(up);
  }
  place(e, b);
  e.addEventListener("pointerdown", ev => drag(ev, stage, e, b, n));
  e.addEventListener("keydown", ev => keys(ev, e, b, n));
  return e;
}

function pick(n, more) {
  const E = editing;
  if (more) E.on.has(n) ? E.on.delete(n) : E.on.add(n);
  else E.on.has(n) && E.on.size === 1 ? E.on.clear() : E.on.has(n) ? E.on.delete(n) : E.on.add(n);
}

function keys(ev, e, b, n) {
  const step = mm() * (ev.altKey ? 5 : 1), arrows = { ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1] }[ev.key];
  const E = editing;
  if (ev.key === "Enter" || ev.key === " ") pick(n, true);
  else if (ev.key === "Delete" || ev.key === "Backspace") { remember(); E.boxes.splice(n, 1); E.on.clear(); }
  else if (arrows) {
    remember();
    if (ev.shiftKey) { b.w = Math.max(5 * mm(), b.w + arrows[0] * step); b.h = Math.max(5 * mm(), b.h + arrows[1] * step); }
    else { b.cx = clamp(b.cx + arrows[0] * step, 0, E.width); b.cy = clamp(b.cy + arrows[1] * step, 0, E.height); }
  } else if (ev.key === "[" || ev.key === "]") { remember(); b.angle += (ev.key === "]" ? 1 : -1) * Math.PI / 360; }
  else return;
  ev.preventDefault();
  draw();
  const all = document.querySelectorAll(".box");
  if (all.length) all[Math.min(n, all.length - 1)].focus();
}

const clamp = (v, a, b) => Math.max(a, Math.min(b, v));

function drag(ev, stage, e, b, n) {
  if (ev.button) return;
  ev.preventDefault(); ev.stopPropagation();
  const E = editing, r = stage.getBoundingClientRect(), f = E.width / r.width, handle = ev.target.dataset.h;
  const at = m => [(m.clientX - r.left) * f, (m.clientY - r.top) * f];
  const [x0, y0] = at(ev), was = { ...b }, before = copyBoxes();
  let moved = false;
  e.focus();
  e.setPointerCapture(ev.pointerId);
  const move = m => {
    const [x, y] = at(m);
    if (!moved && Math.hypot(x - x0, y - y0) < 4 * f) return;
    moved = true;
    if (!handle) { b.cx = clamp(was.cx + x - x0, 0, E.width); b.cy = clamp(was.cy + y - y0, 0, E.height); }
    else if (handle === "spin") {
      let a = Math.atan2(y - b.cy, x - b.cx) + Math.PI / 2;
      const near = Math.round(a / (Math.PI / 2)) * Math.PI / 2;
      if (Math.abs(a - near) < .02) a = near;
      b.angle = Math.atan2(Math.sin(a), Math.cos(a));
    } else {                                     // the opposite corner stays where it is
      const c = Math.cos(was.angle), s = Math.sin(was.angle), sx = handle[1] === "e" ? 1 : -1, sy = handle[0] === "s" ? 1 : -1;
      const ox = was.cx - (sx * was.w / 2 * c - sy * was.h / 2 * s), oy = was.cy - (sx * was.w / 2 * s + sy * was.h / 2 * c);
      const dx = x - ox, dy = y - oy, small = 5 * mm();
      b.w = Math.max(small, sx * (dx * c + dy * s)); b.h = Math.max(small, sy * (-dx * s + dy * c));
      b.cx = clamp(ox + sx * b.w / 2 * c - sy * b.h / 2 * s, 0, E.width);
      b.cy = clamp(oy + sx * b.w / 2 * s + sy * b.h / 2 * c, 0, E.height);
    }
    place(e, b);
  };
  const end = () => {
    e.removeEventListener("pointermove", move);
    e.removeEventListener("pointerup", end);
    e.removeEventListener("pointercancel", end);
    if (moved) { E.past.push(before); if (!E.on.has(n)) E.on = new Set([n]); }
    else if (!handle) pick(n, ev.shiftKey || ev.metaKey);
    draw();
  };
  e.addEventListener("pointermove", move);
  e.addEventListener("pointerup", end);
  e.addEventListener("pointercancel", end);
}

// ---------------------------------------------------------------- photos

const textOf = p => [p.number, p.date, p.place, p.caption, p.album, p.back, ...(p.people || [])].join(" ").toLowerCase();
const wanted = () => S.photos.filter(p => words.toLowerCase().split(/\s+/).every(w => !w || (w === "check" ? p.check.length : textOf(p).includes(w))));

function tile(p, onclick, on) {
  return el("button", { type: "button", className: "photo" + (p.check.length ? " check" : ""), onclick: safely(onclick),
    "aria-pressed": on == null ? null : String(on), style: on ? "outline:4px solid var(--main)" : "" },
    el("img", { src: `/thumb/${p.number}?${p.changed}`, alt: p.caption || `Photo ${p.number}`, loading: "lazy" }),
    el("b", {}, p.number), el("span", {}, p.caption || (p.people || []).join(", ") || p.date || ""));
}

function photosPage() {
  const grid = el("div", { className: "grid" }), count = el("small");
  const fill = () => {
    const list = wanted();
    count.textContent = plural(list.length);
    grid.replaceChildren(...list.map(p => tile(p, () => {
      if (!picking) return openPhoto(p.number);
      picked.has(p.number) ? picked.delete(p.number) : picked.add(p.number);
      draw();
    }, picking ? picked.has(p.number) : null)));
  };
  fill();
  const search = el("input", { type: "search", value: words, placeholder: "Name, place, album, date or words", "aria-label": "Search photos",
    oninput: e => { words = e.target.value; fill(); } });
  search.style.maxWidth = "320px";
  const check = S.photos.filter(p => p.check.length).length, ids = () => [...picked].sort();
  const act = (text, f) => { const b = btn(text, f); b.disabled = !picked.size || S.desk.busy; return b; };
  return [
    el("h1", {}, "Your photos"),
    check > 0 && el("p", { className: "note" }, `${plural(check)} may be sideways or cut badly. `, btn("Show them", () => { words = "check"; draw(); }, "quiet")),
    el("div", { className: "row" }, search, count, btn(picking ? "Done picking" : "Pick several", () => { picking = !picking; picked.clear(); draw(); }),
      btn("Open the folder", () => ask("show", { what: "finished" }))),
    picking && el("div", { className: "row", style: "margin-top:12px" }, el("b", {}, plural(picked.size) + " picked"),
      act("Same album...", async () => { const a = prompt("Album name:"); if (a == null) return; for (const n of ids()) await ask("details", { number: n, album: a }); await refresh(); draw(); }),
      act("Add a person...", async () => { const a = prompt("Who is in all of these?"); if (!a) return;
        for (const n of ids()) await ask("details", { number: n, people: [...(S.photos.find(p => p.number === n).people || []), ...a.split(",")] });
        await refresh(); draw(); }),
      act("Improve copies", () => improveThese(ids())),
      act("Put them in an album", () => { const d = readDraft(); if (d && d.chosen.length && !confirm("You have an album that is not finished. Start a new one instead?")) return goOn();
        return choose("album", ids().map(n => ({ key: "photo:" + n, name: n, changed: S.photos.find(p => p.number === n).changed }))); })),
    S.photos.length ? grid : el("p", { className: "muted", style: "margin-top:24px" }, "No photos yet. Scan some first."),
  ];
}

async function albumOfAll() {
  const title = prompt("Name of the album:", "Our family album");
  if (!title) return;
  const r = await job("album", { title });
  draw(); toast(`"${r.name}" is ready in the Albums folder, with a zip file next to it that you can send to your family.`);
}

let recorder = null;
function openPhoto(number, look = "photo") {
  const v = $("#viewer"), p = S.photos.find(x => x.number === number), list = wanted();
  if (!p) return v.close();
  const at = list.findIndex(x => x.number === number);
  const field = (name, label, hint, area) => {
    const i = el(area ? "textarea" : "input", { name, value: Array.isArray(p[name]) ? p[name].join(", ") : p[name] || "", placeholder: hint || "" });
    return el("label", {}, el("span", {}, label), i);
  };
  const form = el("form", { onsubmit: safely(async e => { e.preventDefault(); await keep(); toast("Saved."); }) },
    field("caption", "What is happening?", "", true), field("people", "Who is in it?", "Names, with commas between"),
    field("date", "When?", "1998, 1998-05 or 1998-05-23"), field("place", "Where?", "The lake, grandmother's house..."), field("album", "Album", "Wedding, Summer 1998..."),
    el("div", { className: "row" }, el("button", { type: "submit", className: "main" }, "Save")));
  const keep = async () => {
    const d = Object.fromEntries(new FormData(form)), old = { ...p, people: (p.people || []).join(", ") };
    if (["caption", "people", "date", "place", "album"].some(k => (d[k] || "") !== (old[k] || ""))) { await ask("details", { number, ...d }); await refresh(); }
  };
  const again = async (l = look) => { await refresh(); draw(); openPhoto(number, l); };
  const step = d => async () => { await keep(); openPhoto(list[at + d].number); };
  const turn = degrees => async () => { await keep(); await ask("turn", { number, degrees }); await again("photo"); };
  const prev = btn("Previous", step(-1)), next = btn("Next", step(1));
  prev.disabled = at <= 0; next.disabled = at < 0 || at >= list.length - 1;
  const pic = el("img", { src: `/${look}/${number}?${p.changed}`, alt: p.caption || `Photo ${number}`, onerror: () => { if (look !== "photo") openPhoto(number); } });
  v.replaceChildren(el("div", { className: "view" },
    el("div", { className: "pic" }, pic, el("div", { className: "row" }, prev,
      btn("Turn left", turn(270)), btn("Turn right", turn(90)), next)),
    el("div", { className: "side" },
      el("div", { className: "row", style: "justify-content:space-between" }, el("h1", {}, number),
        btn("Close", async () => { await keep(); v.close(); draw(); })),
      p.check.length > 0 && el("p", { className: "note" }, p.check.join("\n") + "\n", btn("It is fine", async () => { await ask("checked", { number }); await again(); })),
      form, el("hr"),
      el("h2", {}, "Voice story"),
      p.story ? el("audio", { controls: true, src: `/story/${number}?${Date.now()}` }) : el("p", { className: "muted" }, "Record somebody telling the story of this photo."),
      recordButton(number, again),
      el("hr"), el("h2", {}, "More"),
      el("div", { className: "row" },
        btn(look === "photo" ? "See the improved copy" : "Back to the photo", async () => {
          if (look !== "photo") return openPhoto(number);
          await keep(); toast("Working on the copy..."); await job("improve", { numbers: [number], copy: true }); $("#toast").hidden = true; openPhoto(number, "better"); }),
        p.backs && look !== "back" && btn("See the back", () => openPhoto(number, "back")),
        btn("Scan the back", async () => {
          if (!confirm("Put just this photo on the glass with its BACK facing down, and close the lid. Then press OK.")) return;
          await keep(); toast("Scanning the back. Keep the lid closed.");
          const r = await job("back", { number }); await refresh();
          openPhoto(number, "back");
          toast(r.text ? `The back is saved. It says:\n${r.text}` + (r.dates.length ? `\n\nPossible date: ${r.dates.join(" or ")}` : "") : "The back is saved."); }),
        btn("Remove", async () => {
          if (!confirm(`Move photo ${number} to the "Removed photos" folder?`)) return;
          await ask("remove", { number }); await refresh(); draw();
          const go = list[at + 1] || list[at - 1]; go ? openPhoto(go.number) : v.close(); })),
      p.back && el("p", { style: "margin-top:14px;white-space:pre-line" }, el("b", {}, "On the back: "), p.back))));
  if (!v.open) v.showModal();
}

function recordButton(number, again) {
  const b = btn("Record", async () => {
    if (recorder) return recorder.stop();
    if (!navigator.mediaDevices || !window.MediaRecorder) throw new Error("This browser cannot record. Try Safari or Chrome.");
    let mic;
    try { mic = await navigator.mediaDevices.getUserMedia({ audio: true }); }
    catch { throw new Error("I may not use the microphone. Allow it in the browser, then try again."); }
    const parts = [];
    recorder = new MediaRecorder(mic);
    recorder.ondataavailable = e => parts.push(e.data);
    recorder.onstop = safely(async () => {
      const type = recorder.mimeType || "audio/webm";
      recorder = null; mic.getTracks().forEach(t => t.stop());
      await ask("story/" + number, new Blob(parts, { type }), type);
      toast("The story is saved."); await again();
    });
    recorder.start();
    b.textContent = "Stop and save"; b.className = "main";
  });
  return b;
}
$("#viewer").addEventListener("close", () => { if (recorder) recorder.stop(); });

// ---------------------------------------------------------------- tools

function toolsPage() {
  const n = S.photos.length, off = b => { b.disabled = !n || S.desk.busy; return b; };
  const card = (title, text, ...rest) => el("div", { className: "card" }, el("h2", {}, title), el("p", { className: "muted" }, text), ...rest);
  const draft = readDraft();
  return [el("h1", {}, "Tools"), el("div", { className: "two" },
    card("Improve colours and remove dust", "Makes faded photos look fresher. Choose some, or do them all.", improveChoices(),
      el("div", { className: "row" }, off(btn("Choose photos", () => choose("improve"), "main")),
        off(btn(`Improve all ${plural(n)}`, () => improveThese(S.photos.map(p => p.number)))))),
    card("Make an album", "Go through your photos one by one and pick the ones you want. You can also use documents, or pictures from any other folder.",
      draft && draft.chosen.length > 0 && el("p", { className: "note" }, `You have an album that is not finished${draft.title ? `, "${draft.title}"` : ""}, with ${plural(draft.chosen.length)}. `, btn("Go on with it", goOn)),
      el("div", { className: "row" }, off(btn("Choose photos", () => { if (!draft || !draft.chosen.length || confirm("Start again? The album that is not finished will be forgotten.")) return choose("album"); }, "main")),
        off(btn("Album of everything", albumOfAll)))),
    card("Folders", "Everything is kept as ordinary files on this computer.",
      el("div", { className: "row" }, [["finished", "Finished photos"], ["scans", "Full scans"], ["improved", "Improved"], ["removed", "Removed"], ["stories", "Stories"], ["backs", "Backs"], ["documents", "Documents"], ["albums", "Albums"], ["before", "Before improving"]]
        .map(([what, text]) => btn(text, () => ask("show", { what }))))),
    card("Photos scanned twice", "Finds photos that look the same, even if one is turned.",
      off(btn("Look for them", async () => { sameGroups = (await job("duplicates")).groups; draw(); })),
      sameGroups && (sameGroups.length ? sameGroups.map(g => el("div", { className: "grid" },
        g.map(x => S.photos.find(p => p.number === x)).filter(Boolean).map(p => tile(p, () => openPhoto(p.number))))) :
        el("p", { style: "margin-top:12px" }, "No photos look the same."))))];
}

// ---------------------------------------------------------------- settings

function soundRow(name, when, normal) {
  const own = S.sounds && S.sounds[name];
  const file = el("input", { type: "file", accept: ".mp3,.m4a,.wav,.aif,.aiff", hidden: true, onchange: safely(async () => {
    const f = file.files[0];
    if (!f) return;
    await ask(`own-sound/${name}/${f.name.split(".").pop()}`, f, "application/octet-stream");
    await refresh(); draw(); toast("Your sound is saved."); await ask("sound", { name }); }) });
  return el("div", { className: "sound" }, el("p", {}, el("b", {}, when), el("br"), own ? "Your own sound" : normal),
    el("div", { className: "row" }, btn("Hear it", () => ask("sound", { name })), btn("Choose a sound", () => file.click()),
      own && btn("Use the normal one", async () => { await ask("normal-sound", { name }); await refresh(); draw(); toast("Back to the normal sound."); })), file);
}

function settingsPage() {
  const s = S.settings || {};
  const out = [el("h1", {}, S.ready ? "Settings" : "Welcome"),
    !S.ready && el("p", {}, "Let us set up your scanner. Plug it in, and unlock it if it has a lock switch underneath.")];
  const list = el("div"), folder = el("input", { value: draft.folder ?? S.folder ?? "~/Pictures/Scanned Photos", name: "folder", oninput: e => { draft.folder = e.target.value; } });
  const good = draft.quality ? draft.quality === "good" : s.dpi && s.dpi <= 300;
  const quality = el("select", { onchange: e => { draft.quality = e.target.value; } }, el("option", { value: "best", selected: !good }, "Best for photos (600 dpi)"),
    el("option", { value: "good", selected: good }, "Good and faster (300 dpi)"));
  let choice = null;
  if (scanners) {
    const now = scanners.find(x => x.name === draft.scanner) || scanners.find(x => x.vendor === s.vendor && x.model === s.model) || scanners[0];
    choice = now && now.name;
    list.append(scanners.length ? el("div", {}, scanners.map(x => el("label", {}, el("input", { type: "radio", name: "scanner", checked: x === now,
      onchange: () => { choice = draft.scanner = x.name; } }), `${x.vendor} ${x.model}`))) :
      el("p", { className: "note" }, "No scanner found. Check the cable and the lock switch, and that SANE supports your scanner. Then look again."));
    if (scanners.length === 1) list.append(el("p", { className: "muted" }, "This is the only scanner connected. To use another one, plug it in and look again."));
  } else if (S.ready) list.append(el("p", {}, "Now using: ", el("b", {}, `${s.vendor} ${s.model}`)),
    el("p", { className: "muted" }, "It is remembered and found by itself, in any USB port. To change it, plug in the other scanner first."));
  const look = btn(scanners ? "Look again" : S.ready ? "Choose another scanner" : "Look for my scanner", async () => {
    scanners = (await job("look")).scanners; draw(); }, scanners && scanners.length || S.ready ? "" : "main");
  look.disabled = S.work.busy;
  const use = btn("Save", async () => {
    const first = !S.ready;
    await job("setup", { scanner: scanners ? choice : null, quality: quality.value, folder: folder.value });
    scanners = null; draft = {}; tab = "settings"; draw(); toast(first ? "Saved. Next, test how much of the glass works." : "Saved."); }, "main");
  use.disabled = S.work.busy || !(S.ready || scanners && scanners.length);
  const glass = S.ready && el("div", { className: "card" }, el("h2", {}, "How much of the glass works?"),
    el("p", {}, s.tested ? `The first ${(s.height / 10).toFixed(1)} cm of ${(S.glass.height / 10).toFixed(1)} cm.` : "Not tested yet."),
    s.tested && el("div", { className: "meter", role: "img", "aria-label": `${Math.round(100 * s.height / S.glass.height)}% of the glass works` }, bar(s.height / S.glass.height)),
    el("ol", {}, el("li", {}, "Take your photos off the glass."), el("li", {}, "Cover the whole glass with a newspaper page, busy side down."), el("li", {}, "Close the lid.")),
    el("p", { className: "note" }, "If you hear grinding, unplug the scanner straight away."),
    glassSays && el("p", { style: "white-space:pre-line" }, el("b", {}, glassSays)),
    (() => { const b = btn("Test the glass", async () => { glassSays = ""; glassSays = (await job("glass")).text; draw(); }, s.tested ? "" : "main"); b.disabled = S.work.busy; return b; })());
  out.push(el("div", { className: "two" }, el("div", { className: "card" }, el("h2", {}, "Scanner"), list, el("p", {}, look),
    el("label", {}, el("span", {}, "Quality"), quality), el("label", {}, el("span", {}, "Folder for your photos"), folder), use), glass,
    S.ready && el("div", { className: "card" }, el("h2", {}, "How many photos do you have?"),
      el("p", { className: "muted" }, "Count them roughly. The Scan page then shows how many are left and how long they may take. Leave it empty if you do not know."),
      el("div", { className: "row" }, (() => { const i = el("input", { type: "number", min: 0, value: s.total || "", id: "total", "aria-label": "Number of photos" }); i.style.maxWidth = "140px"; return i; })(),
        btn("Save", async () => { await ask("settings", { total: Number($("#total").value) }); await refresh(); draw(); toast(S.progress.text); }))),
    S.ready && el("div", { className: "card" }, el("h2", {}, "Sounds"),
      soundRow("finished", "When a scan is done", "The horn"), soundRow("failed", "When a scan went wrong", "The siren"),
      el("p", { className: "muted" }, "You can use an MP3, M4A, WAV or AIFF file. Only the first 15 seconds are played.")),
  ), S.version && el("p", { className: "muted", style: "margin-top:18px" }, `Old Scanner Rescue ${S.version}. Nothing is sent over the internet.`));
  return out;
}

// ---------------------------------------------------------------- start

document.querySelectorAll("nav button").forEach(b => b.addEventListener("click", () => {
  if (!S.ready) return toast("Set up your scanner first.");
  go(b.dataset.tab);
}));
$("#quit").addEventListener("click", safely(async () => {
  await ask("quit");
  document.body.replaceChildren(el("main", {}, el("h1", {}, "Closed"), el("p", {}, "You can close this page. Your photos are safe in their folder.")));
}));
// Notice jobs that this page did not start, for example before it was opened again.
async function watch() {
  const busy = () => S.work.busy || S.desk.busy;
  if (jobs || document.hidden) return;
  await refresh();
  if (jobs || !busy()) return;
  jobs++;
  try {
    redraw();
    while (busy()) { await new Promise(r => setTimeout(r, 1000)); await refresh(); showWork(); }
  } finally { jobs--; }
  fresh = null;
  redraw();
  if (S.work.error) toast(S.work.error);
}
safely(async () => {
  await refresh(); draw();
  setInterval(() => watch().catch(() => {}), 3000);
  await watch();
})();
