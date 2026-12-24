/* New film (#/new, #/new/<name>): an empty film on the film screen's own layout. Its scenes are a sketch with no
   timing: what happens, the words on screen, and the Library scene it borrows. The sketch is a board (the same data and
   operations as `spliced board`, so an AI lays it out too); it is saved the first time something is put in it.
   Build the film makes the film from it and hands it to the person's AI. */
window.SketchScreen = (api) => {
"use strict";
const { h, esc, $, toast, copy, menu, BY_KEY, FILMS, fileUrl, send, boards, uid, normalise, debounced, sceneStill, flash } = api;
const icon = window.icon;
const UNTITLED = "Untitled film";
const NOT_YET = "This works as on any film once it is built.";
let name = "";            // the board's name; "" while nothing is in it yet
let draft = null;         // the unsaved sketch
let sel = -1, stageObs = null, tabStop = null, sideTab = null, said = "", building = false;
let saving = null;        // the request that makes the board, until the screen moves to another sketch
let given = null;         // what this empty film was started with (SP.newFilm({prompt, profile, template}))

const fresh = () => ({ items: [], style: "", brief: {} });
const board = () => (name ? boards()[name] || fresh() : draft);
const items = () => board().items;
const title = () => name || draft?.name || UNTITLED;
const shown = () => !!document.querySelector(".sk-screen");
const sceneOf = (it) => (it?.id ? BY_KEY[it.id] : null);
const numOf = (s) => +String(s.id || "").replace(/\D/g, "") || s.id;
const filmOf = (s) => FILMS[s.film]?.title || (s.upload ? "your uploads" : s.film);
const borrowLine = (s) => (s.upload ? `Borrows ${s.title || "an upload"}` : `Borrows ${filmOf(s)}, scene ${numOf(s)}`);
const clipName = (it) => it.note || it.beat || sceneOf(it)?.title || "";
const filled = () => items().some((it) => (it.note || "").trim() || (it.copy || "").trim() || it.id);
function still(s, w = 640) {
  if (!s) return "";
  const f = FILMS[s.film];
  if (!s.upload && !s.own && f?.file) return SP.frameUrl(f.file, s.start + (s.end - s.start) / 2, w);
  return sceneStill(s) || "";
}
const freeName = (base) => { let n = base, i = 2; while (Object.hasOwn(boards(), n)) n = `${base} ${i++}`; return n; };

/* ---------- saving: the first thing put in a sketch makes its board ---------- */
function keep() {
  if (name) return saving;
  const made = freeName(draft.name || UNTITLED);
  const folder = window.Folders && !["", "-"].includes(Folders.filter()) ? Folders.filter() : "";
  const brief = Object.keys(draft.brief || {}).length ? { brief: { ...draft.brief } } : {};
  const b = normalise({ boards: { x: { created: new Date().toISOString().slice(0, 10), items: draft.items, style: draft.style, ...brief, ...(folder ? { folder } : {}) } } }).boards.x;
  boards()[made] = b; name = made;
  saving = send([{ op: "board.create", name, ...(b.style ? { style: b.style } : {}), ...brief, ...(folder ? { folder } : {}),
    items: b.items.map(({ uid: u, id, beat, copy: words, vo, note }) => ({ uid: u, ...(id ? { id } : {}), beat, copy: words, vo, note })) }]);
  api.moved(`#/new/${encodeURIComponent(name)}`);
  return saving;
}
// SP.sketch.save: a plug-in saves the empty film before its AI writes into it
SP.sketch.save = async ({ title: wanted, brief } = {}) => {
  if (!shown()) return null;
  const fresh_ = !name;
  if (fresh_) {
    if (String(wanted || "").trim()) draft.name = String(wanted).trim();
    if (brief) draft.brief = { ...draft.brief, ...brief };
    keep(); paint(); paintSide();
  }
  const made = name;
  if ((await saving) === false) {
    if (fresh_ && name === made) { delete boards()[made]; name = ""; api.moved("#/new"); paint(); paintSide(); }
    throw new Error("The storyboard couldn't be saved");
  }
  return made;
};
const blank = (more = {}) => ({ uid: uid(), beat: "", copy: "", vo: "", note: "", ...more });
function add(more = [blank()]) {
  const was = !!name, list = items();
  list.push(...more); sel = list.length - 1;
  if (!was) keep();
  else send(more.map((it) => ({ op: "item.add", board: name, ...clean(it) })));
}
const clean = ({ uid: u, id, beat, copy: words, vo, note }) => ({ uid: u, ...(id ? { id } : {}), beat, copy: words, vo, note });
function change(i, patch, wait = false) {
  const it = items()[i]; if (!it) return;
  Object.assign(it, patch);
  if (patch.id === "") delete it.id;
  if (!name) { keep(); return; }
  const to = name, op = () => send([{ op: "item.update", board: to, uid: it.uid, patch }]);
  wait ? debounced(`sk:${it.uid}:${Object.keys(patch).join()}`, op) : op();
}
function remove(i) {
  const [gone] = items().splice(i, 1); sel = Math.min(sel, items().length - 1);
  if (name && gone) send([{ op: "item.remove", board: name, uid: gone.uid }]);
  paint();
}
function move(i, to) {
  const list = items(); if (to < 0 || to >= list.length) return;
  const [it] = list.splice(i, 1); list.splice(to, 0, it); sel = to;
  if (name) send([{ op: "item.move", board: name, uid: it.uid, to: to + 1 }]);
  paint();
}
function rename(to) {
  to = String(to || "").trim();
  if (!to || to === title()) return;
  if (!name) { draft.name = to; paint(); api.retab(); return; }
  if (Object.hasOwn(boards(), to)) { toast("A film with that name is already sketched"); return; }
  const all = boards(); all[to] = all[name]; delete all[name];
  send([{ op: "board.rename", name, to }]); name = to;
  api.moved(`#/new/${encodeURIComponent(name)}`);
  paint();
}
function setStyle(v) {
  board().style = v;
  if (name) send([{ op: "board.set", name, style: v }]);
  paint();
}

/* ---------- drawing ---------- */
const RAIL = [["words", "Words", "", "The words on screen, scene by scene"], ["assets", "Assets", "image", "The pictures and clips your films use"], ["music", "Music", "audio-lines", "Your AI picks music when it builds the film"], ["profile", "Profile", "palette", "The look the film is made in"], null,
  ["notes", "Notes", "message-square", "Notes are left on the picture once the film is built"], ["versions", "Versions", "history", "Every render of the film, once it is built"]];
function render(main, parts) {
  stop();
  const wanted = parts[1] ? decodeURIComponent(parts.slice(1).join("/")) : "";
  if (wanted && !Object.hasOwn(boards(), wanted)) {
    main.innerHTML = `<div class="empty">No storyboard called <b>${esc(wanted)}</b> here. <a href="#/studio"><b>Studio</b></a></div>`;
    return;
  }
  const start = !wanted && SP.sketch.pending;
  SP.sketch.pending = null;
  if (!wanted && (name || !draft || start)) { draft = fresh(); said = ""; given = null; }
  if (wanted !== name) given = null;
  if (wanted !== name) { sel = -1; said = ""; saving = null; }
  if (wanted && wanted !== name) SP.film.status(null, "");   // (another storyboard: what was being done was not to it)
  if (start) { given = start; draft.style = start.profile || ""; said = start.prompt || ""; }
  name = wanted;
  if (sel < 0 || sel >= items().length) sel = items().length ? 0 : -1;
  document.body.classList.add("fv-on");
  main.innerHTML = "";
  const el = h(`<div class="fscreen sk-screen">
    <nav class="fv-rail" aria-label="The film's panels"></nav>
    <section class="fv-center">
      <div class="view-head fv-vhead"><h1></h1></div>
      <div class="fv-stage"><div class="fv-pair">
        <div class="fv-film"><div class="fv-ptop"></div><div class="fv-frame sk-frame"></div><div class="fv-tr"></div></div>
        <div class="fv-ref" hidden><div class="fv-reftabs"></div><div class="fv-frame sk-ref"></div><div class="fv-cap"></div></div>
      </div></div>
    </section>
    <div class="fv-under"><div class="fv-tracks sk-tracks"></div></div>
    <aside class="fv-side"><div class="fv-side-head"><div class="seg fv-sidetabs" role="tablist"></div></div><div class="fv-side-body"></div></aside>
  </div>`);
  main.append(el);
  SP.context.set("board", () => ({ name: title(), beats: items().length, profile: board().style || "" }));
  paint(); paintSide();
  stageObs = new ResizeObserver(layout); stageObs.observe($(".fv-stage", el));
  if (name) madeAlready(name);
  if (start) handOver(start);
}
// what New film was started with goes to a plug-in's AI ("film.prompt"); with none taking it, it waits in the composer
function handOver(start) {
  const detail = { prompt: start.prompt || "", profile: start.profile || "", template: start.template || "", becomes: (slug) => SP.sketch.becomes(slug) };
  for (const fn of SP.slots("film.prompt")) { try { if (fn(detail) === true) { said = ""; const ta = $(".sk-screen .sk-composer textarea"); if (ta) ta.value = ""; return; } } catch (e) { console.error(e); } }
}
// SP.sketch.becomes: the empty film is now this film; its screen takes its place
SP.sketch.becomes = (slug) => {
  if (!shown() || !/^[A-Za-z0-9][A-Za-z0-9._-]{0,99}$/.test(String(slug))) return false;
  const doing = SP.film.statusOf(null);
  if (doing && !SP.film.statusOf(String(slug))) SP.film.status(String(slug), doing);
  SP.film.status(null, "");
  api.becomes(String(slug));
  return true;
};
document.addEventListener("sp:new-film", () => { if (shown()) render($("#main"), ["new"]); });
// a storyboard that has become a film opens as the film
async function madeAlready(of) {
  let films = []; try { films = await (await fetch("/api/productions")).json(); } catch { return; }
  const f = films.find((p) => p.board === of && !p.workspace);
  if (!f || name !== of || !shown()) return;
  api.titled(f.slug, f.title);
  location.replace(`#/studio/${encodeURIComponent(f.slug)}`);
}
function stop() {
  stageObs?.disconnect(); stageObs = null;
  if (tabStop) { try { tabStop(); } catch (e) { console.error(e); } tabStop = null; }
  const el = document.querySelector(".sk-screen"); if (!el) return;
  el.remove(); document.body.classList.remove("fv-on");
  const te = document.getElementById("tabs-view"); if (te) te.innerHTML = "";
}
function paint() {
  if (!shown()) return;
  if (sel >= items().length) sel = items().length - 1;
  $(".sk-screen .view-head h1").textContent = title();
  paintRail(); paintStage(); paintTransport(); paintTracks(); paintTop(); layout();
}
function paintRail() {
  const rail = $(".sk-screen .fv-rail");
  rail.innerHTML = RAIL.map((r) => (!r ? `<i class="fv-rail-sep"></i>` : `<button data-r="${r[0]}" title="${esc(r[3])}">${r[0] === "words" ? `<b class="fv-aa" data-g="Aa" aria-hidden="true"></b>` : icon(r[2])}<span>${r[1]}</span></button>`)).join("");
  rail.querySelectorAll("button").forEach((b) => (b.onclick = (e) => {
    const r = b.dataset.r;
    if (r === "words") { if (!items().length) { add(); paint(); } else if (sel < 0) { sel = 0; paint(); } focus(".sk-words"); }
    else if (r === "profile") { e.stopPropagation(); window.Profiles.pick(b, board().style || "", setStyle); }
    else if (r === "assets") location.hash = "#/assets";
    else toast(NOT_YET);
  }));
  if (window.Explain) { const q = window.Explain.button("new"); rail.append(q); window.Explain.first(q); }
}
function paintDoing() {
  const box = $(".sk-screen .sk-frame"); if (!box) return;
  const text = SP.film.statusOf(null);
  box.querySelector(".mk")?.remove();
  box.classList.toggle("doing", !!text);
  if (text) box.append(window.Making.sketch(text, !!items()[sel]));
}
document.addEventListener("sp:film-status", (e) => { if (!e.detail.slug) { paintDoing(); paintTop(); } });
function paintStage() {
  const box = $(".sk-frame"), it = items()[sel], s = sceneOf(it), pic = still(s, 1280);
  if (!it) {
    box.innerHTML = `<div class="sk-void">${items().length ? "Pick a scene on the tracks to describe it." : "An empty film."}<span>Add a scene with + below, or describe the film to ${esc(SP.ai)} on the right.</span></div>`;
  } else {
    box.innerHTML = `${pic ? `<img class="sk-bg" alt="" src="${esc(pic)}">` : ""}<div class="sk-edit ${pic ? "on-pic" : ""}">
      <span class="sk-n">Scene ${sel + 1}</span>
      <textarea class="sk-what" rows="2" placeholder="What happens in this scene? For example: the app opens on a busy inbox" title="What happens in scene ${sel + 1}">${esc(it.note || "")}</textarea>
      <input class="sk-words" placeholder="Words on screen (optional)" value="${esc(it.copy || "")}" title="The words on screen in scene ${sel + 1}">
      <div class="sk-acts">${!refOn() ? `<button class="lb-btn outline" data-a="borrow" title="Borrow a scene or a whole film from the Library: it shows how this should look">${icon("library-big")}${it.id ? "Borrow another" : "Borrow from the Library"}</button>` : ""}
        ${it.id ? `<span class="sk-borrowed">${icon("git-compare")}${esc(s ? borrowLine(s) : `Borrows ${it.id}, which is not in the Library`)}</span><button class="linkish" data-a="unref" title="Stop borrowing it">Remove</button>` : ""}</div></div>`;
    $(".sk-what", box).oninput = (e) => { change(sel, { note: e.target.value }, true); paintTracks(); paintTop(); };
    $(".sk-words", box).oninput = (e) => { change(sel, { copy: e.target.value }, true); paintTracks(); paintTop(); };
    $('[data-a="borrow"]', box)?.addEventListener("click", () => borrow(sel));
    $('[data-a="unref"]', box)?.addEventListener("click", () => { change(sel, { id: "" }); paint(); });
  }
  // the reference sits beside the scene; while it borrows none, its place asks for one (a storyboard: what happens, and how it looks)
  const ref = $(".sk-screen .fv-ref"), on = refOn();
  ref.hidden = !on;
  if (on && s) {
    $(".sk-ref", ref).innerHTML = pic ? `<img class="sk-bg" alt="" src="${esc(pic)}">` : "";
    $(".fv-cap", ref).innerHTML = `<span class="fv-cap-t"><span><a href="#/scene/${esc(s.key)}" title="Open the scene it borrows"><b>${esc(s.upload ? s.title || "An upload" : `${filmOf(s)}, scene ${numOf(s)}`)}</b></a></span></span><button class="linkish" data-a="swap" title="Borrow another scene for scene ${sel + 1}">Change</button><button class="linkish" data-a="unref" title="Stop borrowing it: scene ${sel + 1} borrows nothing">Remove</button>`;
    $('[data-a="swap"]', ref).onclick = () => borrow(sel);
    $('[data-a="unref"]', ref).onclick = () => { change(sel, { id: "" }); paint(); };
  } else if (on) {
    const what = it ? `scene ${sel + 1}` : "a new scene";
    $(".sk-ref", ref).innerHTML = `<button class="sk-slot" data-a="find" title="Browse the Library for a scene that shows how ${what} should look and move">${icon("library-big")}<b>Add a reference</b><span>A scene from the Library: how ${esc(what)} should look and move</span></button>`;
    $(".fv-cap", ref).innerHTML = `<span class="fv-cap-t"><span>${it?.id ? `<span title="Borrows ${esc(it.id)}, which is not in the Library">Borrows ${esc(it.id)}, which is not in the Library</span>` : `<span class="sk-none">No reference yet</span>`}</span></span>${it?.id ? `<button class="linkish" data-a="unref" title="Stop borrowing it">Remove</button>` : ""}<button class="icon-btn ghost sm sq" data-a="hide" title="Hide the reference beside the film">${icon("x")}</button>`;
    $('[data-a="unref"]', ref)?.addEventListener("click", () => { change(sel, { id: "" }); paint(); });
    $('[data-a="find"]', ref).onclick = () => borrow(it ? sel : -1);
    $('[data-a="hide"]', ref).onclick = () => { localStorage.setItem("cr.skRef", "0"); paint(); };
  }
}
const refOn = () => localStorage.getItem("cr.skRef") !== "0";
function paintTransport() {
  const tr = $(".sk-screen .fv-tr"), n = items().length, has = !!sceneOf(items()[sel]);
  tr.innerHTML = `<button class="icon-btn ghost sq" disabled title="Nothing to play yet">${icon("play")}</button><span class="sk-count">${n} scene${n === 1 ? "" : "s"}</span><span class="sk-chip" title="Not built yet: Build the film makes the first version">Not built</span><span class="spacer"></span>
    <button class="icon-btn ghost sq ${refOn() ? "on" : ""}" data-a="ref" title="${has ? `${refOn() ? "Hide" : "Show"} the reference beside the film` : `Add a reference from the Library${sel >= 0 ? ` for scene ${sel + 1}` : ""}`}">${icon("git-compare")}</button>
    <button class="icon-btn ghost sq" data-a="more" title="More: borrow a whole film, name this film">${icon("ellipsis")}</button>`;
  // with a reference, it shows or hides it; without one, it opens the Library to pick one
  $('[data-a="ref"]', tr).onclick = () => {
    if (has) { localStorage.setItem("cr.skRef", refOn() ? "0" : "1"); paint(); return; }
    localStorage.setItem("cr.skRef", "1"); paint(); borrow(items()[sel] ? sel : -1);
  };
  $('[data-a="more"]', tr).onclick = (e) => filmMenu(e.currentTarget);
}
function filmMenu(anchor) {
  menu(anchor, [
    { value: "film", html: `${icon("film")}<span class="lbl">Borrow a whole film…</span>` },
    { value: "name", html: `${icon("pencil")}<span class="lbl">Name this film…</span>` },
    ...(items().length ? [{ value: "copy", html: `${icon("copy")}<span class="lbl">Copy the storyboard</span>` }] : []),
    ...(name ? [{ value: "delete", sep: true, html: `${icon("trash-2")}<span class="lbl">Delete this storyboard</span>` }] : []),
  ], (v) => {
    if (v === "film") borrow(-1, "films");
    else if (v === "name") { const n = prompt("Name the film", title() === UNTITLED ? "" : title()); if (n != null) rename(n); }
    else if (v === "copy") copy(plan(), `Copied. Paste it to ${SP.ai}.`);
    else if (v === "delete" && confirm(`Delete the storyboard "${name}"? It goes to the trash, and can be put back.`)) { const was = name; delete boards()[was]; Promise.resolve(send([{ op: "board.delete", name: was }])).then((j) => j && window.Trash.said(was, j.trash?.[0])); name = ""; location.hash = "#/studio"; }
  });
}
function paintTracks() {
  const box = $(".sk-tracks"); if (!box) return;
  const list = items(), n = list.length, keepAt = $(".fv-trk-sc", box)?.scrollLeft || 0;
  box.innerHTML = `<div class="fv-trk-l sk-labels"><span><button class="fv-fit" disabled title="Zoom comes with timing, after the build">Fit</button></span><span></span><span>${icon("clapperboard")}Scenes</span><span><b class="fv-aa" data-g="Aa" aria-hidden="true"></b>Words</span><span>${icon("audio-lines")}Music</span></div>
    <div class="fv-trk-sc"><div class="sk-trk">
      <div class="sk-ruler" title="No timing yet: ${esc(SP.ai)} times the scenes when it builds the film, then you adjust them">Sketch: no timing yet</div>
      <div class="sk-lane sk-scenes">${list.map((it, i) => { const s = sceneOf(it), nm = clipName(it);
        return `<div class="sk-clip ${i === sel ? "sel" : ""} ${nm || it.id ? "" : "blank"} ${flash.has(it.uid) ? "flash" : ""}" data-i="${i}" title="${esc(`Scene ${i + 1}${nm ? `: ${nm}` : ""}`)}"><span class="fv-n">${i + 1}</span>${s && still(s, 160) ? `<img class="sk-thumb" alt="" loading="lazy" src="${esc(still(s, 160))}">` : ""}<span class="sk-nm">${esc(nm || "Describe it")}</span>${it.id ? `<span class="fv-borrow" title="${esc(s ? borrowLine(s) : it.id)}">${icon("git-compare")}</span>` : ""}<button class="sk-more" data-a="more" title="More for scene ${i + 1}">${icon("ellipsis")}</button></div>`; }).join("")}
        <button class="sk-add ${n ? "" : "wide"}" data-a="add" title="Add a scene">${icon("plus")}${n ? "" : "Add a scene"}</button></div>
      <div class="sk-lane sk-wordsrow">${list.map((it, i) => `<div class="sk-clip sk-cell ${i === sel ? "sel" : ""}" data-i="${i}" title="${esc(it.copy || `No words on screen in scene ${i + 1} yet`)}"><span class="sk-nm">${esc(it.copy || "")}</span></div>`).join("")}</div>
      <div class="sk-lane sk-music"><div class="fv-music-none" title="Music: ${esc(SP.ai)} picks some when it builds the film">No music yet</div></div>
    </div></div>`;
  $(".fv-trk-sc", box).scrollLeft = keepAt;
  $('[data-a="add"]', box).onclick = () => { add(); paint(); focus(".sk-what"); };
  box.querySelectorAll(".sk-clip").forEach((c) => {
    const i = +c.dataset.i, words = c.classList.contains("sk-cell");
    c.onclick = (e) => {
      if (e.target.closest('[data-a="more"]')) { sceneMenu(e.target.closest("button"), i); return; }
      sel = i; paint(); focus(words ? ".sk-words" : ".sk-what");
    };
    c.oncontextmenu = (e) => { e.preventDefault(); sceneMenu(c, i); };
  });
}
const focus = (q) => setTimeout(() => { const t = $(q); if (t) { t.focus(); t.setSelectionRange(t.value.length, t.value.length); } }, 30);
function sceneMenu(anchor, i) {
  menu(anchor, [
    { value: "describe", html: `${icon("pencil")}<span class="lbl">Describe it</span>` },
    { value: "borrow", html: `${icon("library-big")}<span class="lbl">${items()[i]?.id ? "Change the reference…" : "Borrow from the Library…"}</span>` },
    ...(items()[i]?.id ? [{ value: "unref", html: `${icon("x")}<span class="lbl">Remove the reference</span>` }] : []),
    { value: "dup", html: `${icon("copy")}<span class="lbl">Duplicate</span>` },
    ...(i > 0 ? [{ value: "up", html: `${icon("chevron-left")}<span class="lbl">Move earlier</span>` }] : []),
    ...(i < items().length - 1 ? [{ value: "down", html: `${icon("chevron-right")}<span class="lbl">Move later</span>` }] : []),
    { value: "delete", sep: true, html: `${icon("trash-2")}<span class="lbl">Delete</span>` },
  ], (v) => {
    if (v === "describe") { sel = i; paint(); focus(".sk-what"); }
    else if (v === "borrow") borrow(i);
    else if (v === "unref") { change(i, { id: "" }); sel = i; paint(); }
    else if (v === "dup") { const it = { ...items()[i], uid: uid() }; items().splice(i + 1, 0, it); sel = i + 1; if (name) send([{ op: "item.add", board: name, ...clean(it), at: i + 2 }]); else keep(); paint(); }
    else if (v === "up") move(i, i - 1);
    else if (v === "down") move(i, i + 1);
    else if (v === "delete") remove(i);
  });
}
function layout() {
  const st = $(".sk-screen .fv-stage"), fp = $(".sk-screen .fv-film"), rp = $(".sk-screen .fv-ref"); if (!st || !fp) return;
  const cs = getComputedStyle(st), W = st.clientWidth - parseFloat(cs.paddingLeft) - parseFloat(cs.paddingRight), H = st.clientHeight - parseFloat(cs.paddingTop) - parseFloat(cs.paddingBottom);
  const both = !rp.hidden;
  const hF = Math.max(0, Math.min(both ? (W - 16) / (1.47 * 16 / 9) : W * 9 / 16, H - 50 - (both ? 26 : 0)));
  const fw = hF * 16 / 9;
  fp.style.width = `${Math.floor(fw)}px`; rp.style.width = `${Math.floor(fw * 0.47)}px`;
  st.classList.toggle("pane", both);
}
// Build the film sits in the title row, where a film's Export does
function paintTop() {
  const end = document.getElementById("tabs-view"); if (!end || !shown()) return;
  if (SP.film.statusOf(null)) { end.innerHTML = ""; return; }   // (it is being built: nothing to start)
  const on = filled() && !building;
  end.innerHTML = `<button class="icon-btn sm sk-build ${on ? "primary" : ""}" data-a="build" ${on ? "" : "disabled"} title="${on ? `${esc(SP.Ai)} builds the first version from these scenes` : "Add a scene first, and say what happens in it"}">${icon("sparkles")}${building ? "Starting…" : "Build the film"}</button>`;
  $('[data-a="build"]', end).onclick = build;
}

/* ---------- the right column: your AI, or a plug-in's tab made for a sketch (SP.filmTab with sketch: true) ---------- */
const current = () => ({ sketch: true, slug: "", title: title(), board: name, profile: board().style || "", prompt: given?.prompt || "", template: given?.template || "", scenes: items().map((it, i) => ({ n: i + 1, id: it.uid, title: clipName(it), copy: it.copy || "", refs: it.id ? [it.id] : [] })) });
function paintSide() {
  const own = { id: "ai", label: "Your AI", title: `Describe the film to ${SP.ai}` };
  const plugs = SP.filmTabs().filter((t) => t.sketch);
  const tabs = [...plugs.filter((t) => t.first), ...(plugs.some((t) => t.replaces === "notes") ? [] : [own]), ...plugs.filter((t) => !t.first)];
  if (!tabs.some((t) => t.id === sideTab)) sideTab = tabs[0]?.id;
  const seg = $(".sk-screen .fv-sidetabs");
  seg.innerHTML = tabs.map((t) => `<button role="tab" class="${t.id === sideTab ? "on" : ""}" data-t="${esc(t.id)}" title="${esc(t.title || t.label)}">${esc(t.label)}</button>`).join("");
  seg.querySelectorAll("button").forEach((b) => (b.onclick = () => { sideTab = b.dataset.t; paintSide(); }));
  if (tabStop) { try { tabStop(); } catch (e) { console.error(e); } tabStop = null; }
  const body = $(".sk-screen .fv-side-body"); body.innerHTML = "";
  const t = tabs.find((x) => x.id === sideTab);
  SP.filmTabActions($(".sk-screen .fv-side-head"), t, current());
  if (t?.render) { try { t.render(body, current()); tabStop = t.stop || null; } catch (e) { console.error(e); body.innerHTML = `<div class="dim">${esc(t.label)} couldn't be shown: ${esc(e.message || e)}</div>`; } return; }
  aiPanel(body);
}
const STARTS = ["A 20 second product film", "A launch film for a new feature"];
function aiPanel(body) {
  const starters = SP.slots("build.new").map((fn) => { try { return fn(); } catch (e) { console.error(e); return null; } }).filter((x) => x && x.label && typeof x.onclick === "function");
  const box = h(`<div class="sk-ai"><p>Describe the film and ${esc(SP.ai)} lays it out scene by scene. Or add scenes on the tracks yourself, then Build the film.</p>
    <div class="sk-chips">${STARTS.map((c) => `<button class="sk-start" data-c="${esc(c)}" title="Start from this: ${esc(c)}">${esc(c)}</button>`).join("")}<button class="sk-start" data-a="like" title="Lay it out scene by scene like a film in the Library">Make one like a Library film</button>${starters.map((x, i) => `<button class="sk-start" data-s="${i}" title="${esc(x.title || x.label)}">${x.icon ? icon(x.icon) : ""}${esc(x.label)}</button>`).join("")}</div>
    <div class="sk-composer"><textarea rows="3" placeholder="Describe the film" title="What the film is about">${esc(said)}</textarea>
      <button class="icon-btn sm" data-a="go" title="Copy a prompt for ${esc(SP.ai)}: paste it and the scenes appear here">${icon("copy")}Copy prompt</button></div></div>`);
  const ta = $("textarea", box);
  ta.oninput = () => (said = ta.value);
  box.querySelectorAll("[data-c]").forEach((b) => (b.onclick = () => { said = ta.value = b.dataset.c; ta.focus(); }));
  $('[data-a="like"]', box).onclick = () => borrow(-1, "films");
  box.querySelectorAll("[data-s]").forEach((b) => (b.onclick = (e) => { try { starters[+b.dataset.s].onclick(e); } catch (er) { console.error(er); toast(er.message || String(er)); } }));
  $('[data-a="go"]', box).onclick = () => {
    keep(); paint();
    copy(layOutPrompt(ta.value.trim()), `Copied: paste it to ${SP.ai} and the scenes appear here`);
  };
  body.append(box);
}
function profileLine() {
  const P = window.Profiles, r = P.resolve(board().style || ""), p = r !== P.NONE && P.get(r);
  return p ? `Profile: ${p.name}. Make it in this profile: read \`${SP.cmd("profile", "show", r)}\` first. Its look, its motion (built on \`${p.motion.base}\`) and its rules win over the kit's defaults.`
    : "Profile: none chosen. Follow the look of the scenes it borrows; with none, choose one and say what you chose.";
}
const skill = () => ((window.SPLICED || {}).engine === "hyperframes" ? "/make-film-hf" : "/make-film");
const q = SP.q;
function plan() {
  const br = board().brief || {};
  return [`# ${title()}`, "",
    ...Object.entries(br).filter(([, v]) => v).map(([k, v]) => `${k}: ${v}`),
    ...items().map((it, i) => `${i + 1}. ${it.note || it.beat || "(not described)"}${it.copy ? ` | on screen: ${it.copy}` : ""}${it.vo ? ` | voice: ${it.vo}` : ""}${it.id ? ` | borrows \`${it.id}\`${sceneOf(it)?.title ? ` (${sceneOf(it).title})` : ""}` : ""}`)].join("\n");
}
function layOutPrompt(about) {
  return [
    `${skill()} Lay out a new film as a storyboard in Spliced, scene by scene. ${about ? `What it is about: ${about.replace(/\.$/, "")}.` : "Ask me what it is about before anything else."}`,
    `The storyboard is the board ${q(name)}: add each scene with \`${SP.cmd("board")} add ${q(name)} [<film/sNN to borrow>] --note "<what happens>" --copy "<words on screen>"\`, and read it with \`${SP.cmd("board")} show ${q(name)}\`. It shows in Spliced as you write it.`,
    profileLine(),
    "Don't build anything yet: I look through the scenes in Spliced and press Build the film.",
  ].join("\n");
}
function buildPrompt(film, title_) {
  return [
    `${skill()} Build the film ${JSON.stringify(title_)} (${film.dir}/) from its storyboard. I have laid it out in Spliced: build the first version, one beat per scene, in this order.`,
    plan(),
    `Time the scenes yourself. A scene that borrows one follows its motion, and its look when no profile is chosen (\`${SP.cmd("board")} scene <film/sNN>\`). \`${SP.cmd("film")} context ${film.slug}\` has the plan scene by scene.`,
    profileLine(),
  ].join("\n\n");
}
const slugOf = (t) => t.toLowerCase().normalize("NFKD").replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "").slice(0, 48).replace(/-$/, "") || "film";
async function build() {
  if (!filled() || building) return;
  if (!name) keep();
  if (/^Untitled film( \d+)?$/.test(name)) {   // a film's folder takes its name: from the first scene that says something
    const first = items().map((it) => clipName(it) || it.copy).find(Boolean) || "";
    const short = first.split(/\s+/).slice(0, 5).join(" ").replace(/( (a|an|the|on|in|of|to|and|with|at))+$/i, "").replace(/[.,:;]+$/, "");
    if (short) rename(freeName(short));
  }
  const made = name;
  building = true; paintTop();
  try {
    const r = await fetch("/api/productions", { method: "POST", body: JSON.stringify({ slug: slugOf(made), unique: true, board: made, items: items(), profile: board().profile || SPLICED.default_profile, style: board().style || "", brief: board().brief || {} }) });
    const film = await r.json();
    if (!r.ok) throw new Error(film.error || "The film didn't start");
    const prompt = buildPrompt(film, made);
    const detail = { film: film.slug, title: made, board: made, engine: film.engine, dir: film.dir, prompt };
    api.titled(film.slug, film.title);
    location.hash = `#/studio/${film.slug}`;
    // a plug-in with a chat takes the prompt (SP.slot "film.build"); else it is copied for the person's AI
    for (const fn of SP.slots("film.build")) { try { if (fn(detail) === true) return; } catch (e) { console.error(e); } }
    copy(prompt, `Copied: paste it to ${SP.ai} and it builds the first version`);
  } catch (e) { toast(`Couldn't start it: ${e.message}`); }
  finally { building = false; paintTop(); }
}

/* ---------- borrow from the Library: a scene for one of yours, or a whole film laid out scene by scene ----------
   A browser as large as the window: every scene, a page at a time as it scrolls, each playing on hover. Search takes
   several words and finds them in everything the Library knows of a scene (what is on screen, how it moves, its film,
   its brand, its tags); the chips narrow it to a part of a film or to the scenes saved in a collection. */
const libScenes = () => Object.values(BY_KEY).filter((s) => !s.own && s.film !== "system-moves");
const libFilms = () => Object.values(FILMS).filter((f) => f.slug !== "system-moves" && f.scenes?.length);
const STORY = ["cold-open", "hook", "problem", "headline", "product-reveal", "feature-demo", "use-case", "proof", "montage", "bridge", "payoff", "end-card"];
const PAGE = 96;
const hayOf = (s) => (s._hay ||= `${s.key} ${s.text || [s.title, s.on_screen, s.how_it_moves, FILMS[s.film]?.title, FILMS[s.film]?.brand].join(" ")} ${[s.role, s.world, s.pace, s.energy, s.transition_in, ...[].concat(s.motion || [], s.camera || [], s.subject || [], s.type_treatment || [])].join(" ")}`.toLowerCase().replace(/-/g, " "));
const filmHay = (f) => [f.slug, f.title, f.brand, f.category, f.summary, f.structure].join(" ").toLowerCase().replace(/-/g, " ");
const hits = (hay, words) => words.every((w) => hay.includes(w));
const secs = (s) => (s.end > s.start ? `${(s.end - s.start).toFixed(1)} s` : "");
let pickChip = "";   // kept while the app is open: the next scene is often borrowed from the same part of a film
function borrow(i, tab = "scenes") {
  document.querySelector(".sk-borrow")?.remove();
  const it = items()[i], target = i >= 0 && it ? `scene ${i + 1}` : "a new scene";
  const sheet = h(`<div class="imp-scrim sk-borrow"><div class="imp-sheet bl-sheet" role="dialog" aria-label="Borrow from the Library">
    <div class="imp-head"><h2>${i >= 0 && it ? `Borrow for scene ${i + 1}` : "Borrow from the Library"}${it?.note ? `<small>${esc(it.note)}</small>` : ""}</h2><button class="icon-btn ghost sm sq" data-a="x" title="Close (Esc)">${icon("x")}</button></div>
    <div class="bl-tools"><div class="seg bl-seg">${[["scenes", "Scenes", `One scene: how ${target} should look and move`], ["films", "Whole films", "A whole film: yours laid out scene by scene"]].map(([k, l, tt]) => `<button data-v="${k}" title="${tt}">${l}</button>`).join("")}</div>
      <label class="bl-q">${icon("search")}<input class="bl-find" type="search" data-tip-hover title="Search by what is on screen, how it moves, a film, a brand or a tag: every word must match"></label><span class="bl-n"></span></div>
    <div class="bl-chips"></div>
    <div class="bl-grid"></div>
    <p class="bl-sub"></p></div></div>`);
  document.body.append(sheet); requestAnimationFrame(() => sheet.classList.add("in"));
  const close = () => { obs.disconnect(); sheet.remove(); removeEventListener("hashchange", close); document.removeEventListener("keydown", key, true); };
  const key = (e) => { if (e.key === "Escape") { e.stopPropagation(); e.preventDefault(); close(); } };
  addEventListener("hashchange", close); document.addEventListener("keydown", key, true);
  $('[data-a="x"]', sheet).onclick = close;
  sheet.addEventListener("mousedown", (e) => { if (e.target === sheet) close(); });
  const find = $(".bl-find", sheet), grid = $(".bl-grid", sheet), chips = $(".bl-chips", sheet);
  let list = [], shown = 0;
  const saved = () => new Set(Object.values(api.collections?.() || {}).flatMap((c) => (c.items || []).map((x) => x.key)));
  const pick = (k) => {
    close();
    if (tab === "films") likeFilm(k);
    else if (i >= 0 && items()[i]) { change(i, { id: k }); sel = i; paint(); }
    else { add([blank({ id: k })]); paint(); }
  };
  const card = (x) => {
    const scenes = tab === "scenes";
    const s = scenes ? x : BY_KEY[`${x.slug}/${x.scenes[0].id || x.scenes[0]}`] || libScenes().find((y) => y.film === x.slug);
    const where = scenes ? (x.upload ? "Your upload" : `${filmOf(x)}, scene ${numOf(x)}`) : [x.brand, `${x.scenes.length} scene${x.scenes.length === 1 ? "" : "s"}`].filter(Boolean).join(" · ");
    const name_ = scenes ? x.title || where : x.title;
    const pic = still(s, 480);
    const c = h(`<button class="bl-card" data-k="${esc(scenes ? x.key : x.slug)}" title="${esc(scenes ? `${where}: ${x.title || ""}. Borrow it for ${target}` : `Lay yours out like ${x.title}`)}"><span class="bl-pv">${pic ? `<img alt="" loading="lazy" src="${esc(pic)}">` : ""}${scenes && x.role ? `<em>${esc(x.role.replace(/-/g, " "))}</em>` : ""}${scenes && secs(x) ? `<small>${secs(x)}</small>` : ""}</span><b>${esc(name_)}</b><span>${esc(where)}</span></button>`);
    c.onclick = () => pick(c.dataset.k);
    if (s && api.hoverLoop) api.hoverLoop($(".bl-pv", c), s);
    return c;
  };
  const more = () => {
    const end = Math.min(list.length, shown + PAGE);
    grid.querySelector(".bl-more")?.remove();
    for (const x of list.slice(shown, end)) grid.append(card(x));
    shown = end;
    if (shown < list.length) { const m = h(`<div class="bl-more">${list.length - shown} more</div>`); grid.append(m); obs.observe(m); }
  };
  const obs = new IntersectionObserver((es) => { if (es.some((e) => e.isIntersecting)) more(); }, { root: grid, rootMargin: "600px" });
  const paintChips = () => {
    if (tab !== "scenes") { chips.innerHTML = ""; chips.hidden = true; return; }
    chips.hidden = false;
    const count = {}; for (const s of libScenes()) if (s.role) count[s.role] = (count[s.role] || 0) + 1;
    const roles = Object.keys(count).sort((a, b) => ((STORY.indexOf(a) + 1 || 99) - (STORY.indexOf(b) + 1 || 99)) || a.localeCompare(b));
    const keep = saved().size;
    if (pickChip && !(pickChip === "saved" ? keep : count[pickChip])) pickChip = "";
    chips.innerHTML = [`<button data-c="" title="Every scene in the Library">All</button>`,
      ...(keep ? [`<button data-c="saved" title="Scenes you saved to a collection">${icon("bookmark")}Saved</button>`] : []),
      ...roles.map((r) => `<button data-c="${esc(r)}" title="${esc(`${count[r]} scene${count[r] === 1 ? "" : "s"} the Library marks as ${r.replace(/-/g, " ")}`)}">${esc(r.replace(/-/g, " "))}<span>${count[r]}</span></button>`)].join("");
    chips.querySelectorAll("button").forEach((b) => { b.classList.toggle("on", b.dataset.c === pickChip); b.onclick = () => { pickChip = b.dataset.c; paintChips(); fill(); }; });
  };
  const fill = () => {
    const scenes = tab === "scenes", words = find.value.trim().toLowerCase().replace(/-/g, " ").split(/\s+/).filter(Boolean);
    sheet.querySelectorAll(".bl-seg button").forEach((b) => b.classList.toggle("on", b.dataset.v === tab));
    find.placeholder = scenes ? "Search scenes: what is on screen, how it moves, a film, a brand" : "Search films by title, brand or kind";
    $(".bl-sub", sheet).textContent = scenes ? `A scene shows how ${target} should look and move. ${SP.Ai} follows it, in this film's profile. Hover a scene to play it.` : "A whole film lays yours out scene by scene, each borrowing one of its scenes.";
    const keep = scenes && pickChip === "saved" ? saved() : null;
    list = scenes
      ? libScenes().filter((s) => (!pickChip || (keep ? keep.has(s.key) : s.role === pickChip)) && hits(hayOf(s), words))
        .sort((a, b) => (b.steal || 0) - (a.steal || 0) || String(a.film).localeCompare(b.film) || a.start - b.start)
      : libFilms().filter((f) => hits(filmHay(f), words)).sort((a, b) => String(a.title).localeCompare(b.title));
    $(".bl-n", sheet).textContent = `${list.length.toLocaleString()} ${scenes ? "scene" : "film"}${list.length === 1 ? "" : "s"}`;
    obs.disconnect(); grid.innerHTML = ""; grid.scrollTop = 0; shown = 0;
    if (!list.length) grid.innerHTML = `<p class="fv-empty">${words.length || pickChip ? "Nothing matches. Try fewer words, or All." : `The Library is empty. <a href="#/films">Add a film</a> you like first.`}</p>`;
    else more();
  };
  sheet.querySelectorAll(".bl-seg button").forEach((b) => (b.onclick = () => { tab = b.dataset.v; paintChips(); fill(); find.focus(); }));
  find.oninput = fill;
  paintChips(); fill();
  setTimeout(() => find.focus(), 30);
}
function likeFilm(slug) {
  const f = FILMS[slug]; if (!f) return;
  const list = libScenes().filter((s) => s.film === slug && !s.upload).sort((a, b) => a.start - b.start);
  if (!list.length) return;
  // scenes nobody wrote in give way; written ones stay, and the film's scenes follow them
  items().map((it, i) => [it, i]).reverse().forEach(([it, i]) => { if (!it.note && !it.copy && !it.id) remove(i); });
  const first = items().length;
  if (!name && !draft.name) draft.name = `Like ${f.title}`.slice(0, 60);
  add(list.map((s) => blank({ id: s.key })));
  sel = first; paint(); api.retab();
  toast(`Laid out like ${f.title}: ${list.length} scene${list.length === 1 ? "" : "s"}, each borrowing one of its scenes.`);
}

// the storyboards with no film yet, for Studio's grid (newest first)
const list = (films) => {
  const made = new Set((films || []).map((p) => p.board).filter(Boolean));
  return Object.entries(boards()).filter(([n, b]) => !made.has(n) && (b.items.length || Object.keys(b.brief || {}).length))
    .sort((a, b) => String(b[1].updated || b[1].created || "").localeCompare(String(a[1].updated || a[1].created || "")))
    .map(([n, b]) => ({ name: n, scenes: b.items.length, folder: b.folder || "", picture: b.items.map((it) => still(sceneOf(it), 640)).find(Boolean) || "" }));
};
document.addEventListener("sp:film-places", () => { if (shown()) paintSide(); });

return { render, stop, list, title: () => (shown() ? title() : ""), open: shown };
};
