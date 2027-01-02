/* A film being made (#/studio/<slug> before there is anything of it): the film screen's own layout, as New film has it,
   with a spinner, a calm status read from the film's files (/api/productions/<slug>/making) and its scenes appearing on
   the track. Once the film has scenes the film screen takes over (filmview.js), which shows the same on its stage until
   there is something to look at, and then the film itself with a small "Building" pill over it. SP.film.status(slug, text) puts a plug-in's own line under it, and while there is one the
   film is being worked on, not waited for. When the line is taken away, or nobody ever says one, and nothing comes, the stage says
   so and leads on: to the film the AI is on now, to one made or changed meanwhile, or to New film. SP.film.status(null, text) is the same on New film, before there is a film. */
window.Making = (() => {
"use strict";
const esc = (x) => String(x ?? "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c]);
const said = (i) => (i.stage === "rendering" ? "Rendering a first preview" : i.stage === "building" ? `Building scene ${i.n} of ${i.m}`
  : i.stage === "planning" ? "Planning the film" : SP.film.statusOf(i.slug) ? working() : `Waiting for ${SP.ai} to start`);
const working = () => `${SP.Ai} is making the film`;
const under = (i) => (i.stage === "rendering" ? "It plays here as soon as it is done." : i.stage === "building" ? "Each scene shows on the tracks below as it is written."
  : i.stage === "planning" ? "Its scenes show on the tracks below as they are planned." : "Everything shows here as it is made. You can leave and come back.");
const html = (i) => `<i class="mk-spin" aria-hidden="true"></i><b>${esc(said(i))}</b><span>${esc(under(i))}</span><span class="mk-plug" ${SP.film.statusOf(i.slug) ? "" : "hidden"}>${esc(SP.film.statusOf(i.slug))}</span>`;

/* ---------- when nobody is making it any more ---------- */
// What is remembered of a film waited for, so a reload doesn't start the wait again: had and mark (the films there were
// when it began, and when the newest of their files had changed), over (its line was taken away), to (the film the same
// line went on to), done (it was taken away and went nowhere: the AI stopped). The last twenty.
const WAITS = "cr.waits";
const waits = () => { try { const w = JSON.parse(localStorage.getItem(WAITS)); return Array.isArray(w) ? w.filter((x) => x && typeof x.slug === "string") : []; } catch { return []; } };
const waitOf = (slug) => waits().find((x) => x.slug === slug);
const keepWaits = (all) => { try { localStorage.setItem(WAITS, JSON.stringify(all.slice(-20))); } catch { /* no room, or not allowed: it is only asked again */ } };
const remember = (slug, what) => { const all = waits(), was = all.find((x) => x.slug === slug); keepWaits([...all.filter((x) => x !== was), { ...was, slug, ...what }]); };
const forget = (slug) => { if (waitOf(slug)) keepWaits(waits().filter((x) => x.slug !== slug)); };
const lines = new Set();   // the films a plug-in has a line on now ("" is New film)
const since = new Map();   // slug: when this page began to wait for it with no line
const came = new Map();    // slug: {films, titles}: the films that are new or changed since the wait began, and every film's title;
                           // old until a list has been read (since the AI ended), at, asking and failed: when, and how that goes
const held = new Map();    // slug: when what to say began to wait for that list
const moved = new Map();   // slug: when it last came further while this page watched, and what it was then
function note(i) {
  const is = JSON.stringify([i.stage, i.scenes, i.changed]), was = moved.get(i.slug);
  if (was?.is !== is) moved.set(i.slug, { is, at: was ? Date.now() : 0 });
}
const films = async (signal) => { const r = await fetch("/api/productions", { signal }); if (!r.ok) throw new Error(r.statusText); return (await r.json()).filter((f) => !f.workspace); };
const titles = (all) => new Map(all.map((f) => [f.slug, f.title]));
async function begin(slug) {
  if (waitOf(slug)?.had) return;
  remember(slug, {});
  try {
    const all = await films();
    if (!waitOf(slug)?.had) remember(slug, { had: all.map((f) => f.slug), mark: Math.max(0, ...all.map((f) => f.changed || 0)) });
    if (!came.has(slug)) came.set(slug, { at: 0, films: [], titles: titles(all), old: true });
  } catch { /* then none can be told to be new */ }
}
async function look(slug) {
  const was = came.get(slug), ago = Date.now() - (was?.at || 0);
  if (was && ago < (was.asking ? 15000 : was.failed ? 1000 : 4000)) return;
  const mine = { films: [], titles: new Map(), old: true, ...was, at: Date.now(), asking: true };   // (failed stays until a list comes: asking again doesn't change what is said)
  came.set(slug, mine);
  const late = new AbortController(), t = setTimeout(() => late.abort(), 15000);
  try {
    const all = await films(late.signal), w = waitOf(slug), first = (f) => (f.slug === w?.to ? 2 : f.fresh ? 1 : 0);
    mine.films = !w?.had ? [] : all.map((f) => ({ slug: f.slug, title: f.title, changed: f.changed || 0, fresh: !w.had.includes(f.slug) }))
      .filter((f) => f.slug !== slug && (f.fresh || f.changed > w.mark)).sort((a, b) => first(b) - first(a) || b.changed - a.changed).slice(0, 3);
    mine.titles = titles(all); mine.old = mine.failed = false;
  } catch { mine.failed = true; /* asked again in a moment */ } finally { clearTimeout(t); mine.asking = false; }
  if (came.get(slug) !== mine) return;   // (its AI has ended since: that list is from before)
  if (!mine.old) held.delete(slug);
  paintAll();
}
// the AI has ended: what it made is in a list read from now on, and nothing is said of it before that
function lookAgain(slug) { held.delete(slug); came.set(slug, { films: [], titles: new Map(), ...came.get(slug), at: 0, asking: false, failed: false, old: true }); }
/** Is what to say still waiting for the list of films? Only for a few seconds: without one it is said all the same. */
function listing(slug) {
  if (came.get(slug)?.old === false) return false;
  if (!held.has(slug)) held.set(slug, Date.now());
  return Date.now() - held.get(slug) < api.answer;
}
/** Why there is nothing to wait for: "stopped" (its line was taken away and went nowhere else), "silent" (nobody has said a
    word, or not for a while, and nothing comes: whether its AI has stopped isn't known), or "" while it is being made. */
function ended(i) {
  const s = SP.film.statusEntry(i.slug), w = waitOf(i.slug), now = Date.now(), m = moved.get(i.slug)?.at || 0;
  if (i.stage === "rendering") return "";
  if (s?.text) return now - Math.max(s.at, m) > api.quiet ? "silent" : "";   // (as the pill: its line, or the film's own files)
  if (!since.has(i.slug)) since.set(i.slug, now);
  if (m > (s ? s.at + api.settle : 0) && now - m < api.quiet) return "";   // (somebody carries on with it, and has no line to say)
  const waited = now - since.get(i.slug);
  if (w?.over) return waited < (w.done && !s ? 0 : api.settle) ? "" : w.done ? "stopped" : "silent";   // (after a reload it is known already)
  return waited > api.patience && (i.stage === "waiting" || now - (i.changed || 0) * 1000 > api.quiet) ? "silent" : "";
}
/** The film an AI is at work on instead, by its line: "" when it is New film, null when there is no such line. */
function elsewhere(i, why) {
  const w = waitOf(i.slug);
  if (!why && (!w?.over || SP.film.statusOf(i.slug))) return null;
  const live = [...lines].filter((k) => k !== i.slug && Date.now() - (SP.film.statusEntry(k)?.at || 0) <= api.quiet);
  return !live.length ? null : live.includes(w?.to) ? w.to : live.find(Boolean) || "";
}
const button = (a, label, title, slug = "") => `<button class="lb-btn outline" data-a="${a}" data-to="${esc(slug)}" title="${esc(title)}">${esc(label)}</button>`;
const open = (f) => button("open", `Open ${f.title}`, `Open ${f.title} here`, f.slug);
const block = (head, text, acts = []) => `<b>${esc(head)}</b><span>${esc(text)}</span>${acts.length ? `<div class="mk-acts">${acts.join("")}</div>` : ""}`;
function workHtml(i, at) {
  const title = at && came.get(i.slug)?.titles.get(at);
  return `<i class="mk-spin" aria-hidden="true"></i>${title ? block(`${SP.Ai} is working on another film`, `It is on “${title}” now. If something comes here, it shows.`, [open({ slug: at, title })])
    : block(`${SP.Ai} is at work`, "What it makes here shows as it is made. You can leave and come back.")}`;
}
function endedHtml(i, why) {
  const w = waitOf(i.slug), all = i.scenes.length ? [] : came.get(i.slug)?.films || [], to = all.find((f) => f.slug === w?.to), some = to ? [to] : all;
  const on = !i.scenes.length && w?.over && !w.done && !to && came.get(i.slug)?.titles.get(w.to);   // (last heard of there, and nothing since: a reload in the middle)
  if (on) return block("Nothing has been made here", `${SP.Ai} went on to “${on}”. If something comes here, it shows.`, [open({ slug: w.to, title: on })]);
  if (some.length) return block("Nothing was made under this name", to ? `${SP.Ai} ${to.fresh && w.done ? "made" : "worked on"} “${to.title}” instead.`
    : `${SP.Ai} may have ${some.every((f) => f.fresh) ? "made" : "worked on"} ${some.length > 1 ? "one of these" : "this one"} instead:`, some.map(open));
  if (!i.scenes.length && came.get(i.slug)?.old !== false) return block(i.stage === "waiting" ? "Nothing has been made here" : "The film isn't finished", `Your other films ${came.get(i.slug)?.failed ? "couldn't be read just now" : "aren't read yet"}. If ${SP.ai} made it under another name, it is in Studio.`,
    [button("studio", "Go to Studio", "See every film in this project")]);
  if (i.stage === "waiting") return block("Nothing has been made here", `${why === "stopped" ? `${SP.Ai} has stopped. Ask it again` : `If ${SP.ai} isn't working on it, ask it again`}, or start a new film. If something comes, it shows here.`,
    [button("new", "New film", "Start a new film"), button("studio", "Go to Studio", "See every film in this project")]);
  return why === "stopped" ? block(`${SP.Ai} has stopped`, "The film isn't finished. Ask it to carry on, and the rest shows here.")
    : block("Nothing has changed for a few minutes", `The film isn't finished. If ${SP.ai} has stopped, ask it to carry on, and the rest shows here.`);
}
function paint(el) {
  const i = el.info, why = ended(i), at = elsewhere(i, why), away = at !== null;
  if (why || away) look(i.slug);
  const holds = why && !away && !i.scenes.length && listing(i.slug);
  if (holds && el.dataset.now) return;   // (what is there stays until it is known what to say instead)
  const now = away ? workHtml(i, at) : holds ? `<i class="mk-spin" aria-hidden="true"></i>${block("Looking for the film", "One moment.")}` : why ? endedHtml(i, why) : html(i);
  el.closest(".mk-screen")?.classList.toggle("mk-over", away || !!why);
  if (el.dataset.now === now) return;
  el.dataset.now = now;
  const t = document.createElement("div"); t.innerHTML = now;
  const turning = el.querySelector(".mk-spin"), next = t.querySelector(".mk-spin");
  if (turning && next) next.replaceWith(turning);   // (the same spinner: it doesn't start its turn again)
  el.replaceChildren(...t.childNodes);
}
const paintAll = () => document.querySelectorAll(".mk[data-slug]").forEach(paint);
let ticking = 0;
function tick() {
  const all = document.querySelectorAll(".mk[data-slug]");
  if (!all.length) { clearInterval(ticking); ticking = 0; return; }
  all.forEach(paint);
}
function box(info) {
  const el = document.createElement("div");
  el.className = "mk"; el.dataset.slug = info.slug; el.setAttribute("role", "status");
  el.info = info; note(info);
  el.onclick = (e) => {
    const b = e.target.closest("button[data-a]"); if (!b) return;
    if (b.dataset.a === "open") location.hash = `#/studio/${encodeURIComponent(b.dataset.to)}`;
    else if (b.dataset.a === "new") SP.newFilm();
    else location.hash = "#/studio";
  };
  paint(el);
  if (!ticking) ticking = setInterval(tick, 1000);   // (it is on the screen by the first of these)
  return el;
}
function update(info) {
  const el = document.querySelector(`.mk[data-slug="${CSS.escape(info.slug)}"]`);
  if (!el) return;
  el.info = info; note(info); paint(el);
}
// A line taken away and one for another film in the same breath is one AI, gone on to that film: the waits it leaves go with it
const leaving = new Set();
const behind = (slug) => waits().filter((w) => w.over && !w.done && (w.to || w.slug) === slug);
document.addEventListener("sp:film-status", (e) => {
  const { slug, text } = e.detail;
  if (text) {
    lines.add(slug); since.delete(slug);
    const w = waitOf(slug);
    if (w?.done) { forget(slug); came.delete(slug); held.delete(slug); begin(slug); }   // (asked again: a new wait)
    else if (w?.over) remember(slug, { over: false, to: "" });
    if (slug) for (const k of leaving) if (k !== slug) behind(k).forEach((x) => remember(x.slug, { to: slug }));
    leaving.clear();
    paintAll();
  } else if (lines.delete(slug)) {
    since.delete(slug);
    if (waitOf(slug)) remember(slug, { over: true });
    leaving.add(slug);
    queueMicrotask(() => {   // (drawn once it is known whether it went on to another film)
      if (leaving.delete(slug)) behind(slug).forEach((x) => { remember(x.slug, { done: true }); lookAgain(x.slug); });
      paintAll();
    });
  }
});
// New film while a plug-in's AI works on it: over the empty stage, or along the foot of a scene being described
function sketch(text, over) {
  const el = document.createElement("div");
  el.className = `mk mk-sk${over ? " mk-foot" : ""}`; el.setAttribute("role", "status");
  el.innerHTML = `<i class="mk-spin" aria-hidden="true"></i>${over ? "" : `<b>${esc(working())}</b>`}<span class="mk-plug">${esc(text)}</span>`;
  return el;
}

/* ---------- over a film that can already be looked at ---------- */
// what is being done to it, for the pill; null when nothing is: the plug-in cleared its line, the film is complete and
// nobody says otherwise, or neither the line nor the film's code has changed for a while
function doing(slug, info, written) {
  const s = SP.film.statusEntry(slug);
  if (s ? !s.text : !info) return null;
  if (info?.stage !== "rendering" && Date.now() - Math.max(s?.at || 0, (written || 0) * 1000) > api.quiet) return null;
  if (s) return s.text;
  return info.stage === "rendering" ? "Rendering a preview" : info.stage === "building" ? `Scene ${info.n} of ${info.m}` : "";
}
function pill(frame, slug, info, written) {
  let el = frame.querySelector(".mk-pill");
  const text = doing(slug, info, written);
  if (text === null) return el?.remove();
  if (!el) {
    el = document.createElement("div");
    el.className = "mk-pill"; el.setAttribute("role", "status");
    el.innerHTML = `<i class="mk-spin" aria-hidden="true"></i><b>Building</b><span></span>`;
    frame.append(el);
  }
  if (el.dataset.text === text) return;
  el.dataset.text = text;
  el.querySelector("span").textContent = text;
  el.title = text || `${SP.Ai} is still making this film`;
}

/* ---------- the screen while there are no scenes yet ---------- */
let timer = 0, run = 0, tabStop = null, expected = "", sideTab = null;
const RAIL = [["Words", "", "The words on screen show here once the film has scenes"], ["Assets", "image", "The film's pictures and clips show here once it has them"],
  ["Music", "audio-lines", "The film's music shows here once it has some"], ["Profile", "palette", "The look the film is made in"], null,
  ["Notes", "message-square", "Notes are left on the picture once there is one"], ["Versions", "history", "Every render of the film, once there is one"]];
const about = (i) => ({ making: true, slug: i.slug, title: i.title, engine: i.engine, stage: i.stage, scenes: i.scenes.map((s) => ({ n: s.n, id: s.id, title: s.title, built: s.built, copy: "", refs: [] })) });
const shown = (slug) => !!document.querySelector(`.mk-screen[data-slug="${CSS.escape(slug)}"]`);
function screen(main, info) {
  stop();
  const icon = window.icon, slug = info.slug;
  document.body.classList.add("fv-on");
  main.innerHTML = `<div class="fscreen mk-screen" data-slug="${esc(slug)}">
    <nav class="fv-rail" aria-label="The film's panels">${RAIL.map((r) => (!r ? `<i class="fv-rail-sep"></i>` : `<button disabled title="${esc(r[2])}">${r[0] === "Words" ? `<b class="fv-aa" data-g="Aa" aria-hidden="true"></b>` : icon(r[1])}<span>${r[0]}</span></button>`)).join("")}</nav>
    <section class="fv-center">
      <div class="view-head fv-vhead"><h1>${esc(info.title)}</h1></div>
      <div class="fv-stage"><div class="fv-pair"><div class="fv-film"><div class="fv-ptop"></div><div class="fv-frame mk-frame"></div><div class="fv-tr"><button class="icon-btn ghost sq" disabled title="Nothing to play yet">${icon("play")}</button><span class="sk-count"></span><span class="sk-chip" title="${esc(`${SP.Ai} is making it`)}">Being made</span></div></div></div></div>
    </section>
    <div class="fv-under"><div class="fv-tracks sk-tracks mk-tracks"></div></div>
    <aside class="fv-side"><div class="fv-side-head"><div class="seg fv-sidetabs" role="tablist"></div></div><div class="fv-side-body"></div></aside>
  </div>`;
  main.querySelector(".mk-frame").append(box(info));
  SP.context.set("film", () => ({ slug, title: info.title, making: true }));
  tracks(info); side(info); begin(slug);
  const fit = () => {
    const st = main.querySelector(".mk-screen .fv-stage"), fp = main.querySelector(".mk-screen .fv-film"); if (!st || !fp) return;
    const cs = getComputedStyle(st), W = st.clientWidth - parseFloat(cs.paddingLeft) - parseFloat(cs.paddingRight), H = st.clientHeight - parseFloat(cs.paddingTop) - parseFloat(cs.paddingBottom);
    fp.style.width = `${Math.floor(Math.max(0, Math.min(W * 9 / 16, H - 50)) * 16 / 9)}px`;
  };
  const ro = new ResizeObserver(fit); ro.observe(main.querySelector(".mk-screen .fv-stage")); fit();
}
function tracks(info) {
  const bx = document.querySelector(".mk-tracks"); if (!bx) return;
  const icon = window.icon;
  document.querySelector(".mk-screen .sk-count").textContent = info.scenes.length ? `${info.scenes.length} scene${info.scenes.length === 1 ? "" : "s"}` : "";
  bx.innerHTML = `<div class="fv-trk-l sk-labels"><span></span><span></span><span>${icon("clapperboard")}Scenes</span><span><b class="fv-aa" data-g="Aa" aria-hidden="true"></b>Words</span><span>${icon("audio-lines")}Music</span></div>
    <div class="fv-trk-sc"><div class="sk-trk"><div class="sk-ruler">No timing yet</div>
      <div class="sk-lane sk-scenes">${info.scenes.map((s) => `<div class="sk-clip mk-clip ${s.built ? "" : "blank"}" title="${esc(`Scene ${s.n}: ${s.title}${s.built ? "" : ", not written yet"}`)}"><span class="fv-n">${s.n}</span><span class="sk-nm">${esc(s.title)}</span></div>`).join("")}</div>
      <div class="sk-lane sk-wordsrow"></div><div class="sk-lane sk-music"></div></div></div>`;
}
function side(info) {
  const film = about(info), tabs = SP.filmTabs(film);
  const own = { id: "ai", label: SP.Ai, title: `${SP.Ai} is making this film` };
  const list = [...tabs.filter((t) => t.first), ...(tabs.some((t) => t.replaces === "notes") ? [] : [own]), ...tabs.filter((t) => !t.first)];
  if (!list.some((t) => t.id === sideTab)) sideTab = list[0]?.id;
  const seg = document.querySelector(".mk-screen .fv-sidetabs");
  seg.innerHTML = list.map((t) => `<button role="tab" class="${t.id === sideTab ? "on" : ""}" data-t="${esc(t.id)}" title="${esc(t.title || t.label)}">${esc(t.label)}</button>`).join("");
  seg.querySelectorAll("button").forEach((b) => (b.onclick = () => { sideTab = b.dataset.t; side(info); }));
  if (tabStop) { try { tabStop(); } catch (e) { console.error(e); } tabStop = null; }
  const body = document.querySelector(".mk-screen .fv-side-body"); body.innerHTML = "";
  const t = list.find((x) => x.id === sideTab);
  SP.filmTabActions(document.querySelector(".mk-screen .fv-side-head"), t, film);
  if (t?.render) { try { t.render(body, film); tabStop = t.stop || null; } catch (e) { console.error(e); body.innerHTML = `<div class="dim">${esc(t.label)} couldn't be shown: ${esc(e.message || e)}</div>`; } return; }
  body.innerHTML = `<p class="mk-aside">${esc(SP.Ai)} is making this film. Notes are left on the picture once there is one.</p>`;
}
/** Show it and keep it current; ready(info) once the film has scenes (or something to play) for the film screen. */
function show(main, info, ready) {
  if (!shown(info.slug)) screen(main, info);
  else { update(info); tracks(info); }
  clearTimeout(timer);
  const mine = ++run;   // one loop asks: a newer one, or leaving, ends the one before it
  let was = JSON.stringify(info);
  const poll = async () => {
    if (mine !== run || !shown(info.slug)) return;
    let now = null;
    const late = new AbortController(), t = setTimeout(() => late.abort(), 15000);   // (an answer that never comes is given up on)
    try { const r = await fetch(`/api/productions/${encodeURIComponent(info.slug)}/making`, { signal: late.signal }); if (r.ok) now = await r.json(); } catch {} finally { clearTimeout(t); }
    if (mine !== run || !shown(info.slug)) return;
    if (now && (now.scenes.length || now.stage === "ready")) { if (now.stage === "ready") forget(info.slug); ready(now); }
    else if (now && JSON.stringify(now) !== was) { was = JSON.stringify(now); update(now); tracks(now); document.dispatchEvent(new CustomEvent("sp:film-making", { detail: about(now) })); }
    if (mine === run) timer = setTimeout(poll, 1200);
  };
  timer = setTimeout(poll, 1200);
}
function stop() {
  run++; clearTimeout(timer);
  if (tabStop) { try { tabStop(); } catch (e) { console.error(e); } tabStop = null; }
  const el = document.querySelector(".mk-screen"); if (!el) return;
  el.remove(); document.body.classList.remove("fv-on");
}
document.addEventListener("sp:film-places", () => { const el = document.querySelector(".mk-screen"); if (el) { const slug = el.dataset.slug; fetch(`/api/productions/${encodeURIComponent(slug)}/making`).then((r) => r.json()).then((i) => { if (shown(slug)) side(i); }).catch(() => {}); } });

const api = { box, update, begin, forget, show, stop, shown, sketch, pill, quiet: 180000,
  settle: 3000, patience: 20000,   // how long after its line went, and with no line at all, a film is taken as not being made
  answer: 4000,   // and how long that waits for the list of films, before it is said without one
  // New film has become this film: its screen goes up at once, before the server is asked, so nothing blinks
  expect: (slug) => (expected = slug), expecting: (slug) => { const yes = expected === slug; expected = ""; return yes; },
  blank: (slug) => ({ slug, title: slug.replace(/-/g, " ").replace(/^./, (c) => c.toUpperCase()), engine: window.SPLICED?.engine || "", exists: false, stage: "waiting", n: 0, m: 0, scenes: [] }) };
return api;
})();
