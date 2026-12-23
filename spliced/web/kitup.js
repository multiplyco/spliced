/* The packages this project's Remotion films render with, when a Spliced brings newer ones (npmkit.py, /api/kit): asked once per
   project, as a bar at the foot of the page, and always there as a button in Setup. The person's click starts it; the server does
   it in a process of its own and says each step, so the bar follows it in every open tab.

     KitUp.load()          read where it stands and show it; the event {type: "kit"} calls it
     KitUp.update()        the person's click: Update packages, or Try again
     KitUp.button(kind)    the button for Setup's row, or null when there is nothing to press
     KitUp.changed(fn)     fn(state) each time it moved, until it returns false */
window.KitUp = (() => {
"use strict";
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const h = (html) => { const t = document.createElement("template"); t.innerHTML = html.trim(); return t.content.firstElementChild; };
const UPDATE = "Get the versions this Spliced ships and put them in, once they work with your films. It downloads a few hundred MB";
let bar = null, was = "", mine = false;
const hear = new Set();

async function call(body) {
  const r = await fetch("/api/kit", body ? { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) } : { cache: "no-store" });
  const j = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(j.error || "Spliced didn't answer");
  return j;
}

function show(s) {
  if (was === "working" && s.kind === "current") window.crToast?.("This project's packages are up to date", 4000);
  was = s.kind;
  const say = s.kind === "working" ? ["Updating this project's packages", `${s.step}…`]
    : s.kind === "failed" && (s.ask || mine) ? ["The packages weren't updated", s.said]
    : s.kind === "offer" && s.ask ? ["This project's packages are older than this Spliced's", `${s.detail}. New renders can look slightly different`]
    : s.kind === "lock" && s.ask ? ["This project's packages changed, and this computer still has the old ones", s.detail] : null;
  bar?.remove(); bar = null;
  if (say) {
    bar = h(`<div class="upd-bar kit-bar k-${esc(s.kind)}" id="kit-bar" role="status"><span class="dot"></span><span class="kb-say"><b>${esc(say[0])}</b><span title="${esc(say[1])}">${esc(say[1])}</span></span></div>`);
    if (s.kind !== "working") {
      const no = h(`<button class="icon-btn ghost sm" title="Keep the packages as they are. The button stays in Setup">Not now</button>`);
      no.onclick = async () => { mine = false; try { show(await call({ do: "later" })); } catch (e) { window.crToast?.(e.message); } };
      bar.append(button(s.kind), no);
    }
    document.body.append(bar);
  }
  for (const f of hear) if (f(s) === false) hear.delete(f);
}

function button(kind) {
  if (!["offer", "lock", "failed"].includes(kind)) return null;
  const b = h(`<button class="icon-btn sm primary" title="${esc(UPDATE)}">${kind === "failed" ? "Try again" : "Update packages"}</button>`);
  b.onclick = () => { b.disabled = true; update(); };
  return b;
}

async function load() { try { show(await call()); } catch {} }   // (the server is away: the next event asks again)
async function update() { mine = true; try { show(await call({ do: "update" })); } catch (e) { window.crToast?.(e.message, 6000); load(); } }

return { load, update, button, changed: (f) => hear.add(f) };
})();
