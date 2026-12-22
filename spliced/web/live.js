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
  /* What the page says is at a point. The page is an agent's and can say anything: read as at most two short lines of
     text and four numbers, never markup, and it decides nothing. */
  const text = (s, n) => (typeof s === "string" ? [...s.slice(0, 1000).replace(/[\p{C}\p{Zl}\p{Zp}]/gu, " ").replace(/\s+/g, " ").trim()].slice(0, n).join("") : "");
  const things = (list) => (Array.isArray(list) ? list.slice(0, 2) : []).map((x) => ({ scene: text(x?.scene, 80), name: text(x?.name, 60), words: text(x?.words, 80),
    box: Array.isArray(x?.box) && x.box.length === 4 && x.box.every(Number.isFinite) ? x.box : null })).filter((x) => x.name);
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
    let t = 0, paused = true, ended = false, rate = 1, muted = true, volume = 1, base = 0, at = 0, ready = false, raf = 0, dur = +duration || 0, jump = 0, slow = 0, ask = 0, answer = null;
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
      } else if (e.data.type === "what") {   // the answer to the one question asked, once
        if (answer && e.data.ask === ask) answer(things(e.data.things));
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
      /* What is at this point of the stage (0 to 1 across and down)? [{scene, name, words, box}], the topmost first; box is
         on the stage too. [] when the page can't say, or not within a second and a half */
      what(x, y) {
        answer?.([]);
        const r = box.getBoundingClientRect(), k = Math.min(r.width / width, r.height / height) || 0, w = (width * k) / r.width, h = (height * k) / r.height;
        const px = (x - (1 - w) / 2) / w, py = (y - (1 - h) / 2) / h, held = (v) => Math.max(0, Math.min(1, v));
        if (!ready || !(px >= 0 && px <= 1 && py >= 0 && py <= 1)) return Promise.resolve([]);
        return new Promise((done) => {
          const id = ++ask, late = setTimeout(() => answer?.([]), 1500);
          answer = (list) => {
            clearTimeout(late); answer = null;
            done(list.map((o) => { if (!o.box) return o; const [l, t, bw, bh] = o.box, a = held(l), b = held(t);
              return { ...o, box: [(1 - w) / 2 + a * w, (1 - h) / 2 + b * h, Math.max(0, held(l + bw) - a) * w, Math.max(0, held(t + bh) - b) * h] }; }));
          };
          try { f.contentWindow.postMessage({ spliced: "preview", type: "what", ask: id, x: px, y: py }, "*"); } catch { answer([]); }
        });
      },
      reload() { ready = false; f.src = src; },   // the film's code changed: the frame loads it again and comes back to this time
      addEventListener: (n, fn, o) => ev.addEventListener(n, fn, o),
      removeEventListener: (n, fn, o) => ev.removeEventListener(n, fn, o),
      destroy() { answer?.([]); paused = true; cancelAnimationFrame(raf); ro.disconnect(); window.removeEventListener("message", onMessage); wrap.remove(); },
    };
    return api;
  }
  return { mount };
})();
