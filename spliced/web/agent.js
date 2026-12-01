/* Your AI, in the app: a drawer on the right where the person asks their own AI (Claude or Codex, whichever they
   are signed in to here) for a film, and follows what it does as plain steps. The work is the agent's, in the
   project, run by the server on the person's own plan (agent.py, /api/agent); the film shows up in Build as it is
   made, and notes left on a film in Build go back to the same session (Agent.compose, from build.js).

   Nothing here is drawn until the drawer is opened, and the agents' names show only in its picker. Everywhere else the
   app says SP.ai. */
window.Agent = (() => {
"use strict";
const $ = (s, el = document) => el.querySelector(s);
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const h = (html) => { const t = document.createElement("template"); t.innerHTML = html.trim(); return t.content.firstElementChild; };
const icon = (n) => window.icon(n);
const toast = (m, ms) => window.crToast?.(m, ms);
const OPEN = "cr.agentOpen", SID = "cr.agentSession", ENGINE = "cr.agentEngine";
const term = (k, t) => (SP.term ? SP.term(k, t) : esc(t || k));
// a few requests to start from, for someone who has never asked an AI for a film
const EXAMPLES = ["Create a new feature video for the dashboard's new search", "List the films in this project and say which needs work", "Make a 15 second launch teaser in our house look"];

let box = null, engines = null, list = [], cur = null, es = null, seen = -1, running = false;

async function call(path, opts) {
  const r = await fetch(path, { cache: "no-store", ...opts });
  const j = await r.json().catch(() => ({}));
  if (!r.ok) { const e = new Error(j.error || r.statusText); e.signIn = !!j.sign_in; e.engines = j.engines; throw e; }
  return j;
}

/* ---------- the drawer ---------- */
function open(focus = true) {
  if (!box) build();
  document.body.classList.add("agent-open");
  localStorage.setItem(OPEN, "1");
  paintOpener();
  refresh(true).then(() => { if (focus) $(".ag-in", box)?.focus(); });   // (asked afresh: they may have just signed in)
}
function close() {
  document.body.classList.remove("agent-open");
  localStorage.removeItem(OPEN);
  paintOpener();
  stream(null);
  const b = box; box = null;   // gone from the page: what it held is asked for again when it opens
  setTimeout(() => { if (!document.body.classList.contains("agent-open")) b?.remove(); }, 400);
}
const toggle = () => (document.body.classList.contains("agent-open") ? close() : open());

function build() {
  box = h(`<aside class="ag" id="agent" aria-label="${esc(SP.Ai)}">
    <div class="ag-head"><div class="ag-ttl"><b>${esc(SP.Ai)}</b><span class="ag-sub" id="ag-sub"></span></div>
      <button class="icon-btn sm sq ghost" data-a="history" title="Earlier sessions in this project">${icon("history")}</button>
      <button class="icon-btn sm sq ghost" data-a="new" title="A new request, in a new session">${icon("plus")}</button>
      <button class="icon-btn sm sq ghost" data-a="x" title="Close (Esc)">${icon("x")}</button></div>
    <div class="ag-body" id="ag-body"></div>
    <div class="ag-film" id="ag-film" hidden></div>
    <form class="ag-compose" id="ag-compose">
      <textarea class="ag-in" rows="3" placeholder="Create a new feature video for…" title="What you'd like ${esc(SP.ai)} to make or change. Enter sends it, Shift+Enter starts a new line"></textarea>
      <div class="ag-row"><div class="seg quiet ag-eng" id="ag-eng"></div><span class="spacer"></span>
        <button type="button" class="icon-btn sm ghost" data-a="connect" title="Give the agents that open this folder, and the chat apps on this machine, Spliced's tools">${icon("link-2")}Connect your AI…</button>
        <button type="submit" class="icon-btn sm primary" data-a="send" title="Send it to ${esc(SP.ai)} (Enter)">${icon("arrow-up")}Send</button></div>
    </form></aside>`);
  document.body.append(box);
  $('[data-a="x"]', box).onclick = close;
  $('[data-a="new"]', box).onclick = () => pick(null);
  $('[data-a="history"]', box).onclick = (e) => history(e.currentTarget);
  $('[data-a="connect"]', box).onclick = connect;
  const inp = $(".ag-in", box);
  inp.addEventListener("keydown", (e) => {
    e.stopPropagation();   // the app's own keys stay out of what is being typed
    if (e.key === "Enter" && !e.shiftKey && !e.isComposing) { e.preventDefault(); submit(); }
    if (e.key === "Escape") { e.preventDefault(); inp.blur(); }
  });
  $("#ag-compose", box).addEventListener("submit", (e) => { e.preventDefault(); running ? stop() : submit(); });
  box.addEventListener("keydown", (e) => { if (e.key === "Escape" && !e.target.closest("textarea")) { e.stopPropagation(); close(); } });
}

const connect = () => (SP.native ? SP.native.ask("connect") : window.SetupView?.connect?.(() => refresh(true)));

async function refresh(fresh = false) {
  try {
    const j = await call(`/api/agent${fresh ? "?fresh=1" : ""}`);
    engines = j.engines; list = j.sessions;
  } catch (e) { engines = engines || []; paintBody(`<div class="ag-note">${icon("triangle-alert")}<span>Spliced's server isn't answering: ${esc(e.message)}</span></div>`); return; }
  if (!box) return;
  const want = cur?.id || localStorage.getItem(SID);
  const s = want && list.find((x) => x.id === want);
  if (s) await pick(s.id, false); else pick(null, false);
}

/* ---------- which agent ---------- */
const ready = () => (engines || []).filter((e) => e.signed_in);
function chosen() {
  const ok = ready();
  if (cur) return cur.engine;
  const want = localStorage.getItem(ENGINE);
  return ok.find((e) => e.id === want)?.id || ok[0]?.id || "";
}
function paintEngines() {
  const el = $("#ag-eng", box); if (!el) return;
  if (cur) { el.innerHTML = ""; return; }   // a session keeps the agent it began with
  const pick = chosen();
  el.innerHTML = (engines || []).filter((e) => e.installed).map((e) => `<button type="button" data-e="${esc(e.id)}" class="${e.id === pick ? "on" : ""}" ${e.signed_in ? "" : "disabled"}
    title="${esc(e.signed_in ? `Ask ${e.plan}` : `${e.name} isn't signed in here. ${e.how}`)}">${esc(e.name)}</button>`).join("");
  el.querySelectorAll("button[data-e]").forEach((b) => (b.onclick = () => { localStorage.setItem(ENGINE, b.dataset.e); paintEngines(); }));
}

/* ---------- a session ---------- */
async function pick(id, fresh = true) {
  stream(null);
  seen = -1;
  if (!id) {
    cur = null; running = false;
    localStorage.removeItem(SID);
    paintHead(); paintEngines(); paintFilm(); paintSend();
    paintBody(ready().length ? intro() : signIn());
    return;
  }
  try { cur = await call(`/api/agent/${id}`); } catch (e) { toast(e.message); return pick(null); }
  localStorage.setItem(SID, id);
  paintBody(""); paintHead(); paintEngines();
  for (const ev of cur.events) add(ev);
  state(cur);
  if (cur.status === "running" || fresh) stream(id);
}

function stream(id) {
  if (es) { es.close(); es = null; }
  if (!id) return;
  es = new EventSource(`/api/agent/${id}/events?from=${seen + 1}`);
  es.onmessage = (m) => {
    let ev; try { ev = JSON.parse(m.data); } catch { return; }
    if (!cur || cur.id !== id) return;
    if (ev.kind === "session") { state(ev); return; }
    add(ev);
  };
}

function state(s) {
  const was = cur?.film, wasRunning = running;
  cur = { ...cur, ...s };
  delete cur.kind;
  running = cur.status === "running";
  paintHead(); paintSend(); paintFilm();
  body()?.classList.toggle("busy", running);
  // the film it is making shows up in Build as soon as it has one, and again when a turn ends
  if ((cur.film && cur.film !== was) || (wasRunning && !running)) {
    const r = location.hash.replace(/^#\/?/, "").split("?")[0].split("/");
    if (r[0] === "build" && !r[1]) window.dispatchEvent(new HashChangeEvent("hashchange"));
  }
}

function paintHead() {
  const sub = $("#ag-sub", box); if (!sub) return;
  const eng = cur && (engines || []).find((e) => e.id === cur.engine);
  sub.textContent = cur ? `${cur.title}${eng ? ` · ${eng.name}` : ""}` : "New request";
  sub.title = cur ? `A session started ${String(cur.created || "").replace("T", " ")}` : "";
}
function paintSend() {
  const b = $('[data-a="send"]', box); if (!b) return;
  b.innerHTML = running ? `${icon("x")}Stop` : `${icon("arrow-up")}Send`;
  b.title = running ? `Stop ${SP.ai}: it stops where it is, and what it made so far stays` : cur ? `Send it to ${SP.ai}: it carries on from where it was (Enter)` : `Send it to ${SP.ai} (Enter)`;
  if (b.dataset.tip && b.dataset.tip !== b.title) { b.dataset.tip = b.title; b.removeAttribute("title"); window.Tips?.hide(); }   // (the tooltip had the old words)
  b.classList.toggle("primary", !running);
  const inp = $(".ag-in", box);
  if (inp) inp.placeholder = cur ? (running ? `${SP.Ai} is working…` : "What next?") : "Create a new feature video for…";
}
function paintFilm() {
  const el = $("#ag-film", box); if (!el) return;
  el.hidden = !cur?.film;
  if (!cur?.film) return;
  el.innerHTML = `${icon("list-video")}<span>Film <b>${esc(cur.film)}</b></span><span class="spacer"></span><a class="icon-btn sm ghost" href="#/build/${encodeURIComponent(cur.film)}" title="Open ${esc(cur.film)} in Build: the render beside what it borrows from, and your notes">Open in Build${icon("chevron-right")}</a>`;
}

/* ---------- what it says and does ---------- */
const body = () => $("#ag-body", box);
function paintBody(html) { const b = body(); if (b) b.innerHTML = html; }
function intro() {
  return `<div class="ag-intro"><b>Ask ${esc(SP.ai)} for a film</b>
    <p>Say what the film is for. ${esc(SP.Ai)} works in this project with Spliced's tools: it reads the ${term("profile")}, writes the plan, renders a draft and checks it. You follow each step here, and the film appears in Build as it is made.</p>
    <p>Every request is a ${term("session")}: ask for changes in the same one, or send it the notes you leave on the film in Build.</p>
    <div class="ag-ex">${EXAMPLES.map((x) => `<button type="button" class="ag-chip" title="Start from this request: it goes into the box below, to change before you send it">${esc(x)}</button>`).join("")}</div></div>`;
}
function signIn() {
  const any = (engines || []).some((e) => e.installed);
  return `<div class="ag-intro ag-signin"><b>Sign in to your AI first</b>
    <p>${any ? `Spliced hands the work to ${esc(SP.ai)} on your own plan, and none is signed in on this machine yet.` : "Spliced hands the work to your own AI, and neither Claude Code nor Codex is on this machine yet."} Sign in once in a terminal, then check again:</p>
    ${(engines || []).map((e) => `<div class="ag-cmd"><span>${esc(e.plan)}</span>${e.sign_in.map((c, i) => `${i ? `<span class="dim">then</span>` : ""}<code>${esc(c)}</code>`).join("")}<button type="button" class="icon-btn ghost sm sq" data-copy="${esc(e.sign_in[0])}" title="Copy the command">${icon("copy")}</button></div>`).join("")}
    <div class="ag-row"><button type="button" class="icon-btn sm" data-a="again" title="Ask the agents on this machine again whether you are signed in">${icon("rotate-cw")}Check again</button></div></div>`;
}

let lastStep = null, stepList = null;
function add(ev) {
  if (ev.i != null) { if (ev.i <= seen) return; seen = ev.i; }
  const b = body(); if (!b) return;
  const atEnd = b.scrollHeight - b.scrollTop - b.clientHeight < 60;
  if (ev.kind === "step") {
    if (!stepList || stepList !== b.lastElementChild) { stepList = h(`<ol class="ag-steps"></ol>`); b.append(stepList); lastStep = null; }
    if (lastStep && lastStep.dataset.t === ev.text) {   // the same step again (reading three files): counted, not repeated
      const n = +(lastStep.dataset.n || 1) + 1; lastStep.dataset.n = n; $(".ag-n", lastStep).textContent = `×${n}`;
    } else {
      stepList.querySelector(".now")?.classList.remove("now");
      lastStep = h(`<li class="now" data-t="${esc(ev.text)}" title="${esc(ev.detail || ev.text)}"><span class="ag-dot"></span><span>${esc(ev.text)}</span><span class="ag-n"></span></li>`);
      stepList.append(lastStep);
    }
  } else {
    stepList?.querySelector(".now")?.classList.remove("now");
    stepList = null; lastStep = null;
    if (ev.kind === "you") b.append(h(`<div class="ag-you">${esc(ev.text)}</div>`));
    else if (ev.kind === "text") b.append(h(`<div class="ag-text">${rich(ev.text)}</div>`));
    else if (ev.kind === "end") {
      const [ic, word] = ev.state === "done" ? ["check", "Done"] : ev.state === "stopped" ? ["x", "Stopped"] : ["triangle-alert", "It stopped"];
      b.append(h(`<div class="ag-end s-${esc(ev.state)}">${icon(ic)}<span>${word}${ev.state === "failed" && ev.text ? `: ${esc(ev.text)}` : ""}</span></div>`));
    }
  }
  if (atEnd) b.scrollTop = b.scrollHeight;
}
/** What the agent wrote, a little formatted: paragraphs, lists, `code` and **bold**. Everything else stays text. */
function rich(t) {
  const inline = (s) => esc(s).replace(/`([^`]+)`/g, "<code>$1</code>").replace(/\*\*([^*]+)\*\*/g, "<b>$1</b>");
  return String(t).split(/\n{2,}/).map((p) => {
    const lines = p.split("\n");
    if (lines.length > 1 && lines.every((l) => /^\s*\|.*\|\s*$/.test(l))) {   // a table
      const cells = (l) => l.trim().replace(/^\||\|$/g, "").split("|").map((c) => c.trim());
      const rows = lines.filter((l) => !/^\s*\|[\s:|-]+\|\s*$/.test(l)).map(cells);
      return `<table>${rows.map((r, i) => `<tr>${r.map((c) => (i ? `<td>${inline(c)}</td>` : `<th>${inline(c)}</th>`)).join("")}</tr>`).join("")}</table>`;
    }
    if (lines.every((l) => /^\s*([-*]|\d+\.)\s/.test(l))) return `<ul>${lines.map((l) => `<li>${inline(l.replace(/^\s*([-*]|\d+\.)\s/, ""))}</li>`).join("")}</ul>`;
    return `<p>${lines.map(inline).join("<br>")}</p>`;
  }).join("");
}

/* ---------- asking ---------- */
async function submit(text, film) {
  const inp = $(".ag-in", box);
  const prompt = (text ?? inp.value).trim();
  if (!prompt) { inp.focus(); return; }
  const btn = $('[data-a="send"]', box); btn.disabled = true;
  try {
    const s = cur
      ? await call(`/api/agent/${cur.id}`, { method: "POST", body: JSON.stringify({ prompt, film }) })
      : await call("/api/agent", { method: "POST", body: JSON.stringify({ engine: chosen(), prompt, film }) });
    if (text == null) inp.value = "";
    await pick(s.id);
  } catch (e) {
    if (e.signIn) { engines = e.engines || engines; paintEngines(); if (!cur && !ready().length) paintBody(signIn()); }
    toast(e.message, 6000);
  } finally { btn.disabled = false; }
}
async function stop() {
  if (!cur) return;
  try { state(await call(`/api/agent/${cur.id}/stop`, { method: "POST", body: "{}" })); } catch (e) { toast(e.message); }
}

/** Hand text to the drawer: Build's notes for a film. With an idle session already making that film, it goes
    straight to it; otherwise it waits in the box, for the person to choose the agent and send it. */
async function compose(text, { film } = {}) {
  open(false);
  await refresh();
  const s = film && list.find((x) => x.film === film && x.status !== "running" && x.turns > 0 && ready().some((e) => e.id === x.engine));
  if (s) {
    await pick(s.id, false);
    await submit(text, film);
    toast(`Notes sent to ${SP.ai}`);
    return;
  }
  if (!cur || cur.film !== film) await pick(null);
  const inp = $(".ag-in", box); inp.value = text; inp.focus();
}

/* ---------- earlier sessions ---------- */
function history(anchor) {
  if (!list.length) { toast("No earlier sessions in this project"); return; }
  const r = anchor.getBoundingClientRect();
  const menu = h(`<div class="menu ag-menu" role="menu">${list.slice(0, 30).map((s) => `<button role="menuitem" data-id="${esc(s.id)}" class="${cur?.id === s.id ? "on" : ""}" title="${esc(s.title)}">
    <span class="st-dot ag-st-${esc(s.status)}"></span><span class="lbl">${esc(s.title)}</span><span class="dim">${esc(String(s.updated || s.created || "").slice(5, 16).replace("T", " "))}</span></button>`).join("")}</div>`);
  menu.style.top = `${r.bottom + 6}px`; menu.style.right = `${Math.max(8, innerWidth - r.right)}px`;
  document.body.append(menu);
  const done = () => { menu.remove(); document.removeEventListener("mousedown", out, true); };
  const out = (e) => { if (!menu.contains(e.target)) done(); };
  setTimeout(() => document.addEventListener("mousedown", out, true));
  menu.querySelectorAll("button").forEach((b) => (b.onclick = () => { done(); pick(b.dataset.id, false); }));
}

/* ---------- the opener in the sidebar ---------- */
function paintOpener() {
  const b = document.getElementById("agent-open"); if (!b) return;
  b.classList.toggle("on", document.body.classList.contains("agent-open"));
}
function mount() {
  const nav = document.getElementById("views"); if (!nav) return;
  const b = h(`<button type="button" id="agent-open" class="ag-open" title="Ask ${esc(SP.ai)} to make or change a film: it works in this project, and you follow each step (⌘J)">${icon("sparkles")}<span>Ask ${esc(SP.ai)}</span><kbd>⌘J</kbd></button>`);
  b.onclick = toggle;
  nav.append(b);
  document.addEventListener("click", (e) => {   // inside the drawer: example requests, copy buttons, Check again
    if (!box || !box.contains(e.target)) return;
    const chip = e.target.closest(".ag-chip");
    if (chip) { const inp = $(".ag-in", box); inp.value = chip.textContent; inp.focus(); }
    const cp = e.target.closest("[data-copy]");
    if (cp) navigator.clipboard?.writeText(cp.dataset.copy).then(() => toast("Command copied"));
    if (e.target.closest('[data-a="again"]')) refresh(true).then(() => toast(ready().length ? `${SP.Ai} is ready` : "Still not signed in"));
  });
  document.addEventListener("keydown", (e) => {
    if ((e.metaKey || e.ctrlKey) && !e.shiftKey && !e.altKey && e.key.toLowerCase() === "j") { e.preventDefault(); toggle(); }
  });
  window.CR?.command?.({ id: "agent.open", title: `Ask ${SP.ai} for a film`, group: "Make", hint: "⌘J", run: () => open() });
  if (localStorage.getItem(OPEN) === "1") open(false);
}
document.readyState === "loading" ? document.addEventListener("DOMContentLoaded", mount) : mount();

return { open, close, toggle, compose };
})();
