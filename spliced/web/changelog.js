/* What's new: the version of Spliced that is running, and the list of what changed, newest first.

   The list is web/changelog.md, written for the person using the app: a `## ` title, the date on the next line,
   one line in *italics*, then paragraphs and at most a picture. This file reads it, shows it in a sheet that
   scrolls, and remembers the newest entry seen in this browser, so the Settings icon can say "there is news".

   An installed plug-in may bring a list of its own in the same format (plugins.py, CHANGELOG; read from
   /api/changelogs). Then the two are one list, newest first, each entry labelled with where it comes from; the
   entries of Spliced's the plug-in leaves out are not shown, and "news" counts both.

   What opens is short: the newest few (LATEST) of the entries worth a person's time, named at the top of each list
   (<!-- highlights ... -->). Only those are "news". See every update, at its foot, turns it into the whole list, each
   release a heading ("Spliced 1.6.0"), with a filter by where when there is a plug-in. */
window.Changelog = (() => {
"use strict";
const $ = (s, el = document) => el.querySelector(s);
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const h = (html) => { const t = document.createElement("template"); t.innerHTML = html.trim(); return t.content.firstElementChild; };
const SEEN = "cr.changelogSeen";
const LATEST = 5;   // how many entries What's new opens with
let logs = null, sheet = null;   // [{src, name, all, entries, leave}]: Spliced's ("" ) first, then each plug-in's

const inline = (s) => esc(s).replace(/`([^`]+)`/g, "<code>$1</code>").replace(/\*\*([^*]+)\*\*/g, "<b>$1</b>");

/** An entry's id: its title in lower case, words joined by "-" (plugins.entry_id makes the same). */
const entryId = (title) => String(title).toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-+|-+$/g, "");

/** changelog.md -> [{title, date, lead, body: [html], image: {src, alt}?, version, release, id, key}], newest first
    as written. release is {version, date} on the newest entry of each release: where its heading goes. */
const MARK = /^<!-- release (\d+\.\d+\.\d+) (\d{4}-\d{2}-\d{2}) -->\s*$/m;
/* The entries What's new opens with, by title (or id), one a line, in a comment above the first entry. In one place and
   not beside each entry, because others read this file too (the website, an older Spliced) and would show the mark. null: a
   list that names none, such as a plug-in's from before there were any: every entry of it counts. */
const HIGHLIGHTS = /^<!-- highlights\s*\n([\s\S]*?)-->/m;
function highlights(md) {
  const m = md.split(/^## /m)[0].match(HIGHLIGHTS);
  return m ? new Set(m[1].split("\n").map(entryId).filter(Boolean)) : null;
}
function parse(md) {
  const out = [], parts = md.split(/^## /m), picked = highlights(md);
  // A release is marked above the entries it contains (scripts/release.py). Entries above the first mark are in
  // this build but in no release yet: their version is "".
  const top = parts[0].match(MARK);
  let version = top?.[1] || "", begins = top ? { version: top[1], date: top[2] } : null;
  for (const raw of parts.slice(1)) {
    const next = raw.match(MARK), part = raw.replace(MARK, "");
    const lines = part.split("\n");
    const e = { title: lines[0].trim(), date: "", lead: "", body: [], image: null, version, release: begins };
    begins = next ? { version: next[1], date: next[2] } : null;
    if (next) version = next[1];
    const blocks = lines.slice(1).join("\n").split(/\n\s*\n/).map((b) => b.trim()).filter(Boolean);
    for (const b of blocks) {
      const first = b.split("\n");
      if (!e.date && /^\d{4}-\d{2}-\d{2}/.test(first[0])) {   // the date line, with the one-line summary right under it
        e.date = first[0].slice(0, 10);
        const lead = first.slice(1).join(" ").trim().match(/^\*(.+)\*$/);
        if (lead) e.lead = lead[1];
        continue;
      }
      const img = b.match(/^!\[([^\]]*)\]\(([\w./-]+)\)$/);
      if (img) { e.image = { alt: img[1], src: img[2] }; continue; }
      const lead = b.replace(/\n/g, " ").match(/^\*([^*].*)\*$/);
      if (lead && !e.lead && !e.body.length) { e.lead = lead[1]; continue; }
      e.body.push(inline(b.replace(/\n/g, " ")));
    }
    e.key = `${e.date} ${e.title}`;
    e.id = entryId(e.title);
    e.highlight = !picked || picked.has(e.id);
    out.push(e);
  }
  return out;
}

/** Spliced's list and each plug-in's, read once. */
async function load() {
  if (logs) return logs;
  const own = fetch("changelog.md", { cache: "no-store" }).then((r) => (r.ok ? r.text() : "")).catch(() => "");
  const more = fetch("/api/changelogs", { cache: "no-store" }).then((r) => (r.ok ? r.json() : {})).catch(() => ({}));
  const [md, extra] = await Promise.all([own, more]);
  const theirs = (Array.isArray(extra?.changelogs) ? extra.changelogs : []).filter((c) => c && c.plugin && typeof c.text === "string");
  const leave = new Set(theirs.flatMap((c) => (Array.isArray(c.leaves_out) ? c.leaves_out : [])));
  logs = [{ src: "", name: "Spliced", all: parse(md), leave }, ...theirs.map((c) => ({ src: String(c.plugin), name: String(c.name || c.plugin), all: parse(c.text), leave: new Set() }))];
  for (const l of logs) {
    // An entry left out takes nothing with it: when it was the newest of a release, the next one shown begins it.
    let carry = null;
    l.entries = [];
    for (const e of l.all) {
      e.src = l.src; e.from = l.name;
      if (l.leave.has(e.id)) { carry = e.release || carry; continue; }
      if (carry && !e.release && e.version === carry.version) e.release = carry;
      carry = null;
      l.entries.push(e);
    }
    l.released = l.entries.some((e) => e.version);   // before a log's first release there are no versions to show
  }
  return logs;
}

const seenKey = (src) => (src ? `${SEEN}.${src}` : SEEN);
/** The entries of a log newer than the one last seen in this browser (all of them, the first time). */
function fresh(l) {
  const seen = localStorage.getItem(seenKey(l.src)), i = l.all.findIndex((e) => e.key === seen);
  return new Set((i < 0 ? l.all : l.all.slice(0, i)).filter((e) => !l.leave.has(e.id)));
}

/** How many of the entries What's new opens with are newer than the one last seen. */
async function unseen() {
  const ls = await load(), isNew = new Set(ls.flatMap((l) => [...fresh(l)]));
  return latest(ls).filter((e) => isNew.has(e)).length;
}

/** The lists as one, newest first: each keeps its own order, and on the same day Spliced's come first. */
function merged(ls) {
  const at = ls.map(() => 0), out = [];
  for (;;) {
    let best = -1;
    ls.forEach((l, i) => { const e = l.entries[at[i]]; if (e && (best < 0 || e.date > ls[best].entries[at[best]].date)) best = i; });
    if (best < 0) return out;
    out.push(ls[best].entries[at[best]++]);
  }
}

/** What the sheet opens with: the newest highlights of every list. */
const latest = (ls) => merged(ls).filter((e) => e.highlight).slice(0, LATEST);

const pretty = (d) => { const t = new Date(d + "T12:00:00"); return isNaN(t) ? d : t.toLocaleDateString(undefined, { day: "numeric", month: "short", year: "numeric" }); };
/** The version as Settings shows it: "0.3.0", and the build when the app runs from a checkout. */
const version = () => (window.SPLICED?.version || "") + (window.SPLICED?.build ? ` · build ${window.SPLICED.build}` : "");
/** What is running, the first thing said where the app names its version: {name: "Acme Films 2.1.0", on: "on Spliced 0.3.0"}
    where a plug-in makes a product of Spliced (plugins.py PRODUCT), else {name: "Spliced 0.3.0", on: ""}. Text: escape it. */
const running = () => { const p = window.SPLICED?.product, own = `Spliced ${version()}`.trim(); return p ? { name: `${p.name} ${p.version}`, on: `on ${own}` } : { name: own, on: "" }; };

async function open() {
  if (sheet) return;
  // "New" marks what arrived since you last looked. The first time there is no "last", so nothing is marked.
  const ls = await load(), many = ls.length > 1;
  const isNew = localStorage.getItem(SEEN) ? new Set(ls.flatMap((l) => [...fresh(l)])) : new Set();
  const every = merged(ls), short = latest(ls), released = new Map(ls.map((l) => [l.src, l.released]));
  const where = (e) => (many ? ` data-src="${esc(e.src)}"` : "");
  const pill = (e) => !released.get(e.src) ? "" : `<span class="cl-v" title="${e.version ? `Arrived in ${esc(e.from)} ${esc(e.version)}` : `In this build, and in the next release${many ? ` of ${esc(e.from)}` : ""}`}">${e.version ? esc(e.version) : "Next release"}</span>`;
  const entry = (e, all) => `${all && many && e.release ? `<div class="cl-rel"${where(e)}><h4>${esc(e.from)} ${esc(e.release.version)}</h4><time datetime="${esc(e.release.date)}" title="When ${esc(e.from)} ${esc(e.release.version)} was released">${esc(pretty(e.release.date))}</time></div>` : ""}<article class="cl-entry"${where(e)}>
      <header><h3>${esc(e.title)}${isNew.has(e) ? `<span class="cl-new">New</span>` : ""}</h3>${many ? `<span class="cl-src" title="A change to ${esc(e.from)}">${esc(e.from)}</span>` : ""}${pill(e)}<time datetime="${esc(e.date)}">${esc(pretty(e.date))}</time></header>
      ${e.lead ? `<p class="cl-lead">${inline(e.lead)}</p>` : ""}${e.body.map((p) => `<p>${p}</p>`).join("")}
      ${e.image ? `<figure><img loading="lazy" alt="${esc(e.image.alt)}" src="${esc(e.image.src)}"></figure>` : ""}</article>`;
  sheet = h(`<div class="imp-scrim cl"><div class="imp-sheet cl-sheet" role="dialog" aria-label="What's new in Spliced">
    <div class="imp-head cl-head"><button class="icon-btn ghost sm sq cl-back" data-a="latest" title="Back to the latest" aria-label="Back to the latest" hidden>${window.icon("chevron-left")}</button><h2>What's new</h2><span class="cl-ver">${running().on ? `<b title="The version of the app you have">${esc(running().name)}</b> <span title="The version of Spliced it is built on">${esc(running().on)}</span>` : esc(running().name)}</span>${many ? `<div class="seg quiet cl-only" role="group" aria-label="Show" hidden>${
      [["*", "All", "Everything, newest first"], ...ls.map((l) => [l.src, l.name, `Only what is new in ${l.name}`])].map(([v, label, title], i) => `<button data-v="${esc(v)}" class="${i ? "" : "on"}" title="${esc(title)}">${esc(label)}</button>`).join("")}</div>` : ""}<button class="icon-btn ghost sm sq" data-a="x" title="Close (Esc)">${window.icon("x")}</button></div>
    <div class="cl-list" tabindex="-1"></div></div></div>`);
  const box = $(".cl-list", sheet);
  const draw = (all) => {
    const list = all ? every : short;
    box.innerHTML = list.map((e) => entry(e, all)).join("") || (every.length ? "" : `<p class="cl-lead">The list of changes couldn't be read.</p>`);
    if (!all && every.length > short.length) box.append(h(`<button type="button" class="cl-every" data-a="every" title="The whole list of changes, small ones too, newest first">See every update${window.icon("chevron-right")}</button>`));
    $('[data-a="every"]', box)?.addEventListener("click", () => { draw(true); box.focus(); });
    // the whole list has its filter (back at All) and, in the header, the way back to the short one
    const only = $(".cl-only", sheet); if (only) only.hidden = !all;
    sheet.querySelectorAll(".cl-only button").forEach((x, i) => x.classList.toggle("on", !i));
    $(".cl-back", sheet).hidden = !all;
    box.scrollTop = 0;
  };
  $(".cl-back", sheet).onclick = () => { draw(false); box.focus(); };
  draw(false);
  if (many) $(".cl-only", sheet).onclick = (ev) => {
    const b = ev.target.closest("button[data-v]");
    if (!b) return;
    sheet.querySelectorAll(".cl-only button").forEach((x) => x.classList.toggle("on", x === b));
    sheet.querySelectorAll(".cl-list [data-src]").forEach((x) => { x.hidden = b.dataset.v !== "*" && x.dataset.src !== b.dataset.v; });
    $(".cl-list", sheet).scrollTop = 0;
  };
  document.body.append(sheet);
  requestAnimationFrame(() => sheet?.classList.add("in"));
  const close = () => { const s = sheet; sheet = null; s.classList.remove("in"); setTimeout(() => s.remove(), 180); };
  $('[data-a="x"]', sheet).onclick = close;
  sheet.addEventListener("mousedown", (e) => { if (e.target === sheet) close(); });
  sheet.tabIndex = -1;
  sheet.addEventListener("keydown", (e) => { if (e.key === "Escape") { e.stopPropagation(); close(); } });
  sheet.focus();
  for (const l of ls) if (l.all.length) localStorage.setItem(seenKey(l.src), l.all[0].key);   // opening it is seeing it
  document.dispatchEvent(new CustomEvent("spliced:changelog-seen"));
}

return { open, unseen, version, running, parse, entryId, first: () => !localStorage.getItem(SEEN) };
})();
