/* The live preview: a HyperFrames film shown from its own code, in Studio's render pane, before (or instead of) a render.

   A HyperFrames film is a page an agent wrote, scripts and all, so it never runs on the app's own origin (which holds
   /api/). It is served by the film preview's own server (preview.py, its address in SPLICED.preview) and framed here
   with sandbox="allow-scripts" and nothing else: its scripts run, but with no origin of their own, so they can't
   reach the app, its storage or its cookies, and the server's Content-Security-Policy lets them connect nowhere.

   The object mount() returns behaves like the <video> Build plays a render in (currentTime, paused, play(), pause(),
   playbackRate, muted, volume, ended, events), so the transport, the beat bar, the loop and the sound panel work on it
   unchanged. Build keeps the clock; each frame it sends the film time, and preview.js in the frame shows that frame.
   Messages from the frame are only read as numbers and short text, never as markup. */
window.LivePreview = (() => {
  "use strict";
  function mount(box, { src, width = 1920, height = 1080, duration = 0 }) {
    const wrap = document.createElement("div");
    wrap.className = "bx-live";
    const f = document.createElement("iframe");
    f.setAttribute("sandbox", "allow-scripts");   // never allow-same-origin: the film's page gets no origin, so nothing of the app's
    f.setAttribute("allow", "autoplay");          // its <video> and <audio> may play once you press play
    f.setAttribute("referrerpolicy", "no-referrer");
    f.title = "The film from its code, as it is now (live preview)";
    f.width = width; f.height = height; f.tabIndex = -1;
    f.src = src;
    wrap.append(f);
    box.append(wrap);
    const fit = () => {   // the frame is the film's own size, scaled to fit the stage
      const r = box.getBoundingClientRect(), k = Math.min(r.width / width, r.height / height) || 0;
      f.style.transform = `translate(${(r.width - width * k) / 2}px, ${(r.height - height * k) / 2}px) scale(${k})`;
    };
    const ro = new ResizeObserver(fit);
    ro.observe(box);
    fit();

    const ev = new EventTarget();
    let t = 0, paused = true, ended = false, rate = 1, muted = true, volume = 1, base = 0, at = 0, ready = false, raf = 0, dur = +duration || 0, jump = 0, slow = 0;
    const now = () => (paused ? t : Math.min(dur || Infinity, base + ((performance.now() - at) / 1000) * rate));
    const send = () => { try { f.contentWindow.postMessage({ spliced: "preview", t: now(), playing: !paused, rate, muted, volume, jump }, "*"); } catch {} };
    const fire = (n) => { ev.dispatchEvent(new Event(n)); const h = api["on" + n]; if (typeof h === "function") h.call(api); };
    const loop = () => {
      raf = 0;
      if (paused) return;
      if (dur && now() >= dur) { t = dur; paused = true; ended = true; send(); fire("pause"); fire("ended"); return; }
      send();
      raf = requestAnimationFrame(loop);
    };
    const onMessage = (e) => {
      if (e.source !== f.contentWindow || !e.data || e.data.spliced !== "preview") return;
      if (e.data.type === "ready") {
        ready = true;
        if (e.data.width > 0 && e.data.height > 0 && (e.data.width !== width || e.data.height !== height)) { f.width = width = e.data.width; f.height = height = e.data.height; fit(); }   // what the page says it is
        if (typeof e.data.duration === "number" && e.data.duration > 0) dur = e.data.duration;
        api.problem = "";
        send();
        fire("loadedmetadata"); fire("canplay");
      } else if (e.data.type === "clock") {   // where the film's sound is: the picture follows it, never the other way round
        const { t: x, at: then } = e.data;
        if (paused || e.data.jump !== jump || !Number.isFinite(x) || !Number.isFinite(then)) return;
        const here = x + (Math.max(0, performance.timeOrigin + performance.now() - then) / 1000) * rate;
        if (Math.abs(here - now()) > 0.04) { base = Math.max(0, here); at = performance.now(); }
      } else if (e.data.type === "pace") {   // drawing under 12 pictures a second twice running: the live preview can't keep up
        if (!Number.isFinite(e.data.fps) || document.hidden) return;
        slow = e.data.fps < 12 ? slow + 1 : 0;
        if (slow === 2) fire("slow");
      } else if (e.data.type === "error") {
        api.problem = String(e.data.message || "a script failed").slice(0, 300);
        fire("problem");
      }
    };
    window.addEventListener("message", onMessage);
    const api = {
      live: true, frame: f, problem: "", seeking: false, onplay: null, onpause: null, onerror: null,
      get currentTime() { return now(); },
      set currentTime(v) {
        const x = Math.max(0, Math.min(+v || 0, dur || Infinity));
        ended = false; jump++;
        if (paused) t = x; else { base = x; at = performance.now(); }
        send(); fire("seeking"); fire("seeked");
      },
      get paused() { return paused; },
      get ended() { return ended; },
      get duration() { return dur; },
      get readyState() { return ready ? 1 : 0; },   // (never 2: there is no picture element to copy a frame from)
      get playbackRate() { return rate; },
      set playbackRate(v) { const x = now(); rate = +v || 1; if (!paused) { base = x; at = performance.now(); } send(); fire("ratechange"); },
      get muted() { return muted; },
      set muted(v) { muted = !!v; send(); },
      get volume() { return volume; },
      set volume(v) { volume = Math.max(0, Math.min(1, +v || 0)); send(); },
      play() {
        if (!paused) return Promise.resolve();
        if (ended || (dur && t >= dur - 0.001)) t = 0;
        ended = false; base = t; at = performance.now(); paused = false; jump++; slow = 0;
        send(); fire("play"); fire("playing");
        if (!raf) raf = requestAnimationFrame(loop);
        return Promise.resolve();
      },
      pause() { if (paused) return; t = now(); paused = true; send(); fire("pause"); },
      reload() { ready = false; f.src = src; },   // the film's code changed: the frame loads it again and comes back to this time
      addEventListener: (n, fn, o) => ev.addEventListener(n, fn, o),
      removeEventListener: (n, fn, o) => ev.removeEventListener(n, fn, o),
      destroy() { paused = true; cancelAnimationFrame(raf); ro.disconnect(); window.removeEventListener("message", onMessage); wrap.remove(); },
    };
    return api;
  }
  return { mount };
})();
