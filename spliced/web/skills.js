/* Settings, Skills (#/settings?sec=skills): the skills in this workspace's .claude/skills/, as cards in tabs
   (Installed, Discover, Built-in, and any a plug-in adds), and the ways one comes in: a file, GitHub, this computer,
   skills.sh, or made with the person's AI. Nothing from outside is installed before the person has seen what it is,
   its files and the scripts it brings, and has said they trust where it comes from.

   The work is the server's (skillstore.py, /api/skills). Places a plug-in fills (docs/plugins.md, In the app):
     SP.slot("skills.tab", fn)       fn() -> {id, label, title, lead, empty, list: async () => [skill]}: a tab of its own
     SP.slot("skills.discover", fn)  fn() -> [{id, title, lead, github}]: a repository's skills, listed in Discover
     SP.slot("skills.note", fn)      fn({action: "install"|"remove", names}) -> a sentence said before it happens
   and the app's own: SP.who({kind: "skill", id, where}) on each card and page, and "job.ai" for Create. */
window.Skills = (() => {
"use strict";
const $ = (s, el = document) => el.querySelector(s);
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const h = (html) => { const t = document.createElement("template"); t.innerHTML = html.trim(); return t.content.firstElementChild; };
const icon = (n) => window.icon(n);
const toast = (m, ms) => window.crToast?.(m, ms);

const TRUST_SHORT = "Install skills only from people you trust. A skill tells your AI what to do, and can bring code it runs on this computer.";
const TRUST = [
  "Nobody checks the skills you bring in: not Spliced, and not GitHub or skills.sh, which only list what people publish.",
  "A skill can tell your AI to read your files, use your accounts and keys, or run the code it brings, with all the access your AI has on this computer.",
  "Read a skill before you install it, and install only skills from people you trust. You install them at your own risk: Spliced and its makers aren't responsible for what a skill you install does.",
];
const SUGGEST = ["video", "motion design", "brand voice", "copywriting", "storyboard", "design system"];

let st = { tab: "installed", q: "", skills: [], folder: true, sec: null, found: null, search: {}, repos: {} };

async function call(path, opts) {
  const r = await fetch(path, { cache: "no-store", ...opts });
  const j = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(j.error || r.statusText);
  return j;
}
const post = (path, body) => call(path, { method: "POST", body: JSON.stringify(body) });
const slots = (name, arg) => SP.slots(name).map((fn) => { try { return fn(arg); } catch (e) { console.error(e); return null; } }).filter(Boolean);
const note = (action, names) => slots("skills.note", { action, names }).filter((x) => typeof x === "string").join(" ");
const tabs = () => slots("skills.tab").filter((t) => t && /^[a-z-]+$/.test(t.id || "") && typeof t.list === "function");

/* ---------- words and small parts ---------- */
const PALETTE = ["#E8B44A", "#5BC08A", "#6FA8FF", "#E8708A", "#B48CFF", "#4FC6C6", "#F08A4B", "#9AA0A6"];
function avatar(name, size = 40) {
  const words = String(name || "?").split("-").filter(Boolean);
  const ini = (words.length > 1 ? words[0][0] + words[1][0] : (words[0] || "?").slice(0, 2)).toUpperCase();
  let n = 0; for (const c of String(name)) n = (n * 31 + c.charCodeAt(0)) >>> 0;
  return `<span class="sk-av" style="--sk-c:${PALETTE[n % PALETTE.length]};--sk-s:${size}px" aria-hidden="true">${esc(ini)}</span>`;
}
function sourceLine(s) {
  const src = s.source || {};
  const ic = { spliced: "sparkles", github: "git-branch", "skills.sh": "globe", file: "file-text", computer: "monitor", made: "message-square", here: "folder", team: "cloud" }[src.kind] || "folder";
  const label = esc(src.label || "Added in this workspace");
  const inner = src.url ? `<a href="${esc(src.url)}" target="_blank" rel="noopener noreferrer" title="Open where it came from">${label}</a>` : label;
  return `<span class="sk-meta" title="Where it came from">${icon(ic)}${inner}</span>`;
}
const scriptsLine = (s) => s.scripts?.length
  ? `<span class="sk-meta sk-warn" title="Files ${esc(SP.ai)} may run: ${esc(s.scripts.slice(0, 8).join(", "))}${s.scripts.length > 8 ? "…" : ""}">${icon("terminal")}Brings ${s.scripts.length} script${s.scripts.length === 1 ? "" : "s"}</span>` : "";
const STATE = { current: "Up to date", edited: "You changed it", older: "A newer version is out", unknown: "Changed here", missing: "Not in this workspace" };

/* ---------- the section ---------- */
function render(sec) {
  st.sec = sec;
  sec.classList.add("sk");
  sec.innerHTML = `<div class="sk-head"><h2>Skills</h2><span class="spacer"></span>
      <button class="icon-btn sm" data-a="import" title="Bring in a skill: a file, a GitHub repository, or one already on this computer">${icon("download")}Import skill${icon("chevron-down")}</button>
      <button class="icon-btn sm primary" data-a="create" title="Describe a skill, and ${esc(SP.ai)} writes it with you">${icon("plus")}Create skill</button></div>
    <p class="set-lead">Skills teach ${esc(SP.ai)} how to do something your way: a voice, a kind of film, a house rule. Each is a folder of instructions in this workspace, which ${esc(SP.ai)} reads when it fits the task.</p>
    <p class="sk-trust" title="${esc(TRUST.join(" "))}">${icon("triangle-alert")}<span>${esc(TRUST_SHORT)}</span><button class="sk-link" data-a="trust" title="What installing a skill means">Read more</button></p>
    <div class="sk-bar"><div class="sk-tabs" role="tablist"></div><span class="spacer"></span>
      <label class="sk-find">${icon("search")}<input type="search" placeholder="Search skills" aria-label="Search skills" title="Find a skill by a word in its name or what it does. In Discover, also searches skills.sh" autocomplete="off" spellcheck="false"></label></div>
    <div class="sk-body"></div>`;
  $('[data-a="import"]', sec).onclick = (e) => importMenu(e.currentTarget);
  $('[data-a="create"]', sec).onclick = () => create();
  $('[data-a="trust"]', sec).onclick = () => trustSheet();
  const find = $(".sk-find input", sec);
  let t = 0;
  find.value = st.q;
  find.oninput = () => { st.q = find.value; clearTimeout(t); t = setTimeout(paint, st.tab === "discover" ? 350 : 0); };
  find.onkeydown = (e) => { if (e.key === "Escape" && find.value) { e.preventDefault(); e.stopPropagation(); find.value = st.q = ""; paint(); } };
  sec.addEventListener("dragover", (e) => { if ([...e.dataTransfer.types].includes("Files")) { e.preventDefault(); sec.classList.add("sk-drop"); } });
  sec.addEventListener("dragleave", (e) => { if (!sec.contains(e.relatedTarget)) sec.classList.remove("sk-drop"); });
  sec.addEventListener("drop", (e) => { sec.classList.remove("sk-drop"); const f = e.dataTransfer.files?.[0]; if (f) { e.preventDefault(); upload(f); } });
  load();
}

async function load() {
  try { const j = await call("/api/skills"); st.skills = j.skills; st.folder = j.folder !== false; }
  catch (e) { st.skills = null; st.err = e.message; }
  paint();
}

function paintTabs() {
  const box = $(".sk-tabs", st.sec); if (!box) return;
  const own = (st.skills || []).filter((s) => !s.builtin);
  const list = [["installed", "Installed", own.length, "The skills you and your team brought into this workspace"],
    ...tabs().map((t) => [t.id, t.label, null, t.title || t.label]),
    ["discover", "Discover", null, "Skills others have published, to bring in"],
    ["builtin", "Built-in", (st.skills || []).filter((s) => s.builtin).length, "Spliced's own skills, which make your films"]];
  if (!list.some((x) => x[0] === st.tab)) st.tab = "installed";
  box.innerHTML = list.map(([id, label, n, title]) => `<button role="tab" data-t="${esc(id)}" class="${st.tab === id ? "on" : ""}" aria-selected="${st.tab === id}" title="${esc(title)}">${esc(label)}${n ? `<span class="n">${n}</span>` : ""}</button>`).join("");
  box.querySelectorAll("button").forEach((b) => (b.onclick = () => { st.tab = b.dataset.t; paint(); }));
}

const match = (s) => !st.q.trim() || `${s.name} ${s.title} ${s.description} ${s.source?.label || ""}`.toLowerCase().includes(st.q.trim().toLowerCase());

function paint() {
  if (!st.sec?.isConnected) return;
  paintTabs();
  const body = $(".sk-body", st.sec);
  if (st.skills === null) { body.innerHTML = `<p class="sk-empty">Couldn't read the skills: ${esc(st.err || "the server didn't answer")}</p>`; return; }
  if (st.tab === "discover") return discover(body);
  const extra = tabs().find((t) => t.id === st.tab);
  if (extra) return plugTab(body, extra);
  const builtin = st.tab === "builtin";
  const rows = st.skills.filter((s) => s.builtin === builtin).filter(match);
  body.innerHTML = "";
  if (!rows.length) {
    body.append(h(`<div class="sk-empty">${st.q.trim() ? "No skill here has that word." : `<b>No skills of your own yet</b><span>Import one, find one in Discover, or create one with ${esc(SP.ai)}.</span>
      <div class="sk-empty-acts"><button class="icon-btn sm" data-a="go-discover" title="Skills others have published">${icon("search")}Discover skills</button><button class="icon-btn sm" data-a="create" title="Describe a skill, and ${esc(SP.ai)} writes it with you">${icon("plus")}Create skill</button></div>`}</div>`));
    $('[data-a="go-discover"]', body)?.addEventListener("click", () => { st.tab = "discover"; paint(); });
    $('[data-a="create"]', body)?.addEventListener("click", () => create());
    return;
  }
  const grid = h(`<div class="sk-grid"></div>`);
  for (const s of rows) grid.append(card(s));
  body.append(grid);
}

/* A card: what it is, where it came from, and what can be done with it. `act` is the button at its foot. */
function card(s, { act, onOpen } = {}) {
  const el = h(`<article class="sk-card" tabindex="0" title="${esc(s.title)}: open it">
    <div class="sk-top">${avatar(s.name)}<b class="sk-name">${esc(s.title)}</b><span class="sk-who"></span>${s.installed && !act ? `<button class="icon-btn sm ghost sq" data-a="more" title="More for ${esc(s.title)}" aria-label="More">${icon("ellipsis")}</button>` : ""}</div>
    <p class="sk-desc">${s.description === null ? `<span class="sk-dim">Listed on skills.sh. What it says and the files it brings are shown before anything is installed.</span>` : esc(s.description || "No description: its SKILL.md doesn't say what it does.")}</p>
    <div class="sk-metas">${sourceLine(s)}${scriptsLine(s)}${s.builtin ? `<span class="sk-meta" title="Whether it is the newest Spliced has">${icon(s.state === "current" ? "check" : "info")}${esc(STATE[s.state] || s.state)}</span>` : ""}${s.installs ? `<span class="sk-meta" title="How many times skills.sh says it was installed">${icon("download")}${Number(s.installs).toLocaleString()} installs</span>` : ""}</div>
    <div class="sk-act"></div></article>`);
  const who = s.installed ? SP.who?.({ kind: "skill", id: s.name, where: "card" }) : null;
  if (who) $(".sk-who", el).append(who);
  const foot = $(".sk-act", el);
  const a = act || (s.builtin && !s.installed ? { label: "Put it back", icon: "rotate-cw", title: "Put Spliced's skills back in this workspace", run: putBack }
    : s.installed ? { label: "Installed", icon: "check", done: true, title: "It is in this workspace" } : null);
  if (a) {
    const b = h(`<button class="icon-btn sm ${a.done ? "sk-done" : ""}" title="${esc(a.title || a.label)}" ${a.done ? "disabled" : ""}>${icon(a.icon || "download")}${esc(a.label)}</button>`);
    b.onclick = async (e) => { e.stopPropagation(); b.disabled = true; try { await a.run(s, b); } finally { if (b.isConnected && !a.done) b.disabled = false; } };
    foot.append(b);
  }
  const open = onOpen || (s.installed ? () => detail(s.name) : null);
  if (open) {
    el.onclick = (e) => { if (!e.target.closest("a, button")) open(); };
    el.onkeydown = (e) => { if (e.key === "Enter" && e.target === el) open(); };
  }
  $('[data-a="more"]', el)?.addEventListener("click", (e) => { e.stopPropagation(); moreMenu(e.currentTarget, s); });
  return el;
}

function moreMenu(anchor, s) {
  const items = [{ value: "open", html: `${icon("file-text")}<span>Open</span>` }];
  if (SP.allows("finder")) items.push({ value: "finder", html: `${icon("folder-open")}<span>Show in Finder</span>` });
  if (s.source?.url) items.push({ value: "web", html: `${icon("external-link")}<span>Open where it came from</span>` });
  if (!s.builtin) items.push({ value: "remove", html: `${icon("trash-2")}<span>Remove</span>`, danger: true, sep: true });
  window.CR.menu(anchor, items, (v) => {
    if (v === "open") detail(s.name);
    else if (v === "finder") reveal(s.path);
    else if (v === "web") window.open(s.source.url, "_blank", "noopener");
    else if (v === "remove") remove(s);
  });
}

async function reveal(path) {
  try { await post("/api/reveal", { path, how: "reveal" }); } catch (e) { toast(`Couldn't show it: ${e.message}`); }
}

async function putBack() {
  try { const j = await post("/api/skills/builtin", {}); st.skills = j.skills; paint(); toast("Spliced's skills are back in this workspace"); }
  catch (e) { toast(`Couldn't put them back: ${e.message}`); }
}

async function remove(s, then) {
  const more = note("remove", [s.name]);
  if (!confirm(`Remove ${s.title} from this workspace?\n\n${s.title} is kept in .cache/skills-removed, so you can bring it back.${more ? `\n\n${more}` : ""}`)) return;
  try {
    const j = await call(`/api/skill/${encodeURIComponent(s.name)}`, { method: "DELETE" });
    st.skills = j.skills; paint(); then?.();
    toast(`${s.title} removed. A copy is in ${j.kept}`, 4000);
  } catch (e) { toast(`Couldn't remove it: ${e.message}`); }
}

/* ---------- a plug-in's tab ---------- */
async function plugTab(body, t) {
  body.innerHTML = `<p class="sk-lead2">${esc(t.lead || "")}</p><p class="sk-empty">Asking…</p>`;
  let rows;
  try { rows = await t.list(); } catch (e) { body.innerHTML = `<p class="sk-empty">${esc(e.message || "Couldn't ask")}</p>`; return; }
  if (st.tab !== t.id) return;
  const here = new Map((st.skills || []).map((s) => [s.name, s]));
  // what the plug-in says comes first (its source line), and what the workspace knows fills in the rest
  rows = (rows || []).map((r) => { const x = here.get(r.name); return { ...(x || {}), ...r, description: r.description || x?.description || "", scripts: x?.scripts || r.scripts || [], installed: !!x?.installed }; }).filter(match);
  body.innerHTML = t.lead ? `<p class="sk-lead2">${esc(t.lead)}</p>` : "";
  if (!rows.length) { body.append(h(`<p class="sk-empty">${esc(st.q.trim() ? "No skill here has that word." : t.empty || "Nothing here yet.")}</p>`)); return; }
  const grid = h(`<div class="sk-grid"></div>`);
  for (const r of rows) grid.append(card(r, r.installed || !r.install ? {} : { act: { label: "Install", icon: "download", title: `Install ${r.title}`, run: () => fromGithub(r.install.github, r.install.skill) } }));
  body.append(grid);
}

/* ---------- Discover: a plug-in's picks, then skills.sh ---------- */
function discover(body) {
  body.innerHTML = "";
  for (const d of slots("skills.discover").flat().filter((x) => x && x.github && /^[a-z0-9-]+$/i.test(x.id || ""))) {
    const part = h(`<div class="sk-part"><div class="sk-part-head"><h3>${esc(d.title || d.github)}</h3><span class="spacer"></span><a class="sk-link" href="https://github.com/${esc(d.github)}" target="_blank" rel="noopener noreferrer" title="The repository on GitHub">${icon("git-branch")}${esc(d.github)}</a></div>${d.lead ? `<p class="sk-lead2">${esc(d.lead)}</p>` : ""}<div class="sk-grid"><p class="sk-empty">Reading ${esc(d.github)}…</p></div></div>`);
    body.append(part);
    repoPart(d, $(".sk-grid", part));
  }
  const ss = h(`<div class="sk-part"><div class="sk-part-head"><h3>From skills.sh</h3><span class="spacer"></span><a class="sk-link" href="https://skills.sh" target="_blank" rel="noopener noreferrer" title="skills.sh, an open directory of skills">${icon("globe")}skills.sh</a></div>
    <p class="sk-lead2">An open directory of skills anyone can publish, and copies of each other's under other names. Install counts are what the site says. Look at who published a skill before you trust it.</p><div class="sk-grid sk-ss"></div></div>`);
  body.append(ss);
  searchPart($(".sk-ss", ss));
}

async function repoPart(d, grid) {
  try {
    const got = st.repos[d.github] && Date.now() - st.repos[d.github].at < 300000 ? st.repos[d.github] : (st.repos[d.github] = { at: Date.now(), j: await post("/api/skills/stage", { github: d.github }) });
    if (!grid.isConnected) return;
    const mine = new Set((st.skills || []).filter((s) => s.installed).map((s) => `${s.name} ${s.source?.label || ""}`));
    const rows = got.j.skills.filter((s) => !s.problem).map((s) => ({ ...s, installed: mine.has(`${s.name} ${got.j.source.label}`), source: got.j.source })).filter(match);
    grid.innerHTML = rows.length ? "" : `<p class="sk-empty">${st.q.trim() ? "None of these has that word." : "There are no skills in it."}</p>`;
    for (const s of rows) grid.append(card(s, s.installed ? {} : { act: { label: "Install", icon: "download", title: `Install ${s.title}: you see what it is first`, run: () => confirmInstall({ ...got.j, skills: got.j.skills.filter((x) => x.name === s.name) }) }, onOpen: () => staged(got.j, s) }));
  } catch (e) { delete st.repos[d.github]; if (grid.isConnected) grid.innerHTML = `<p class="sk-empty">${esc(e.message)}</p>`; }
}

async function searchPart(grid) {
  const q = st.q.trim();
  if (q.length < 2) {
    grid.classList.add("sk-chips");
    grid.innerHTML = `<p class="sk-empty">Search above to look through skills.sh, or try one of these:</p><div class="sk-sugg">${SUGGEST.map((w) => `<button class="chip" data-q="${esc(w)}" title="Search skills.sh for ${esc(w)}">${esc(w)}</button>`).join("")}</div>`;
    grid.querySelectorAll("[data-q]").forEach((b) => (b.onclick = () => { st.q = b.dataset.q; $(".sk-find input", st.sec).value = st.q; paint(); }));
    return;
  }
  grid.classList.remove("sk-chips");
  grid.innerHTML = `<p class="sk-empty">Searching skills.sh…</p>`;
  let res = st.search[q];
  try { if (!res) res = st.search[q] = (await call(`/api/skills/search?q=${encodeURIComponent(q)}`)).results; }
  catch (e) { if (grid.isConnected) grid.innerHTML = `<p class="sk-empty">${esc(e.message)}</p>`; return; }
  if (!grid.isConnected || st.q.trim() !== q) return;
  // installed only when it is this one: the same name from the same repository (skills.sh lists many copies under one name)
  const mine = new Set((st.skills || []).filter((s) => s.installed).map((s) => `${s.name} ${s.source?.label || ""}`));
  grid.innerHTML = res.length ? "" : `<p class="sk-empty">skills.sh has nothing for “${esc(q)}”.</p>`;
  for (const r of res) {
    const s = { ...r, description: null, installed: mine.has(`${r.name} ${r.repo}`), source: { kind: "skills.sh", label: r.repo, url: r.url } };
    grid.append(card(s, s.installed ? {} : { act: { label: "Install", icon: "download", title: `See ${r.title} from ${r.repo}, then install it`, run: () => fromGithub(r.url) } }));
  }
}

/* ---------- bringing one in ---------- */
function importMenu(anchor) {
  const items = [
    { value: "file", html: `${icon("upload")}<span>Upload a .zip or .skill file</span>` },
    { value: "github", html: `${icon("git-branch")}<span>Import from GitHub</span>` },
  ];
  if (st.folder) items.push({ value: "local", html: `${icon("search")}<span>Find skills on this computer</span>` });
  window.CR.menu(anchor, items, (v) => (v === "file" ? pickFile() : v === "github" ? githubSheet() : localSheet()));
}

function pickFile() {
  const inp = h(`<input type="file" accept=".zip,.skill,.md" hidden>`);
  inp.onchange = () => { if (inp.files[0]) upload(inp.files[0]); inp.remove(); };
  document.body.append(inp); inp.click();
}

async function upload(file) {
  toast(`Reading ${file.name}…`);
  try {
    const j = await call("/api/skills/upload", { method: "POST", body: file, headers: { "X-Filename": encodeURIComponent(file.name) } });
    confirmInstall(j);
  } catch (e) { toast(e.message, 4000); }
}

async function fromGithub(spec, skill) {
  try { confirmInstall(await post("/api/skills/stage", { github: spec, ...(skill ? { skill } : {}) })); }
  catch (e) { toast(e.message, 4000); }
}

function sheet(title, inner, { wide } = {}) {
  const scrim = h(`<div class="fb-scrim sk-scrim"><div class="fb-sheet sk-sheet ${wide ? "wide" : ""}" role="dialog" aria-label="${esc(title)}">
    <div class="fb-head"><b>${esc(title)}</b><span class="spacer"></span><button type="button" class="icon-btn sm ghost sq" data-a="x" title="Close (Esc)" aria-label="Close">${icon("x")}</button></div>${inner}</div></div>`);
  const close = () => { scrim.remove(); document.removeEventListener("keydown", key, true); };
  const key = (e) => { if (e.key === "Escape") { e.preventDefault(); e.stopPropagation(); close(); } };
  scrim.addEventListener("mousedown", (e) => { if (e.target === scrim) close(); });
  scrim.querySelectorAll('[data-a="x"]').forEach((b) => (b.onclick = close));
  document.addEventListener("keydown", key, true);
  document.body.append(scrim);
  return { el: $(".sk-sheet", scrim), close };
}

function githubSheet() {
  const { el, close } = sheet("Import from GitHub", `<p class="sk-lead2">A repository, a folder in one, or a skills.sh page. Spliced reads its skills and shows you what they are before anything is installed.</p>
    <form class="sk-gh"><input type="text" placeholder="owner/repo, or a link to it" aria-label="GitHub repository or link" title="owner/repo, github.com/owner/repo/tree/main/skills/name, or skills.sh/owner/repo/skill" autocomplete="off" spellcheck="false" required>
    <button class="icon-btn sm primary" title="Read its skills">Look</button></form>`);
  const f = $("form", el), inp = $("input", el), b = $("button.primary", el);
  setTimeout(() => inp.focus());
  f.onsubmit = async (e) => {
    e.preventDefault(); b.disabled = true; b.textContent = "Reading…";
    try { const j = await post("/api/skills/stage", { github: inp.value.trim() }); close(); confirmInstall(j); }
    catch (err) { toast(err.message, 4000); b.disabled = false; b.textContent = "Look"; }
  };
}

async function localSheet() {
  const { el, close } = sheet("Skills on this computer", `<p class="sk-lead2">The skills your agents keep (Claude Code, Codex and others), Claude Code's plug-ins and your other workspaces. Installing one copies it into this workspace.</p>
    <label class="sk-find sk-find-in">${icon("search")}<input type="search" placeholder="Filter" aria-label="Filter the skills found" title="Show only the skills with this word" autocomplete="off" spellcheck="false"></label><div class="sk-local"><p class="sk-empty">Looking…</p></div>`, { wide: true });
  let found;
  try { found = st.found || (st.found = (await call("/api/skills/local")).found); }
  catch (e) { $(".sk-local", el).innerHTML = `<p class="sk-empty">${esc(e.message)}</p>`; return; }
  const box = $(".sk-local", el), inp = $("input", el);
  const draw = () => {
    const q = inp.value.trim().toLowerCase();
    const rows = found.filter((x) => !q || `${x.name} ${x.description} ${x.where}`.toLowerCase().includes(q));
    if (!rows.length) { box.innerHTML = `<p class="sk-empty">${found.length ? "None has that word." : "No skills were found on this computer."}</p>`; return; }
    const groups = [...new Set(rows.map((x) => x.where))];
    box.innerHTML = groups.map((g) => `<h4>${esc(g)}</h4>${rows.filter((x) => x.where === g).map((x) => `<div class="sk-row">${avatar(x.name, 28)}<div><b>${esc(x.title)}</b><span>${esc(x.description || "No description")}</span></div>${x.exists ? `<span class="sk-here" title="A skill of this name is in this workspace">${icon("check")}Here</span>` : `<button class="icon-btn sm" data-p="${esc(x.path)}" title="See ${esc(x.title)}, then install it">Install</button>`}</div>`).join("")}`).join("");
    box.querySelectorAll("[data-p]").forEach((b) => (b.onclick = async () => {
      b.disabled = true;
      try { const j = await post("/api/skills/stage", { folder: b.dataset.p }); close(); confirmInstall(j); }
      catch (e) { toast(e.message, 4000); b.disabled = false; }
    }));
  };
  inp.oninput = draw; draw(); setTimeout(() => inp.focus());
}

/* What is about to come in, with the word on trust: nothing is installed until the person ticks it and says so. */
function confirmInstall(j) {
  const ok = j.skills.filter((s) => !s.problem), many = j.skills.length > 1;
  const title = many ? `Install skills from ${j.source.label}` : `Install ${j.skills[0].title}?`;
  const extra = note("install", ok.map((s) => s.name));
  const src = j.source.url ? `<a href="${esc(j.source.url)}" target="_blank" rel="noopener noreferrer" title="Look at it where it came from">${esc(j.source.label)}</a>` : esc(j.source.label);
  const { el, close } = sheet(title, `<p class="sk-from">${icon({ github: "git-branch", "skills.sh": "globe", file: "file-text", computer: "monitor" }[j.source.kind] || "folder")}From ${src}</p>
    <div class="sk-pick">${j.skills.map((s) => `<label class="sk-row ${s.problem ? "bad" : ""}">${many ? `<input type="checkbox" data-n="${esc(s.name)}" ${s.problem ? "disabled" : ok.length <= 3 ? "checked" : ""} title="Install ${esc(s.title)}">` : ""}${avatar(s.name, 28)}<div><b>${esc(s.title)}</b><span>${esc(s.problem || s.description || "No description: its SKILL.md doesn't say what it does.")}</span>
      <span class="sk-facts">${s.count} file${s.count === 1 ? "" : "s"}${s.scripts.length ? ` · <em title="${esc(s.scripts.join(", "))}">${icon("terminal")}${s.scripts.length} script${s.scripts.length === 1 ? "" : "s"} ${esc(SP.ai)} may run: ${esc(s.scripts.slice(0, 3).join(", "))}${s.scripts.length > 3 ? "…" : ""}</em>` : " · no scripts"}${s.exists ? ` · <em>a skill of this name is here: it will be replaced, and the old one kept</em>` : ""}</span></div>
      <button type="button" class="icon-btn sm ghost" data-read="${esc(s.name)}" title="Read its SKILL.md before you decide">Read it</button></label>`).join("")}</div>
    <div class="sk-warnbox">${icon("triangle-alert")}<div>${TRUST.map((t) => `<p>${esc(t)}</p>`).join("")}${extra ? `<p><b>${esc(extra)}</b></p>` : ""}</div></div>
    <label class="sk-agree"><input type="checkbox" data-a="agree" title="Say you trust where it comes from"><span>I trust ${esc(j.source.label)} and install ${many ? "these skills" : "this skill"} at my own risk</span></label>
    <div class="fb-foot"><span class="spacer"></span><button type="button" class="icon-btn sm ghost" data-a="x" title="Install nothing">Cancel</button><button type="button" class="icon-btn sm primary" data-a="go" title="Tick that you trust it first" disabled>Install</button></div>`, { wide: true });
  el.querySelectorAll('[data-a="x"]').forEach((b) => (b.onclick = close));
  const go = $('[data-a="go"]', el), agree = $('[data-a="agree"]', el);
  const chosen = () => (many ? [...el.querySelectorAll("input[data-n]:checked")].map((x) => x.dataset.n) : ok.map((s) => s.name));
  const sync = () => { const n = chosen().length; go.disabled = !agree.checked || !n; go.textContent = many && n > 1 ? `Install ${n}` : "Install"; go.title = !agree.checked ? "Tick that you trust it first" : n ? "Copy it into this workspace" : "Pick one first"; };
  el.querySelectorAll("input[type=checkbox]").forEach((c) => (c.onchange = sync)); sync();
  el.querySelectorAll("[data-read]").forEach((b) => (b.onclick = (e) => { e.preventDefault(); staged(j, j.skills.find((s) => s.name === b.dataset.read)); }));
  go.onclick = async () => {
    go.disabled = true; go.textContent = "Installing…";
    try {
      const names = chosen();
      const r = await post("/api/skills/install", { token: j.token, names, replace: true });
      close(); st.skills = r.skills; st.found = null;
      for (const k of Object.keys(st.repos)) st.repos[k].at = 0;
      if (r.installed.length) { st.tab = "installed"; st.q = ""; const f = st.sec && $(".sk-find input", st.sec); if (f) f.value = ""; }
      paint();
      toast(r.installed.length ? `Installed ${r.installed.length === 1 ? r.installed[0] : `${r.installed.length} skills`}. ${SP.Ai} reads ${r.installed.length === 1 ? "it" : "them"} from its next session` : `Nothing installed: ${r.skipped.map((x) => x.why).join("; ")}`, 4200);
    } catch (e) { toast(e.message, 4000); sync(); }
  };
}

/* A staged skill's SKILL.md, read from the server's copy before it is installed (never run, shown as text). */
async function staged(j, s) {
  // the staged files aren't served (they aren't the project's yet): the sheet shows what the manifest knows, and
  // the source's own page for the words
  const { el } = sheet(s.title, `<p class="sk-from">${esc(s.where && s.where !== "." ? s.where : j.source.label)}</p><p class="sk-lead2">${esc(s.description || "No description.")}</p>
    <h4>Files</h4><ul class="sk-files">${s.files.map((f) => `<li class="${s.scripts.includes(f) ? "run" : ""}">${s.scripts.includes(f) ? icon("terminal") : icon("file-text")}${esc(f)}</li>`).join("")}${s.count > s.files.length ? `<li>and ${s.count - s.files.length} more</li>` : ""}</ul>
    ${j.source.url ? `<p><a class="sk-link" href="${esc(j.source.url)}${s.where && s.where !== "." && !/\/tree\//.test(j.source.url) ? `/tree/HEAD/${esc(s.where)}` : ""}" target="_blank" rel="noopener noreferrer" title="Read it on GitHub">${icon("external-link")}Read it on GitHub</a></p>` : ""}`, { wide: true });
  return el;
}

/* An installed skill: what it says, its files, where it came from. */
async function detail(name) {
  let s;
  try { s = await call(`/api/skill/${encodeURIComponent(name)}`); } catch (e) { toast(e.message); return; }
  const body = String(s.text || "").replace(/^---[\s\S]*?\n---\n?/, "").trim();
  const { el, close } = sheet(s.title, `<div class="sk-dhead">${avatar(s.name, 44)}<div><p class="sk-lead2">${esc(s.description || "No description: its SKILL.md doesn't say what it does.")}</p><div class="sk-metas">${sourceLine(s)}${scriptsLine(s)}<span class="sk-meta" title="Where it is in this workspace">${icon("folder")}${esc(s.path)}</span></div><span class="sk-dwho"></span></div></div>
    <h4>What it tells ${esc(SP.ai)}</h4><pre class="sk-text">${esc(body || "(empty)")}</pre>
    <details class="sk-more"><summary title="Every file in the skill">${s.files.length} file${s.files.length === 1 ? "" : "s"}</summary><ul class="sk-files">${s.files.map((f) => `<li class="${s.scripts.includes(f.path) ? "run" : ""}">${icon(s.scripts.includes(f.path) ? "terminal" : "file-text")}${esc(f.path)}<span>${f.size < 1024 ? `${f.size} B` : `${Math.round(f.size / 1024)} KB`}</span></li>`).join("")}</ul></details>
    <div class="fb-foot">${s.builtin ? `<span class="fb-note">One of Spliced's own: ${esc(STATE[s.state] || "")}</span>` : `<button type="button" class="icon-btn sm ghost danger" data-a="rm" title="Take it out of this workspace (a copy is kept)">${icon("trash-2")}Remove</button>`}<span class="spacer"></span>
      ${SP.allows("finder") ? `<button type="button" class="icon-btn sm ghost" data-a="finder" title="Show its folder in Finder">${icon("folder-open")}Show in Finder</button>` : ""}<button type="button" class="icon-btn sm" data-a="x" title="Close (Esc)">Done</button></div>`, { wide: true });
  el.querySelectorAll('[data-a="x"]').forEach((b) => (b.onclick = close));
  const who = SP.who?.({ kind: "skill", id: s.name, where: "page" });
  if (who) $(".sk-dwho", el).append(who);
  $('[data-a="finder"]', el)?.addEventListener("click", () => reveal(s.path));
  $('[data-a="rm"]', el)?.addEventListener("click", () => remove(s, close));
}

/* ---------- making one with the person's AI ---------- */
function prompt(what) {
  return `Make a new skill for this workspace with me. A skill is a folder in .claude/skills/<name>/ with a SKILL.md: at its top, between --- lines, a name (lower case words joined by dashes) and a description (what it does and when to use it, in one or two sentences: it is the line you read to decide whether to use it), then the instructions themselves.

What I want it to do: ${what.trim() || "(ask me)"}

First ask me what you need to know: when it should be used, what good looks like, an example or two. Then write it short and plain, in the words I would use, with only the files it needs (no scripts unless I ask for one). Show it to me when it's written, and change it until I'm happy.`;
}

function create() {
  const own = SP.slots("job.ai").map((fn) => { try { return fn({ job: null, type: "skill", title: "A new skill", prompt: "(a new skill)" }); } catch { return null; } }).find((a) => a && a.label);
  const { el, close } = sheet("Create a skill", `<p class="sk-lead2">Say what ${esc(SP.ai)} should know or do, in your own words. ${esc(SP.Ai)} asks what it needs, writes the skill into this workspace and shows it to you.</p>
    <textarea placeholder="For example: write every film's captions in our voice: short, warm, never an exclamation mark" aria-label="What the skill should do" title="What the skill should do, in your own words"></textarea>
    <p class="fb-note">Or write one yourself: a folder in .claude/skills with a SKILL.md. It shows up here.</p>
    <div class="fb-foot"><span class="spacer"></span><button type="button" class="icon-btn sm ghost" data-a="x" title="Make nothing">Cancel</button>
    <button type="button" class="icon-btn sm primary" data-a="go" title="${own ? `Hand it to ${esc(SP.ai)}` : `Copy what to say to ${esc(SP.ai)}`}">${own ? `${icon("message-square")}Make it with ${esc(SP.ai)}` : `${icon("copy")}Copy for ${esc(SP.ai)}`}</button></div>`);
  el.querySelectorAll('[data-a="x"]').forEach((b) => (b.onclick = close));
  const ta = $("textarea", el); setTimeout(() => ta.focus());
  $('[data-a="go"]', el).onclick = () => {
    const p = prompt(ta.value);
    const a = SP.slots("job.ai").map((fn) => { try { return fn({ job: null, type: "skill", title: "A new skill", prompt: p }); } catch { return null; } }).find((x) => x && typeof x.run === "function");
    close();
    if (a) a.run();
    else { navigator.clipboard?.writeText(p); toast(`Copied: paste it to ${SP.ai}. The skill shows up here once it is written`, 4200); }
  };
}

function trustSheet() {
  sheet("Installing skills safely", `<div class="sk-warnbox">${icon("triangle-alert")}<div>${TRUST.map((t) => `<p>${esc(t)}</p>`).join("")}</div></div>
    <p class="sk-lead2">Before you install one: look at who published it and how long they have, read its SKILL.md, and look at any script it brings. Spliced shows you all of that first, and keeps a copy of anything it removes or replaces in .cache/skills-removed.</p>`);
}

// The palette: straight to the section, and its two ways in
CR.command?.({ id: "skills.open", title: "Skills", hint: "The skills in this workspace: import, discover or create one", group: "App", run: () => (location.hash = "#/settings?sec=skills") });
CR.command?.({ id: "skills.create", title: "Create a skill", hint: `Describe it, and your AI writes it with you`, group: "App", run: () => create() });
CR.command?.({ id: "skills.import", title: "Import a skill from GitHub", hint: "A repository, a folder in one, or a skills.sh page", group: "App", run: () => githubSheet() });

return { render, create, reload: load };
})();
