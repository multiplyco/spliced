/* What the person's AI asked to delete (asks.py): a card that lists every thing and waits for their click. Nothing goes before
   it, and only what the card shows goes after it. Requests that come while it is open join it: one question, not twenty. Each
   thing says when it was asked for, and one nobody answered for an hour goes by itself. The card never outlives the question:
   when the server says nothing waits it goes, whatever was drawn before, and while it is up it asks the server again now and then.

     Asks.load()           read what waits (GET /api/asks) and show it; the event {type: "asks"} calls it
     SP.slot("asks", fn)   fn(card) -> true when a plug-in put the card in a place of its own (a chat); else it floats here.
                           Called again each time the card is drawn. card is null when nothing waits any more */
window.Asks = (() => {
"use strict";
const $ = (s, el = document) => el.querySelector(s);
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const h = (html) => { const t = document.createElement("template"); t.innerHTML = html.trim(); return t.content.firstElementChild; };
const icon = (n) => window.icon(n);
const KINDS = { film: ["film", "Films"], board: ["clapperboard", "Storyboards"], collection: ["images", "Collections"], reference: ["library-big", "Reference films"],
  upload: ["image", "Uploads"], profile: ["palette", "Profiles"], skill: ["sparkles", "Skills"], trash: ["trash-2", "In the trash"] };
const things = (n) => `${n} thing${n === 1 ? "" : "s"}`;
const key = (list) => list.map((x) => `${x.kind}:${x.name}:${x.at}`).join("\n");   // (asked again, or about another of that name: a new question)
const ago = (at) => { const m = Math.floor((Date.now() / 1000 - at) / 60); return m < 1 ? "just now" : `${m} min ago`; };
const clock = (at) => new Date(at * 1000).toLocaleTimeString(undefined, { hour: "2-digit", minute: "2-digit" });

const EVERY = 20000, LIMIT = 15000;   // ms: how often a card that is up asks whether it still waits, and how long an answer to that may take

let card = null, shown = "", waits = [], busy = false, asking = null;   // (asking: the question to the server that is out, to end it; shown: what the card was drawn for, "" to draw it again; waits: that list)

async function call(path, body, signal) {
  const r = await fetch(path, body ? { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) } : { cache: "no-store", signal });
  const j = await r.json().catch((e) => { if (r.ok) throw e; return {}; });   // (half an answer is none: it doesn't say that nothing waits)
  if (!r.ok) throw Object.assign(new Error(j.error || "Spliced didn't answer"), { answered: true });
  return j;
}

/** One question: `list` is what it is about, `empty` when it is about emptying the trash, which can't be undone. */
function question(list, empty) {
  const who = SP.whoName(list[0].by) || SP.Ai, one = list.length === 1;
  const groups = Object.keys(KINDS).map((k) => [k, list.filter((x) => x.kind === k)]).filter(([, l]) => l.length);
  const el = h(`<section class="ask-q" role="group" aria-label="${esc(empty ? "Empty the trash?" : `Delete ${things(list.length)}?`)}">
    <h3>${esc(who)} wants to ${empty ? `delete ${one ? "this" : things(list.length)} from the trash for good` : `delete ${one ? `“${esc(list[0].title)}”` : things(list.length)}`}</h3>
    <div class="ask-list">${groups.map(([k, l]) => `${groups.length > 1 ? `<h4>${esc(KINDS[k][1])}</h4>` : ""}${l.map((x) => `<div class="ask-row">${icon(KINDS[k][0])}<b title="${esc(x.title)}">${esc(x.title)}</b><span>${esc(x.note || (groups.length > 1 ? "" : x.what))}</span><time data-at="${+x.at}" title="Asked at ${esc(clock(x.at))}">${esc(ago(x.at))}</time></div>`).join("")}`).join("")}</div>
    <p>${empty ? "This can't be undone." : `${one ? "It goes" : "They go"} to the trash, and you can put ${one ? "it" : "them"} back.`}</p>
    <div class="ask-foot"><button class="lb-btn outline" data-a="no" title="${esc(one ? "Keep it. Nothing is deleted" : "Keep them all. Nothing is deleted")}">${one ? "Keep it" : "Keep them"}</button>
      <button class="lb-btn destroy" data-a="yes" title="${esc(empty ? "Delete for good what is listed here" : "Move what is listed here to the trash")}">${empty ? "Delete for good" : "Move to trash"}</button></div></section>`);
  const buttons = [...el.querySelectorAll("button")];
  buttons.forEach((b) => (b.disabled = true));   // (the list just changed under the pointer: a click meant for the one before doesn't count)
  setTimeout(() => buttons.forEach((b) => (b.disabled = false)), 700);
  const answer = async (yes) => {
    busy = true;
    buttons.forEach((b) => (b.disabled = true));
    try {
      const j = await call("/api/asks/decide", { yes, things: list.map((x) => ({ kind: x.kind, name: x.name })) });
      busy = false;
      paint(j.asks);
      if (yes) tell(j.done, empty);
    } catch (e) {   // (no reply at all: it may have been done, so don't say that it wasn't)
      busy = false;
      buttons.forEach((b) => (b.disabled = false));
      SP.toast(e.answered || !yes ? `Nothing was deleted: ${e.message}` : "Spliced didn't answer, so this may or may not be deleted. If it still waits for your yes, the card stays", { kind: "error", ms: 6000 });
    }
    load();   // (what came while this was being answered wasn't drawn)
  };
  $('[data-a="no"]', el).onclick = () => answer(false);
  $('[data-a="yes"]', el).onclick = () => answer(true);
  return el;
}

function tell(done, empty) {
  const bad = done.filter((x) => x.error), ok = done.filter((x) => !x.error);
  if (!done.length) return SP.toast(`This question was already over.${empty ? "" : " If it was deleted, it's in the trash."}`, { ms: 6000 });   // (here, in another tab or by hand: the server doesn't say which)
  if (bad.length) SP.toast(`${bad[0].title} wasn't deleted: ${bad[0].error}${bad.length > 1 ? `. ${things(bad.length - 1)} more weren't either` : ""}`, { kind: "error", ms: 8000 });
  else if (empty) SP.toast(`${things(ok.length)} deleted for good`, { kind: "done", ms: 3200 });
  else if (ok.length === 1) window.Trash.said(ok[0].title, ok[0].trash);
  else if (ok.length) SP.toast(`${things(ok.length)} are in the trash`, { kind: "done", ms: 8000, actions: [{ label: "Open trash", title: "Settings, Trash: put any of them back", run: () => (location.hash = "#/settings?sec=trash") }] });
}

function place(el) {
  for (const fn of SP.slots("asks")) { try { if (fn(el) === true) return true; } catch (e) { console.error(e); } }
  return false;
}

function paint(list) {
  list ||= [];
  if (list.length ? busy || (key(list) === shown && card?.isConnected) : !card) return;   // (nothing waits: the card goes, always)
  shown = key(list);
  waits = list;
  card?.remove();
  card = null;
  if (!list.length) { place(null); return; }
  const go = list.filter((x) => x.kind !== "trash"), empty = list.filter((x) => x.kind === "trash");
  card = h(`<div class="ask-card" role="alertdialog" aria-live="assertive" aria-label="Your AI asks before it deletes"></div>`);
  if (go.length) card.append(question(go, false));
  if (empty.length) card.append(question(empty, true));   // (another question: that one can't be taken back)
  if (!place(card)) { card.classList.add("floats"); document.body.append(card); }
  for (const q of card.querySelectorAll(".ask-q")) {   // (a list longer than its place says so: nobody agrees to what they didn't see)
    const l = $(".ask-list", q);
    if (l.scrollHeight > l.clientHeight + 4) $("p", q).prepend("Scroll to see them all. ");
  }
}

/** True when the server answered in time. One question is out at a time: a new one ends the one before, whose answer would say what
    was so then, and one that isn't answered in LIMIT is given up. */
async function load() {
  asking?.abort();
  const mine = asking = new AbortController(), late = setTimeout(() => mine.abort(), LIMIT);
  try {
    const j = await call("/api/asks", null, mine.signal);
    if (mine === asking) paint(j.things);
    return true;
  } catch { return false; }   // (the next event asks again, and so does the timer below while a card is up)
  finally { clearTimeout(late); }
}

setInterval(async () => {   // while a card is up: the times as they pass, and whether it still waits. One too old goes, answer or no answer
  if (!card) return;
  for (const t of card.querySelectorAll("time[data-at]")) t.textContent = ago(+t.dataset.at);
  if (!(await load())) paint(waits.filter((x) => Date.now() / 1000 - x.at < 3600));
}, EVERY);

return { load, again: () => { shown = ""; load(); } };
})();
