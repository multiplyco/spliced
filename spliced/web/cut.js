/* A film made as a cut (cut.py), played as it is now with nothing rendered: each scene's chosen take from its in to its
   out, one after another, the next one loaded and waiting. A take is a clip, or a frame folder played from the clip
   Spliced makes of it; a gap (a scene with no take yet) is a card with what should go there.

   Only the project's own media is played (SP.fileUrl), on the app's page: no code of the film's runs here. The object
   mount() returns behaves like the <video> Build plays a render in (currentTime, paused, play(), pause(),
   playbackRate, muted, volume, ended, events), as live.js does, so the transport, the scene bar and the loop work on
   it unchanged. Its clock is the playing clip's while one plays, and the wall clock across a gap. */
window.CutPlayer = (() => {
  "use strict";
  const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
  function mount(box, { segments = [], duration = 0, fileUrl = (p) => p, status = () => null }) {
    const wrap = document.createElement("div");
    wrap.className = "bx-cut";
    const A = document.createElement("video"), Bv = document.createElement("video");
    for (const v of [A, Bv]) { v.muted = true; v.playsInline = true; v.preload = "auto"; v.hidden = true; wrap.append(v); }
    const card = document.createElement("div");
    card.className = "bx-cut-card"; card.hidden = true;
    wrap.append(card);
    box.append(wrap);

    const ev = new EventTarget();
    let segs = segments, dur = +duration || 0;
    let t = 0, paused = true, ended = false, rate = 1, muted = true, volume = 1, base = 0, at = 0, raf = 0, shown = -1;
    let front = A, back = Bv;   // front: the clip on screen; back: the next one, loaded and waiting
    const fire = (n) => { ev.dispatchEvent(new Event(n)); const h = api["on" + n]; if (typeof h === "function") h.call(api); };
    const segAt = (x) => { for (let i = segs.length - 1; i >= 0; i--) if (x >= segs[i].start - 1e-4) return i; return segs.length ? 0 : -1; };
    const wall = () => (paused ? t : Math.min(dur || Infinity, base + ((performance.now() - at) / 1000) * rate));
    const url = (s) => (s && s.file ? fileUrl(s.file) : "");
    const has = (v, s) => !!url(s) && v.dataset.src === url(s);
    const load = (v, s, into) => {
      const u = url(s);
      if (v.dataset.src !== u) { v.dataset.src = u; if (u) v.src = u; else v.removeAttribute("src"); }
      if (u) { const go = () => { try { v.currentTime = Math.max(0, into); } catch {} }; v.readyState >= 1 ? go() : v.addEventListener("loadedmetadata", go, { once: true }); }
    };
    const say = (s) => {   // a gap, or a frame folder whose clip isn't made yet
      card.innerHTML = s.gap
        ? (() => {   // a gap Blender is filling: the loader, how far, and how long to go
            const r = status(s.id);
            if (!r) return `<b>${esc(s.title)}</b><span>No take yet · ${(s.end - s.start).toFixed(1)} s</span>${s.prompt ? `<p>${esc(s.prompt)}</p>` : ""}`;
            return `${r.stopped ? "" : `<span class="spl-loader bx-cut-load" aria-hidden="true"></span>`}<b>${esc(s.title)}</b>
              <div class="bx-cut-bar ${r.stopped ? "stopped" : ""}" role="progressbar" aria-valuemin="0" aria-valuemax="100" aria-valuenow="${Math.round(r.pct)}" title="${esc(r.title || "")}"><i style="width:${r.pct}%"></i></div>
              <span>${esc(r.text)}</span>`;
          })()
        : `<b>${esc(s.title)}</b><span>Making a clip of these frames to play here…</span>`;
      card.hidden = false;
    };
    // show the film at film time x: the right clip in front, at the right frame; the next one waiting behind
    function show(x, play) {
      const i = segAt(x); if (i < 0) return;
      const s = segs[i], into = s.in + (x - s.start);
      if (i !== shown) {
        if (has(back, s)) [front, back] = [back, front];
        shown = i;
      }
      if (url(s)) {
        card.hidden = true;
        load(front, s, into);
        front.hidden = false; back.hidden = true;
        front.playbackRate = rate;
        if (play) front.play().catch(() => {}); else front.pause();
      } else { front.pause(); front.hidden = true; back.hidden = true; say(s); }
      back.pause();
      const n = segs[i + 1];
      if (n && url(n)) load(back, n, n.in);
    }
    function sync(x) {   // while a clip plays, its own clock is the film's: the wall clock follows it
      const i = segAt(x), s = segs[i];
      if (!s || !url(s) || front.paused || front.readyState < 2 || front.seeking) return;
      const here = s.start + (front.currentTime - s.in);
      if (Math.abs(here - x) > 0.05 && here >= s.start - 0.05 && here <= s.end + 0.05) { base = here; at = performance.now(); }
    }
    const loop = () => {
      raf = 0;
      if (paused) return;
      let x = wall();
      if (dur && x >= dur) { t = dur; paused = true; ended = true; front.pause(); fire("timeupdate"); fire("pause"); fire("ended"); return; }
      const i = segAt(x);
      if (i !== shown) show(x, true);
      else { sync(x); x = wall(); }
      fire("timeupdate");
      raf = requestAnimationFrame(loop);
    };
    const api = {
      cut: true, live: true, seeking: false, onplay: null, onpause: null, onerror: null,
      get currentTime() { return wall(); },
      set currentTime(v) {
        const x = Math.max(0, Math.min(+v || 0, dur || Infinity));
        ended = false;
        if (paused) t = x; else { base = x; at = performance.now(); }
        shown = -1; show(x, !paused);
        fire("seeking"); fire("seeked"); fire("timeupdate");
      },
      get paused() { return paused; },
      get ended() { return ended; },
      get duration() { return dur; },
      get readyState() { return segs.length ? 1 : 0; },   // (never 2: there is no one picture element to copy a frame from)
      get playbackRate() { return rate; },
      set playbackRate(v) { const x = wall(); rate = +v || 1; front.playbackRate = rate; if (!paused) { base = x; at = performance.now(); } fire("ratechange"); },
      get muted() { return muted; },
      set muted(v) { muted = !!v; },
      get volume() { return volume; },
      set volume(v) { volume = Math.max(0, Math.min(1, +v || 0)); },
      play() {
        if (!paused) return Promise.resolve();
        if (ended || (dur && t >= dur - 0.001)) t = 0;
        ended = false; base = t; at = performance.now(); paused = false;
        shown = -1; show(t, true);
        fire("play"); fire("playing");
        if (!raf) raf = requestAnimationFrame(loop);
        return Promise.resolve();
      },
      pause() { if (paused) return; t = wall(); paused = true; front.pause(); back.pause(); fire("pause"); fire("timeupdate"); },
      // the cut changed (a take chosen, a trim, a scene moved): the same film time, the new cut
      reload(next, d) {
        const x = wall();
        if (next) segs = next;
        if (d != null) dur = +d || 0;
        if (paused) t = Math.min(x, dur); else { base = Math.min(x, dur); at = performance.now(); }
        shown = -1; show(wall(), !paused);
        fire("durationchange"); fire("timeupdate");
      },
      addEventListener: (n, fn, o) => ev.addEventListener(n, fn, o),
      removeEventListener: (n, fn, o) => ev.removeEventListener(n, fn, o),
      destroy() { paused = true; cancelAnimationFrame(raf); for (const v of [A, Bv]) { v.pause(); v.removeAttribute("src"); v.load(); } wrap.remove(); },
    };
    show(0, false);
    setTimeout(() => { fire("loadedmetadata"); fire("canplay"); }, 0);
    return api;
  }
  return { mount };
})();
