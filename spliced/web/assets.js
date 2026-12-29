/* The asset library (#/assets): every still, clip and sound the films are made of, across films and profiles: Higgsfield
   generations, ElevenLabs music, voice and effects, design exports, uploads, stock, and what a profile was drafted from.
   Pictures and video are grouped by where they come from (each profile, the films, Uploads, Made for the films, Stock
   footage), in rows where every tile keeps its shape, each group folding and showing two rows until you ask for all;
   clips play on hover. Sound is a list in sections by kind with a player docked at the bottom, like a music app:
   arrows step through, it plays on to the next. Data: /api/assets (film.py library_assets) and each profile's
   sources (Profiles.all()). */
window.AssetsView = (() => {
"use strict";
const $ = (s, el = document) => el.querySelector(s);
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const h = (html) => { const t = document.createElement("template"); t.innerHTML = html.trim(); return t.content.firstElementChild; };
const icon = (n) => window.icon(n);
const fileUrl = SP.fileUrl;
const SOURCES = { upload: "Uploaded", higgsfield: "Higgsfield", elevenlabs: "ElevenLabs", pexels: "Pexels", pixabay: "Pixabay", unsplash: "Unsplash", nasa: "NASA", openverse: "Openverse", stock: "Stock", code: "Made in code", blender: "Blender", design: "Design", placeholder: "Placeholder", reference: "Reference still", profile: "A profile's sources", other: "Other" };
// one row of kinds: pictures and video are rows of tiles, Sound a track list in sections by kind (Music, Effects, Voice)
const VKINDS = [["all", "All", "Every picture and video"], ["still", "Pictures", "Only pictures: stills, logos and frames"], ["clip", "Video", "Only video clips"]];
const SKINDS = [["music", "Music"], ["effect", "Effects"], ["voice", "Voice"]];
const SOUND = new Set(["music", "voice", "effect"]);
const ago = (s) => { if (!s) return ""; const d = Date.now() / 1000 - s; return d < 3600 ? `${Math.max(1, Math.floor(d / 60))}m ago` : d < 86400 ? `${Math.floor(d / 3600)}h ago` : `${Math.floor(d / 86400)}d ago`; };
const size = (b) => b == null ? "" : b > 1e6 ? `${(b / 1e6).toFixed(1)} MB` : `${Math.round(b / 1e3)} KB`;
let data = null, raf = 0;
const f = { view: "visuals", kind: "all", source: "all", film: "", profile: "", q: "", extras: false, stack: "" };   // source: all assets unless picked; stack: the one that is open

function readHash() {
  const p = new URLSearchParams(location.hash.split("?")[1] || "");
  f.kind = p.get("kind") || "all"; f.view = p.get("view") === "sound" || SOUND.has(f.kind) ? "sound" : "visuals"; f.source = p.get("source") || "all"; f.film = p.get("film") || ""; f.profile = p.get("profile") || ""; f.q = p.get("q") || ""; f.extras = p.get("extras") === "1"; f.stack = p.get("stack") || "";
}
function writeHash() {
  const p = new URLSearchParams();
  if (f.view === "sound") p.set("view", "sound"); if (f.kind !== "all") p.set("kind", f.kind); if (f.source !== "all") p.set("source", f.source);
  if (f.film) p.set("film", f.film); if (f.profile) p.set("profile", f.profile); if (f.q) p.set("q", f.q); if (f.extras) p.set("extras", "1"); if (f.stack) p.set("stack", f.stack);
  history.replaceState(null, "", "#/assets" + (p.toString() ? "?" + p : ""));
}
const role = (a) => a.type === "audio" ? a.role : a.type === "video" ? "clip" : "still";
const profName = (slug) => window.Profiles?.get(slug)?.name || slug;
// whose it is: its profile, its film, or for a file put straight into one of the project's folders (or the shared assets/), that folder
const whose = (a) => a.profile ? profName(a.profile) : a.film || (window.Folders ? Folders.name(a.folder) : "");
const byFolder = () => window.Folders?.any();
// made for the films: generated, rendered in Blender, or a sound made in code (the films' own effects)
const made = (a) => a.generated || a.source === "blender" || (a.type === "audio" && a.source === "code");
/** What each profile was drafted from, as assets: its pictures and films (a website's screenshots among them), the default profile first. */
function profileAssets() {
  const P = window.Profiles; if (!P?.all) return [];
  const def = P.default();
  return P.all().filter((p) => !p.away).sort((a, b) => (b.slug === def) - (a.slug === def)).flatMap((p) => (p.sources || [])
    .filter((x) => (x.kind === "image" || x.kind === "video") && x.file)
    .map((x) => ({ file: x.file, name: x.name, label: "", film: "", folder: "", profile: p.slug, engine: "", dir: "sources", type: x.kind === "video" ? "video" : "image",
      role: x.kind === "video" ? "clip" : "still", source: "profile", generated: false, stock: false, used: null, raw: false, size: x.bytes })));
}
const everything = () => [...profileAssets(), ...data.assets];
function match(a, ignore) {
  if (ignore !== "view" && (a.type === "audio") !== (f.view === "sound")) return false;
  if (ignore !== "kind" && ignore !== "view" && f.kind !== "all" && role(a) !== f.kind) return false;
  if (ignore !== "source" && f.source === "generated" && !made(a)) return false;
  if (ignore !== "source" && f.source === "stock" && !a.stock) return false;
  if (ignore !== "source" && !["generated", "all", "stock"].includes(f.source) && a.source !== f.source) return false;
  if (f.film && a.film !== f.film) return false;
  if (f.profile && a.profile !== f.profile) return false;
  if (ignore !== "folder" && byFolder() && !Folders.matches(a.folder)) return false;
  if (!f.extras && (a.raw || a.source === "placeholder")) return false;
  if (f.q) { const t = `${a.name} ${a.label || ""} ${a.file} ${a.prompt || ""} ${a.note || ""}`.toLowerCase(); for (const w of f.q.toLowerCase().split(/\s+/).filter(Boolean)) if (!t.includes(w)) return false; }
  return true;
}

async function render(main) {
  stop(); readHash(); document.body.dataset.dropAssets = "1";   // what the drop overlay says here (style.css)
  main.innerHTML = `<div class="view-head"><h1>Assets</h1><span class="meta">Loading…</span></div>`;
  try { [data] = await Promise.all([fetch("/api/assets").then((r) => r.json()), window.Profiles?.load?.(),
    fetch("/api/productions").then((r) => r.json()).then((l) => { for (const p of l || []) TITLES[p.slug] = p.title; }).catch(() => {})]); } catch { main.innerHTML = `<div class="empty">Spliced's server isn't answering. Start it with <b>${SP.cmd("open")}</b>.</div>`; return; }
  if (!location.hash.startsWith("#/assets")) return;
  draw(main);
}
/* ---------- stacks: the frames of one render shown as one card ----------
   The server marks every frame with its stack (film.py stack_assets) and still lists each one. Here a stack is one
   tile: its middle frame, the count, and the frames running under the pointer. Opening it shows every frame, each
   still its own asset with its own path. */
const stackOf = (id) => (data.stacks || []).find((s) => s.id === id);
const framesOf = (id) => data.assets.filter((a) => a.stack === id).sort((a, b) => a.frame - b.frame);
/** The filtered list with each stack folded into one entry, where it first appears: assets and {stack, frames}. */
function folded(list) {
  const out = [], at = new Map();
  for (const a of list) {
    const s = a.stack && stackOf(a.stack);
    if (!s) { out.push(a); continue; }
    if (at.has(s.id)) at.get(s.id).frames.push(a); else { const e = { stack: s, frames: [a] }; at.set(s.id, e); out.push(e); }
  }
  return out.map((e) => (e.stack && e.frames.length === 1 ? e.frames[0] : e));   // a search that finds one frame shows that frame
}
function stackTile(e, i, main) {
  const s = e.stack, frames = e.frames.slice().sort((a, b) => a.frame - b.frame), cover = frames[Math.floor(frames.length / 2)];
  const part = frames.length < s.count ? `${frames.length} of ${s.count}` : `${s.count}`;
  const el = h(`<button class="as-tile stack ${s.used === false ? "unused" : ""}" data-file="${esc(s.id)}" style="animation-delay:${Math.min(i, 30) * 14}ms" title="${esc(`${s.pattern}\nA stack: ${s.count} frames, ${s.first} to ${s.last}. Move across it to run through them; click to open every frame.`)}">
    <div class="th"><img alt="" src="${fileUrl(cover.file)}"><span class="stk as-tag">${icon("layout-list")}${part} frames</span><i class="run"></i></div>
    <div class="cap"><span class="nm">${esc(s.label || s.name)}</span><span class="sub">${esc(usedText(s))}</span><span class="src">${esc(whose(s))} · ${esc(SOURCES[s.source] || s.source)}</span></div></button>`);
  learn(el, s.id, $("img", el));
  // moving across the tile runs through the frames: a dozen of them, evenly spread, so a long render doesn't load whole
  const pick = Array.from({ length: Math.min(12, frames.length) }, (_, k) => frames[Math.round((k * (frames.length - 1)) / Math.max(1, Math.min(12, frames.length) - 1))]);
  const th = $(".th", el), img = $("img", el), run = $(".run", el);
  th.onmousemove = (ev) => { const r = th.getBoundingClientRect(), x = Math.max(0, Math.min(0.999, (ev.clientX - r.left) / r.width)), a = pick[Math.floor(x * pick.length)]; const u = fileUrl(a.file); if (img.getAttribute("src") !== u) img.src = u; run.style.width = `${x * 100}%`; };
  th.onmouseleave = () => { img.src = fileUrl(cover.file); run.style.width = "0"; };
  el.onclick = () => { f.stack = s.id; writeHash(); draw(main); main.scrollTop = 0; };
  return el;
}
function drawStack(main) {
  const s = stackOf(f.stack), frames = framesOf(f.stack);
  main.innerHTML = "";
  const back = () => { f.stack = ""; writeHash(); draw(main); };
  if (!s) { main.append(h(`<div class="view-head"><h1><a class="crumb" href="#/assets">Assets</a></h1></div>`), h(`<div class="empty">That stack is gone: its frames were removed or renamed.</div>`)); return; }
  const w = s.pattern.split("#").length - 1, num = (n) => String(n).padStart(w, "0");
  const head = h(`<div class="view-head"><h1><a class="crumb" href="#/assets" data-a="back">Assets</a><span class="sep">/</span><span class="nm">${esc(s.label || s.name)}</span></h1>
    <span class="meta">${s.count} frames, ${num(s.first)} to ${num(s.last)} · ${esc(whose(s))} · ${esc(SOURCES[s.source] || s.source)} · ${size(s.size)}</span><span class="spacer"></span>
    <button class="icon-btn sm" data-a="pattern" title="Copy the frames' path, with # for the number: what to hand to your AI or to code that plays the sequence">${icon("copy")}Copy the path</button></div>`);
  $('[data-a="back"]', head).onclick = (ev) => { ev.preventDefault(); back(); };
  $('[data-a="pattern"]', head).onclick = () => navigator.clipboard?.writeText(s.pattern).then(() => window.crToast?.(`Copied: ${s.pattern}`));
  main.append(head);
  const grid = h(`<div class="as-grid frames"></div>`);
  frames.forEach((a, i) => { const t = tile(a, i, frames); $(".nm", t).textContent = `Frame ${num(a.frame)}`; $(".sub", t).textContent = a.name; grid.append(t); });
  main.append(grid);
  main.append(h(`<p class="as-foot">Each frame is its own file and can be used on its own. The stack is only how they are shown.</p>`));
}

/* ---------- groups: where things come from ----------
   Each profile's sources (the default first), the films (one group, each film's own files under its name), each of
   the project's folders, then Uploads, Made for the films and Stock footage across the films. A group folds
   (remembered in this browser) and shows two rows until +N. */
const FOLD_KEY = "cr.assetsFolded";
const folds = new Set((() => { try { return JSON.parse(localStorage.getItem(FOLD_KEY) || "[]"); } catch { return []; } })());
const whole = new Set();   // groups (and films) shown whole this visit (+N)
const ROW_H = 132, FILM_H = 118, GAP = 8;   // a row's height in a group, and in a film inside Films
const TITLES = {};   // a film's title by its slug, for the group headings
const filmName = (slug) => TITLES[slug] || slug;
const filmLink = (a) => a.film && ["remotion", "hyperframes"].includes(a.engine) ? `#/studio/${encodeURIComponent(a.film)}/assets` : "";
/** Whether a file is used, in words: "Used in <film>", "Not used yet", or nothing when nobody knows. A file added to the
    project itself says every film that uses it (used_in, film.py _say_used). */
const usedText = (a) => a.used_in?.length ? `Used in ${a.used_in.length === 1 ? filmName(a.used_in[0]) : `${a.used_in.length} films`}` : a.used === false ? "Not used yet" : a.used ? (a.film ? `Used in ${filmName(a.film)}` : "Used") : "";
/** A profile's group, said simply: the default, or what it was read from (its websites and how many files). */
function profSub(slug) {
  if (slug === window.Profiles?.default()) return "your default profile";
  const srcs = window.Profiles?.get(slug)?.sources || [], sites = srcs.filter((x) => x.kind === "site").map((x) => x.name.replace(/\.site\.md$/, ""));
  const files = srcs.filter((x) => x.kind !== "site" && !sites.some((st) => x.name.startsWith(`${st} `))).length;
  const bits = [sites.join(", "), files ? `${files} file${files > 1 ? "s" : ""}` : ""].filter(Boolean);
  return bits.length ? `read from ${bits.join(" and ")}` : "what it was drafted from";
}
function groupOf(a) {
  if (a.profile) return { key: `p:${a.profile}`, rank: 0, name: profName(a.profile), sub: profSub(a.profile),
    href: `#/profiles/${encodeURIComponent(a.profile)}`, link: "Open profile", tip: `Open ${profName(a.profile)}: its look, its rules and what it was drafted from` };
  const added = { key: "uploads", rank: 3, name: "Uploads", sub: "files you added" };
  if (a.used_in) return added;   // added in Assets, in no film (assets/uploads/)
  if (a.engine === "folder" || a.engine === "shared") {   // a file put straight into one of the project's folders (or the shared assets/): under that folder
    const name = (window.Folders ? Folders.name(a.folder) : "") || a.folder || "Shared";
    return { key: `d:${a.folder || ""}`, rank: 2, name, sub: a.folder ? `files in ${a.folder}/` : "files every folder shares" };
  }
  if (a.source === "upload") return added;
  if (a.stock) return { key: "stock", rank: 5, name: "Stock footage", sub: "free photos and clips, with author and licence" };
  if (made(a)) return { key: "made", rank: 4, name: "Made for the films", sub: "generated, rendered in Blender, or made in code" };
  const name = (a.film && filmName(a.film)) || (window.Folders ? Folders.name(a.folder) : "") || "Shared", folder = a.film && a.folder && window.Folders ? Folders.name(a.folder) : "";
  return { key: "films", rank: 1, name: "Films", sub: "what each film uses",
    film: { key: `f:${a.film}|${a.folder || ""}`, name, folder, href: filmLink(a), tip: `Open ${name} with its assets beside it` } };
}
function groupsOf(list) {
  const by = new Map();
  for (const a of list) {
    const g = groupOf(a);
    if (!by.has(g.key)) by.set(g.key, { ...g, items: [], films: g.film ? new Map() : null });
    const G = by.get(g.key);
    G.items.push(a);
    if (G.films) { if (!G.films.has(g.film.key)) G.films.set(g.film.key, { ...g.film, items: [] }); G.films.get(g.film.key).items.push(a); }
  }
  return [...by.values()].map((g) => ({ ...g, films: g.films && [...g.films.values()] })).sort((x, y) => x.rank - y.rank);   // stable: within a kind, the newest first
}
/* "From": everywhere, a profile, a film, uploads, made for the films, stock footage, or what made it; and drafts. */
function fromLabel() {
  const bits = [];
  if (f.profile) bits.push(profName(f.profile));
  if (f.film) bits.push(filmName(f.film));
  if (f.source !== "all") bits.push({ generated: "Made for the films", stock: "Stock footage", upload: "Uploads" }[f.source] || SOURCES[f.source] || f.source);
  return bits.join(", ") || "Everywhere";
}
function fromMenu(anchor, main) {
  const all = everything(), profs = [...new Set(all.filter((a) => a.profile).map((a) => a.profile))];
  const films = data.films.filter((x) => !byFolder() || Folders.matches(x.folder) || x.slug === f.film);
  const makers = Object.keys(SOURCES).filter((k) => !["upload", "stock", "profile"].includes(k) && all.some((a) => a.source === k));
  const row = (lbl, hint = "") => `<span class="lbl">${esc(lbl)}</span>${hint ? `<span class="c">${esc(hint)}</span>` : ""}`;
  const none = !f.profile && !f.film && f.source === "all";
  CR.menu(anchor, [
    { value: "all", on: none, html: row("Everywhere") },
    ...profs.map((p, i) => ({ value: `profile:${p}`, sep: i === 0, on: f.profile === p, html: row(profName(p), "profile") })),
    ...films.map((x, i) => ({ value: `film:${x.slug}`, sep: i === 0, on: f.film === x.slug, html: row(filmName(x.slug), x.engine === "beds" ? "beds" : "film") })),
    { value: "src:upload", sep: true, on: f.source === "upload", html: row("Uploads") },
    { value: "src:generated", on: f.source === "generated", html: row("Made for the films", "generated, Blender, code") },
    { value: "src:stock", on: f.source === "stock", html: row("Stock footage") },
    ...makers.map((k, i) => ({ value: `src:${k}`, sep: i === 0, on: f.source === k, html: row(SOURCES[k], "made with") })),
    { value: "drafts", sep: true, on: f.extras, html: row("Show drafts", "placeholders, raw takes") },
  ], (v) => {
    if (v === "drafts") f.extras = !f.extras;
    else { f.profile = ""; f.film = ""; f.source = "all";
      if (v.startsWith("profile:")) f.profile = v.slice(8); else if (v.startsWith("film:")) f.film = v.slice(5); else if (v.startsWith("src:")) f.source = v.slice(4); }
    writeHash(); draw(main);
  });
}

function draw(main) {
  document.getElementById("sp-player")?.remove(); rowsRO?.disconnect(); boxes.clear();
  if (f.stack && f.view === "visuals") return drawStack(main);
  const all = everything(), list = all.filter((a) => match(a));
  main.innerHTML = "";
  const kind = f.view === "sound" ? "sound" : f.kind;
  const head = h(`<div class="view-head as-head"><h1>Assets</h1><span class="spacer"></span>
    <div class="seg as-seg" id="as-kind" role="group" aria-label="Kind">${[...VKINDS, ["sound", "Sound", "Music, effects and voice, as a list with a player"]].map(([k, l, tip]) => `<button data-v="${k}" class="${kind === k ? "on" : ""}" aria-pressed="${kind === k}" title="${esc(tip)}">${l}</button>`).join("")}</div>
    <button class="as-from" data-a="from" title="Where it comes from: everywhere, a profile, a film, uploads, stock footage, or what made it. Drafts are here too">From <b>${esc(fromLabel())}</b>${icon("chevron-down")}</button>
    <label class="as-search" title="${f.view === "sound" ? "Search the names, prompts and notes of the films' sounds" : stockOn() ? "Search your films' and profiles' pictures and video, and below them photos and clips from free libraries (Pexels, Pixabay, Unsplash, NASA, Openverse) to add to a film" : "Search your films' and profiles' pictures and video"}">${icon("search")}<input placeholder="Search" value="${esc(f.q)}" spellcheck="false" aria-label="Search assets"></label>
    <button class="as-add" data-a="upload" title="Add your own files from this computer (or drop them anywhere here)">${icon("plus")}Add files</button></div>`);
  $('[data-a="upload"]', head).onclick = (e) => uploadPop(e.currentTarget, main);
  $('[data-a="from"]', head).onclick = (e) => fromMenu(e.currentTarget, main);
  head.querySelectorAll("#as-kind button").forEach((b) => (b.onclick = () => {
    const v = b.dataset.v, was = f.view;
    if (v === "sound") { if (was === "sound" && f.kind === "all") return; f.view = "sound"; f.kind = "all"; } else { f.view = "visuals"; f.kind = v; }
    writeHash(); if (was === "sound" && f.view !== "sound") stop(); draw(main);
  }));
  main.append(head);
  if (byFolder()) main.append(Folders.chips(() => draw(main), Folders.count(all.filter((a) => match(a, "folder")), (a) => a.folder)));
  $(".as-search input", head).onkeydown = (e) => { if (e.key === "Enter") { clearTimeout(extT); f.q = e.target.value.trim(); writeHash(); draw(main); searchExt(main, true); } };
  let qT; $(".as-search input", head).oninput = (e) => { clearTimeout(qT); qT = setTimeout(() => { f.q = e.target.value.trim(); writeHash(); const pos = e.target.selectionStart; draw(main); const inp = $(".as-search input", main); inp.focus(); inp.setSelectionRange(pos, pos); clearTimeout(extT); extT = setTimeout(() => searchExt(main), 450); }, 200); };

  const ext = f.view === "visuals" && f.q.length >= 2 && stockOn();   // a search in pictures and video reaches the free libraries too (unless a plug-in turned stock off)
  if (!list.length) {
    main.append(h(`<div class="empty as-empty${ext ? " sm" : ""}">${ext ? `Nothing in your films or profiles matches “${esc(f.q)}”.` : `Nothing here with these filters.${f.source === "generated" ? " Made for the films means Higgsfield, ElevenLabs, Blender and sounds made in code; pick <b>Everywhere</b> under From to see everything." : ""}`}</div>`));
    if (ext) extSection(main); else if (f.view === "sound") playerBar();
    return;
  }
  if (f.view === "visuals") {
    const wrap = h(`<div class="as-groups"></div>`);
    for (const g of groupsOf(list)) {
      const shut = folds.has(g.key);
      const sec = h(`<section class="as-grp ${shut ? "shut" : ""}"><div class="as-grp-h ${shut ? "shut" : ""}"><button class="as-fold" title="${shut ? "Show" : "Fold away"} ${esc(g.name)}" aria-expanded="${!shut}">${icon("chevron-down")}<b>${esc(g.name)}</b><span class="as-grp-sub">${esc(g.sub)}</span></button>
        <span class="spacer"></span>${g.href ? `<a class="as-grp-link" href="${esc(g.href)}" title="${esc(g.tip)}">${esc(g.link)}</a>` : ""}</div></section>`);
      $(".as-fold", sec).onclick = () => { shut ? folds.delete(g.key) : folds.add(g.key); localStorage.setItem(FOLD_KEY, JSON.stringify([...folds])); draw(main); };
      if (!shut) {
        if (g.films) {   // Films: each film under its own name, side by side while they fit
          const films = h(`<div class="as-films"></div>`);
          for (const fm of g.films) {
            const blk = h(`<div class="as-film">${fm.href ? `<a class="as-fn" href="${esc(fm.href)}" title="${esc(fm.tip)}">${esc(fm.name)}</a>` : `<span class="as-fn">${esc(fm.name)}</span>`}${fm.folder ? `<span class="as-fn-in">in ${esc(fm.folder)}</span>` : ""}</div>`);
            blk.append(rowsBox(folded(fm.items), FILM_H, fm.key, fm.name, true));
            films.append(blk);
          }
          sec.append(films);
        } else sec.append(rowsBox(folded(g.items), ROW_H, g.key, g.name, false));
      }
      wrap.append(sec);
    }
    main.append(wrap);
    boxes.forEach(justify);
    let w0 = wrap.clientWidth;
    rowsRO = new ResizeObserver(() => { if (wrap.isConnected && wrap.clientWidth !== w0) { w0 = wrap.clientWidth; boxes.forEach(justify); } });
    rowsRO.observe(wrap);
    if (ext) extSection(main);
  } else { soundList(main, list); playerBar(); }
}

/* ---------- rows of tiles ----------
   Every tile keeps its picture's shape, and a full row fills the width exactly (its height gives a little). A group
   shows two rows, the second ending with +N for the rest. A tile's shape is learned when its picture loads, and the
   rows are laid out again then, and when the page changes width. */
const boxes = new Set();
let rowsRO = null, relayRaf = 0;
const ars = new Map();   // a file's (or a stack's) width over height
const pending = new Set();
const keyOf = (e) => (e.stack ? e.stack.id : e.file);
const arOf = (e) => ars.get(keyOf(e)) || (e.type === "video" ? 16 / 9 : 1.5);
function learn(el, key, img) {
  const set = () => {
    if (!img.naturalWidth) return;
    const ar = Math.max(0.42, Math.min(2.6, img.naturalWidth / img.naturalHeight)), was = ars.get(key);
    if (was && Math.abs(was - ar) < 0.01) return;
    ars.set(key, ar);
    const box = el.closest(".as-rows"); if (!box || !box._st) return;
    pending.add(box);
    if (!relayRaf) relayRaf = requestAnimationFrame(() => { relayRaf = 0; pending.forEach(justify); pending.clear(); });
  };
  img.addEventListener("load", set); if (img.complete) set();   // (a tile made from a template is complete before it loads)
}
function rowsBox(entries, H, key, name, fit) {
  const box = h(`<div class="as-grid as-rows"></div>`);
  box._st = { entries: entries.slice(0, 400), H, key, name, fit, els: new Map() };
  boxes.add(box);
  return box;
}
function justify(box) {
  const st = box._st; if (!box.isConnected) return;
  const H = st.H, MORE = { more: 1 };
  const nat = (row) => row.reduce((s, e) => s + (e.more ? H : H * arOf(e)) + GAP, -GAP);
  let W;
  if (st.fit) {   // a film inside Films is as wide as its tiles, up to the whole width
    const all = box.closest(".as-films")?.clientWidth || 1000;
    W = Math.floor(Math.min(nat(st.entries), all));
    box.parentElement.style.width = `${W}px`;
  } else W = box.clientWidth || 1000;
  // greedy rows at the target height; a row is full once its tiles reach the width
  const rows = []; let row = [], x = 0;
  for (const e of st.entries) { const w = H * arOf(e); if (row.length && x + w > W) { rows.push(row); row = []; x = 0; } row.push(e); x += w + GAP; }
  if (row.length) rows.push(row);
  let out = rows, more = 0;
  if (!whole.has(st.key) && rows.length > 2) {   // two rows; the second ends with +N
    const r2 = rows[1].slice();
    while (r2.length > 1 && nat([...r2, MORE]) > W) r2.pop();
    more = st.entries.length - rows[0].length - r2.length;
    out = [rows[0], [...r2, MORE]];
  }
  const kids = [];
  out.forEach((r, i) => {
    const sum = r.reduce((s, e) => s + (e.more ? 1 : arOf(e)), 0), need = (W - GAP * (r.length - 1)) / sum;
    const full = i < out.length - 1 || (more > 0 && i === 1) || nat(r) > W * 0.82, fill = full && need <= H * 1.3, rh = Math.round(fill ? need : H);
    let used = 0;
    r.forEach((e, j) => {
      let w = Math.floor(rh * (e.more ? 1 : arOf(e)));
      if (fill && j === r.length - 1) w = Math.max(40, W - GAP * (r.length - 1) - used);
      used += w;
      let el;
      if (e.more) { el = h(`<button class="as-more" title="Show all of ${esc(st.name)}">+${more}</button>`); el.onclick = () => { whole.add(st.key); justify(box); }; }
      else { el = st.els.get(e); if (!el) { el = e.stack ? stackTile(e, 0, $("#main")) : tile(e, 0); st.els.set(e, el); } }
      el.style.width = `${w}px`; el.style.height = `${rh}px`; el.classList.toggle("narrow", !e.more && w < 150);
      kids.push(el);
    });
  });
  if (kids.length !== box.children.length || kids.some((k, i) => box.children[i] !== k)) box.replaceChildren(...kids);
}
function tile(a, i, among) {   // among: the frames of the stack this one is shown in, so the viewer can step through them
  const src = a.type === "video" ? `/api/frame?file=${encodeURIComponent(a.file)}&t=0.6&w=480&v=${Math.round(a.mtime || 0)}` : fileUrl(a.file);
  const el = h(`<div class="as-tile ${a.used === false ? "unused" : ""}" data-file="${esc(a.file)}" role="button" tabindex="0" style="animation-delay:${Math.min(i, 30) * 14}ms" title="${esc(`${a.label || a.name}: click to open it. ${a.file}`)}">
    <div class="th"><img ${a.type === "video" ? 'loading="lazy"' : ""} alt="" src="${src}">${a.type === "video" ? `<span class="as-dur">${icon("play")}<span></span></span>` : ""}
      <button class="as-tile-more" data-a="more" title="More: open it, copy the path, open its film or profile">${icon("ellipsis")}</button></div>
    <div class="cap"><span class="nm">${esc(a.label || a.name)}</span><span class="sub">${esc(usedText(a))}</span><span class="src">${esc(whose(a))} · ${esc(SOURCES[a.source] || a.source)}</span></div></div>`);
  learn(el, a.file, $("img", el));
  if (a.type === "video") {
    const th = $(".th", el);
    if (durs.has(a.file)) $(".as-dur span", el).textContent = mmss(durs.get(a.file));
    else measure(a, (d) => { $(".as-dur span", el).textContent = mmss(d); });
    el.onmouseenter = () => { if (th.querySelector("video")) return; const v = document.createElement("video"); v.muted = true; v.loop = true; v.playsInline = true; v.src = fileUrl(a.file); th.append(v); v.play().catch(() => {}); };
    el.onmouseleave = () => th.querySelector("video")?.remove();
  }
  $('[data-a="more"]', el).onclick = (e) => { e.stopPropagation(); tileMenu(e.currentTarget, a, among); };
  el.onclick = () => preview(a, among);
  el.onkeydown = (e) => { if ((e.key === "Enter" || e.key === " ") && e.target === el) { e.preventDefault(); preview(a, among); } };
  return el;
}
function tileMenu(anchor, a, among) {
  const go = a.profile ? `#/profiles/${encodeURIComponent(a.profile)}` : filmLink(a);
  CR.menu(anchor, [
    { value: "open", html: `${icon("maximize-2")}<span class="lbl">Open</span>` },
    { value: "copy", html: `${icon("copy")}<span class="lbl">Copy the path</span>` },
    ...(go ? [{ value: "go", html: `${icon(a.profile ? "palette" : "film")}<span class="lbl">${a.profile ? `Open ${esc(profName(a.profile))}` : `Open ${esc(a.film)}`}</span>` }] : []),
  ], (v) => {
    if (v === "open") preview(a, among);
    else if (v === "copy") navigator.clipboard?.writeText(a.file).then(() => window.crToast?.("Path copied"));
    else if (v === "go") location.hash = go;
  });
}
/* ---------- Sound: the list and the player ----------
   A list in sections by kind (Music, Effects, Voice), each sound a row: play, its name, its waveform, where it is used
   and what made it, and its length. A player sits at the foot of the page, like a music app's: arrows step through,
   and it plays on to the next or loops the one sound. */
const title = (a) => a.label || String(a.name).replace(/\.[a-z0-9]+$/i, "").replace(/[-_]+/g, " ").replace(/^\w/, (c) => c.toUpperCase());
const KIND = { music: "Music", voice: "Voice", effect: "Effect" };
const mmss = (t) => !isFinite(t) || t == null ? "" : `${Math.floor(t / 60)}:${String(Math.floor(t % 60)).padStart(2, "0")}`;
const len = (t) => !isFinite(t) || t == null ? "" : t < 10 ? `${t.toFixed(1)}s` : mmss(t);   // effects are short: tenths count
const durs = new Map(), peaks = new Map();
/** Where a sound is used and what made it, in one line. */
const soundLine = (a) => [usedText(a) || whose(a), SOURCES[a.source] || a.source].filter(Boolean).join(" · ");
// when a sound ends: play through the list, or loop it to hear it again and again (short effects); kept in this browser
let queue = [], cur = -1, now = null, audio = null, smode = localStorage.getItem("cr.sndMode") === "loop" ? "loop" : "through", durObs = null;
function soundList(main, list) {
  const parts = SKINDS.map(([k, l]) => [l, list.filter((a) => a.role === k)]).filter(([, x]) => x.length);
  queue = parts.flatMap(([, x]) => x).slice(0, 600);
  cur = now ? queue.findIndex((a) => a.file === now.file) : -1;   // the sound playing keeps playing when the filters change
  const box = h(`<div class="snd-list"></div>`);
  durObs?.disconnect();
  durObs = new IntersectionObserver((es) => es.forEach((e) => { if (!e.isIntersecting) return; durObs.unobserve(e.target); const i = +e.target.dataset.i, a = queue[i];
    if (!durs.has(a.file)) measure(a, (d) => { const x = e.target.querySelector(".dur"); if (x) x.textContent = len(d); });
    wantPeaks(a); }), { rootMargin: "200px" });
  let i = 0;
  for (const [l, items] of parts) {
    if (i >= queue.length) break;
    box.append(h(`<div class="snd-h">${esc(l)}</div>`));
    for (const a of items) {
      if (i >= queue.length) break;
      const n = i++;
      const el = h(`<div class="snd-row ${a.used === false ? "unused" : ""}" data-i="${n}" data-file="${esc(a.file)}" title="${esc(`${title(a)}: click to play it (Space). ${a.file}`)}">
        <button class="snd-pp" title="Play (Space)">${icon("play")}</button>
        <span class="snd-n">${esc(title(a))}</span>
        <canvas class="snd-w" aria-hidden="true"></canvas>
        <span class="snd-u">${esc(soundLine(a))}</span>
        <span class="snd-l dur">${len(durs.get(a.file))}</span>
        <button class="icon-btn sm sq ghost tc-copy" data-copy="${esc(a.file)}" title="Copy the path">${icon("copy")}</button></div>`);
      el.onclick = (e) => {
        if (e.target.closest(".tc-copy")) return;
        if (n === cur && audio && e.target.closest(".snd-w") && audio.duration) { const r = e.target.getBoundingClientRect(); audio.currentTime = Math.max(0, Math.min(1, (e.clientX - r.left) / r.width)) * audio.duration; if (audio.paused) toggle(); return; }
        n === cur && audio ? toggle() : playAt(n);
      };
      box.append(el); durObs.observe(el);
    }
  }
  main.append(box);
  requestAnimationFrame(() => { box.querySelectorAll(".snd-row").forEach((r) => drawRow(+r.dataset.i)); paintRows(); });
}
let measuring = 0; const waitQ = [];
function measure(a, done) {   // a file's length from its metadata, a few at a time
  if (!a) return;
  if (durs.has(a.file)) return done?.(durs.get(a.file));
  if (measuring >= 4) { waitQ.push([a, done]); return; }
  measuring++;
  const x = new Audio(); x.preload = "metadata";
  const end = () => { measuring--; x.src = ""; const nx = waitQ.shift(); if (nx) measure(...nx); };
  x.onloadedmetadata = () => { durs.set(a.file, x.duration); done?.(x.duration); end(); };
  x.onerror = end; x.src = fileUrl(a.file);
}
/* The player at the foot of the page. It is fixed over the bottom of the page (outside it, so the page's own
   scrolling never moves it) and follows the page's edges when they move. */
let dockRO = null;
function placeDock() {
  const d = document.getElementById("sp-player"), m = document.getElementById("main"); if (!d || !m) return;
  const r = m.getBoundingClientRect(), bar = m.offsetWidth - m.clientWidth;
  d.style.left = `${r.left}px`; d.style.width = `${Math.max(0, r.width - bar)}px`; d.style.bottom = `${Math.max(0, innerHeight - r.bottom)}px`;
}
function playerBar() {
  const el = h(`<div class="snd-dock" id="sp-player" role="region" aria-label="Sound player"></div>`);
  document.body.append(el);
  placeDock();
  dockRO?.disconnect(); dockRO = new ResizeObserver(placeDock); dockRO.observe(document.getElementById("main"));
  window.addEventListener("resize", placeDock);
  paintPlayer();
  return el;
}
function playAt(i) {
  const a = queue[i]; if (!a) return;
  if (audio) { audio.onended = null; audio.pause(); }
  cur = i; now = a; audio = new Audio(fileUrl(a.file));
  SP.context.set("asset", () => (now ? { ...here(now), ...(audio ? { at: +audio.currentTime.toFixed(2) } : {}) } : null));
  audio.loop = smode === "loop";
  audio.onended = () => { if (smode === "through" && cur >= 0 && cur < queue.length - 1) playAt(cur + 1); else { paintRows(); paintPlayer(); } };
  audio.onloadedmetadata = () => { durs.set(a.file, audio.duration); paintPlayer(); };
  audio.onplay = audio.onpause = () => { paintRows(); paintPlayer(); };
  audio.play().catch(() => {});
  wantPeaks(a);
  paintRows(); paintPlayer();
  document.querySelector(`.snd-row[data-i="${i}"]`)?.scrollIntoView({ block: "nearest", behavior: "smooth" });
  cancelAnimationFrame(raf);
  const tick = () => {
    raf = requestAnimationFrame(tick);
    if (!audio) return;
    const p = audio.duration ? audio.currentTime / audio.duration : 0;
    const t = document.getElementById("sp-t"); if (t) t.textContent = mmss(audio.currentTime);
    const b = document.querySelector("#sp-bar i"); if (b) b.style.width = `${p * 100}%`;
    drawRow(cur);
  };
  tick();
}
function toggle() {
  if (!audio) { playAt(cur >= 0 ? cur : 0); return; }
  if (cur < 0 && audio.paused && audio.ended) { playAt(0); return; }
  if (audio.paused) audio.play().catch(() => {}); else audio.pause();
  paintRows(); paintPlayer();
}
function step(d, button) {   // the back button works like a music app's: a few seconds in, it restarts the sound first
  if (!queue.length) return;
  if (button && d < 0 && audio && audio.currentTime > 3) { audio.currentTime = 0; if (audio.paused) toggle(); return; }
  playAt(Math.max(0, Math.min(queue.length - 1, (cur < 0 ? (d > 0 ? -1 : 0) : cur) + d)));
}
function setSMode(m, viaKey) {
  smode = m; localStorage.setItem("cr.sndMode", m);
  if (audio) audio.loop = m === "loop";
  paintPlayer();
  if (viaKey) window.crToast?.(m === "loop" ? "Looping this sound" : "Playing through the list");
}
function paintRows() {
  const on = audio && !audio.paused;
  document.querySelectorAll(".snd-row").forEach((r) => {
    const me = +r.dataset.i === cur, b = $(".snd-pp", r); r.classList.toggle("cur", me); r.classList.toggle("on", me && on);
    b.innerHTML = icon(me && on ? "pause" : "play"); b.title = me && on ? "Pause (Space)" : "Play (Space)";
    drawRow(+r.dataset.i);
  });
}
function paintPlayer() {
  const el = document.getElementById("sp-player"); if (!el) return;
  const a = now, on = audio && !audio.paused, K = window.KB, kl = (id, d) => K.label(K.get(id)[0] || d);
  el.classList.toggle("idle", !a);
  if (!a) { el.innerHTML = `<span class="snd-dock-e">${icon("audio-lines")}Pick a sound to hear it. ${esc(kl("sPrev", "ArrowUp"))} and ${esc(kl("sNext", "ArrowDown"))} move through the list, Space plays.</span>`; return; }
  const p = audio && audio.duration ? audio.currentTime / audio.duration : 0;
  el.innerHTML = `<button class="snd-ib" data-a="prev" title="Previous (${esc(kl("sPrev", "ArrowUp"))})">${icon("step-back")}</button>
    <button class="snd-ib snd-ib-pp" data-a="pp" title="${on ? "Pause" : "Play"} (Space)">${icon(on ? "pause" : "play")}</button>
    <button class="snd-ib" data-a="next" title="Next (${esc(kl("sNext", "ArrowDown"))})">${icon("step-forward")}</button>
    <b>${esc(title(a))}</b><span class="snd-dock-m">${esc(KIND[a.role] || a.role)} · ${esc(soundLine(a))}</span>
    <span class="snd-tm" id="sp-t">${mmss(audio?.currentTime || 0)}</span><span class="snd-bar" id="sp-bar" title="Drag to move through the sound (← and →)"><i style="width:${p * 100}%"></i></span><span class="snd-tm" id="sp-d">${mmss(audio?.duration || durs.get(a.file)) || "0:00"}</span>
    <button class="snd-ib ${smode === "loop" ? "on" : ""}" data-a="loop" aria-pressed="${smode === "loop"}" title="${smode === "loop" ? "Looping this sound. Click to play through the list instead" : "Loop this sound, to hear it again and again. Now it plays on through the list"} (L)">${icon("repeat-1")}</button>
    <button class="snd-ib" data-a="copy" title="Copy the path">${icon("copy")}</button>`;
  $('[data-a="prev"]', el).onclick = () => step(-1, true);
  $('[data-a="next"]', el).onclick = () => step(1);
  $('[data-a="pp"]', el).onclick = () => toggle();
  $('[data-a="loop"]', el).onclick = () => setSMode(smode === "loop" ? "through" : "loop");
  $('[data-a="copy"]', el).onclick = () => now && navigator.clipboard?.writeText(now.file).then(() => window.crToast?.("Path copied"));
  const bar = $("#sp-bar", el);
  let drag = false;
  const seekAt = (e) => { if (!audio || !audio.duration) return; const r = bar.getBoundingClientRect(); audio.currentTime = Math.max(0, Math.min(1, (e.clientX - r.left) / r.width)) * audio.duration; };
  bar.onpointerdown = (e) => { drag = true; bar.setPointerCapture(e.pointerId); seekAt(e); };
  bar.onpointermove = (e) => drag && seekAt(e);
  bar.onpointerup = () => (drag = false);
}
/* The waveforms: each row's sound read once (two at a time), drawn as thin bars; the sound playing lights up as it plays. */
let actx = null, decoding = 0;
const peakQ = [];
function wantPeaks(a) {
  if (!a || peaks.has(a.file)) return;
  if (decoding >= 2) { if (!peakQ.includes(a)) peakQ.push(a); return; }
  decoding++;
  loadPeaks(a).finally(() => { decoding--; const nx = peakQ.shift(); if (nx) wantPeaks(nx); });
}
async function loadPeaks(a) {
  if (peaks.has(a.file)) return;
  peaks.set(a.file, null);
  try {
    actx = actx || new (window.AudioContext || window.webkitAudioContext)();
    const buf = await actx.decodeAudioData(await (await fetch(fileUrl(a.file))).arrayBuffer());
    const ch = buf.getChannelData(0), n = 200, step = Math.floor(ch.length / n) || 1, out = [];
    for (let i = 0; i < n; i++) { let m = 0; for (let j = i * step, e = Math.min(ch.length, j + step); j < e; j += 8) m = Math.max(m, Math.abs(ch[j])); out.push(m); }
    const top = Math.max(...out, 0.01); peaks.set(a.file, out.map((v) => v / top));
  } catch { peaks.delete(a.file); }
  queue.forEach((x, i) => { if (x.file === a.file) drawRow(i); });
}
function drawRow(i) {
  const a = queue[i], cv = document.querySelector(`.snd-row[data-i="${i}"] .snd-w`); if (!a || !cv) return;
  const dpr = devicePixelRatio || 1, W = cv.clientWidth, H = cv.clientHeight; if (!W || !H) return;
  if (cv.width !== Math.round(W * dpr) || cv.height !== Math.round(H * dpr)) { cv.width = Math.round(W * dpr); cv.height = Math.round(H * dpr); }
  const g = cv.getContext("2d"); g.setTransform(dpr, 0, 0, dpr, 0, 0); g.clearRect(0, 0, W, H);
  const cs = getComputedStyle(cv), rest = cs.color, lit = cs.borderTopColor, pk = peaks.get(a.file);
  const p = i === cur && audio && audio.duration ? audio.currentTime / audio.duration : 0;
  const n = Math.floor(W / 3);
  for (let k = 0; k < n; k++) {
    const v = pk ? pk[Math.min(pk.length - 1, Math.floor((k / n) * pk.length))] : 0.08, hh = Math.max(2, v * (H - 2));
    g.fillStyle = (k + 0.5) / n <= p ? lit : rest;
    g.beginPath(); g.roundRect(k * 3 + 0.7, (H - hh) / 2, 1.6, hh, 0.8); g.fill();
  }
}
function onKey(e) {
  if (f.view !== "sound" || !document.getElementById("sp-player")) return false;
  const K = window.KB;
  if (K.is(e, "sPlay")) { e.preventDefault(); toggle(); }
  else if (K.is(e, "sNext")) { e.preventDefault(); step(1); }
  else if (K.is(e, "sPrev")) { e.preventDefault(); step(-1); }
  else if (K.is(e, "sLoop")) { e.preventDefault(); setSMode(smode === "loop" ? "through" : "loop", true); }
  else if (K.is(e, "sBack") || K.is(e, "sFwd")) { e.preventDefault(); if (audio && audio.duration) audio.currentTime = Math.max(0, Math.min(audio.duration, audio.currentTime + (K.is(e, "sFwd") ? 1 : -1) * (e.shiftKey ? 1 : 5))); }
  else return false;
  return true;
}
/** An asset as SP.context() gives it. */
const here = (a) => ({ file: a.file, name: a.label || a.name, kind: role(a), ...(a.film ? { film: a.film } : {}), ...(a.stack ? { stack: a.stack } : {}) });
function preview(a, among) {
  const at = among ? among.indexOf(a) : -1, st = a.stack && stackOf(a.stack);
  const box = h(`<div class="imp-scrim as-lb"><div class="as-lb-in">
    <div class="as-lb-media">${a.type === "video" ? `<video src="${fileUrl(a.file)}" controls autoplay muted loop playsinline></video>` : `<img src="${fileUrl(a.file)}" alt="">`}</div>
    <div class="as-lb-side"><div class="imp-head"><h2>${esc(a.label || a.name)}</h2><button class="icon-btn sm sq ghost" data-a="x" title="Close (Esc)">${icon("x")}</button></div>
      ${st ? `<div class="as-step"><button class="icon-btn sm sq" data-a="prev" title="The frame before (←)" ${at > 0 ? "" : "disabled"}>${icon("chevron-left")}</button><span>${at >= 0 ? `Frame ${at + 1} of ${among.length}` : `Frame ${a.frame}`} in <a href="#/assets?stack=${encodeURIComponent(st.id)}" data-a="stack">${esc(st.label || st.name)}</a></span><button class="icon-btn sm sq" data-a="next" title="The frame after (→)" ${at >= 0 && at < among.length - 1 ? "" : "disabled"}>${icon("chevron-right")}</button></div>` : ""}
      <dl><dt>${a.profile ? "Profile" : a.film ? "Film" : "Folder"}</dt><dd>${a.profile ? `<a href="#/profiles/${encodeURIComponent(a.profile)}" title="Open the profile">${esc(whose(a))}</a>` : esc(whose(a))}</dd>${a.film && a.folder ? `<dt>Folder</dt><dd>${esc(Folders.name(a.folder))}</dd>` : ""}<dt>Made with</dt><dd>${esc(SOURCES[a.source] || a.source)}${a.model ? ` · ${esc(a.model)}` : ""}</dd>
      ${a.credits != null ? `<dt>Credits</dt><dd>${esc(a.credits)}</dd>` : ""}
      ${a.author ? `<dt>By</dt><dd>${a.author_url ? `<a href="${esc(a.author_url)}" target="_blank" rel="noopener">${esc(a.author)}</a>` : esc(a.author)}</dd>` : ""}
      ${a.license ? `<dt>Licence</dt><dd>${a.license_url ? `<a href="${esc(a.license_url)}" target="_blank" rel="noopener">${esc(a.license)}</a>` : esc(a.license)}${a.credit ? `<br><span class="dim">${esc(a.credit)}</span>` : ""}</dd>` : ""}
      ${a.page ? `<dt>Source</dt><dd><a href="${esc(a.page)}" target="_blank" rel="noopener">Open the original</a></dd>` : ""}${a.profile ? "" : `<dt>Used</dt><dd>${a.used_in?.length ? `in ${esc(a.used_in.map(filmName).join(", "))}` : a.used == null ? "unknown" : a.used ? "in the film" : "not used"}</dd>`}
      <dt>File</dt><dd class="mono tc-copy" data-copy="${esc(a.file)}" title="Copy the path">${esc(a.file)}</dd><dt>Size</dt><dd>${[size(a.size), ago(a.mtime)].filter(Boolean).join(" · ") || "unknown"}</dd></dl>
      ${a.prompt ? `<h5>Prompt</h5><p class="as-prompt tc-copy" data-copy="${esc(a.prompt)}" title="Copy the prompt">${esc(a.prompt)}</p>` : a.profile ? `<p class="dim">One of the files ${esc(SP.ai)} drafted this profile from.</p>` : `<p class="dim">No prompt recorded for this file.</p>`}
      ${a.engine === "remotion" ? `<a class="icon-btn sm" href="#/studio/${esc(a.film)}/assets" title="Open the film with its assets beside it">${icon("list-video")}Open the film</a>` : ""}</div></div></div>`);
  document.body.append(box); requestAnimationFrame(() => box.classList.add("in"));
  SP.context.set("asset", () => (box.isConnected ? here(a) : null));
  const close = () => { box.classList.remove("in"); setTimeout(() => box.remove(), 180); document.removeEventListener("keydown", key, true); SP.context.set("asset", null); };
  const step = (d) => { if (at < 0 || !among[at + d]) return; box.remove(); document.removeEventListener("keydown", key, true); preview(among[at + d], among); document.querySelector(".as-lb")?.classList.add("in"); };
  const key = (e) => { if (e.key === "Escape") { e.stopPropagation(); close(); } else if (e.key === "ArrowLeft") { e.preventDefault(); e.stopPropagation(); step(-1); } else if (e.key === "ArrowRight") { e.preventDefault(); e.stopPropagation(); step(1); } };
  $('[data-a="prev"]', box)?.addEventListener("click", () => step(-1)); $('[data-a="next"]', box)?.addEventListener("click", () => step(1));
  $('[data-a="stack"]', box)?.addEventListener("click", () => close());
  document.addEventListener("keydown", key, true);
  $('[data-a="x"]', box).onclick = close; box.onmousedown = (e) => { if (e.target === box) close(); };
  $("a", box)?.addEventListener("click", close);
}
/* ---------- the same search in the free libraries (stock.py): photos and clips to add to a film ----------
   Under the films' own results, for the same words; the kind filter picks photos (Stills), clips (Clips) or both.
   Added files go into the film's stock/ folder with author and licence, and show above from then on. */
const KEY_HELP = { pexels: ["PEXELS_API_KEY", "https://www.pexels.com/api/"], pixabay: ["PIXABAY_API_KEY", "https://pixabay.com/api/docs/"], unsplash: ["UNSPLASH_ACCESS_KEY", "https://unsplash.com/developers"] };
const extCache = new Map();   // "q|kind" -> {loading, results, errors, missing}
let extT = 0, srcs = null, target = localStorage.getItem("cr.stockFilm") || "";
const extKinds = () => f.kind === "still" ? ["photo"] : f.kind === "clip" ? ["video"] : ["video", "photo"];
const extKey = () => `${f.q.toLowerCase()}|${extKinds().join(",")}`;
const stockOn = () => window.SP?.allows?.("stock") !== false;   // a plug-in may turn the free libraries off (SP.allows)
async function searchExt(main, now) {
  if (f.view !== "visuals" || f.q.length < 2 || !stockOn()) return;
  const key = extKey(); if (extCache.has(key) && !now) return paintExt();
  const q = f.q, kinds = extKinds();
  if (!srcs) { extCache.set(key, { loading: true }); paintExt(); try { srcs = (await (await fetch("/api/stock/sources")).json()).sources; } catch { srcs = []; } }
  // each library on its own, so the quick ones show while a slow one (Openverse can take 15 s) is still answering
  const ready = srcs.filter((x) => x.ready).map((x) => x.id);
  const st = { byReq: {}, errors: {}, waiting: new Set(ready), missing: srcs.filter((x) => !x.ready).map((x) => x.id) };
  extCache.set(key, st); paintExt();
  const per = Math.max(4, Math.round(24 / Math.max(1, ready.length * kinds.length)) + 2);
  await Promise.all(ready.flatMap((src) => kinds.map(async (k) => {
    try { const r = await (await fetch(`/api/stock/search?q=${encodeURIComponent(q)}&kind=${k}&source=${src}&n=${per}`)).json(); st.byReq[`${src}|${k}`] = r.results || []; Object.assign(st.errors, r.errors || {}); }
    catch (e) { st.errors[src] = e.message; }
    if (kinds.every((kk) => `${src}|${kk}` in st.byReq || st.errors[src])) st.waiting.delete(src);
    if (extKey() === key) paintExt();
  })));
}
// every library's results woven together: the first of each, then the second of each…
function extResults(st) {
  const lists = Object.values(st.byReq || {}), out = [];
  for (let i = 0; lists.some((l) => l[i]); i++) for (const l of lists) if (l[i]) out.push(l[i]);
  return out;
}
function extSection(main) {
  const films = data.films.filter((x) => x.engine === "remotion").map((x) => x.slug);
  if (f.film && films.includes(f.film)) target = f.film;
  if (!films.includes(target)) target = films[0] || "";
  const sec = h(`<section class="as-ext" id="as-ext"><h2 class="as-h">From free libraries <span>Pexels, Pixabay, Unsplash, NASA, Openverse</span><span class="spacer"></span>
      <label class="as-to">Add to <select title="The film added files go into">${films.map((x) => `<option ${x === target ? "selected" : ""}>${esc(x)}</option>`).join("")}</select></label></h2>
    <div class="as-ext-body"></div></section>`);
  $("select", sec).onchange = (e) => { target = e.target.value; localStorage.setItem("cr.stockFilm", target); };
  main.append(sec);
  if (!extCache.has(extKey())) { clearTimeout(extT); extT = setTimeout(() => searchExt(main), 450); }
  paintExt();
}
function paintExt() {
  const body = document.querySelector("#as-ext .as-ext-body"); if (!body) return;
  const r = extCache.get(extKey());
  const res = r ? extResults(r) : [], waiting = r?.waiting ? [...r.waiting] : [];
  if (!r || r.loading || (!res.length && waiting.length)) { body.innerHTML = `<div class="st-empty">${icon("loader")} Searching the free libraries for “${esc(f.q)}”…</div>`; return; }
  body.innerHTML = "";
  if (waiting.length) body.append(h(`<div class="as-ext-wait">${icon("loader")} Still asking ${esc(waiting.map((x) => SOURCES[x] || x).join(", "))}</div>`));
  const errs = Object.entries(r.errors || {}).filter(([k]) => !waiting.includes(k)).map(([k, v]) => `${SOURCES[k] || k}: ${/timeout|timed out|504/i.test(v) ? "didn't answer in time" : v}`);
  if (errs.length) body.append(h(`<div class="st-err">${esc(errs.join(" · "))}</div>`));
  if (!res.length) body.append(h(`<div class="st-empty">Nothing in the free libraries for “${esc(f.q)}”.</div>`));
  else {
    const grid = h(`<div class="as-grid"></div>`);
    res.forEach((x, i) => grid.append(extTile(x, i)));
    body.append(grid);
  }
  const off = (srcs || []).filter((x) => !x.ready);
  if (off.length && window.SP?.hosted) body.append(h(`<p class="as-ext-keys">Also searchable with a key the host sets: ${esc(off.map((x) => SOURCES[x.id] || x.id).join(", "))}</p>`));
  else if (off.length && SP.allows("keys")) {
    const ln = h(`<p class="as-ext-keys">Also searchable with a free key: ${off.map((x) => `<span>${esc(SOURCES[x.id] || x.id)} <a href="${esc(KEY_HELP[x.id]?.[1] || "#")}" target="_blank" rel="noopener">get a key</a> · <button data-src="${esc(x.id)}">paste key</button></span>`).join(", ")}</p>`);
    ln.querySelectorAll("button").forEach((b) => (b.onclick = () => addKey(b.dataset.src)));
    body.append(ln);
  }
}
async function addKey(src) {
  const label = SOURCES[src] || src;
  const v = prompt(`Paste your ${label} API key${src === "unsplash" ? " (the Access Key, not the Secret key)" : ""}. It's saved in .env at the repo root, which git ignores.`);
  if (!v) return;
  try {
    const r = await fetch("/api/stock/key", { method: "POST", body: JSON.stringify({ source: src, value: v.trim() }) });
    const j = await r.json(); if (!r.ok) throw new Error(j.error);
    srcs = null; extCache.clear(); searchExt($("#main"), true);
  } catch (e) { alert(`Couldn't save the key: ${e.message}`); }
}
function extTile(x, i) {
  const el = h(`<div class="as-tile ext" style="animation-delay:${Math.min(i, 30) * 14}ms" title="${esc(x.title || "")}">
    <div class="th">${x.thumb ? `<img loading="lazy" alt="" src="${esc(x.thumb)}">` : ""}${x.kind === "video" ? `<span class="vid">${icon("play")}</span>` : ""}${x.duration ? `<span class="dur">${esc(x.duration)}s</span>` : ""}
      <button class="icon-btn sm primary st-add" title="Download into ${esc(target)}/stock, with its author and licence">${icon("plus")}Add</button></div>
    <div class="cap"><span class="nm">${esc(x.title || "(untitled)")}</span><span class="sub">${esc(SOURCES[x.source] || x.source)}${x.author ? ` · ${esc(x.author)}` : ""}${x.license ? ` · ${esc(x.license)}` : ""}</span></div></div>`);
  const th = $(".th", el);
  if (x.preview) {
    th.onmouseenter = () => { if (th.querySelector("video")) return; const v = document.createElement("video"); v.muted = true; v.loop = true; v.playsInline = true; v.src = x.preview; th.append(v); v.play().catch(() => {}); };
    th.onmouseleave = () => th.querySelector("video")?.remove();
  }
  $(".st-add", el).onclick = async (e) => {
    const b = e.currentTarget; b.disabled = true; b.innerHTML = `${icon("loader")}Adding`;
    try {
      const rr = await fetch("/api/stock/get", { method: "POST", body: JSON.stringify({ id: x.id, film: target, name: f.q }) });
      const j = await rr.json(); if (!rr.ok) throw new Error(j.error);
      b.innerHTML = `${icon("check")}Added`; b.classList.remove("primary");
      window.crToast?.(`Added to ${target}: ${j.path}`);
      // it's one of the films' assets now (stock): it shows under Everywhere and Stock footage
      try { data = await (await fetch("/api/assets")).json(); } catch {}
      if (!["all", "stock"].includes(f.source)) window.crToast?.(`Added to ${target}. Pick Everywhere or Stock footage under From to see it with the films' assets`, 4200);
    } catch (err) { b.disabled = false; b.innerHTML = `${icon("plus")}Add`; alert(`Couldn't add it: ${err.message}`); }
  };
  return el;
}
/* ---------- Add files: the person's own, into the project (stock.py add_file) ----------
   From this computer only (the file picker, or drop files anywhere on Assets). They land in the project's own
   assets/uploads/ (a sound in music/ or sfx/ there), in no film; a film is given files on its own screen. Links
   (YouTube, a page) belong to the Library's Add reference, which downloads, analyses and breaks them down. */
let upPop = null;
function closeUpPop() { if (!upPop) return; upPop.remove(); upPop = null; document.removeEventListener("pointerdown", upOutside, true); document.removeEventListener("keydown", upEsc, true); }
const upOutside = (e) => { if (upPop && !upPop.contains(e.target) && !e.target.closest('[data-a="upload"]')) closeUpPop(); };
const upEsc = (e) => { if (e.key === "Escape") { e.stopPropagation(); closeUpPop(); } };
function uploadPop(anchor, main) {
  if (upPop) return closeUpPop();
  upPop = h(`<div class="as-up" role="dialog" aria-label="Add files">
    <div class="as-up-hd"><b>Add files</b><button class="icon-btn sm sq ghost" data-a="x" title="Close (Esc)">${icon("x")}</button></div>
    <button class="as-up-file" data-a="pick">${icon("folder-open")}<span><b>From this computer…</b><small>Images, clips and sounds, up to 95 MB</small></span></button>
    <p class="as-up-hint">Or drop files anywhere on Assets. Links go in the Library, with Add reference.</p></div>`);
  document.body.append(upPop);
  const r = anchor.getBoundingClientRect(), w = upPop.offsetWidth, page = document.getElementById("main").getBoundingClientRect().left;
  // under the button, its right edges in line, but never over the sidebar (the button may stand at the page's left) or past the window
  upPop.style.top = `${r.bottom + 8}px`; upPop.style.left = `${Math.max(12, Math.min(Math.max(page + 12, r.right - w), innerWidth - 12 - w))}px`;
  $('[data-a="x"]', upPop).onclick = closeUpPop;
  $('[data-a="pick"]', upPop).onclick = () => {
    const inp = document.createElement("input"); inp.type = "file"; inp.multiple = true; inp.accept = "image/*,video/*,audio/*,.gif"; inp.hidden = true;
    document.body.append(inp);   // attached, so every browser sends its change
    inp.onchange = () => { const fs = [...inp.files]; inp.remove(); closeUpPop(); uploadAssets(fs, main); }; inp.click();
  };
  $('[data-a="pick"]', upPop).focus();
  document.addEventListener("pointerdown", upOutside, true); document.addEventListener("keydown", upEsc, true);
}
function sendAsset(file, onProgress, onXhr, kind) {
  return new Promise((res, rej) => {
    const x = new XMLHttpRequest(); onXhr?.(x);
    x.onabort = () => rej(new Error("cancelled"));
    x.open("POST", "/api/assets/upload"); x.setRequestHeader("X-Filename", encodeURIComponent(file.name));
    if (kind) x.setRequestHeader("X-Kind", kind);   // a sound: music or an effect (app.js soundKind), so it is listed as one
    x.upload.onprogress = (e) => e.lengthComputable && onProgress(e.loaded / e.total);
    x.onload = () => { let j = {}; try { j = JSON.parse(x.responseText); } catch {} x.status < 300 ? res(j) : rej(new Error(j.error || x.statusText)); };
    x.onerror = () => rej(new Error("the toolbox didn't answer")); x.send(file);
  });
}
async function uploadAssets(files, main) {
  files = [...files]; if (!files.length) return;
  const dock = window.Imports?.upload, added = [], after = "In your project's assets";
  let xhr = null, stop = false;
  dock?.start(files, { after, open: `#/assets?${files.every((x) => window.CR?.isSound?.(x)) ? "view=sound&" : ""}source=upload`, cancel: () => { stop = true; xhr?.abort(); } });
  for (const [i, file] of files.entries()) {
    if (stop) break;
    dock?.file(i, file.name);
    try { const kind = window.CR?.isSound?.(file) ? await window.CR.soundKind(file) : ""; added.push((await sendAsset(file, (p) => dock?.progress(p), (x) => (xhr = x), kind)).file); dock?.done(true); }
    catch (e) { if (stop) break; dock?.done(false); window.crToast?.(`Couldn't upload ${file.name}: ${e.message}`, 4200); }
  }
  dock?.end({ cancelled: stop });
  if (added.length && await showAdded(main, added)) dock?.say(`${after}, filters cleared`);
}
/** The page again with the files just added in view, scrolled to the first and all of them marked for a moment, so it is
    plain that they came in. What would hide them all is changed, and nothing else: the folder picked, the kind shown, the
    filters. True when a folder or a filter was cleared. */
async function showAdded(main, files) {
  try { data = await (await fetch("/api/assets")).json(); } catch { return; }
  if (!location.hash.startsWith("#/assets")) return;
  const now = data.assets.filter((a) => files.includes(a.file)), one = now[0];
  if (!one) return draw(main);
  let cleared = false;
  if (byFolder() && !now.some((a) => Folders.matches(a.folder))) { Folders.showAll(); cleared = true; }
  const seen = () => !f.stack && now.some((a) => match(a));
  if (!seen()) {
    const here = now.find((a) => (a.type === "audio") === (f.view === "sound")) || one;
    Object.assign(f, { view: here.type === "audio" ? "sound" : "visuals", kind: "all", stack: "" });
  }
  if (!seen()) { Object.assign(f, { source: "all", film: "", profile: "", q: "" }); cleared = true; }
  if (f.view === "visuals" && folds.delete("uploads")) localStorage.setItem(FOLD_KEY, JSON.stringify([...folds]));
  writeHash(); draw(main);
  const keys = new Set(now.flatMap((a) => [a.file, a.stack].filter(Boolean)));
  const marks = () => [...main.querySelectorAll(".snd-row, .as-tile")].filter((el) => keys.has(el.dataset.file));
  if (!marks().length && f.view === "sound") {   // past what the list shows at once: its own kind only, where the newest is first
    f.kind = now.find((a) => a.type === "audio").role; writeHash(); draw(main);
  }
  const els = marks();
  els.forEach((el) => el.classList.add("just-added"));
  els[0]?.scrollIntoView({ block: "center" });
  setTimeout(() => els.forEach((el) => el.classList.remove("just-added")), 4000);
  return cleared;
}
// files dropped on Assets go into the project's assets, not the Library (app.js asks first)
function drop(files) { uploadAssets(files, $("#main")); return true; }
window.CR?.command({ id: "as.up", title: "Add files to Assets…", group: "App", run: () => { location.hash = "#/assets"; setTimeout(() => { const b = $('[data-a="upload"]'); if (b) uploadPop(b, $("#main")); }, 500); } });
if (stockOn()) window.CR?.command({ id: "as.stock", title: "Search assets and free libraries…", group: "App", run: () => { location.hash = "#/assets"; setTimeout(() => $(".as-search input")?.focus(), 500); } });
function stop() {
  closeUpPop(); delete document.body.dataset.dropAssets; if (audio) { audio.onended = null; audio.pause(); audio = null; } cur = -1; now = null; cancelAnimationFrame(raf); durObs?.disconnect();
  document.getElementById("sp-player")?.remove(); dockRO?.disconnect(); window.removeEventListener("resize", placeDock); rowsRO?.disconnect(); boxes.clear();
}
window.CR?.command({ id: "as.go", title: "Go to Assets", group: "Go to", run: () => (location.hash = "#/assets") });
window.CR?.command({ id: "as.hf", title: "Assets: Higgsfield generations", group: "Go to", run: () => (location.hash = "#/assets?source=higgsfield") });
window.CR?.command({ id: "as.el", title: "Assets: ElevenLabs sounds", group: "Go to", run: () => (location.hash = "#/assets?source=elevenlabs") });
window.CR?.command({ id: "as.snd", title: "Assets: Sound (music, voice, effects)", group: "Go to", run: () => (location.hash = "#/assets?view=sound") });
return { render, stop, onKey, drop };
})();
