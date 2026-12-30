/* A film being made (#/studio/<slug> before there is anything of it): the film screen's own layout, as New film has it,
   with a spinner, a calm status read from the film's files (/api/productions/<slug>/making) and its scenes appearing on
   the track. Once the film has scenes the film screen takes over (filmview.js), which shows the same on its stage until
   there is something to look at, and then the film itself with a small "Building" pill over it. SP.film.status(slug, text) puts a plug-in's own line under it, and while there is one the
   film is being worked on, not waited for. When the line is taken away, or nobody ever says one, and nothing comes, the stage says
   so and leads on: to a film made meanwhile under another name, or to New film. SP.film.status(null, text) is the same on New film, before there is a film. */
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
// What is remembered of a film waited for, so a reload doesn't start the wait again: had (the films there were when it
// began), over (its line was taken away: the AI stopped, or went on under another name), to (that name, when the same line
// went straight on to it). The last twenty.
const WAITS = "cr.waits";
const waits = () => { try { const w = JSON.parse(localStorage.getItem(WAITS)); return Array.isArray(w) ? w.filter((x) => x && typeof x.slug === "string") : []; } catch { return []; } };
const waitOf = (slug) => waits().find((x) => x.slug === slug);
function remember(slug, what) {
  const all = waits(), was = all.find((x) => x.slug === slug);
  try { localStorage.setItem(WAITS, JSON.stringify([...all.filter((x) => x !== was), { ...was, slug, ...what }].slice(-20))); } catch { /* it is only asked again */ }
}
const forget = (slug) => { if (waitOf(slug)) localStorage.setItem(WAITS, JSON.stringify(waits().filter((x) => x.slug !== slug))); };
const lines = new Map();   // slug: a plug-in's line there is now, on any film
const since = new Map();   // slug: when this page began to wait for it with no line
const came = new Map();    // slug: {at, films}: the films that weren't there when the wait for it began
const moved = new Map();   // slug: when it last came further while this page watched, and what it was then
function note(i) {
  const is = JSON.stringify([i.stage, i.scenes]), was = moved.get(i.slug);
  if (was?.is !== is) moved.set(i.slug, { is, at: was ? Date.now() : 0 });
}
const films = async () => { const r = await fetch("/api/productions"); if (!r.ok) throw new Error(r.statusText); return (await r.json()).filter((f) => !f.workspace); };
async function begin(slug) {
  if (waitOf(slug)?.had) return;
  try { const had = (await films()).map((f) => f.slug); if (!waitOf(slug)?.had) remember(slug, { had }); } catch { /* then none can be told to be new */ }
}
async function look(slug) {
  const had = waitOf(slug)?.had, was = came.get(slug);
  if (!had || (was && Date.now() - was.at < 4000)) return;
  came.set(slug, { at: Date.now(), films: was?.films || [] });
  try {
    const now = (await films()).filter((f) => f.slug !== slug && !had.includes(f.slug)).sort((a, b) => b.updated - a.updated).sort((a, b) => (b.slug === waitOf(slug).to) - (a.slug === waitOf(slug).to)).slice(0, 3);
    came.set(slug, { at: Date.now(), films: now.map((f) => ({ slug: f.slug, title: f.title })) });
  } catch { /* asked again in a moment */ }
}
/** Why there is nothing to wait for: "stopped" (its line was taken away, or left alone too long), "silent" (nobody has said a
    word, and there is nothing of it, or its files haven't changed for a while), or "" while it is being made. */
function ended(i) {
  const s = SP.film.statusEntry(i.slug), now = Date.now();
  if (i.stage === "rendering") return "";
  if (s?.text) return now - s.at > api.quiet ? "stopped" : "";
  const m = moved.get(i.slug)?.at || 0;
  if (m > (s ? s.at + api.settle : 0) && now - m < api.quiet) return "";   // (somebody carries on with it, and has no line to say)
  if (s ? now - s.at > api.settle : waitOf(i.slug)?.over) return "stopped";
  if (!since.has(i.slug)) since.set(i.slug, now);
  return now - since.get(i.slug) > api.patience && (i.stage === "waiting" || now - (i.changed || 0) * 1000 > api.quiet) ? "silent" : "";
}
const button = (a, label, title, slug = "") => `<button class="lb-btn outline" data-a="${a}" data-to="${esc(slug)}" title="${esc(title)}">${esc(label)}</button>`;
function endedHtml(i, why) {
  const all = i.scenes.length ? [] : came.get(i.slug)?.films || [], to = all.find((f) => f.slug === waitOf(i.slug)?.to), others = to ? [to] : all;
  const [head, text, acts] = others.length
    ? ["Nothing was made under this name", to ? `${SP.Ai} ${lines.has(to.slug) ? "is making" : "made"} “${to.title}” instead.` : `${SP.Ai} may have made ${others.length > 1 ? "one of these" : "this one"} instead:`,
      others.map((f) => button("open", `Open ${f.title}`, `Open ${f.title} here`, f.slug))]
    : i.stage === "waiting"
      ? ["Nothing has been made here", `${why === "stopped" ? `${SP.Ai} has stopped. Ask it again` : `If ${SP.ai} isn't working on it, ask it again`}, or start a new film. If something comes, it shows here.`,
        [button("new", "New film", "Start a new film"), button("studio", "Go to Studio", "See every film in this project")]]
      : why === "stopped" ? [`${SP.Ai} has stopped`, "The film isn't finished. Ask it to carry on, and the rest shows here.", []]
        : ["Nothing has changed for a few minutes", `The film isn't finished. If ${SP.ai} has stopped, ask it to carry on, and the rest shows here.`, []];
  return `<b>${esc(head)}</b><span>${esc(text)}</span>${acts.length ? `<div class="mk-acts">${acts.join("")}</div>` : ""}`;
}
function paint(el) {
  const i = el.info, why = ended(i);
  if (why && !i.scenes.length) look(i.slug);
  // the AI went on under a name there is no film of yet: it is at work, so this isn't the end
  const had = waitOf(i.slug)?.had, elsewhere = why && i.stage === "waiting" && !came.get(i.slug)?.films.length
    && [...lines.keys()].some((k) => k && k !== i.slug && had && !had.includes(k));
  const now = !why ? html(i) : elsewhere ? `<i class="mk-spin" aria-hidden="true"></i><b>${esc(working())}</b><span>${esc(under(i))}</span>` : endedHtml(i, why);
  el.closest(".mk-screen")?.classList.toggle("mk-over", !!why && !elsewhere);
  if (el.dataset.now === now) return;
  el.dataset.now = now;
  const t = document.createElement("div"); t.innerHTML = now;
  const turning = el.querySelector(".mk-spin"), next = t.querySelector(".mk-spin");
  if (turning && next) next.replaceWith(turning);   // (the same spinner: it doesn't start its turn again)
  el.replaceChildren(...t.childNodes);
}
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
let left = null;   // the film whose line was just taken away: a line for another in the same breath is the same AI, gone on to it
document.addEventListener("sp:film-status", (e) => {
  const { slug, text } = e.detail;
  if (text && slug && left && left !== slug && waitOf(left)?.had && !waitOf(left).had.includes(slug)) remember(left, { to: slug });
  if (!text && slug && lines.has(slug)) { left = slug; queueMicrotask(() => { left = null; }); } else left = null;
  if (text) { lines.set(slug, text); since.delete(slug); } else lines.delete(slug);
  if (slug && waitOf(slug) && !!waitOf(slug).over === !!text) remember(slug, { over: !text });
  const el = document.querySelector(`.mk[data-slug="${CSS.escape(slug)}"]`);
  if (el) paint(el);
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
  const tabs = SP.filmTabs();
  const own = { id: "ai", label: SP.Ai, title: `${SP.Ai} is making this film` };
  const list = [...tabs.filter((t) => t.first), ...(tabs.some((t) => t.replaces === "notes") ? [] : [own]), ...tabs.filter((t) => !t.first)];
  if (!list.some((t) => t.id === sideTab)) sideTab = list[0]?.id;
  const seg = document.querySelector(".mk-screen .fv-sidetabs");
  seg.innerHTML = list.map((t) => `<button role="tab" class="${t.id === sideTab ? "on" : ""}" data-t="${esc(t.id)}" title="${esc(t.title || t.label)}">${esc(t.label)}</button>`).join("");
  seg.querySelectorAll("button").forEach((b) => (b.onclick = () => { sideTab = b.dataset.t; side(info); }));
  if (tabStop) { try { tabStop(); } catch (e) { console.error(e); } tabStop = null; }
  const body = document.querySelector(".mk-screen .fv-side-body"); body.innerHTML = "";
  const t = list.find((x) => x.id === sideTab), film = about(info);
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

const api = { box, update, show, stop, shown, sketch, pill, quiet: 180000,
  settle: 3000, patience: 20000,   // how long after its line went, and with no line at all, a film is taken as not being made
  // New film has become this film: its screen goes up at once, before the server is asked, so nothing blinks
  expect: (slug) => (expected = slug), expecting: (slug) => { const yes = expected === slug; expected = ""; return yes; },
  blank: (slug) => ({ slug, title: slug.replace(/-/g, " ").replace(/^./, (c) => c.toUpperCase()), engine: window.SPLICED?.engine || "", exists: false, stage: "waiting", n: 0, m: 0, scenes: [] }) };
return api;
})();
