/* Usage analytics (analytics.py): the one-time ask, and the row in Settings.

   Off until the person chooses. Once, after the welcome, a small card asks: Share usage, or No thanks. Both are an
   answer and the card doesn't come back; Settings changes it any time. A plug-in may word the ask its own way. One
   whose analytics are on by default (status.tell) gets a card that says so once, in its words, with OK and Settings
   instead of the question. The choice is the person's on this machine, for every project, kept by the server
   (~/.config/spliced/settings.json), never in this browser.

   What the page sends goes through SP.track (core.js): a view's name, a command's id. The server keeps an event only
   while sharing is on, and only names from the tool get through. */
window.Usage = (() => {
"use strict";
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const h = (html) => { const t = document.createElement("template"); t.innerHTML = html.trim(); return t.content.firstElementChild; };
let card = null;

const status = () => fetch("/api/analytics", { cache: "no-store" }).then((r) => (r.ok ? r.json() : null)).catch(() => null);

async function choose(body) {
  const r = await fetch("/api/analytics/choice", { method: "POST", body: JSON.stringify(body) });
  const st = await r.json();
  window.SPLICED.analytics = !!st.on;
  document.dispatchEvent(new CustomEvent("spliced:analytics", { detail: st }));
  return st;
}

function close() {
  if (!card) return;
  const c = card; card = null;
  c.classList.remove("in");
  setTimeout(() => c.remove(), 180);
}

function show(st) {
  if (card) return;
  card = h(`<div class="usage-ask" role="dialog" aria-label="Help improve Spliced">
    <b>Help improve Spliced?</b>
    <p>${esc(st.notice)}</p>
    <div class="usage-btns"><button class="icon-btn sm ghost" data-a="no" title="Don't share usage. You can change this in Settings">No thanks</button><button class="icon-btn sm primary" data-a="yes" title="Share anonymous usage with Spliced's makers. You can stop in Settings">Share usage</button></div>
  </div>`);
  document.body.append(card);
  requestAnimationFrame(() => card?.classList.add("in"));
  const on = (a, fn) => card.querySelector(`[data-a="${a}"]`)?.addEventListener("click", fn);
  on("yes", async () => { close(); await choose({ on: true }); window.crToast?.("Thank you. Usage is shared from now on", 2200); SP.track("analytics on"); });
  on("no", () => { close(); choose({ on: false }); window.crToast?.("Nothing is shared. Change it any time in Settings", 2600); });
}

/* A plug-in's analytics are on by default: say so once, and where to turn them off. Either button means it was seen. */
function tell(st) {
  if (card) return;
  card = h(`<div class="usage-ask usage-tell" role="status" aria-label="Usage analytics">
    <p>${esc(st.notice)}</p>
    <div class="usage-btns"><button class="icon-btn sm ghost" data-a="settings" title="Open Settings, where analytics can be turned off">Settings</button><button class="icon-btn sm primary" data-a="ok" title="Close this">OK</button></div>
  </div>`);
  document.body.append(card);
  requestAnimationFrame(() => card?.classList.add("in"));
  const seen = () => { close(); fetch("/api/analytics/choice", { method: "POST", body: JSON.stringify({ told: true }) }).catch(() => {}); };
  card.querySelector('[data-a="ok"]').addEventListener("click", seen);
  card.querySelector('[data-a="settings"]').addEventListener("click", () => { seen(); location.hash = "#/settings?sec=usage"; });
}

/** Called once the app has loaded: asks (or tells) once, after the welcome has been closed. */
async function maybe() {
  const st = await status();
  if (!st || !(st.ask || st.tell)) return;
  const wait = () => (document.querySelector(".wl") ? setTimeout(wait, 1500) : setTimeout(() => (st.tell ? tell(st) : show(st)), 1200));
  wait();
}

/** The row in Settings: what is shared, and the switch. */
function row() {
  const el = h(`<div class="set-row"><div><b>Share usage analytics</b><span class="usage-what">Which views and commands are used, never your films, files or words</span></div>
    <div class="seg" data-usage title="Whether anonymous usage is shared with Spliced's makers"><button data-v="1" title="Share anonymous usage">On</button><button data-v="0" title="Share nothing">Off</button></div></div>`);
  const seg = el.querySelector("[data-usage]"), what = el.querySelector(".usage-what");
  const paint = (st) => {
    what.textContent = st.blocked ? `Off: ${st.blocked}` : st.about;
    seg.querySelectorAll("button").forEach((b) => { b.classList.toggle("on", (b.dataset.v === "1") === !!st.on); b.disabled = !!st.blocked; });
  };
  status().then((st) => { if (!st) { what.textContent = `Open Spliced with ${SP.cmd("open")} to change this.`; return; } paint(st); });
  seg.querySelectorAll("button").forEach((b) => (b.onclick = async () => {
    const on = b.dataset.v === "1";
    try {
      const st = await choose({ on });
      paint(st);
      if (on) SP.track("analytics on");
      window.crToast?.(on ? "Usage is shared from now on" : "Nothing is shared from now on", 2200);
    } catch { window.crToast?.("Couldn't change it: the server didn't answer"); }
  }));
  return el;
}

return { maybe, row, close };
})();
