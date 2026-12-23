/* A film being made (#/studio/<slug> before there is anything of it): the film screen's own layout, as New film has it,
   with a spinner, a calm status read from the film's files (/api/productions/<slug>/making) and its scenes appearing on
   the track. Once the film has scenes the film screen takes over (filmview.js), which shows the same on its stage until
   there is something to look at, and then the film itself with a small "Building" pill over it. SP.film.status(slug, text) puts a plug-in's own line under it, and while there is one the
   film is being worked on, not waited for. SP.film.status(null, text) is the same on New film, before there is a film. */
window.Making = (() => {
"use strict";
const esc = (x) => String(x ?? "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c]);
const said = (i) => (i.stage === "rendering" ? "Rendering a first preview" : i.stage === "building" ? `Building scene ${i.n} of ${i.m}`
  : i.stage === "planning" ? "Planning the film" : SP.film.statusOf(i.slug) ? working() : `Waiting for ${SP.ai} to start`);
const working = () => `${SP.Ai} is making the film`;
const under = (i) => (i.stage === "rendering" ? "It plays here as soon as it is done." : i.stage === "building" ? "Each scene shows on the tracks below as it is written."
  : i.stage === "planning" ? "Its scenes show on the tracks below as they are planned." : "Everything shows here as it is made. You can leave and come back.");
const html = (i) => `<b>${esc(said(i))}</b><span>${esc(under(i))}</span><span class="mk-plug" ${SP.film.statusOf(i.slug) ? "" : "hidden"}>${esc(SP.film.statusOf(i.slug))}</span>`;
function box(info) {
  const el = document.createElement("div");
  el.className = "mk"; el.dataset.slug = info.slug; el.setAttribute("role", "status");
  el.innerHTML = `<i class="mk-spin" aria-hidden="true"></i>${html(info)}`;
  el.info = info;
  return el;
}
function update(info) {
  const el = document.querySelector(`.mk[data-slug="${CSS.escape(info.slug)}"]`);
  if (!el) return;
  el.info = info;
  const now = `<i class="mk-spin" aria-hidden="true"></i>${html(info)}`;
  if (el.dataset.now !== now) { el.innerHTML = now; el.dataset.now = now; }
}
document.addEventListener("sp:film-status", (e) => {
  const el = document.querySelector(`.mk[data-slug="${CSS.escape(e.detail.slug)}"]`);
  if (!el) return;
  el.querySelector("b").textContent = said(el.info);
  const line = el.querySelector(".mk-plug"); line.textContent = e.detail.text; line.hidden = !e.detail.text;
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
  tracks(info); side(info);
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
    if (now && (now.scenes.length || now.stage === "ready")) { ready(now); }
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
  // New film has become this film: its screen goes up at once, before the server is asked, so nothing blinks
  expect: (slug) => (expected = slug), expecting: (slug) => { const yes = expected === slug; expected = ""; return yes; },
  blank: (slug) => ({ slug, title: slug.replace(/-/g, " ").replace(/^./, (c) => c.toUpperCase()), engine: window.SPLICED?.engine || "", exists: false, stage: "waiting", n: 0, m: 0, scenes: [] }) };
return api;
})();
