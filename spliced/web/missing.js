/* A video that won't play, said for what it is (spliced/bring.py). The server is asked whether the file is here
   (GET /api/media): when it isn't, the player says so, where it belongs and what to do, and a plug-in that can bring
   it (a team's copy) is asked to, with how far it has come in the player, which plays it once it is here.
   SP.unplayable(box, file, {what, ready}) fills box with that: what names it ("The video of this film"), and
   ready() is called when the file has arrived, to put the player back. */
(() => {
  const esc = (x) => String(x ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const mb = (n) => (n >= 1e9 ? `${(n / 1e9).toFixed(1)} GB` : n >= 1e6 ? `${(n / 1e6).toFixed(1)} MB` : `${Math.max(1, Math.round(n / 1e3))} KB`);
  const ask = async (file, start) => {
    const r = start ? await fetch("/api/media", { method: "POST", body: JSON.stringify({ file }) })
      : await fetch(`/api/media?file=${encodeURIComponent(file)}`);
    if (r.status === 404) return null;
    if (!r.ok) throw new Error(`the server answered ${r.status}`);
    return r.json();
  };
  SP.unplayable = (box, file, { what = "This video", ready } = {}) => {
    const el = document.createElement("div");
    el.className = "nofile unplayable";
    box.replaceChildren(el);
    const again = (label, title, fn) => {
      const b = document.createElement("button");
      b.type = "button"; b.className = "icon-btn sm"; b.textContent = label; b.title = title;
      b.onclick = fn; el.append(b);
    };
    const paint = async (st, tried) => {
      if (!el.isConnected) return;
      if (!st) { el.innerHTML = `<b>Can't play ${esc(file)}</b><span>It isn't a picture, clip or sound of this project.</span>`; return; }
      if (st.here) {
        if (tried && ready) { ready(); return; }
        el.innerHTML = `<b>Can't play ${esc(file)}</b><span>The file is on this Mac, but this player can't read it: it may be a kind of video the browser doesn't play, or still being written.</span>`;
        if (ready) again("Try again", "Load the video again", ready);
        return;
      }
      if (st.bringing) {
        const { done = 0, total } = st.bringing, pct = total ? Math.min(100, (done / total) * 100) : 0;
        el.innerHTML = `<b>Bringing ${esc(what.charAt(0).toLowerCase() + what.slice(1))} to this Mac</b><span>${st.from ? `From ${esc(st.from)}. ` : ""}${total ? `${mb(done)} of ${mb(total)}` : done ? mb(done) : "Starting"}</span>
          <div class="unplayable-bar${total ? "" : " busy"}" role="progressbar" aria-valuemin="0" aria-valuemax="100" aria-valuenow="${Math.round(pct)}" title="${total ? `${Math.round(pct)}%` : "Bringing it"}"><i style="width:${pct}%"></i></div>`;
        setTimeout(() => ask(file).then((n) => paint(n, true), () => paint(st, true)), 500);
        return;
      }
      if (st.can_bring && !st.problem && !tried) {   // a plug-in can bring it: opening the film is asking for it
        try { paint(await ask(file, true), true); } catch (e) { el.innerHTML = `<b>${esc(what)} isn't on this Mac</b><span>${esc(e.message)}</span>`; }
        return;
      }
      el.innerHTML = `<b>${esc(what)} isn't on this Mac</b>${st.problem ? `<span>${esc(st.problem)}</span>` : ""}<span>${esc(st.said)}</span>`;
      if (st.can_bring) again("Try again", `Bring it${st.from ? ` from ${st.from}` : ""} again`, async () => {
        try { paint(await ask(file, true), true); } catch { /* said on the next look */ }
      });
    };
    ask(file).then((st) => paint(st, false), () => {
      el.innerHTML = `<b>Can't play ${esc(file)}</b><span>Spliced isn't answering. Is the app still open?</span>`;
    });
    return el;
  };
})();
