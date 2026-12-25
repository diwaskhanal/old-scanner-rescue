"use strict";
// Choosing pictures one by one (for albums and for improving them), and paper documents.
// Uses the small helpers in app.js, which is loaded after this file.

// ---------------------------------------------------------------- the chooser

let C = null;                                 // what is being chosen now, or null
const DRAFT = "album-draft";                  // an unfinished album is remembered, even after Quit
const pic = (x, small) => `/${small ? "small" : "item"}/${encodeURIComponent(x.key)}?${x.changed || ""}`;

function pictures(source) {
  if (source === "photos") return S.photos.map(p => ({ key: "photo:" + p.number, name: p.number, text: p.caption || p.date || "", changed: p.changed }));
  if (source === "improved") return S.improved.map(p => ({ key: "better:" + p.number, name: p.number, text: "Improved", changed: p.changed }));
  if (source === "pages") return S.documents.flatMap(d => d.pages.map((p, n) => ({ key: "page:" + p.page, name: `${d.title}, page ${n + 1}`, text: "", changed: lookOf(p) })));
  return C.folders[source] || [];
}

function storeDraft() {
  if (!C || C.what !== "album") return;
  try { localStorage.setItem(DRAFT, JSON.stringify({ ...C, folders: Object.keys(C.folders) })); } catch { /* it still works, it is just not remembered */ }
}
function readDraft() { try { return JSON.parse(localStorage.getItem(DRAFT)); } catch { return null; } }
function dropDraft() { try { localStorage.removeItem(DRAFT); } catch { /* nothing to drop */ } }

async function choose(what, chosen = [], source = "photos") {
  C = { what, source, at: 0, chosen, many: false, folders: {}, title: "", note: "", order: "picked", as: "web" };
  editing = null; tab = "tools"; storeDraft(); draw(); window.scrollTo(0, 0);
}

async function goOn() {                       // back to an album that was not finished
  const d = readDraft();
  if (!d) return;
  C = { ...d, folders: {} };
  for (const f of d.folders) { try { C.folders[f] = (await ask("folder", { folder: f })).items; } catch (e) { toast(e.message); } }
  if (!["photos", "improved", "pages"].includes(C.source) && !C.folders[C.source]) C.source = "photos";
  const there = new Set(["photos", "improved", "pages", ...Object.keys(C.folders)].flatMap(pictures).map(x => x.key));
  C.chosen = C.chosen.filter(x => there.has(x.key));
  tab = "tools"; draw(); window.scrollTo(0, 0);
}

function chooser() {
  const list = pictures(C.source), album = C.what === "album", has = x => C.chosen.some(y => y.key === x.key);
  C.at = Math.max(0, Math.min(C.at, list.length - 1));
  const big = el("img", { alt: "" }), frame = el("iframe", { title: "PDF" }), name = el("b"), where = el("span", { className: "muted" }), tray = el("div", { className: "tray" }), count = el("h2"), none = el("p", { className: "muted" }, "Nothing chosen yet.");
  const add = btn("", () => toggle(list[C.at]), "main"), prev = btn("Previous", () => show(C.at - 1)), next = btn("Next", () => show(C.at + 1));
  const strip = el("div", { className: C.many ? "grid" : "strip" }, list.map((x, n) => el("button", { type: "button", className: "photo", onclick: () => C.many ? (C.at = n, toggle(x)) : show(n) },
    el("img", { src: pic(x, true), alt: x.name, loading: "lazy" }), el("b", {}, x.name), C.many && el("span", {}, x.text))));

  const mark = () => {
    [...strip.children].forEach((e, n) => {
      e.classList.toggle("in", has(list[n]));
      if (C.many) e.setAttribute("aria-pressed", String(has(list[n])));
      else if (n === C.at) e.setAttribute("aria-current", "true"); else e.removeAttribute("aria-current");
    });
    const x = list[C.at], n = C.chosen.length;
    add.textContent = x && has(x) ? (album ? "Take out of the album" : "Do not improve this one") : (album ? "Add to the album" : "Improve this one");
    add.className = x && has(x) ? "" : "main";
    count.textContent = album ? `In the album: ${n}` : `Chosen: ${n}`;
    tray.replaceChildren(...C.chosen.map((y, k) => el("div", { className: "mini" },
      el("button", { type: "button", title: `Show ${y.name}`, onclick: () => { const at = list.findIndex(z => z.key === y.key); if (at >= 0 && !C.many) show(at); } }, el("img", { src: pic(y, true), alt: y.name, loading: "lazy" })),
      el("small", {}, y.name),
      el("div", {}, album && k > 0 && btn("◀", () => move(k, -1), "tiny"), album && k < n - 1 && btn("▶", () => move(k, 1), "tiny"), btn("✕", () => toggle(y), "tiny")))));
    tray.querySelectorAll(".tiny").forEach(b => b.setAttribute("aria-label", { "◀": "Earlier", "▶": "Later", "✕": "Take out" }[b.textContent]));
    none.hidden = n > 0;
    done.disabled = !n || S.desk.busy;
    done.textContent = album ? "Make the album" : n ? `Improve ${plural(n)}` : "Improve";
    storeDraft();
  };
  const move = (k, d) => { C.chosen.splice(k + d, 0, ...C.chosen.splice(k, 1)); mark(); };
  const toggle = x => {
    if (!x) return;
    if (has(x)) C.chosen = C.chosen.filter(y => y.key !== x.key);
    else C.chosen.push({ key: x.key, name: x.name, changed: x.changed, pdf: x.pdf });
    mark();
  };
  const show = n => {
    if (n < 0 || n >= list.length) return;
    C.at = n;
    const x = list[n];
    big.hidden = !!x.pdf; frame.hidden = !x.pdf;
    if (x.pdf) frame.src = "/pdf/" + x.key.slice(5); else { frame.removeAttribute("src"); big.src = pic(x); big.alt = `Photo ${x.name}`; }
    name.textContent = x.name;
    where.textContent = [`${n + 1} of ${list.length}`, x.text].filter(Boolean).join(" · ");
    prev.disabled = !n; next.disabled = n === list.length - 1;
    if (list[n + 1] && !list[n + 1].pdf) new Image().src = pic(list[n + 1]);         // ready before it is asked for
    mark();
    const e = strip.children[n];
    if (e) strip.scrollTo({ left: e.offsetLeft - strip.clientWidth / 2 + e.clientWidth / 2 });
  };
  C.keys = { ArrowLeft: () => show(C.at - 1), ArrowRight: () => show(C.at + 1), " ": () => toggle(list[C.at]) };

  const done = btn("", async () => {
    if (!album) {
      const r = await improveThese(C.chosen.map(x => x.name));
      if (r) { C = null; draw(); }
      return;
    }
    const pdf = C.as === "pdf";
    const r = await job("album", { items: C.chosen.map(x => x.key), title: C.title, note: C.note, order: C.order, pdf });
    C = null; dropDraft(); draw();
    toast(pdf ? `"${r.name}" is ready in the Albums folder.` : `"${r.name}" is ready in the Albums folder, with a zip file next to it that you can send to your family.`);
  }, "main");
  const from = el("select", { "aria-label": "Show pictures from", onchange: safely(async e => {
    if (e.target.value !== "other") C.source = e.target.value;
    else {
      const f = prompt("Which folder? Write the whole name:", "~/Pictures/");
      if (f) { const r = await ask("folder", { folder: f }); C.folders[r.folder] = r.items; C.source = r.folder; }
    }
    C.at = 0; draw(); }) },
    [["photos", "Finished photos"], S.improved.length && ["improved", "Improved photos"], S.documents.length && ["pages", "Documents"],
      ...Object.keys(C.folders).map(f => [f, f]), ["other", "Another folder..."]].filter(Boolean).map(([v, t]) => el("option", { value: v, selected: v === C.source }, t)));
  const field = (key, label, hint, area) => el("label", {}, el("span", {}, label), el(area ? "textarea" : "input", { value: C[key], placeholder: hint, oninput: e => { C[key] = e.target.value; storeDraft(); } }));
  const pickOne = (key, label, options) => el("label", {}, el("span", {}, label), el("select", { onchange: e => { C[key] = e.target.value; storeDraft(); } }, options.map(([v, t]) => el("option", { value: v, selected: v === C[key] }, t))));

  const views = el("div", { className: "row" }, album && from,
    btn(C.many ? "One at a time" : "Show them all", () => { C.many = !C.many; draw(); if (!C.many) window.scrollTo(0, 0); }),
    C.many && btn("Choose all", () => { list.filter(x => !has(x)).forEach(x => C.chosen.push({ key: x.key, name: x.name, changed: x.changed, pdf: x.pdf })); mark(); }),
    btn("Choose none", () => { if (C.chosen.length < 5 || confirm("Take out all of them?")) { C.chosen = []; mark(); } }),
    btn(album ? "Close and finish later" : "Close", () => { storeDraft(); C = null; draw(); }));
  const out = [
    el("h1", {}, album ? "Make an album" : "Which photos should be improved?"),
    el("p", { className: "muted" }, C.many ? "Click the ones you want." : "Go through them with the arrow keys. Press the space bar to choose one, or to take it out again."),
    views,
    el("div", { className: "choose" },
      el("div", {},
        list.length && !C.many ? el("div", { className: "bigpic" }, el("div", { className: "holder" }, big, frame), el("div", { className: "row" }, prev, add, next, name, where)) : null,
        list.length ? strip : el("p", { className: "note" }, "There is nothing here yet.")),
      el("div", { className: "card side" }, count, none, tray,
        album ? [field("title", "Name of the album", "Our family album"), field("note", "Words for the first page", "Summer at grandmother's house, 1998", true),
          pickOne("order", "Order", [["picked", "As shown above"], ["number", "By number or name"], ["date", "By date"]]),
          pickOne("as", "Save it as", [["web", "Web page and zip, to send"], ["pdf", "PDF, just the pictures"]])] : improveChoices(),
        done))];
  if (list.length && !C.many) show(C.at); else mark();
  if (!C.many) requestAnimationFrame(() => { if (C && strip.isConnected && list.length) show(C.at); });      // now the strip has a size
  return out;
}

document.addEventListener("keydown", ev => {
  if (!C || C.many || tab !== "tools" || ev.metaKey || ev.ctrlKey || ev.altKey || document.querySelector("dialog[open]")) return;
  if (ev.target.closest("input, textarea, select") || ev.key === " " && ev.target.closest("button, a")) return;
  const f = C.keys && C.keys[ev.key];
  if (f) { ev.preventDefault(); f(); }
});

// ---------------------------------------------------------------- improving

function improveChoices() {
  const how = { ...S.improve };
  const keepIt = safely(async () => { await ask("settings", { improve: how }); await refresh(); });
  const tick = (key, text) => el("label", {}, el("input", { type: "checkbox", checked: how[key], onchange: safely(async e => {
    how[key] = e.target.checked; await keepIt(); if (key === "keep") says(); }) }), text);
  const folder = el("input", { value: how.folder, onchange: safely(async e => {
    try { await ask("settings", { improve: { ...how, folder: e.target.value } }); } catch (x) { e.target.value = how.folder; throw x; }
    how.folder = e.target.value || "Improved photos"; await refresh(); toast("Better photos now go there."); }) });
  const place = el("label", {}, el("span", {}, "Folder for the better photos"), folder), note = el("p", { className: "note" }, 'The better photo takes the place of the finished one. The original moves to the folder "Before improving".');
  const says = () => { place.hidden = !how.keep; note.hidden = how.keep; };
  says();
  return [tick("colour", "Bring back faded colours"), tick("dust", "Remove small dust specks"), tick("keep", "Keep my originals as they are"), place, note];
}

async function improveThese(numbers) {
  if (!S.improve.keep && !confirm(`Replace ${plural(numbers.length)} with the better ones? The originals move to the folder "Before improving".`)) return null;
  const r = await job("improve", { numbers });
  draw();
  toast(r.kept ? `${r.count} improved ${r.count === 1 ? "copy is" : "copies are"} in the folder "${r.folder}". Your finished photos are unchanged.`
    : `${plural(r.count)} improved. The originals are in the folder "Before improving".`);
  return r;
}

// ---------------------------------------------------------------- documents

let openDoc = null, openPage = null;
const lookOf = p => [p.look, p.bright, p.contrast, p.sharp, p.turn].join("_");

function paperCard() {                        // on the Scan page
  const to = el("select", { "aria-label": "Put the page in" }, el("option", { value: "" }, "A new document"),
    [...S.documents].reverse().map(d => el("option", { value: d.id, selected: d.id === openDoc }, `Add to "${d.title}"`)));
  const scan = btn("Scan this page", () => scanPaper(Number(to.value) || null), "main big");
  const cm = S.settings.height ? S.settings.height / 10 : null;
  return el("div", { className: "card" },
    el("ol", {}, el("li", {}, "Lay the page face down at the end where scanning starts."),
      cm && cm < 29 && el("li", {}, `Only the first ${cm.toFixed(1)} cm of the glass is scanned. A longer page is done in two halves, and I join them.`),
      el("li", {}, "Close the lid and press Scan, or the Return key.")),
    el("label", {}, el("span", {}, "Put it in"), to),
    S.work.busy ? el("div", { id: "scanning", role: "status" }) : scan);
}

async function scanPaper(document, rest_of) {
  const r = await job("page", { document, rest_of });
  if (r.joined === false) toast("I could not join the two halves, so this is only the second one. Close it to try again, or save each half as its own page.");
  if (editing) return toast("The page is scanned. Finish this one first, then scan it again.");
  startEditing({ ...r, look: "clear", bright: 0, contrast: 0, sharp: 0 }, true);
}

const sliders = (now, change) => [["bright", "Brightness", -50], ["contrast", "Contrast", -50], ["sharp", "Sharpness", 0]].map(([k, text, min]) => el("label", {}, el("span", {}, text),
  el("input", { type: "range", min, max: k === "sharp" ? 100 : 50, step: 5, value: now[k] || 0, onchange: safely(e => change({ [k]: Number(e.target.value) })) })));
const paper = (name, l, small) => `/paper/${encodeURIComponent(name)}?look=${l.look}&bright=${l.bright || 0}&contrast=${l.contrast || 0}&sharp=${l.sharp || 0}${small ? "&small=1" : ""}`;

function paperTools(E) {                      // under the picture, when a page has just been scanned
  const looks = el("div", { className: "looks" }, Object.entries(S.looks).map(([k, text]) => el("button", { type: "button", className: "photo", "aria-pressed": String(E.look === k), onclick: () => { E.look = k; draw(); } },
    el("img", { src: paper(E.scan, { look: k }, true), alt: "" }), el("b", {}, text))));
  const doc = S.documents.find(d => d.id === E.document);
  const title = el("input", { value: E.title || "", placeholder: "Land papers, letter from uncle...", oninput: e => { E.title = e.target.value; } });
  return el("div", { className: "card" }, el("h2", {}, "How should it look?"), looks,
    el("div", { className: "three" }, sliders(E, x => { Object.assign(E, x); draw(); })),
    doc ? el("p", {}, "It goes in ", el("b", {}, doc.title), ".") : el("label", {}, el("span", {}, "Name of the document"), title),
    !E.joined && el("p", { className: "hint" }, "Is the page longer than the glass? ", btn("Scan the other end", async () => {
      if (!confirm("Turn the page round, so that its other end lies where scanning starts. Keep it face down and straight, and close the lid. Then press OK.")) return;
      const { scan, document } = E;
      editing = null;
      await scanPaper(document, scan);
    }, "link")));
}

async function savePaper(E) {
  const r = await job("save-pages", { scan: E.scan, boxes: E.boxes, document: E.document, title: E.title || "", look: E.look, bright: E.bright, contrast: E.contrast, sharp: E.sharp });
  editing = null; openDoc = r.document; openPage = null; tab = "documents"; draw(); window.scrollTo(0, 0);
  toast("The page is saved. Scan the next one, or save the document as a PDF or as pictures.");
}

function documentsPage() {
  const d = S.documents.find(x => x.id === openDoc);
  if (d) return documentPage(d);
  const another = btn("Scan a document", () => { kind = "paper"; go("scan"); }, "main");
  return [el("h1", {}, "Your documents"), el("p", { className: "muted" }, "Letters, certificates and other papers. Each one can have many pages, and can be saved as a PDF or as pictures."),
    el("div", { className: "row" }, another, S.documents.length > 0 && btn("Open the folder", () => ask("show", { what: "documents" }))),
    el("div", { className: "grid" }, [...S.documents].reverse().map(x => el("button", { type: "button", className: "photo", onclick: () => { openDoc = x.id; openPage = null; draw(); window.scrollTo(0, 0); } },
      x.pages.length ? el("img", { src: `/small/page:${x.pages[0].page}?${lookOf(x.pages[0])}`, alt: "", loading: "lazy" }) : null, el("b", {}, x.title), el("span", {}, plural(x.pages.length, "page")))))];
}

function documentPage(d) {
  const p = d.pages.find(x => x.page === openPage) || d.pages[0], at = d.pages.indexOf(p);
  const again = async () => { await refresh(); draw(); };
  const change = async x => { await ask("change-page", { page: p.page, ...x }); await again(); };
  const all = el("input", { type: "checkbox", checked: documentPage.all, onchange: e => { documentPage.all = e.target.checked; } });
  const look = x => change({ ...x, everywhere: all.checked });
  const title = el("input", { value: d.title, "aria-label": "Name of the document", onchange: safely(async e => { await ask("name-document", { document: d.id, title: e.target.value }); await refresh(); toast("Saved."); }) });
  const pdf = btn("Save as PDF", async () => { const r = await job("pdf", { document: d.id }); draw(); toast(`"${r.file}" is in the Documents folder.`); viewPdf(d.id, r.file); }, "main");
  const pictures = btn("Save as pictures (PNG)", async () => { const r = await job("pictures", { document: d.id }); draw(); toast(r.names.length === 1 ? `"${r.names[0]}" is in the Documents folder.` : `${r.names.length} pictures are in the Documents folder.`); }, "main");
  pdf.disabled = pictures.disabled = !d.pages.length || S.desk.busy;
  return [el("div", { className: "row" }, btn("All documents", () => { openDoc = null; draw(); }), el("div", { className: "title" }, title), pdf, pictures,
      d.pdf && btn("See the last PDF", () => viewPdf(d.id, d.title)), btn("Scan another page", () => { kind = "paper"; go("scan"); }),
      btn("Remove the document", async () => { if (!confirm(`Remove "${d.title}"? Its pages move to Documents, Removed pages.`)) return; await ask("remove-document", { document: d.id }); openDoc = null; await again(); })),
    p ? el("div", { className: "choose" }, el("div", {},
      el("div", { className: "bigpic" }, el("div", { className: "holder" }, el("img", { src: `/item/page:${p.page}?${lookOf(p)}`, alt: `Page ${at + 1}` })),
        el("div", { className: "row" }, btn("Turn left", () => change({ turn: 270 })), btn("Turn right", () => change({ turn: 90 })),
          at > 0 && btn("Earlier", () => change({ move: -1 })), at < d.pages.length - 1 && btn("Later", () => change({ move: 1 })),
          btn("Remove", async () => { if (!confirm(`Remove page ${at + 1}? It moves to Documents, Removed pages.`)) return; await ask("remove-page", { page: p.page }); openPage = null; await again(); }))),
      el("div", { className: "strip" }, d.pages.map((x, n) => el("button", { type: "button", className: "photo", "aria-current": x === p ? "true" : null, onclick: () => { openPage = x.page; draw(); } },
        el("img", { src: `/small/page:${x.page}?${lookOf(x)}`, alt: "", loading: "lazy" }), el("b", {}, `Page ${n + 1}`))))),
      el("div", { className: "card side" }, el("h2", {}, "How it looks"),
        el("div", { className: "pills" }, Object.entries(S.looks).map(([k, text]) => el("button", { type: "button", "aria-pressed": String(p.look === k), onclick: safely(() => look({ look: k })) }, text))),
        sliders(p, look), el("label", {}, all, "Do the same to every page"),
        el("p", { className: "hint" }, "The page itself is kept as it was scanned, so you can always change this.")))
      : el("p", { className: "note" }, "There are no pages in this document. Scan one.")];
}

function viewPdf(id, name) {
  const v = $("#viewer");
  v.replaceChildren(el("div", { className: "pdf" }, el("div", { className: "row" }, el("b", {}, name), el("a", { className: "button", href: `/pdf/${id}`, target: "_blank" }, "Open in a new tab"),
    btn("Show the file", () => ask("show", { what: "documents" })), btn("Close", () => v.close())), el("iframe", { src: `/pdf/${id}`, title: name })));
  if (!v.open) v.showModal();
}
