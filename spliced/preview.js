/* Spliced's film preview player. It runs inside a HyperFrames film's page, on the preview origin (preview.py), in a
   frame Build sandboxes with allow-scripts only: the page has no origin of its own, no cookies, no storage, and
   nothing it can fetch. The server puts this script first in the film's <head>.

   What it does, and nothing more:
     - gives the film what HyperFrames' runtime would: window.__timelines, and window.__hyperframes.getVariables()
       with the defaults the film declares (data-composition-variables)
     - mounts hand-written sub-compositions (data-composition-src) from the copies the server put in the page
     - shows the frame at the film time Build sends: seeks every registered timeline, shows each clip only inside
       its window (data-start, data-duration), and keeps <video> and <audio> on the same clock
   Build keeps the clock, and while a film's sound plays it follows the sound: the sound is only moved when the person
   moves (a play, a seek, a loop), never to chase the picture. Only the newest time is drawn, so a film that draws
   slowly drops frames instead of falling behind.
   Messages in: {spliced: "preview", t, playing, rate, muted, volume, jump} (jump counts the person's moves). Messages
   out (to the parent only): {spliced: "preview", type: "ready", duration, width, height}, {type: "clock", t, at, jump}
   (where the sound is), {type: "pace", fps} (how fast it draws while playing) and {type: "error", message}.
   One question: {spliced: "preview", type: "what", ask, x, y} (a point, 0 to 1 across and down) is answered once with
   {type: "what", ask, things}: what is there, as data. */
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

  // what HyperFrames gives each sub-composition: its declared defaults, under what its host sets
  function variables(id, parsed, host) {
    const out = {};
    const json = (s, d) => { try { return JSON.parse(s) ?? d; } catch { return d; } };
    for (const v of json(parsed.documentElement.getAttribute("data-composition-variables"), [])) if (v && typeof v.id === "string") out[v.id] = v.default;
    Object.assign(out, json(host.getAttribute("data-variable-values"), {}));
    (window.__hfVariablesByComp = window.__hfVariablesByComp || {})[id] = out;
  }

  // In a scene's own script, __hyperframes.getVariables() is that scene's values, as in a render (HyperFrames gives
  // each composition's script its own __hyperframes). A script that names it is run with the scene's bound to it.
  window.__splicedScope = (id) => Object.assign(Object.create(window.__hyperframes), { getVariables: () => ({ ...((window.__hfVariablesByComp || {})[id] || {}) }) });
  function scoped(code, id, type) {
    if (!code.includes("__hyperframes") || !/^$|javascript|^module$/i.test(type)) return code;
    const own = code.replace(/\b(?:window|globalThis|self)\s*\.\s*__hyperframes\b/g, "__hyperframes"), scope = `window.__splicedScope(${JSON.stringify(id)})`;
    return type === "module" ? `const __hyperframes = ${scope};\n${own}` : `(function (__hyperframes) {\n${own}\n})(${scope});`;
  }

  async function mount(host, copies, depth) {
    const src = host.getAttribute("data-composition-src"), id = host.getAttribute("data-composition-id") || "";
    const text = copies[src];
    if (typeof text !== "string") { tell({ type: "error", message: `${src}: not in the film's folder` }); return; }
    const parsed = new DOMParser().parseFromString(text, "text/html");
    variables(id, parsed, host);
    const tpl = parsed.querySelector("template");
    const nodes = tpl ? [...tpl.content.childNodes] : [...parsed.body.childNodes];
    Object.assign(host.style, { position: "absolute", left: "0", top: "0", width: `${num(host, "data-width", 1920)}px`, height: `${num(host, "data-height", 1080)}px` });
    // Markup brought in from a <template> would run its scripts as it lands, in no set order: hold each one (a type the
    // browser doesn't run) and run it once below. A script run twice draws the scene twice (and a 3D one takes two of
    // the browser's few WebGL contexts).
    for (const n of nodes) {
      const copy = document.importNode(n, true);
      if (copy.nodeType === 1) for (const s of [...(copy.matches("script") ? [copy] : []), ...copy.querySelectorAll("script")]) {
        if (s.hasAttribute("type")) s.setAttribute("data-held-type", s.getAttribute("type"));
        s.setAttribute("type", "spliced/held");
      }
      host.appendChild(copy);
    }
    const scope = `[data-composition-src][data-composition-id="${CSS.escape(id)}"] > [data-composition-id="${CSS.escape(id)}"]`;
    host.querySelectorAll("style").forEach((s) => (s.textContent = s.textContent.replace(/#root\b/g, scope)));
    for (const old of [...host.querySelectorAll('script[type="spliced/held"]')]) {   // each held script, once, in turn
      const s = document.createElement("script");
      for (const a of old.attributes) if (a.name !== "type" && a.name !== "data-held-type") s.setAttribute(a.name, a.value);
      if (old.hasAttribute("data-held-type")) s.setAttribute("type", old.getAttribute("data-held-type"));
      s.textContent = scoped(old.textContent, id, s.getAttribute("type") || "");
      await new Promise((done) => { if (s.src) s.onload = s.onerror = done; old.replaceWith(s); if (!s.src) done(); });
    }
    if (depth < 4) for (const inner of [...host.querySelectorAll("[data-composition-src]")]) await mount(inner, copies, depth + 1);
  }

  let root = null, clips = [], media = [], state = { t: 0, playing: false, rate: 1, muted: true, volume: 1, jump: 0 };
  let got = 0, drawing = 0, moved = -1, reported = 0, draws = 0, since = 0;
  // the film time now: what Build last said, carried on while it plays (a message may have waited behind a slow frame)
  const now = () => (state.playing ? state.t + ((performance.now() - got) / 1000) * state.rate : state.t);
  function picture(t) {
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
  }
  // The <video>s and <audio>s on the film's clock. A playing one is left to play: it is moved when the person moved
  // (jump), when it starts, or when it is far off (a second for sound, a quarter for a silent picture).
  function sound(t, jumped) {
    for (const m of media) {
      const local = t - m.start, inside = local >= 0 && t < m.end, el = m.el;
      el.muted = state.muted || m.silent;
      el.volume = Math.max(0, Math.min(1, state.volume * m.gain));
      el.playbackRate = state.rate * m.speed;
      const want = m.from + local * m.speed;
      if (!inside) { if (!el.paused) el.pause(); continue; }
      const off = Math.abs(el.currentTime - want);
      const move = !state.playing ? off > 0.02 : jumped || el.paused ? off > 0.05 : !el.seeking && off > (el.tagName === "AUDIO" ? 1 : 0.25);
      if (move) try { el.currentTime = want; } catch {}
      if (state.playing) { if (el.paused) el.play().catch(() => {}); }
      else if (!el.paused) el.pause();
    }
  }
  // where the sound is, told to Build a few times a second so the picture follows it
  function clock() {
    if (!state.playing || performance.now() - reported < 200) return;
    const m = media.filter((x) => x.el.tagName === "AUDIO" && !x.el.paused && !x.el.seeking && x.el.readyState >= 3)
      .sort((a, b) => (b.end - b.start) - (a.end - a.start))[0];
    if (!m) return;
    reported = performance.now();
    tell({ type: "clock", t: m.start + (m.el.currentTime - m.from) / m.speed, at: performance.timeOrigin + performance.now(), jump: state.jump });
  }
  function draw() {
    drawing = 0;
    const t = now();
    picture(t);
    if (!state.playing) { since = 0; return; }
    sound(t, false);
    clock();
    if (!since) { since = performance.now(); draws = 0; return; }
    draws++;
    const spent = performance.now() - since;
    if (spent >= 2000) { tell({ type: "pace", fps: (draws * 1000) / spent }); since = performance.now(); draws = 0; }
  }

  /* What is at a point of the picture (a note was left there): up to two things, the topmost a person would mean and,
     when another one overlaps it there, that one too. Each is {scene, name, words, box}: in a film made from a plan the
     name is film.json's field (the classes hf.py writes), in one written as code the best the page itself says. Words
     count only where they are on screen, a box only when it is painted, a picture that fills the frame only when nothing
     is on it; with nothing sure, nothing is named. */
  const WORDY = "h1,h2,h3,h4,h5,h6,p,li,button,blockquote,figcaption,label,td,th", INLINE = /^(span|a|b|i|em|strong|small|mark|sub|sup|u|br)$/i;
  const DULL = /^(clip|scene|stage|root|main|wrap(per)?|inner|outer|container|content|layer|words?|chars?|lines?|span|div|box|cols?|rows?|text|part|pic|absolute|relative|fixed|block|hidden|(css|sc|jsx|flex|grid|inline|text|font|bg|items|justify|rounded|shadow)-.*|flex|grid)$/i;
  const FIELDS = {
    kicker: "kicker", title: "title", sub: (el, sc) => (sc.querySelector(".title") ? "subtitle" : "tagline"), heading: "heading", body: "body", label: "label",
    quote: "quote", by: "by", caption: "caption", name: "name", url: "url", addr: "url", logo: "logo", stat: "number (value)", cta: "button (cta)",
    pic: "picture (src)", illo: "drawing (src)", gl3d: "3D model (src)", bgimg: "background (bg)", device: "device", toast: "note (ui.note)", uit: "title (ui.title)", btn: "button (ui.button)",
    item: (el) => `item ${nth(el)} (items)`, ctitle: (el) => `${side(el)} title (${side(el)}_title)`,
    row: (el) => (el.closest(".ui") ? (el.matches(".total") ? "total (ui.total)" : `row ${nth(el)} (ui.rows)`) : `bar ${nth(el)} (bars)`),
  };
  const nth = (el) => [...el.parentElement.children].indexOf(el) + 1, side = (el) => (el.closest(".card.right") ? "right" : "left");
  const seen = (el) => { let o = 1; for (let p = el; p && p !== doc; p = p.parentElement) o *= +getComputedStyle(p).opacity; return o; };
  const solid = (css) => { const m = /^rgba?\(([^)]+)\)/.exec(css), p = m && m[1].split(/[\s,/]+/); return p ? (p.length > 3 ? +p[3] : 1) : css && css !== "transparent" ? 1 : 0; };
  const line = (s, n) => String(s || "").slice(0, 2000).replace(/\s+/g, " ").trim().slice(0, n);
  const around = (rs) => { const l = Math.min(...rs.map((r) => r.left)), t = Math.min(...rs.map((r) => r.top)); return { left: l, top: t, width: Math.max(...rs.map((r) => r.right)) - l, height: Math.max(...rs.map((r) => r.bottom)) - t }; };

  // where an element's words are on screen now, when the point is on them (or within a third of a line of them)
  function wordsAt(el, x, y) {
    const walk = document.createTreeWalker(el, NodeFilter.SHOW_TEXT), rects = [];
    for (let n = walk.nextNode(), i = 0; n && i < 400; n = walk.nextNode(), i++) {
      if (!n.data.trim() || seen(n.parentElement) < 0.15) continue;
      const r = document.createRange(); r.selectNodeContents(n);
      rects.push(...[...r.getClientRects()].filter((q) => q.width && q.height));
    }
    return rects.some((r) => { const m = r.height / 3; return x >= r.left - m && x <= r.right + m && y >= r.top - m && y <= r.bottom + m; }) ? around(rects) : null;
  }
  const called = (el) => {
    const said = el.getAttribute("aria-label") || el.getAttribute("data-name");
    if (said) return `(${line(said, 30)})`;
    const ok = (s) => /^[a-z]{3,}[a-z0-9]*([-_]+[a-z0-9]+)*$/i.test(s) && s.length <= 32 && !DULL.test(s);
    if (ok(el.id || "")) return `#${el.id}`;
    const c = [...el.classList].find(ok);
    return c ? `.${c}` : "";
  };
  function owner(el, sc) {   // the thing a hit belongs to: the headline a letter is in, the drawing a line is in
    if (el.ownerSVGElement) { for (let p = el; p.ownerSVGElement; p = p.parentElement) if (called(p)) return p; return el.closest("svg:not(svg svg)") || el; }
    const w = el.closest(WORDY);
    if (w && w !== sc && sc.contains(w)) return w;
    while (INLINE.test(el.tagName) && el.parentElement !== sc && [...el.parentElement.children].every((c) => INLINE.test(c.tagName))) el = el.parentElement;
    return el;
  }
  function thing(hit, x, y, W, H) {
    const sc = hit.closest("[data-scene], [data-composition-src]") || root;
    if (hit === sc) return null;
    const plan = sc.hasAttribute("data-scene") && sc.id === `scene-${sc.getAttribute("data-scene")}`;
    let el = null, name = "";
    if (plan) {
      for (let p = hit; p && p !== sc && !name; p = p.parentElement) {
        const c = p.matches(".card li") ? "li" : [...p.classList].find((k) => Object.hasOwn(FIELDS, k));
        if (c) { el = p; name = c === "li" ? `${side(p)} ${nth(p)} (${side(p)})` : typeof FIELDS[c] === "function" ? FIELDS[c](p, sc) : FIELDS[c]; }
      }
      if (!el) return null;
    } else el = owner(hit, sc);
    const tag = el.tagName.toLowerCase(), media = /^(img|video|canvas|svg)$/.test(tag) || !!el.ownerSVGElement || (plan && /\((src|bg)\)$|^(logo|device)$/.test(name));
    const at = wordsAt(el, x, y), css = getComputedStyle(el), r = el.getBoundingClientRect(), fills = r.width >= W * 0.9 && r.height >= H * 0.9;
    const painted = !fills && (solid(css.backgroundColor) > 0.1 || css.backgroundImage !== "none" || css.boxShadow !== "none" || (parseFloat(css.borderTopWidth) > 0 && solid(css.borderTopColor) > 0.1));
    if (!at && !media && !painted) return null;
    if (!plan) {
      const role = el.getAttribute("role") || "";
      const kind = /^[a-z]{3,20}$/.test(role) ? role : /^h[1-6]$/.test(tag) ? "heading" : { img: "picture", video: "video", canvas: "canvas", button: "button", a: "link" }[tag] || (at ? "text" : media ? "drawing" : "box");
      let own = called(el);
      for (let p = el.parentElement, i = 0; !own && p && p !== sc && p !== root && i < 3; p = p.parentElement, i++) if (called(p)) own = `in ${called(p)}`;
      name = own ? `${kind} ${own}` : kind;
    }
    const pic = el.matches("img, video") ? el : el.querySelector("img, video"), src = pic ? pic.getAttribute("src") || "" : "";
    const words = line(el.tagName === "CANVAS" ? "" : el.innerText || el.textContent, 80) || (pic && (line(pic.getAttribute("alt"), 80) || (src.startsWith("data:") ? "" : line(src.split(/[?#]/)[0].split("/").pop(), 80)))) || "";
    const b = at && !painted ? at : r;
    return { el, fills, scene: line(sc.getAttribute("data-scene") || (sc === root ? "" : sc.getAttribute("data-composition-id")), 80), name, words, box: [b.left / W, b.top / H, b.width / W, b.height / H] };
  }
  function what(fx, fy) {
    const W = num(root, "data-width", 1920), H = num(root, "data-height", 1080), x = fx * W, y = fy * H, found = [];
    picture(now());   // the moment Build shows, drawn (the newest one may still be waiting for its frame)
    const all = document.createElement("style");   // an overlay that lets clicks through is on the picture too
    all.textContent = "* { pointer-events: auto !important; }";
    doc.append(all);
    let hits;
    try { hits = document.elementsFromPoint(x, y); } finally { all.remove(); }
    for (const hit of hits.slice(0, 80)) {
      if (hit === root || !root.contains(hit)) continue;
      const shown = seen(hit);
      if (shown < 0.15) continue;
      const it = thing(hit, x, y, W, H);
      if (it && !found.some((f) => f.el === it.el)) found.push(it);
      if (shown > 0.95 && (hit.tagName === "VIDEO" || solid(getComputedStyle(hit).backgroundColor) > 0.95)) break;   // nothing under it shows
    }
    const on = found.filter((f) => !f.fills), first = on[0] || found[0];
    const next = first && on.find((f) => f !== first && !f.el.contains(first.el) && !first.el.contains(f.el));
    return [first, next].filter(Boolean).map(({ scene, name, words, box }) => ({ scene, name, words, box }));
  }

  window.addEventListener("message", (e) => {
    if (e.source !== window.parent || !e.data || e.data.spliced !== "preview" || !root) return;
    const d = e.data, n = (v, x) => (typeof v === "number" && Number.isFinite(v) ? v : x);
    if (d.type === "what") {
      let things = [];
      try { things = what(n(d.x, -1), n(d.y, -1)); } catch {}   // (a page that can't be read names nothing)
      tell({ type: "what", ask: n(d.ask, 0), things });
      return;
    }
    const was = state;
    state = { t: Math.max(0, n(d.t, state.t)), playing: !!d.playing, rate: n(d.rate, 1), muted: d.muted !== false, volume: n(d.volume, 1), jump: n(d.jump, 0) };
    got = performance.now();
    // the sound at once for anything the person did (play, pause, seek, volume); the picture on the next frame
    const jumped = state.jump !== moved;
    moved = state.jump;
    if (jumped || !state.playing || !was.playing || state.muted !== was.muted || state.volume !== was.volume || state.rate !== was.rate) sound(state.t, jumped);
    if (!drawing) drawing = requestAnimationFrame(draw);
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
    picture(0);
    const main = window.__timelines[root.getAttribute("data-composition-id")];
    const tlDur = main && typeof main.duration === "function" ? main.duration() : 0;
    tell({ type: "ready", duration: num(root, "data-duration", tlDur), width: w, height: h });
  }
  // after the film's own scripts (they register the timelines at the end of <body>) and its fonts and pictures
  if (document.readyState === "complete") start(); else window.addEventListener("load", () => start());
})();
