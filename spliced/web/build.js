/* Studio: every film you are making, as a grid (#/studio), and the storyboards not built yet. A film itself opens in
   the film screen (filmview.js), a storyboard in New film (sketch.js). Data comes live from film.py through toolbox.py
   (/api/productions). */
window.BuildView = (api) => {
"use strict";
const { h, esc, $, tsf, toast, thumb, BY_KEY, fileUrl } = api;
const icon = window.icon;

/* ---------- a small popover menu (status picker) ---------- */
let menu = null;
function closeMenu() { if (menu) { menu._anchor?.classList.remove("is-open"); menu.remove(); menu = null; document.removeEventListener("mousedown", outside, true); document.removeEventListener("keydown", menuKey, true); } }
function menuKey(e) { if (menu && e.key === "Escape") { e.stopPropagation(); e.preventDefault(); closeMenu(); } }
function outside(e) { if (menu && !menu.contains(e.target)) closeMenu(); }
function openMenu(anchor, items, onPick) {
  closeMenu();
  menu = h(`<div class="menu" role="menu">${items.map((it) => it.sep ? `<hr class="menu-sep">` : it.value === "" && !it.on && /class="lbl dim"/.test(it.html) ? `<div class="menu-info">${it.html}</div>` : `<button role="menuitem" data-v="${esc(it.value)}" class="${it.on ? "on" : ""}${it.danger ? " danger" : ""}">${it.html}${it.on ? icon("check") : ""}</button>`).join("")}</div>`);
  const r = anchor.getBoundingClientRect();
  menu.style.top = `${Math.min(r.bottom + 6, innerHeight - 220)}px`; menu.style.left = `${Math.min(r.left, innerWidth - 220)}px`;
  menu.querySelectorAll("button").forEach((b) => (b.onclick = () => { closeMenu(); onPick(b.dataset.v); }));
  document.body.append(menu);
  const mh = menu.offsetHeight; if (r.bottom + 6 + mh > innerHeight - 8) menu.style.top = `${Math.max(8, innerHeight - mh - 8)}px`;
  const mw = menu.offsetWidth; if (r.left + mw > innerWidth - 8) menu.style.left = `${Math.max(8, Math.min(r.right, innerWidth - 8) - mw)}px`;
  setTimeout(() => { document.addEventListener("mousedown", outside, true); document.addEventListener("keydown", menuKey, true); });
}

const ago = (s) => { const d = Date.now() / 1000 - s; return d < 60 ? "just now" : d < 3600 ? `${Math.floor(d / 60)}m ago` : d < 86400 ? `${Math.floor(d / 3600)}h ago` : `${Math.floor(d / 86400)}d ago`; };
const clamp = (x, a, b) => Math.min(b, Math.max(a, x));
async function call(path, opts) {
  const r = await fetch(path, opts);
  const j = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(j.error || r.statusText);
  return j;
}

let gen = 0;

function stop() { gen++; stopListPreviews(); closeMenu(); }   // (a list still loading is dropped once another view is up)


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
  const q = p.queue, mins = (x) => (x >= 3600 ? `${Math.floor(x / 3600)} h ${Math.round((x % 3600) / 60)} min` : `${Math.max(1, Math.round(x / 60))} min`);
  const out = [
    q?.state === "running" ? `<span class="yf-fact yf-wip" title="${esc(`Blender is rendering ${q.scene}: ${q.done} of ${q.total || "?"} frames${q.eta ? `, about ${mins(q.eta)} left for the scenes waiting` : ""}`)}"><i></i>Rendering ${q.m > 1 ? esc(`${q.n} of ${q.m}`) : esc(q.scene)}${q.eta ? ` · ${mins(q.eta)} left` : ""}</span>` : "",
    q?.state === "stopped" ? `<span class="yf-fact yf-stale" title="${esc(`The render stopped at ${q.done} of ${q.total || "?"} frames of ${q.scene}. Rendering again goes on from there`)}"><i></i>Render stopped</span>` : "",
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
    box.append(h(`<span class="fm-part" title="${esc(`No render of the whole film yet: this is ${f.name}, one beat. ${SP.cmd("film", "render", p.slug)} renders all of it.`)}">${b ? `${SP.term("beat", "Beat")} ${esc(b.n)} only` : "One beat only"}</span>`));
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
const ENGINES = { remotion: "Remotion", hyperframes: "HyperFrames", cut: "Clips and frames" };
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
  const files = [
    ...(l && SP.allows("finder") ? [{ value: "finder", html: `${icon("folder-open")}<span class="lbl">Show the render in Finder</span>` }] : []),
    ...(SP.allows("folder") ? [{ value: "code", html: `${icon("folder-open")}<span class="lbl">Open the film's folder</span>` }] : []),
  ];
  openMenu(anchor, [
    { value: "open", html: `${icon("film")}<span class="lbl">Open the film</span>` },
    { value: "rename", html: `${icon("pencil")}<span class="lbl">Rename…</span>` },
    ...(window.Folders?.any() ? [{ value: "folder", html: `${icon("folder")}<span class="lbl">Move to folder…</span><span class="c">${esc(Folders.name(p.folder))}</span>` }] : []),
    ...(files.length ? [{ sep: true }, ...files] : []),
    ...(SP.allows("delete") ? [{ sep: true }, { value: "delete", danger: true, html: `${icon("trash-2")}<span class="lbl">Delete film…</span>` }] : []),
  ], (v) => {
    if (v === "open") location.hash = `#/studio/${p.slug}`;
    else if (v === "finder") reveal(l.file);
    else if (v === "code") reveal(p.dir, "open");
    else if (v === "rename") api.renameFilm(p.slug, p.title, () => renderList($("#main"), true));
    else if (v === "delete") api.deleteFilm(p.slug, p.title, () => renderList($("#main")));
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
  const nb = h(`<button class="lb-btn primary" id="yf-new" title="New film: an empty film, to lay out scene by scene">${icon("plus")}New film</button>`);
  head.append(fb, nb);
  fb.onclick = () => yfFilter(fb, list, () => renderList(main, true));
  if (yfPop) fb.classList.add("is-open");
  nb.onclick = () => SP.newFilm();
  const shown = list.filter(yfShows);
  // storyboards with no film yet (New film, `spliced board`): they open on the empty film screen
  const sketched = YF.show === "all" && !YF.engine ? api.sketches(list).filter((b) => !byFolder || Folders.matches(b.folder)) : [];
  const sketchCard = (b, ws) => {
    const el = h(`<a class="bx-film yf-film" href="#/new/${encodeURIComponent(b.name)}" title="${esc(ws ? `Bring the storyboard ${b.name} here from ${ws.name} and open it` : `${b.name}: a storyboard, not built yet. Open it`)}" data-search="${esc(`${b.name} storyboard`)}">
      <div class="bx-media sk-media">${b.picture ? `<img alt="" loading="lazy" src="${esc(b.picture)}">` : icon("clapperboard")}</div>
      <div class="top"><h3>${esc(b.name)}</h3>${ws ? `<span class="bx-eng" title="Sketched in the workspace ${esc(ws.name)}">${esc(ws.name)}</span>` : ""}</div>
      <div class="k foot">${b.scenes} scene${b.scenes === 1 ? "" : "s"} · Not built</div></a>`);
    if (ws) el.addEventListener("click", (e) => { e.preventDefault(); api.openAway(b.name); });
    return el;
  };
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
    const here = sketched.filter((b) => !byFolder || (b.folder || "") === (folder || ""));
    if (byFolder && !items.length && !here.length && Folders.filter() === "") continue;   // (an empty folder shows when it's the one asked for)
    if (byFolder) {
      main.append(h(`<h2 class="bx-group" title="${esc(tip)}">${esc(label)}<span>${items.length + here.length}</span>${folder && SP.allows("finder") ? `<button class="bx-gfinder" title="Show ${esc(folder)}/ in Finder">${icon("folder-open")}</button>` : ""}</h2>`));
      main.lastElementChild.querySelector(".bx-gfinder")?.addEventListener("click", () => reveal(folder, "open"));
    }
    if (!items.length && !here.length) {
      main.append(h(byFolder ? `<div class="empty">No film in ${esc(label)} yet. Open a film and choose <b>Move to folder</b> in its menu, or press <b>New film</b> while looking at this folder.</div>`
        : list.length ? `<div class="empty">No film matches the filter. <button class="vs-clear" data-a="unfilter">Show every film</button></div>`
        : `<div class="empty">No film yet. Press <b>New film</b>, or open a film in the <a href="#/films"><b>Library</b></a> and press <b>Make one like this</b>. Each film opens here, large, beside the scene it borrows.</div>`));
      main.lastElementChild.querySelector('[data-a="unfilter"]')?.addEventListener("click", () => { YF.show = "all"; YF.engine = ""; renderList(main); });
      continue;
    }
    const grid = h(`<div class="bx-films yf-grid"></div>`);
    here.forEach((b) => grid.append(sketchCard(b)));
    items.forEach((p, i) => grid.append(card(p, i)));
    main.append(grid);
  }
  const awayShown = away.filter((p) => !window.Folders?.any() || Folders.matches(p.folder)).filter(yfShows).sort((a, b) => b.updated - a.updated);
  const awayBoards = YF.show === "all" && !YF.engine ? api.away() : [];
  if (awayShown.length || awayBoards.length) {
    main.append(h(`<h2 class="bx-group" title="Films that are only in another copy of this project so far (a git worktree, such as a Conductor workspace, or the main checkout). Their renders are shared; the film itself arrives when its branch is merged. Open one there to review it.">In other workspaces<span>${awayShown.length + awayBoards.length}</span></h2>`));
    const grid = h(`<div class="bx-films yf-grid"></div>`);
    awayShown.forEach((p, i) => grid.append(card(p, i, true)));
    awayBoards.forEach((x) => grid.append(sketchCard({ name: x.name, scenes: (x.board.items || []).length, picture: "" }, x.workspace)));
    main.append(grid);
  }
  if (list.length || awayShown.length || sketched.length) ViewSearch.attach(head, "build", { placeholder: "Search Studio", cards: ".bx-films .bx-film",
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

return { renderList, stop };
};
