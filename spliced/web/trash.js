/* The workspace's trash (trash.py): everything deleted is kept there until the person empties it. Settings, Trash
   (#/settings?sec=trash) lists it, and whatever deletes something says so with Undo:

     Trash.said("Acme launch", id)   a toast that it is in the trash, with Undo
     Trash.restore(id)               put one thing back; says what happened. True when it is back
     Trash.render(section)           Settings' section */
window.Trash = (() => {
"use strict";
const $ = (s, el = document) => el.querySelector(s);
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const h = (html) => { const t = document.createElement("template"); t.innerHTML = html.trim(); return t.content.firstElementChild; };
const icon = (n) => window.icon(n);
const ICONS = { film: "film", board: "clapperboard", collection: "images", upload: "image", reference: "library-big", profile: "palette", skill: "sparkles", boards: "clapperboard", uploads: "image", replaced: "file-text", values: "settings" };
const cap = (s) => s.charAt(0).toUpperCase() + s.slice(1);
const size = (n) => (n >= 1e9 ? `${(n / 1e9).toFixed(1)} GB` : n >= 1e5 ? `${(n / 1e6).toFixed(1)} MB` : `${Math.max(1, Math.round(n / 1e3))} KB`);
const things = (n) => `${n} thing${n === 1 ? "" : "s"}`;

let shown = null;   // Settings' section while it is on the page

function when(at) {
  const d = new Date(at), days = Math.round((new Date().setHours(0, 0, 0, 0) - new Date(d).setHours(0, 0, 0, 0)) / 864e5);
  const t = d.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
  return days === 0 ? `today ${t}` : days === 1 ? `yesterday ${t}` : d.toLocaleDateString([], { day: "numeric", month: "short", year: "numeric" });
}
const who = (by) => (by && by !== "browser" && by !== "someone" && by !== "command line" ? ` by ${esc(SP.whoName(by))}` : "");

async function call(path, body) {
  const r = await fetch(path, body ? { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) } : { cache: "no-store" });
  const j = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(j.error || "the server didn't answer");
  return j;
}

async function restore(id) {
  try {
    const j = await call(`/api/trash/${encodeURIComponent(id)}/restore`, { client: SP.client });
    SP.toast([`${j.title} is back`, ...(j.said || [])].join(". ").replace(/\.$/, ""), { ms: j.said?.length ? 7000 : 2600, kind: "done",
      actions: j.replaced ? [{ label: "Undo", title: `Swap ${j.title} back`, run: () => restore(j.replaced) }] : null });
    paint(j.trash);
    return true;
  } catch (e) { SP.toast(`Not put back: ${e.message}`, { ms: 7000, kind: "error" }); return false; }
}

const said = (title, id, words) => SP.toast(words || `${title} is in the trash`, { ms: 8000, kind: "done",
  actions: id ? [{ label: "Undo", title: `Put ${title} back`, run: () => restore(id) }] : null });

/** The person's yes before the trash is emptied: what goes, and that it can't be undone. */
function sure(t) {
  return new Promise((res) => {
    const sheet = h(`<div class="imp-scrim ml del"><div class="imp-sheet lb-sheet ml-sheet" role="alertdialog" aria-label="Empty the trash">
      <div class="imp-head"><h2>Delete ${things(t.entries.length)} for good?</h2></div>
      <p class="del-say">This frees ${size(t.size)}. It can't be undone, and nothing in the trash can be put back after it.</p>
      <div class="imp-foot"><span class="imp-hint"></span><button class="lb-btn" data-a="no" title="Keep what is in the trash (Esc)">Cancel</button>
        <button class="lb-btn destroy" data-a="go" title="Delete everything in the trash for good">Empty trash</button></div></div></div>`);
    const done = (v) => { document.removeEventListener("keydown", key, true); sheet.classList.remove("in"); setTimeout(() => sheet.remove(), 180); res(v); };
    const key = (e) => { if (e.key === "Escape") { e.preventDefault(); done(false); } e.stopPropagation(); };
    document.addEventListener("keydown", key, true);
    sheet.addEventListener("mousedown", (e) => { if (e.target === sheet) done(false); });
    $('[data-a="no"]', sheet).onclick = () => done(false);
    $('[data-a="go"]', sheet).onclick = () => done(true);
    document.body.append(sheet);
    requestAnimationFrame(() => sheet.classList.add("in"));
    $('[data-a="no"]', sheet).focus();
  });
}

function paint(t) {
  const card = shown?.isConnected && $(".set-card", shown);
  if (!card || !t) return;
  if (!t.entries.length) { card.innerHTML = `<p class="set-trash-none">Nothing here. What you delete in this workspace lands here first.</p>`; return; }
  card.innerHTML = t.entries.map((e) => `<div class="set-row" data-id="${esc(e.id)}"><span class="ws-av">${icon(ICONS[e.kind] || "trash-2")}</span>
      <div><b>${esc(e.title)}</b><span>${esc(cap(e.what))} · ${size(e.size || 0)} · ${e.kind === "replaced" || e.kind === "values" ? "replaced" : "deleted"} ${esc(when(e.at))}${who(e.by)}${e.from ? ` in ${esc(e.from)}` : ""}</span></div>
      <button class="icon-btn sm" data-a="back" title="${esc(e.kind === "replaced" || e.kind === "values" ? `Put ${e.title} back. What is there now comes here` : `Put ${e.title} back where it was`)}">Restore</button></div>`).join("")
    + `<div class="set-row set-trash-all"><div><b>${things(t.entries.length)}, ${size(t.size)}</b><span>Nothing leaves the trash by itself</span></div>
      ${SP.allows("delete") ? `<button class="icon-btn sm" data-a="empty" title="Delete everything in the trash for good. Asks first">Empty trash…</button>` : ""}</div>`;
  card.querySelectorAll('[data-a="back"]').forEach((b) => (b.onclick = async () => { b.disabled = true; if (!(await restore(b.closest(".set-row").dataset.id))) b.disabled = false; }));
  const all = $('[data-a="empty"]', card);
  if (all) all.onclick = async () => {
    if (!(await sure(t))) return;
    try {
      const j = await call("/api/trash/empty", { ids: t.entries.map((e) => e.id) });   // (only what the list showed)
      paint(j.trash);
      SP.toast(`${things(j.deleted)} deleted for good, ${size(j.size)} freed`, { kind: "done", ms: 3200 });
    } catch (e) { SP.toast(`Couldn't empty the trash: ${e.message}`, { kind: "error", ms: 5000 }); }
  };
}

async function render(sec) {
  shown = sec;
  try { paint(await call("/api/trash")); }
  catch (e) { $(".set-card", sec).innerHTML = `<p>Couldn't read the trash: ${esc(e.message)}</p>`; }
}

return { render, restore, said, changed: () => { if (shown?.isConnected) render(shown); } };
})();
