/* Studio: every film you are making, as a grid (#/studio), and the script of a film a board became (Boards). A film
   itself opens in the film screen (filmview.js). Data comes live from film.py through toolbox.py (/api/productions). */
window.BuildView = (api) => {
"use strict";
const { h, esc, $, tsf, toast, copy, thumb, BY_KEY, fileUrl, stampRange, tcCopy } = api;
const icon = window.icon;
const dot = (s) => `<span class="st-dot st-${s}"></span>`;
const cap = (x) => x.charAt(0).toUpperCase() + x.slice(1);

/* ---------- a small popover menu (status picker) ---------- */
let menu = null;
function closeMenu() { if (menu) { menu._anchor?.classList.remove("is-open"); menu.remove(); menu = null; document.removeEventListener("mousedown", outside, true); document.removeEventListener("keydown", menuKey, true); } }
function menuKey(e) { if (menu && e.key === "Escape") { e.stopPropagation(); e.preventDefault(); closeMenu(); } }
function outside(e) { if (menu && !menu.contains(e.target)) closeMenu(); }
function openMenu(anchor, items, onPick) {
  closeMenu();
  menu = h(`<div class="menu" role="menu">${items.map((it) => it.sep ? `<hr class="menu-sep">` : it.value === "" && !it.on && /class="lbl dim"/.test(it.html) ? `<div class="menu-info">${it.html}</div>` : `<button role="menuitem" data-v="${esc(it.value)}" class="${it.on ? "on" : ""}">${it.html}${it.on ? icon("check") : ""}</button>`).join("")}</div>`);
  const r = anchor.getBoundingClientRect();
  menu.style.top = `${Math.min(r.bottom + 6, innerHeight - 220)}px`; menu.style.left = `${Math.min(r.left, innerWidth - 220)}px`;
  menu.querySelectorAll("button").forEach((b) => (b.onclick = () => { closeMenu(); onPick(b.dataset.v); }));
  document.body.append(menu);
  const mh = menu.offsetHeight; if (r.bottom + 6 + mh > innerHeight - 8) menu.style.top = `${Math.max(8, innerHeight - mh - 8)}px`;
  const mw = menu.offsetWidth; if (r.left + mw > innerWidth - 8) menu.style.left = `${Math.max(8, Math.min(r.right, innerWidth - 8) - mw)}px`;
  setTimeout(() => { document.addEventListener("mousedown", outside, true); document.addEventListener("keydown", menuKey, true); });
}

const STATUS = { todo: "not built", wip: "building", review: "to review", changes: "changes asked", approved: "approved" };
const ago = (s) => { const d = Date.now() / 1000 - s; return d < 60 ? "just now" : d < 3600 ? `${Math.floor(d / 60)}m ago` : d < 86400 ? `${Math.floor(d / 3600)}h ago` : `${Math.floor(d / 86400)}d ago`; };
const clamp = (x, a, b) => Math.min(b, Math.max(a, x));
async function call(path, opts) {
  const r = await fetch(path, opts);
  const j = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(j.error || r.statusText);
  return j;
}
const patchBeat = (slug, id, body) => call(`/api/productions/${slug}/beats/${encodeURIComponent(id)}`, { method: "PATCH", body: JSON.stringify(body) });


let P = null, R = null;   // the film whose script is being drawn, and its newest render
let gen = 0;

const openPins = () => (P.pins || []).filter((x) => x.status !== "done");
const pinsOf = (b) => openPins().filter((x) => x.beat === b.id);
const spokenText = (b) => (b.spoken || []).map((x) => x.text).join(" / ");
const scriptCopy = (b) => b.copy || b.in_film || b.board?.copy || "";
const scriptVo = (b) => b.vo || spokenText(b) || b.board?.vo || "";
const norm = (s) => String(s || "").toLowerCase().replace(/[’']/g, "'").replace(/[^a-z0-9']+/g, " ").trim();
const copyChanged = (b) => !!b.copy && !!b.in_film && norm(b.copy) !== norm(b.in_film);
const voChanged = (b) => !!b.vo && norm(b.vo) !== norm(spokenText(b));

function actsOf() {
  const out = [];
  P.beats.forEach((b, i) => { const a = b.act || ""; if (!out.length || out[out.length - 1].name !== a) out.push({ name: a, from: i, to: i }); else out[out.length - 1].to = i; });
  return out.length > 1 ? out : [];
}

function stop() { stopListPreviews(); closeMenu(); }

const win = (b) => (R && R.beats && R.beats[b.id]) || [b.start, b.end];
const span = () => (R && R.span) || [0, Infinity];
function covered(b) {
  if (!R || b.start == null) return false;
  const [a, e] = win(b), [s0, s1] = span();
  return a >= s0 - 0.01 && e <= s1 + 0.01;
}
const stills = (b) => covered(b) && !R.live;   // frames cut from the render: a live preview has none
const frameUrl = (t, w = 320) => `/api/frame?file=${encodeURIComponent(R.file)}&t=${(t - (R.offset || 0)).toFixed(3)}&w=${w}&v=${Math.round(R.mtime)}`;

/* ---------- list of films ---------- */
/* What a film card says instead of the five statuses (they stay in the data, for the AI): the facts the film screen
   shows. Building (a scene in progress), New since you looked (a scene changed after you last watched it there: the
   film screen keeps when, per scene, in cr.fvSeen.<slug>), Open notes, and how many scenes are locked. */
function seenOf(slug) { try { return JSON.parse(localStorage.getItem(`cr.fvSeen.${slug}`) || "null"); } catch { return null; } }
function facts(p) {
  const seen = seenOf(p.slug), sc = (n) => `${n} ${n === 1 ? "scene" : "scenes"}`;
  const wip = p.beats.filter((b) => b.status === "wip").length;
  const fresh = seen ? p.beats.filter((b) => b.status !== "wip" && b.changed && (seen[b.id] || 0) < b.changed - 0.5).length : 0;
  const notes = p.beats.filter((b) => b.review).length + (p.pins || 0);
  const locks = p.beats.filter((b) => b.status === "approved").length;
  const l = p.latest, scenes = sc(p.beats.length);
  const out = [
    wip ? `<span class="yf-fact yf-wip" title="${esc(`${SP.Ai} is building ${sc(wip)}`)}"><i></i>${esc(SP.Ai)} is working</span>` : "",
    fresh ? `<span class="yf-fact yf-new" title="${esc(`${sc(fresh)} changed since you last watched ${fresh === 1 ? "it" : "them"}`)}"><i></i>${fresh} new since you looked</span>` : "",
    notes ? `<span class="yf-fact yf-notes" title="${esc(`${notes} open ${notes === 1 ? "note" : "notes"} on this film`)}"><i></i>${notes} ${notes === 1 ? "note" : "notes"} open</span>` : "",
    locks ? `<span class="yf-fact yf-lock" title="${esc(`${locks} of its ${scenes} locked: ${SP.ai} asks before changing ${locks === 1 ? "it" : "them"}`)}">${icon("lock")}${locks}</span>` : "",
    l?.stale ? `<span class="yf-fact yf-stale" title="${esc(`The scenes' times changed since the latest render, ${l.file}. The next render catches up.`)}"><i></i>Timing changed since the render</span>` : "",
  ].filter(Boolean);
  // with nothing going on, the film's size and when it was last rendered; otherwise those are a hover away
  const when = l ? `rendered ${ago(l.mtime)}` : "not rendered yet";
  return `<span class="yf-facts" title="${esc(`${scenes}, ${when}${l ? `: ${l.file}` : ""}`)}">${out.length ? out.join("") : `<span class="yf-calm">${scenes} · ${when}</span>`}</span>`;
}
/* A film card's picture, like the Films view: a frame of its newest full render; on hover the render plays a few
   seconds of three beats (the first, one from the middle, the last one built), muted, with the beat as the tag. */
const PREVIEW_S = 2.4;
function filmCardMedia(p) {
  const f = p.full, dur = p.duration || 0;
  const box = h(`<div class="film-media bx-media"><div class="fm-bars"></div><span class="fm-tag"></span>${dur ? `<span class="fm-dur">${tsf(dur).replace(/\.\d+$/, "")}</span>` : ""}</div>`);
  if (!f) {
    const s = BY_KEY[p.beats.find((b) => b.ref && BY_KEY[b.ref])?.ref];
    box.classList.add("bx-media-none");
    if (s) box.prepend(thumb(s, { scrub: false }));
    box.append(h(`<span class="bx-media-msg">Not rendered yet</span>`));
    return box;
  }
  const wins = (b) => (f.beats && f.beats[b.id]) || (b.start != null ? [b.start, b.end] : null);
  // a render of one beat (no whole render yet): only what it covers, and the card says so
  const inside = (b) => !f.partial || !f.span || (wins(b) && wins(b)[0] >= f.span[0] - 0.01 && wins(b)[1] <= f.span[1] + 0.01);
  const timed = p.beats.filter((b) => wins(b) && inside(b));
  if (f.partial) {
    const b = p.beats.find((x) => x.id === f.beat);
    box.append(h(`<span class="fm-part" title="${esc(`No render of the whole film yet: this is ${f.name}, one beat. ${SP.cmd("film", "render", p.slug)} renders all of it.`)}">${b ? `${SP.term("beat", "Beat")} ${b.n} only` : "One beat only"}</span>`));
  }
  const built = timed.filter((b) => b.status !== "todo");
  const picks = [...new Set([timed[0], timed[Math.floor(timed.length / 2)], built[built.length - 1] || timed[timed.length - 1]].filter(Boolean))].sort((a, b) => wins(a)[0] - wins(b)[0]);
  const off = f.offset || 0;
  const segs = picks.map((b) => { const [a0, e0] = wins(b), a = a0 + Math.min(0.15, (e0 - a0) / 4); return { b, a: a - off, e: Math.min(e0 - 0.05, a + PREVIEW_S) - off }; });
  const mid = (timed.length ? wins(timed[Math.floor(timed.length / 2)]) : [dur / 2, dur / 2]);
  const img = h(`<img class="fm-poster" alt="" loading="lazy" src="/api/frame?file=${encodeURIComponent(f.file)}&t=${Math.max(0, (mid[0] + mid[1]) / 2 - off).toFixed(2)}&w=720&v=${Math.round(f.mtime)}">`);
  img.onerror = () => img.remove();
  box.prepend(img);
  const bars = $(".fm-bars", box); bars.innerHTML = segs.map(() => "<i><b></b></i>").join("");
  const tag = $(".fm-tag", box), bb = [...bars.querySelectorAll("b")];
  let v = null, k = 0, raf = 0, hoverT = 0;
  const go = (j) => { k = j % segs.length; try { v.currentTime = segs[k].a; } catch {} };
  const loop = () => {
    raf = requestAnimationFrame(loop);
    if (!v || v.readyState < 2) return;
    const g = segs[k];
    if (v.currentTime >= g.e || v.currentTime < g.a - 0.4) go(k + 1);
    tag.textContent = `${g.b.n} · ${g.b.title}`;
    bb.forEach((x, j) => (x.style.width = j < k ? "100%" : j > k ? "0%" : `${clamp((v.currentTime - g.a) / Math.max(0.1, g.e - g.a), 0, 1) * 100}%`));
  };
  const start = () => {
    if (!segs.length) return;
    if (!v) {
      v = document.createElement("video"); v.muted = true; v.playsInline = true; v.preload = "auto"; v.disablePictureInPicture = true;
      v.addEventListener("playing", () => box.classList.add("live")); v.addEventListener("error", () => box.classList.add("nofile"));
      box.append(v);
    }
    if (!v.src) v.src = fileUrl(f.file);
    box.classList.add("on");
    const begin = () => { go(0); v.play().catch(() => {}); };
    v.readyState >= 1 ? begin() : v.addEventListener("loadedmetadata", begin, { once: true });
    cancelAnimationFrame(raf); raf = requestAnimationFrame(loop);
  };
  const stopIt = () => { clearTimeout(hoverT); cancelAnimationFrame(raf); box.classList.remove("on", "live"); bb.forEach((x) => (x.style.width = "0%")); if (v) v.pause(); };
  box.addEventListener("mouseenter", () => { hoverT = setTimeout(start, 120); });
  box.addEventListener("mouseleave", stopIt);
  return box;
}
function stopListPreviews() { document.querySelectorAll(".bx-media video").forEach((v) => { v.pause(); v.removeAttribute("src"); v.load(); }); }
/* Studio: one grid. The heading carries a search, a quiet Filter (what is going on in a film, the engine when the
   project uses both, the folder when it has folders) and New film. Folders still group the grid, as in Boards and
   Assets; with none, every film is in one grid, newest first. */
const YF = { show: "all", engine: "" };
const ENGINES = { remotion: "Remotion", hyperframes: "HyperFrames" };
function yfShows(p) {
  if (YF.engine && p.engine !== YF.engine) return false;
  if (YF.show === "wip") return p.beats.some((b) => b.status === "wip");
  if (YF.show === "notes") return p.beats.some((b) => b.review) || (p.pins || 0) > 0;
  return true;
}
let yfPop = null;
function closeYfPop() { if (!yfPop) return; yfPop.remove(); yfPop = null; document.removeEventListener("mousedown", yfOutside, true); document.removeEventListener("keydown", yfKey, true); document.querySelector("#yf-filter")?.classList.remove("is-open"); }
function yfOutside(e) { if (yfPop && !yfPop.contains(e.target) && !e.target.closest("#yf-filter")) closeYfPop(); }
function yfKey(e) { if (e.key === "Escape") { e.stopPropagation(); e.preventDefault(); closeYfPop(); } }
function yfFilter(btn, list, redraw) {
  if (yfPop) { closeYfPop(); return; }
  const engines = [...new Set(list.map((p) => p.engine))].filter((e) => ENGINES[e]);
  const seg = (k, opts) => `<div class="lb-seg">${opts.map(([v, l, t]) => `<button class="${YF[k] === v ? "on" : ""}" data-k="${k}" data-v="${v}" title="${esc(t)}">${l}</button>`).join("")}</div>`;
  const paint = () => {
    const fold = window.Folders?.any() ? Folders.filter() : null;
    yfPop.innerHTML = `<div class="lb-fp">
      <div class="lb-fp-sec"><div class="lb-fp-k">Show</div>${seg("show", [["all", "All", "Every film"], ["wip", "Building", `The films ${SP.ai} is building a scene of`], ["notes", "With notes", "The films with notes still open"]])}</div>
      ${engines.length > 1 ? `<div class="lb-fp-sec"><div class="lb-fp-k">Made with</div><div class="lb-chips">${engines.map((e) => `<button class="lb-chip ${YF.engine === e ? "on" : ""}" data-k="engine" data-v="${e}" title="${YF.engine === e ? "Every engine again" : `Only the films made with ${ENGINES[e]}`}">${ENGINES[e]}</button>`).join("")}</div></div>` : ""}
      ${fold != null ? `<div class="lb-fp-sec"><div class="lb-fp-k">Folder</div><div class="lb-chips">${[["", "All", "Everything, folder by folder"], ...Folders.list().map((x) => [x.folder, x.name, `Only what is in ${x.folder}/`]), ["-", "Shared", "Only what is in no folder: shared by all of them"]].map(([v, l, t]) => `<button class="lb-chip ${fold === v ? "on" : ""}" data-k="folder" data-v="${esc(v)}" title="${esc(t)}">${esc(l)}</button>`).join("")}<button class="lb-chip" data-k="folder" data-v="+" title="Make a new folder to sort films, boards and assets into">${icon("plus")}New folder</button></div></div>` : ""}
    </div>`;
    yfPop.querySelectorAll("button[data-k]").forEach((b) => (b.onclick = async () => {
      const k = b.dataset.k, v = b.dataset.v;
      if (k === "folder") { let val = v; if (val === "+") { val = await Folders.create(); if (!val) return; } localStorage.setItem("cr.folder", val); }
      else if (k === "engine") YF.engine = YF.engine === v ? "" : v;
      else YF[k] = v;
      paint(); redraw();
    }));
  };
  yfPop = h(`<div class="lb-pop" role="dialog" aria-label="Filter the films"></div>`);
  document.body.append(yfPop); paint();
  const r = btn.getBoundingClientRect();
  yfPop.style.top = `${r.bottom + 6}px`; yfPop.style.left = `${Math.max(8, Math.min(r.right - yfPop.offsetWidth, innerWidth - yfPop.offsetWidth - 8))}px`;
  btn.classList.add("is-open");
  setTimeout(() => { document.addEventListener("mousedown", yfOutside, true); document.addEventListener("keydown", yfKey, true); });
}
/* A film card's ⋯: what can be done to a film from the list (the film screen has the rest) */
function yfMenu(anchor, p) {
  const l = p.latest;
  openMenu(anchor, [
    { value: "open", html: `${icon("film")}<span class="lbl">Open the film</span>` },
    ...(window.Folders?.any() ? [{ value: "folder", html: `${icon("folder")}<span class="lbl">Move to folder…</span><span class="c">${esc(Folders.name(p.folder))}</span>` }] : []),
    { sep: true },
    ...(l ? [{ value: "finder", html: `${icon("folder-open")}<span class="lbl">Show the render in Finder</span>` }] : []),
    { value: "code", html: `${icon("folder-open")}<span class="lbl">Open the film's folder</span>` },
  ], (v) => {
    if (v === "open") location.hash = `#/studio/${p.slug}`;
    else if (v === "finder") reveal(l.file);
    else if (v === "code") reveal(p.dir, "open");
    else if (v === "folder") openMenu(anchor, Folders.items(p.folder || "", icon, true), async (w) => {
      const to = await Folders.pick(w);
      if ((w === "+" && !to) || (to || "") === (p.folder || "")) return;
      try { await call(`/api/productions/${encodeURIComponent(p.slug)}/folder`, { method: "POST", body: JSON.stringify({ folder: to }) }); toast(to ? `Moved to ${Folders.name(to)}` : "Moved out of its folder"); renderList($("#main")); }
      catch (e) { toast(`Couldn't move it: ${e.message}`); }
    });
  });
  menu.classList.add("lb-menu");
  menu._anchor = anchor; anchor.classList.add("is-open");
  const r = anchor.getBoundingClientRect(); menu.style.left = `${Math.max(8, r.right - menu.offsetWidth)}px`;   // (it opens under the ⋯, toward the card)
}
/* New film. The open-source app has no Home to start one from, so New film copies a prompt for the person's AI, in
   the profile they pick, and offers any other way to start a film an installed plug-in brings (SP.slot "build.new"). */
let nfSheet = null;
function newFilmSheet() {
  if (nfSheet) return;
  const P = window.Profiles, hf = (window.SPLICED || {}).engine === "hyperframes";
  let prof = P.resolve("");
  const made = SP.slots("build.new").map((fn) => { try { return fn(); } catch (e) { console.error(e); return null; } }).filter((x) => x && x.label && typeof x.onclick === "function");
  const sheet = nfSheet = h(`<div class="imp-scrim nf"><div class="imp-sheet lb-sheet nf-sheet" role="dialog" aria-label="New film">
    <div class="imp-head"><h2>New film</h2><button class="icon-btn ghost sm sq" data-a="x" title="Close (Esc)">${icon("x")}</button></div>
    <p class="lb-sheet-sub">${esc(SP.Ai)} makes it with you: the brief, the ${SP.term("storyboard")}, then the scenes. It shows here as soon as it starts.</p>
    <label class="lb-field"><span>What is it about?</span><textarea data-a="about" rows="3" placeholder="For example: a 30-second launch film for Acme's one-tap checkout" title="What the film is about: the prompt starts with it"></textarea></label>
    <div class="lb-field-row"><span>${SP.term("profile", "Profile")}</span><button type="button" class="pf-for lb-picker" data-a="prof" title="The profile the film is made in"></button></div>
    <p class="lb-sheet-note">Or start from a film you like: open it in <a href="#/films">Films</a> and press Make one like this.</p>
    ${made.length ? `<div class="nf-starters"><span>Other ways to start</span>${made.map((x, i) => `<button class="lb-btn outline" data-a="start-${i}">${x.icon ? icon(x.icon) : ""}${esc(x.label)}</button>`).join("")}</div>` : ""}
    <div class="imp-foot"><span class="gap"></span><button class="lb-btn" data-a="no" title="Close (Esc)">Cancel</button>
      <button class="lb-btn primary" data-a="go" title="Copy the prompt for ${esc(SP.ai)}: paste it to start the film">${icon("copy")}Copy prompt</button></div></div></div>`);
  document.body.append(sheet);
  requestAnimationFrame(() => sheet.classList.add("in"));
  const about = $('[data-a="about"]', sheet), pb = $('[data-a="prof"]', sheet);
  const paint = () => { const p = prof !== P.NONE && P.get(prof);
    pb.innerHTML = `<span class="pf-dots">${p ? (p.palette || []).slice(0, 3).map((c) => `<i style="background:${esc(c.hex)}"></i>`).join("") || `<i class="none"></i>` : `<i class="none"></i>`}</span><span class="nm">${esc(p ? p.name : "No profile")}</span>${icon("chevron-down")}`; };
  const close = () => { if (nfSheet !== sheet) return; nfSheet = null; removeEventListener("hashchange", close); sheet.classList.remove("in"); setTimeout(() => sheet.remove(), 180); };
  addEventListener("hashchange", close);
  pb.onclick = (e) => { e.stopPropagation(); P.pick(pb, prof, (v) => { prof = v; paint(); }); };
  $('[data-a="x"]', sheet).onclick = close; $('[data-a="no"]', sheet).onclick = close;
  sheet.addEventListener("mousedown", (e) => { if (e.target === sheet) close(); });
  sheet.addEventListener("keydown", (e) => { if (e.key === "Escape") { e.stopPropagation(); close(); } else if (e.key === "Enter" && (e.metaKey || e.ctrlKey)) $('[data-a="go"]', sheet).click(); });
  made.forEach((x, i) => { const b = $(`[data-a="start-${i}"]`, sheet); b.title = x.title || x.label; b.onclick = (e) => { close(); try { x.onclick(e); } catch (er) { console.error(er); toast(er.message || String(er)); } }; });
  $('[data-a="go"]', sheet).onclick = () => {
    const said = about.value.trim().replace(/\.$/, ""), r = P.resolve(prof), p = r !== P.NONE && P.get(r);
    const text = [
      `${hf ? "/make-film-hf" : "/make-film"} A new film for this project. ${said ? `What it is about: ${said}.` : "Ask me what it is about before anything else."}`,
      p ? `Profile: ${p.name}. Make it in this profile: read \`${SP.cmd("profile", "show", r)}\` first. Its look, its motion (built on \`${p.motion.base}\`) and its rules win over the kit's defaults.`
        : "Profile: none chosen yet. Ask me what it should look like, or borrow the look of scenes in the Spliced Library.",
      "Follow the skill: the brief, then a storyboard I say yes to, before any code. Start the film the way the skill says, so it shows in Spliced under Studio, where I watch it and leave notes.",
    ].join("\n");
    copy(text, `Copied: paste it to ${SP.ai} to start the film`);
    close();
  };
  paint(); about.focus();
}
async function renderList(main, keepFilter = false) {
  stop(); const my = ++gen;
  if (!keepFilter) closeYfPop();   // (a choice in the Filter draws the list again under it, open)
  main.innerHTML = "";
  const head = h(`<div class="view-head lh"><h1>Studio</h1><span class="meta"></span><span class="spacer"></span></div>`);
  main.append(head);
  let list;
  try { list = await call("/api/productions"); }
  catch { main.append(h(`<div class="empty">Spliced's server isn't answering. Start it with <b>${SP.cmd("open")}</b>.</div>`)); return; }
  if (my !== gen) return;
  // films that so far exist only in another git worktree (a Conductor workspace): shown last, with the renders that came here
  const away = list.filter((p) => p.workspace);
  list = list.filter((p) => !p.workspace);
  const byFolder = window.Folders?.any();
  const filterOn = YF.show !== "all" || !!YF.engine || (byFolder && Folders.filter() !== "");
  const fb = h(`<button class="lb-btn ${filterOn ? "is-active" : ""}" id="yf-filter" title="Filter the films: what is going on in them${byFolder ? ", their folder" : ""}">${icon("sliders")}<span>${filterOn ? "Filter · on" : "Filter"}</span></button>`);
  const nb = h(`<button class="lb-btn primary" id="yf-new" title="New film: copy a prompt for ${esc(SP.ai)} to start one, in the profile you pick">${icon("plus")}New film</button>`);
  head.append(fb, nb);
  fb.onclick = () => yfFilter(fb, list, () => renderList(main, true));
  if (yfPop) fb.classList.add("is-open");
  nb.onclick = () => newFilmSheet();
  const shown = list.filter(yfShows);
  // With folders, a group per folder, as in Boards and Assets; without, one grid
  const sets = byFolder
    ? Folders.groups(shown, (p) => p.folder).map((g) => [g.name, g.folder ? `${g.folder}/: renders go to ${g.folder}/renders/` : "Films in no folder", g.items, g.folder])
    : [["", "", shown, null]];
  const card = (p, i, away = false) => {
    const l = p.latest, ws = p.workspace, tag = away ? "div" : "a";
    const el = h(`<${tag} class="bx-film yf-film ${away ? "bx-away" : ""}" ${away ? `role="button" tabindex="0" title="${esc(l ? `Play ${l.name} (it is in ${l.file.replace(/^@main\//, "")})` : "Not rendered yet")}"` : `href="#/studio/${esc(p.slug)}" title="${esc(`${p.title}: open it. Made with ${ENGINES[p.engine] || p.engine}`)}"`} style="animation-delay:${Math.min(i, 20) * 22}ms" data-search="${esc([p.title, p.slug, p.message, p.board, p.profile, p.engine, ...(ws ? [ws.branch, ws.name] : p.beats.map((b) => `${b.id} ${b.title} ${b.review || ""} ${b.status}`))].join(" "))}">
      <div class="top"><h3>${esc(p.title)}</h3>${ws ? `<span class="bx-eng" title="Being made in the workspace ${esc(ws.name)}, on the branch ${esc(ws.branch)}">${esc(ws.name)}</span>` : ""}</div>
      <div class="k foot">${facts(p)}</div>
    </${tag}>`);
    const media = filmCardMedia(p);
    el.prepend(media);
    if (p.beats.some((b) => b.status === "wip")) media.append(h(`<span class="yf-making" title="${esc(`${SP.Ai} is building a scene of it`)}"><i></i>Building</span>`));
    if (!away) {
      const more = h(`<button class="yf-more" title="More: open it${byFolder ? ", move it to a folder" : ""}, show its render or its folder" aria-label="More">${icon("ellipsis")}</button>`);
      media.append(more);
      more.addEventListener("click", (e) => { e.preventDefault(); e.stopPropagation(); yfMenu(more, p); });
    } else {
      const open = h(`<button class="yf-more" title="${esc(`Open ${ws.name}${ws.branch && ws.branch !== ws.name ? ` (${ws.branch})` : ""} in Spliced at this film, to review it and leave notes there`)}" aria-label="Open it there">${icon("external-link")}</button>`);
      media.append(open);
      const play = () => (l ? reveal(l.file, "open") : toast(`${p.title} has no render yet`));
      el.addEventListener("click", (e) => { if (!e.target.closest(".yf-more")) play(); });
      el.addEventListener("keydown", (e) => { if (e.key === "Enter") play(); });
      open.addEventListener("click", (e) => { e.stopPropagation(); SP.openIn({ ...ws, label: ws.name }, `#/studio/${p.slug}`).catch((er) => toast(er.message, 6000)); });
    }
    return el;
  };
  for (const [label, tip, all, folder] of sets) {
    const items = all.slice().sort((a, b) => b.updated - a.updated);
    if (byFolder && !items.length && Folders.filter() === "") continue;   // (an empty folder shows when it's the one asked for)
    if (byFolder) {
      main.append(h(`<h2 class="bx-group" title="${esc(tip)}">${esc(label)}<span>${items.length}</span>${folder ? `<button class="bx-gfinder" title="Show ${esc(folder)}/ in Finder">${icon("folder-open")}</button>` : ""}</h2>`));
      main.lastElementChild.querySelector(".bx-gfinder")?.addEventListener("click", () => reveal(folder, "open"));
    }
    if (!items.length) {
      main.append(h(byFolder ? `<div class="empty">No film in ${esc(label)} yet. Open a film and choose <b>Move to folder</b> in its menu, or start one from a board that is in this folder.</div>`
        : list.length ? `<div class="empty">No film matches the filter. <button class="vs-clear" data-a="unfilter">Show every film</button></div>`
        : `<div class="empty">No film yet. Press <b>New film</b>, or open a film in the <a href="#/films"><b>Library</b></a> and press <b>Make one like this</b>. Each film opens here, large, beside the scene it borrows.</div>`));
      main.lastElementChild.querySelector('[data-a="unfilter"]')?.addEventListener("click", () => { YF.show = "all"; YF.engine = ""; renderList(main); });
      continue;
    }
    const grid = h(`<div class="bx-films yf-grid"></div>`);
    items.forEach((p, i) => grid.append(card(p, i)));
    main.append(grid);
  }
  const awayShown = away.filter((p) => !window.Folders?.any() || Folders.matches(p.folder)).filter(yfShows).sort((a, b) => b.updated - a.updated);
  if (awayShown.length) {
    main.append(h(`<h2 class="bx-group" title="Films that are only in another copy of this project so far (a git worktree, such as a Conductor workspace, or the main checkout). Their renders are shared; the film itself arrives when its branch is merged. Open one there to review it.">In other workspaces<span>${awayShown.length}</span></h2>`));
    const grid = h(`<div class="bx-films yf-grid"></div>`);
    awayShown.forEach((p, i) => grid.append(card(p, i, true)));
    main.append(grid);
  }
  if (list.length || awayShown.length) ViewSearch.attach(head, "build", { placeholder: "Search Studio", cards: ".bx-films .bx-film",
    count: (n, total, q) => (head.querySelector(".meta").textContent = q ? `${n} of ${total} films` : ""),
    // a group whose films are all filtered out goes with them (its heading is the grid's own neighbour)
    after: (root, q) => root.querySelectorAll(".bx-films").forEach((g) => { const hd = g.previousElementSibling; if (hd?.matches(".bx-group")) hd.classList.toggle("vs-hide", !!q && !g.querySelector(".bx-film:not(.vs-hide)")); }) });
}

async function reveal(path, how = "reveal") {
  try {
    const r = await fetch("/api/reveal", { method: "POST", body: JSON.stringify({ path, how }) });
    const j = await r.json().catch(() => ({}));
    if (!r.ok) throw new Error(j.error || r.statusText);
    toast(how === "open" ? `Opening ${path.split("/").pop()}` : `Showing ${j.path} in Finder`);
  } catch (e) { toast(`Couldn't open it: ${e.message}`); }
}

function actHead(box, i) {
  const a = actsOf().find((x) => x.from === i); if (!a) return;
  const b0 = P.beats[a.from], b1 = P.beats[a.to];
  box.append(h(`<h3 class="bx-act"><span>${esc(a.name)}</span><small>beats ${b0.n}${a.to > a.from ? ` to ${b1.n}` : ""}${b0.start != null && b1.start != null ? ` · ${tsf(win(b0)[0])} to ${tsf(win(b1)[1])}` : ""}</small></h3>`));
}

/* ---------- the script: picture · on screen · voice-over, the whole film on one page ----------
   Each beat's words as the film has them (its storyboard copy / vo, else what's in the film, else the board's plan).
   Editing writes the plan (storyboard.json copy / vo); where the plan and the film differ the row says so, and
   "Copy notes prompt" asks the agent to make the film match. */
let vo = null; // a voice line being played on its own
function renderScript(box) {
  const slug = P.slug;
  const tbl = h(`<div class="bx-script"><div class="bx-shead"><span>#</span><span>Picture</span><span>On screen</span><span>Voice-over</span></div></div>`);
  P.beats.forEach((b, i) => {
    actHead(tbl, i);
    const [a, e] = b.start == null ? [null, null] : win(b);
    const sp = b.spoken || [];
    const el = h(`<div class="bx-srow st-${b.status}" data-i="${i}">
      <div class="n">${dot(b.status)}${b.n}<small>${a == null ? "" : tcCopy(tsf(a), stampRange(`${P.slug}/${b.id}`, a, e))}</small><small>${a == null ? "" : `${(e - a).toFixed(1)}s`}</small></div>
      <div class="pic"><div class="fr"></div><div class="t">${esc(b.title)}</div></div>
      <div class="col"><textarea data-f="copy" rows="2" placeholder="No words on screen">${esc(scriptCopy(b))}</textarea>
        ${copyChanged(b) ? `<div class="diff" title="The plan says one thing, the film shows another">${icon("circle-help")}In the film: ${esc(b.in_film)}</div>` : !b.copy && !b.in_film && b.board?.copy ? `<div class="from">from the board</div>` : ""}</div>
      <div class="col"><textarea data-f="vo" rows="2" placeholder="No voice-over">${esc(scriptVo(b))}</textarea>
        <div class="lines">${sp.map((x, k) => `<button class="vo-line" data-k="${k}" title="Hear this line (${esc(x.file)})">${icon("play")}<span>${tsf(x.start)}</span>${esc(x.text)}</button>`).join("")}</div>
        ${voChanged(b) ? `<div class="diff">${icon("circle-help")}${sp.length ? "Recorded: " + esc(spokenText(b)) : "Not recorded yet"}</div>` : !b.vo && !sp.length && b.board?.vo ? `<div class="from">from the board, not recorded</div>` : ""}</div>
    </div>`);
    const fr = $(".fr", el);
    if (stills(b)) fr.append(h(`<img loading="lazy" alt="" src="${frameUrl(a + (e - a) * 0.5)}">`));
    else { const s = BY_KEY[b.refs[0]]; if (s) { fr.append(thumb(s, { scrub: false })); fr.classList.add("ref"); } else fr.append(h(`<span>${a == null ? "no time" : "not rendered"}</span>`)); }
    const pins = pinsOf(b);
    if (pins.length) $(".pic", el).append(h(`<div class="pinc" title="${esc(pins.map((x) => `${tsf(x.t)} ${x.note}`).join("\n"))}">${icon("message-square")}${pins.length} note${pins.length > 1 ? "s" : ""}</div>`));
    $(".pic", el).onclick = () => { location.hash = `#/studio/${slug}?beat=${encodeURIComponent(b.id)}`; };
    el.querySelectorAll(".vo-line").forEach((btn) => (btn.onclick = (ev) => { ev.stopPropagation(); hear(sp[+btn.dataset.k], btn); }));
    el.querySelectorAll("textarea").forEach((ta) => {
      let t1; ta.oninput = () => {
        clearTimeout(t1);
        t1 = setTimeout(() => {
          const f = ta.dataset.f, v = ta.value.trim();
          // saving the film's own words unchanged is not an edit: keep the plan empty so the row follows the film
          const same = f === "copy" ? norm(v) === norm(b.in_film || b.board?.copy) : norm(v) === norm(spokenText(b) || b.board?.vo);
          saveScript(b, { [f]: same && !b[f] ? "" : v }, slug);
        }, 700);
      };
    });
    tbl.append(el);
  });
  box.append(tbl);
}
async function saveScript(b, body, slug) {
  try {
    const np = await patchBeat(slug, b.id, body);
    const nb = np.beats.find((x) => x.id === b.id); Object.assign(b, { copy: nb.copy, vo: nb.vo });
    const el = document.querySelector(`.bx-srow[data-i="${b.n - 1}"]`);
    if (el) {
      for (const [f, changed, msg] of [["copy", copyChanged(b), `In the film: ${esc(b.in_film || "")}`], ["vo", voChanged(b), (b.spoken || []).length ? "Recorded: " + esc(spokenText(b)) : "Not recorded yet"]]) {
        const col = el.querySelector(`textarea[data-f="${f}"]`).parentElement;
        col.querySelector(".diff")?.remove(); col.querySelector(".from")?.remove();
        if (changed) col.append(h(`<div class="diff">${icon("circle-help")}${msg}</div>`));
      }
    }
    toast(`Saved to storyboard.json: Copy notes prompt asks ${SP.ai} to match the film`);
  } catch (e) { toast(`Couldn't save: ${e.message}`); }
}
function hear(line, btn) {
  if (vo) { vo.pause(); document.querySelectorAll(".vo-line.on").forEach((x) => x.classList.remove("on")); if (vo._line === line) { vo = null; return; } }
  vo = new Audio(fileUrl(line.file)); vo._line = line; btn.classList.add("on");
  vo.onended = () => { btn.classList.remove("on"); vo = null; };
  vo.play().catch(() => toast(`Can't play ${line.file}`));
}
// the Boards view shows a board that became a film as the film's script
async function scriptFor(box, slug) {
  let p; try { p = await call(`/api/productions/${encodeURIComponent(slug)}`); } catch { return false; }
  P = p; R = p.renders[0] || null;
  renderScript(box);
  return p;
}

return { renderList, stop, scriptFor };
};
