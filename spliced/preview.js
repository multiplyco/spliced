/* Spliced's film preview player. It runs inside a HyperFrames film's page, on the preview origin (preview.py), in a
   frame Build sandboxes with allow-scripts only: the page has no origin of its own, no cookies, no storage, and
   nothing it can fetch. The server puts this script first in the film's <head>.

   What it does, and nothing more:
     - gives the film what HyperFrames' runtime would: window.__timelines, and window.__hyperframes.getVariables()
       with the defaults the film declares (data-composition-variables)
     - mounts hand-written sub-compositions (data-composition-src) from the copies the server put in the page
     - shows the frame at the film time Build sends: seeks every registered timeline, shows each clip only inside
       its window (data-start, data-duration), and keeps <video> and <audio> on the same clock
   Build keeps the clock. Messages in: {spliced: "preview", t, playing, rate, muted, volume}. Messages out (to the
   parent only): {spliced: "preview", type: "ready", duration, width, height} and {type: "error", message}. */
(() => {
  "use strict";
  if (window.__splicedPreview) return;
  window.__splicedPreview = true;
  window.__timelines = window.__timelines || {};
  const doc = document.documentElement;
  const declared = () => { try { return JSON.parse(doc.getAttribute("data-composition-variables") || "[]"); } catch { return []; } };
  window.__hyperframes = Object.assign(window.__hyperframes || {}, {
    getVariables() {
      const out = {};
      for (const v of declared()) if (v && typeof v.id === "string") out[v.id] = v.default;
      return out;
    },
  });
  const tell = (msg) => { try { window.parent.postMessage({ spliced: "preview", ...msg }, "*"); } catch {} };
  window.addEventListener("error", (e) => tell({ type: "error", message: String(e.message || "a script failed").slice(0, 300) }));

  const num = (el, k, d = 0) => { const v = parseFloat(el.getAttribute(k)); return Number.isFinite(v) ? v : d; };
  // the film time an element's own times count from: the start of the composition it is in
  function offset(el) {
    let t = 0;
    for (let p = el.parentElement; p; p = p.parentElement) if (p.hasAttribute("data-composition-id")) t += num(p, "data-start");
    return t;
  }

  async function mount(host, copies, depth) {
    const src = host.getAttribute("data-composition-src"), id = host.getAttribute("data-composition-id") || "";
    const text = copies[src];
    if (typeof text !== "string") { tell({ type: "error", message: `${src}: not in the film's folder` }); return; }
    const parsed = new DOMParser().parseFromString(text, "text/html");
    const tpl = parsed.querySelector("template");
    const nodes = tpl ? [...tpl.content.childNodes] : [...parsed.body.childNodes];
    Object.assign(host.style, { position: "absolute", left: "0", top: "0", width: `${num(host, "data-width", 1920)}px`, height: `${num(host, "data-height", 1080)}px` });
    for (const n of nodes) host.appendChild(document.importNode(n, true));
    const scope = `[data-composition-src][data-composition-id="${CSS.escape(id)}"] > [data-composition-id="${CSS.escape(id)}"]`;
    host.querySelectorAll("style").forEach((s) => (s.textContent = s.textContent.replace(/#root\b/g, scope)));
    for (const old of [...host.querySelectorAll("script")]) {   // scripts that arrive as markup don't run: run each in turn
      const s = document.createElement("script");
      for (const a of old.attributes) s.setAttribute(a.name, a.value);
      s.textContent = old.textContent;
      await new Promise((done) => { if (s.src) s.onload = s.onerror = done; old.replaceWith(s); if (!s.src) done(); });
    }
    if (depth < 4) for (const inner of [...host.querySelectorAll("[data-composition-src]")]) await mount(inner, copies, depth + 1);
  }

  let root = null, clips = [], media = [], state = { t: 0, playing: false, rate: 1, muted: true, volume: 1 };
  function frame() {
    const t = state.t;
    for (const [id, tl] of Object.entries(window.__timelines)) {
      if (!tl || typeof tl.seek !== "function") continue;
      const host = id === root.getAttribute("data-composition-id") ? root : document.querySelector(`[data-composition-src][data-composition-id="${CSS.escape(id)}"]`);
      if (!host) continue;
      const start = host === root ? 0 : offset(host) + num(host, "data-start"), dur = num(host, "data-duration", Infinity);
      try { tl.seek(Math.max(0, Math.min(t - start, dur)), false); } catch (e) { tell({ type: "error", message: String(e.message || e).slice(0, 300) }); }
    }
    for (const c of clips) {
      const on = t >= c.start && t < c.end;
      if (on !== c.on) { c.on = on; c.el.style.visibility = on ? c.vis : "hidden"; }
    }
    for (const m of media) {
      const local = t - m.start, inside = local >= 0 && t < m.end;
      m.el.muted = state.muted || m.silent;
      m.el.volume = Math.max(0, Math.min(1, state.volume * m.gain));
      m.el.playbackRate = state.rate * m.speed;
      const want = m.from + local * m.speed;
      if (!inside) { if (!m.el.paused) m.el.pause(); continue; }
      if (state.playing) {
        if (Math.abs(m.el.currentTime - want) > 0.25) try { m.el.currentTime = want; } catch {}
        if (m.el.paused) m.el.play().catch(() => {});
      } else {
        if (!m.el.paused) m.el.pause();
        if (Math.abs(m.el.currentTime - want) > 0.02) try { m.el.currentTime = want; } catch {}
      }
    }
  }

  window.addEventListener("message", (e) => {
    if (e.source !== window.parent || !e.data || e.data.spliced !== "preview" || !root) return;
    const d = e.data, n = (v, x) => (typeof v === "number" && Number.isFinite(v) ? v : x);
    state = { t: Math.max(0, n(d.t, state.t)), playing: !!d.playing, rate: n(d.rate, 1), muted: d.muted !== false, volume: n(d.volume, 1) };
    frame();
  });

  async function start() {
    root = document.querySelector("[data-composition-id]");
    if (!root) { tell({ type: "error", message: "no element with data-composition-id: is this a HyperFrames film?" }); return; }
    const w = num(root, "data-width", 1920), h = num(root, "data-height", 1080);
    Object.assign(root.style, { width: `${w}px`, height: `${h}px` });
    Object.assign(document.body.style, { margin: "0", overflow: "hidden" });
    let copies = {};
    const given = window.__splicedCompositions;   // set by the server as a script value, never read back from the page's text
    if (given && typeof given === "object") copies = given;
    for (const host of [...root.querySelectorAll("[data-composition-src]")]) await mount(host, copies, 0);
    for (const el of root.querySelectorAll("[data-start]")) {
      if (el.hasAttribute("data-composition-id") && el === root) continue;
      const start = offset(el) + num(el, "data-start");
      const isMedia = el.tagName === "VIDEO" || el.tagName === "AUDIO";
      const dur = num(el, "data-duration", el.tagName === "IMG" ? 3 : Infinity);
      if (isMedia) {
        el.preload = "auto"; el.removeAttribute("autoplay"); el.pause();
        media.push({ el, start, end: start + dur, from: num(el, "data-media-start"), speed: num(el, "data-playback-rate", 1) || 1,
                     gain: num(el, "data-volume", 1), silent: el.tagName === "VIDEO" && el.hasAttribute("muted") && !el.hasAttribute("data-has-audio") });
      }
      if (el.tagName !== "AUDIO") clips.push({ el, start, end: start + dur, on: null, vis: el.style.visibility });
    }
    frame();
    const main = window.__timelines[root.getAttribute("data-composition-id")];
    const tlDur = main && typeof main.duration === "function" ? main.duration() : 0;
    tell({ type: "ready", duration: num(root, "data-duration", tlDur), width: w, height: h });
  }
  // after the film's own scripts (they register the timelines at the end of <body>) and its fonts and pictures
  if (document.readyState === "complete") start(); else window.addEventListener("load", () => start());
})();
