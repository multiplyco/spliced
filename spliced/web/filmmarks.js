/* Marks on the film on screen: moments on its tracks and spots on its picture that a plug-in shows (SP.filmMarks).
   Here: who has marks, what is taken of them, and how they are drawn. filmview.js says when, and where the film is.
   With nobody's marks nothing here touches the page. What a mark says is written as text, never as HTML.

   SP.filmMarks({id, label, marks(film), open(id)}) -> {refresh(), show(id or null), remove()}
     id: lower case letters and dashes; the same id again takes the earlier one's place. label: its row's name.
     marks(film) -> [{id, t, end, x, y, text, title, dim}], id at most 200 characters, film as SP.film.current() gives it. Asked when a film is drawn
     and on refresh(), never on each frame. t and end in seconds; x and y, both from 0 to 1, a spot on the picture;
     text at most 2 characters; title what it is, for the tooltip and a screen reader; dim: true drawn fainter.
     open(id): the person chose that mark. The film has stopped and is at its moment.
     show(id): keeps that mark's spot on the picture and its place on the row lit, wherever the playhead is; null lets go. */
window.FilmMarks = (() => {
const MAX = 500, NEAR = 0.6;   // marks drawn of one source; seconds around its moment that a spot shows
const SOURCES = [];
let revs = 0;
const api = { changed: null };   // changed(source, ask): filmview.js draws again, asking that source first when ask is true

const num = (v) => typeof v === "number" && Number.isFinite(v);
const part = (v) => num(v) && v >= 0 && v <= 1;
const words = (v, n) => Array.from(String(v ?? "").slice(0, n * 4).replace(/[\u0000-\u001f\u007f]+/g, " ").trim()).slice(0, n).join("");
const clock = (t) => `${Math.floor(t / 60)}:${String(Math.floor(t % 60)).padStart(2, "0")}`;

/** What is taken of a source's list: marks in the film, each with an id of its own. The others are left out. */
function clean(list, dur) {
  if (list == null) return [];
  if (!Array.isArray(list)) throw new TypeError("marks(film) returns a list");
  const out = [], seen = new Set();
  for (const m of list) {
    if (out.length >= MAX) break;
    if (!m || typeof m !== "object") continue;
    const { id, t, end, x, y } = m, key = typeof id === "string" || num(id) ? String(id) : "";
    if (!key || key.length > 200 || seen.has(key) || !num(t) || t < 0 || t > dur) continue;
    if (end != null && !(num(end) && end >= t)) continue;
    const spot = x != null || y != null;
    if (spot && !(part(x) && part(y))) continue;
    seen.add(key);
    out.push({ id, key, t, ...(end > t ? { end } : {}), ...(spot ? { x, y } : {}), text: words(m.text, 2), title: words(m.title, 300), dim: !!m.dim });
  }
  return out;
}

/** Ask for the marks of the film on screen: every source's, or only one's. */
function ask(film, dur, only = null) {
  if (!film) return;
  for (const s of SOURCES.slice()) {
    if ((only && s !== only) || s.asking) continue;
    if (s.film !== film.slug) { s.film = film.slug; s.shown = null; }
    s.asking = true; s.rev = ++revs;
    try { s.list = clean(s.marks(film), dur); }
    catch (e) {
      s.list = [];
      if (!s.told) { s.told = true; console.error(`SP.filmMarks: ${s.id}'s marks couldn't be read:`, e); }
    } finally { s.asking = false; }
  }
}

function button(s, m, cls, go) {
  const b = document.createElement("button"), says = m.title || m.text;
  b.type = "button";
  b.className = `${cls}${m.text ? "" : " dot"}${m.dim ? " dim" : ""}${s.shown === m.key ? " on" : ""}`;
  b.dataset.src = s.id; b.dataset.id = m.key;
  if (says) b.title = says;
  b.setAttribute("aria-label", `${s.label}${says ? `: ${says}` : ""}, at ${clock(m.t)}`);
  const t = document.createElement("span"); t.textContent = m.text; b.append(t);
  b.onpointerdown = (e) => e.stopPropagation();   // (or the tracks take the press, to move the playhead)
  b.onkeydown = (e) => { if (e.key === "Enter" || e.key === " ") e.stopPropagation(); };   // (or Space plays the film)
  b.onclick = (e) => { e.stopPropagation(); go(s, m); };
  return b;
}
/** Draw again without taking the keyboard from the mark that had it. */
function keepFocus(box, redraw) {
  const a = document.activeElement, had = a && box.contains(a) && a.dataset?.src ? [a.dataset.src, a.dataset.id, a.className.split(" ")[0]] : null;
  redraw();
  if (had) for (const b of box.querySelectorAll(`.${had[2]}`)) if (b.dataset.src === had[0] && b.dataset.id === had[1]) { b.focus({ preventScroll: true }); return; }
}

/** The tracks: a row for each source with marks in the film, under the notes' row (pins). rows: the tracks' own heights. */
function lanes({ trk, labels, under, pins, rows, dur, go }) {
  const mine = SOURCES.map((s) => [s, s.list.filter((m) => m.t <= dur)]).filter(([, l]) => l.length);
  if (!mine.length && !under.classList.contains("marks")) return;
  keepFocus(trk, () => {
    for (const e of [...trk.querySelectorAll(".fv-mkrow"), ...labels.querySelectorAll(".fv-mk-l")]) e.remove();
    let after = pins, name = labels.children[1];
    for (const [s, list] of mine) {
      const row = document.createElement("div"); row.className = "fv-mkrow"; row.dataset.src = s.id;
      for (const m of list) {
        const end = Math.min(m.end ?? m.t, dur), b = button(s, m, "fv-mk", go), at = (m.t / dur) * 100;
        if (end > m.t) { b.classList.add("range"); b.style.left = `${at}%`; b.style.width = `${((end - m.t) / dur) * 100}%`; }
        else b.style.left = `clamp(7px, ${at}%, 100% - 7px)`;
        row.append(b);
      }
      after.after(row); after = row;
      const l = document.createElement("span"); l.className = "fv-mk-l"; l.textContent = s.label; l.title = s.label;
      name.after(l); name = l;
    }
    const heights = rows.replace("22px 14px", `22px 14px${" 14px".repeat(mine.length)}`);
    trk.style.gridTemplateRows = heights; labels.style.gridTemplateRows = heights;
    under.classList.toggle("marks", mine.length > 0);
    if (mine.length) under.style.setProperty("--fv-marks", String(mine.length)); else under.style.removeProperty("--fv-marks");
  });
}

/** The marks whose spot is on the picture at t. */
const near = (t) => SOURCES.flatMap((s) => s.list.filter((m) => m.x != null && (s.shown === m.key || Math.abs(t - m.t) <= NEAR + 1e-6 || (m.end != null && t >= m.t && t <= m.end))).map((m) => [s, m]));
/** The picture: called on each frame, draws only when what shows has changed. notes: the notes' own spots, which stay on top. */
function spots(frame, notes, t, go) {
  let box = frame.querySelector(".fv-mkspots");
  if (!box && !SOURCES.length) return;
  const now = t == null ? [] : near(t);
  if (!now.length) { box?.remove(); return; }
  const key = now.map(([s, m]) => `${s.rev} ${m.key}${s.shown === m.key ? " on" : ""}`).join("\n");
  if (!box) { box = document.createElement("div"); box.className = "fv-mkspots"; notes.before(box); }
  if (box.dataset.k === key) return;
  box.dataset.k = key;
  keepFocus(box, () => {
    box.replaceChildren(...now.map(([s, m]) => { const b = button(s, m, "fv-mkspot", go); b.style.left = `${m.x * 100}%`; b.style.top = `${m.y * 100}%`; return b; }));
  });
}

/** The person chose a mark: whose it is hears which. */
function open(s, m) { try { s.open?.(m.id); } catch (e) { console.error(e); } }

SP.filmMarks = (spec = {}) => {
  if (!/^[a-z][a-z-]{0,23}$/.test(String(spec.id || "")) || !spec.label || typeof spec.marks !== "function") {
    console.error(`SP.filmMarks: ${JSON.stringify(spec.id)} can't show marks (an id of lower case letters and dashes, a label, and marks)`);
    return null;
  }
  const s = { id: spec.id, label: words(spec.label, 40), marks: (film) => spec.marks(film), open: typeof spec.open === "function" ? (id) => spec.open(id) : null,
    list: [], shown: null, film: null, rev: 0, told: false, asking: false };
  const i = SOURCES.findIndex((x) => x.id === s.id);
  if (i < 0) SOURCES.push(s); else SOURCES[i] = s;
  const here = () => SOURCES.includes(s);   // (one whose place another took does nothing more)
  api.changed?.(s, true);
  return {
    refresh() { if (here() && !s.asking) api.changed?.(s, true); },
    show(id = null) { if (here()) { s.shown = id == null ? null : String(id); if (!s.asking) api.changed?.(s, false); } },
    remove() { if (here()) { SOURCES.splice(SOURCES.indexOf(s), 1); api.changed?.(s, false); } },
  };
};

return Object.assign(api, { clean, ask, lanes, spots, near, open });
})();
