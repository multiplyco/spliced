/* Settings, Connected tools (spliced/connected.py): a row a tool, with its mark, a line on what the switch allows, and the switch;
   "Get it" when the app isn't on this Mac. One press is the choice: nothing more is asked. The section isn't there with no tools. */
(() => {
  const h = (html) => { const t = document.createElement("template"); t.innerHTML = html.trim(); return t.content.firstElementChild; };
  const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const row = (t) => h(`<div class="set-row"><img class="ct-logo" src="${esc(t.logo)}" alt=""><div><b>${esc(t.name)}</b><span id="tool-${esc(t.id)}">${esc(t.what)}</span></div>${t.installed
    ? `<button class="set-switch ${t.on ? "on" : ""}" role="switch" aria-checked="${t.on}" data-tool="${esc(t.id)}" aria-label="${esc(t.name)}" aria-describedby="tool-${esc(t.id)}" title="${esc(`Turn ${t.name} ${t.on ? "off" : "on"}`)}"><i></i></button>`
    : `<a class="icon-btn sm" href="${esc(t.get)}" target="_blank" rel="noopener" title="${esc(`Open ${t.name}'s own download page`)}">Get it</a>`}</div>`);

  async function render(sec, changed) {
    if (!sec) return;
    const card = sec.querySelector(".set-tools");
    const gone = () => { sec.remove(); changed(); };
    const paint = (st) => {
      const had = card.contains(document.activeElement) ? document.activeElement.dataset.tool : "";
      card.replaceChildren(...st.tools.map((t) => {
        const el = row(t), b = el.querySelector("button");
        if (b) b.onclick = () => choose(st, t, b);
        return el;
      }), h(`<div class="set-row"><div><b>Only for this folder</b><span>${esc(st.folder)}<br>Kept on this Mac, for the project in this folder. If you move or copy it, every tool starts off again there.</span></div></div>`));
      if (had) card.querySelector(`[data-tool="${CSS.escape(had)}"]`)?.focus();   // (drawn again under a person at the keyboard)
    };
    async function choose(st, t, b) {
      b.setAttribute("aria-busy", "true"); b.onclick = null;   // (one press at a time)
      try {
        const r = await fetch("/api/connected-tools", { method: "POST", body: JSON.stringify({ tool: t.id, on: !t.on }) });
        const j = await r.json(); if (!r.ok) throw new Error(j.error || "Couldn't change it");
        st = j;
      } catch (e) { SP.toast(e.message, { ms: 6000 }); }
      paint(st);
    }
    try {
      const r = await fetch("/api/connected-tools", { cache: "no-store" }), st = await r.json();
      if (!r.ok || !st.tools.length) return gone();
      paint(st);
    } catch { gone(); }
  }
  window.Connected = { render };
})();
