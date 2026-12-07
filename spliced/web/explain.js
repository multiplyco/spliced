/* A view's explainer: a "?" in the view's heading (the film screen's at the foot of its rail) opens a few lines about
   what the view is for and the two or three things to try. A volt dot sits on it until it has been opened once. It
   never opens by itself, unless Settings, Help says to the first time a view is opened.

   The words are written for someone who has never edited a film: no jargon that isn't in the glossary, and a
   film word is marked with SP.term so its meaning is one hover away.

   A short loop can sit beside the words: when the app ships web/explainers/<key>.mp4 the server names it in
   SPLICED.explainers and it plays, silent and looping. None ships yet.

   Views don't call this (the film screen draws its own rail, so it asks for the button). It watches the main area
   and puts the "?" in whatever heading the view drew, so a new view needs only an entry in VIEWS. */
window.Explain = (() => {
"use strict";
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const h = (html) => { const t = document.createElement("template"); t.innerHTML = html.trim(); return t.content.firstElementChild; };
const SEEN = "cr.explained", FIRST = "cr.explainFirst";
const T = (k, text) => (window.SP?.term ? SP.term(k, text) : esc(text || k));
const K = (k) => `<kbd>${esc(k)}</kbd>`;

// key -> [title, the lines]. Lines are functions so the film words and the AI's name are filled in when shown.
const VIEWS = {
  scenes: ["This is your library", () => [
    `Every ${T("scene")} from the films you have added, and the pictures and clips you uploaded.`,
    `Move the pointer across a card to run through it. Click one to open it: it plays just that scene, and says what is on screen, how it moves and how to recreate it.`,
    `The pictures button on a card saves it to a collection, and <b>⋯</b> keeps it as a favourite or borrows it for your ${T("board")}. <b>Filter</b> narrows by any ${T("tag")}. In an open scene, ${K("N")} writes your own note on it, and the note goes into the brief you copy.`,
    `Under Library in the sidebar are the films the scenes come from, their moves and styles, the frames you saved, and your collections.`]],
  collection: ["A collection is a mood board", () => [
    `A ${T("collection")} gathers the ${T("scene", "scenes")} that share a look, a client or a mood, like pinning pictures to a board. A scene can be in as many collections as you like.`,
    `Save one with the pictures button on its card, by dragging the card onto a collection in the sidebar, or with ${K("S")} in an open scene.`,
    `<b>Copy for ${esc(SP.ai)}</b> in the menu hands the collection over as the look to aim for in your next film.`]],
  boards: ["Boards are your films' scripts", () => [
    `A ${T("board")} is one film, written down: the scenes it borrows, in order, each with its words and its length.`,
    `Start one with <b>New board</b>, or ask ${esc(SP.ai)} to put one together from a sentence about what the film should say.`]],
  board: ["This board is a script", () => [
    `Each row is a ${T("beat")}: the scene it borrows, the words on screen, the line that is spoken, and how many seconds it lasts. The running time adds them up.`,
    `Drag a row to reorder. Type straight into any field; ${esc(SP.ai)} can edit the same board while you watch.`,
    `<b>Copy build prompt</b> hands the script to ${esc(SP.ai)} to build. <b>Start film</b> turns it into a film in production, which you then follow in Studio.`]],
  build: ["Every film you are making", () => [
    `Open one to watch it, leave notes and see what changed. The line under each film says where it is.`]],
  "build-film": ["Your film, beside what it borrows from", () => [
    `Your film plays in the middle. When a scene borrows from a film in the Library, that ${T("reference")} plays beside it, in step, so you can compare.`,
    `Click the picture to leave a note right there. It is saved on the film at once, so ${esc(SP.ai)} sees it, fixes it and says what changed.`,
    `The rail on the left has the words, assets, music and profile, then the notes, every version and Controls: speed, loop, what you hear and the keys.`]],
  assets: ["Everything your films are made of", () => [
    `Every still, clip and sound across your films and profiles, grouped by where it comes from, with what made each one and whether it is used.`,
    `The search also looks in free footage libraries. <b>Add</b> pulls a clip or photo into a film and writes down its author and licence.`,
    `Prompts, models and credits show when the film's <code>assets.json</code> records them. Files come from <code>remotion/public/films/</code>, <code>videos/*/assets/</code>, the project's folders, <code>music/</code> and each profile's <code>sources/</code>.`]],
  profiles: ["The looks your films are made in", () => [
    `A ${T("profile")} is a look: your company's own, or one you want to try. It keeps a palette, a typeface, its motion, the scenes that show it and your own words, and ${esc(SP.ai)} adds the rules it learns on every film.`,
    `Briefs start in the default profile. Each brief you copy can choose another, or <b>No profile</b> to copy the reference as it is.`,
    `Start one with <b>New profile</b>, or from a film you like: its page has <b>Make a profile from this film</b>.`]],
};

// a view's entry: the app's own, or a plug-in view's `explain` (SP.view): [title, [lines]], its lines as written
const entry = (key) => VIEWS[key] || (() => {
  const x = window.SP?.viewOf?.(key)?.explain;
  return Array.isArray(x) && x[0] && Array.isArray(x[1]) ? [String(x[0]), () => x[1].map(String)] : null;
})();
const read = () => { try { return new Set(JSON.parse(localStorage.getItem(SEEN) || "[]")); } catch { return new Set(); } };
const label = (key) => (key === "build-film" ? "How this screen works" : "What this view is for");

function button(key) {
  const el = h(`<button type="button" class="icon-btn ghost sm sq help-btn ${read().has(key) ? "" : "is-new"}" data-help="${esc(key)}" title="${label(key)}" aria-label="${label(key)}">${window.icon("circle-help")}</button>`);
  el.onclick = () => (pop?.anchor === el ? close() : open(el, key));
  return el;
}

let pop = null;
function close() { if (!pop) return; pop.off(); pop.el.remove(); pop.anchor.classList.remove("is-open"); pop = null; }
function open(anchor, key) {
  close();
  const [title, lines] = entry(key), loop = window.SPLICED?.explainers?.[key];
  const el = h(`<div class="explain" role="dialog" data-key="${esc(key)}" aria-label="${label(key)}">
    ${loop ? `<video class="ex-loop" autoplay muted loop playsinline preload="metadata" src="${esc(loop)}"></video>` : ""}
    <b>${esc(title)}</b>${lines().map((l) => `<p>${l}</p>`).join("")}<button type="button" class="linkish" data-a="ok" title="Close this explainer">Got it</button></div>`);
  document.body.append(el);
  const r = anchor.getBoundingClientRect(), w = el.offsetWidth, hh = el.offsetHeight;
  el.style.left = `${Math.max(8, Math.min(r.left + w > innerWidth - 8 ? r.right - w : r.left, innerWidth - w - 8))}px`;
  el.style.top = `${Math.max(8, r.bottom + 8 + hh < innerHeight ? r.bottom + 8 : r.top - hh - 8)}px`;
  const s = read(); s.add(key); localStorage.setItem(SEEN, JSON.stringify([...s]));
  anchor.classList.remove("is-new"); anchor.classList.add("is-open");
  const out = (e) => { if (!el.contains(e.target) && !anchor.contains(e.target)) close(); };
  const keyd = (e) => { if (e.key === "Escape") { e.stopPropagation(); e.preventDefault(); close(); } };
  document.addEventListener("mousedown", out, true); document.addEventListener("keydown", keyd, true);
  pop = { el, anchor, off: () => { document.removeEventListener("mousedown", out, true); document.removeEventListener("keydown", keyd, true); } };
  el.querySelector('[data-a="ok"]').onclick = close;
}
/* Settings, Help: each view explains itself the first time it opens */
function first(btn) { if (localStorage.getItem(FIRST) === "1" && btn.classList.contains("is-new")) setTimeout(() => { if (btn.isConnected && btn.classList.contains("is-new")) open(btn, btn.dataset.help); }, 300); }

// which explainer the address asks for; null while a scene is open over a view (leave what is there alone)
function keyOf() {
  const parts = location.hash.replace(/^#\/?/, "").split("?")[0].split("/").filter(Boolean), v = parts[0] || "scenes";
  if (v === "scene") return null;
  if (v === "scenes" && new URLSearchParams(location.hash.split("?")[1] || "").get("collection")) return "collection";
  if (v === "boards") return parts[1] ? "board" : "boards";
  if (v === "studio") return parts[1] ? "build-film" : "build";
  if (v === "profiles") return parts[1] ? null : "profiles";
  if (window.SP?.viewOf?.(v)) return parts[1] ? null : v;   // a plug-in's view: its explainer on its first page
  return v;
}

function place() {
  const main = document.getElementById("main"), key = keyOf();
  if (!main || key === null || key === "build-film") return;
  const head = main.querySelector(".view-head");
  if (!head || !entry(key)) return;
  const have = head.querySelector(".help-btn");
  if (have?.dataset.help === key) return;
  have?.remove();
  const b = button(key); head.append(b); first(b);
}

function start() {
  const main = document.getElementById("main");
  if (!main) return;
  new MutationObserver(place).observe(main, { childList: true });
  addEventListener("hashchange", () => { close(); place(); });
  place();
}
if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", start); else start();

/** Open this view's explainer (⌘K, "About this view"). */
function show() { const key = keyOf(), b = document.querySelector(`#main .help-btn[data-help="${key}"]`); if (!b) return false; open(b, key); return true; }

return { button, first, show, close, has: () => !!entry(keyOf()), VIEWS };
})();
