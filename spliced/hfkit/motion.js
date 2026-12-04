// Spliced's motion for HyperFrames films written as code: the film's profile as GSAP, so a film made in a profile
// moves the same whether it is a plan, a hand-written composition or a Remotion film. Copied into a film's kit/ by
// `spliced film kit` (with kit/profile.js, the film's profile); kit update keeps it current. Don't edit it.
//
// Film code never names a curve: it asks for a ROLE (enter, exit, move, ui, emphasis, camera, textReveal) and the
// profile decides how fast and on what curve. Everything goes on the composition's paused GSAP timeline, so every
// frame renders on its own.
//
//   const M = Spliced.motion, tl = gsap.timeline({ paused: true });
//   M.words(tl, "#title", 0.2);                          // words arrive in the profile's word style
//   M.enter(tl, ".card", 0.6, { move: "rise", role: "ui", stagger: true });
//   M.count(tl, "#stat", 42, 1.0, { suffix: "%" });
//   M.camera(tl, "#shot", { scale: 1 }, { scale: 1.06 }, 0, 4);
//   M.tween(tl, "#bar", { scaleX: 0 }, { scaleX: 1 }, 1.4, "emphasis");
//   const k = M.at("camera", t, 0.5, 3);                 // in frame code (3D, canvas): eased 0..1 at time t
//
// Spliced.look is the profile's colours, typefaces and logo; Spliced.three(fn) loads the kit's 3D (kit/3d.js).
(() => {
  "use strict";
  const P = window.SPLICED_PROFILE;
  const S = (window.Spliced = window.Spliced || {});
  if (!P) {
    console.error("Spliced: kit/profile.js must load before kit/motion.js (spliced film kit writes both into the page's head)");
    return;
  }
  S.profile = P;
  S.look = P.look;
  /** The film's size, the part of it words may use, and the smallest type a phone reads at a glance:
   * {w, h, vertical, safe: {top, right, bottom, left}, minText} in pixels (minText: 4% of the short side).
   * On 9:16 the safe area keeps words clear of what social players draw over a film (the top bar, the buttons down
   * the right, the caption at the bottom). Pictures may fill the whole frame; words stay inside. */
  S.frame = () => {
    const root = document.querySelector('[data-composition-id="main"]') || document.querySelector("[data-width]");
    const w = +(root && root.getAttribute("data-width")) || 1920, h = +(root && root.getAttribute("data-height")) || 1080;
    const F = P.safe || { tall: [0.16, 0.19, 0.36, 0.125], vertical: [0.08, 0.09, 0.08, 0.09], wide: 0.09 };
    let safe;
    if (h > w) {
      const [t, r, b, l] = h / w > 1.6 ? F.tall : F.vertical;
      safe = { top: Math.round(h * t), right: Math.round(w * r), bottom: Math.round(h * b), left: Math.round(w * l) };
    } else {
      const m = Math.round(Math.min(w, h) * F.wide);
      safe = { top: m, right: m, bottom: m, left: m };
    }
    return { w, h, vertical: h > w, safe, minText: Math.round(Math.min(w, h) * 0.04) };
  };
  const clamp01 = (x) => Math.max(0, Math.min(1, x));
  const role = (r) => P.roles[r] || P.roles.move;

  // the frame's size, for moves measured as a share of it
  const frame = () => {
    const root = document.querySelector('[data-composition-id="main"]') || document.querySelector("[data-width]");
    return { w: +(root && root.getAttribute("data-width")) || 1920, h: +(root && root.getAttribute("data-height")) || 1080 };
  };
  const size = (v) => {
    if (!Array.isArray(v)) return v;
    const f = frame();
    return Math.round((v[0] === "w" ? f.w : f.h) * v[1] * 10) / 10;
  };
  const sized = (o) => Object.fromEntries(Object.entries(o).map(([k, v]) => [k, size(v)]));

  // where things come from (fractions of the frame), as the plan's moves (hf.py ENTER, EXIT)
  const MOVES = {
    fade: [{ opacity: 0 }, { opacity: 1 }],
    rise: [{ opacity: 0, y: ["h", 0.04] }, { opacity: 1, y: 0 }],
    drop: [{ opacity: 0, y: ["h", -0.04] }, { opacity: 1, y: 0 }],
    "slide-left": [{ opacity: 0, x: ["w", 0.05] }, { opacity: 1, x: 0 }],
    "slide-right": [{ opacity: 0, x: ["w", -0.05] }, { opacity: 1, x: 0 }],
    scale: [{ opacity: 0, scale: 0.92 }, { opacity: 1, scale: 1 }],
    pop: [{ opacity: 0, scale: 0.6 }, { opacity: 1, scale: 1 }],
    blur: [{ opacity: 0, filter: "blur(18px)" }, { opacity: 1, filter: "blur(0px)" }],
    wipe: [{ clipPath: "inset(0% 100% 0% 0%)" }, { clipPath: "inset(0% 0% 0% 0%)" }],
  };
  const EXITS = {
    fade: { opacity: 0 }, fall: { opacity: 0, y: ["h", 0.03] }, lift: { opacity: 0, y: ["h", -0.03] },
    blur: { opacity: 0, filter: "blur(18px)" }, scale: { opacity: 0, scale: 1.06 },
  };
  const CHANGES = {
    fadeThrough: [{ opacity: 0 }, { opacity: 0 }],
    blurThrough: [{ opacity: 0, filter: "blur(16px)", y: -12 }, { opacity: 0, filter: "blur(16px)", y: 12 }],
    sharedAxisX: [{ opacity: 0, x: ["w", -0.05] }, { opacity: 0, x: ["w", 0.05] }],
    sharedAxisY: [{ opacity: 0, y: ["h", -0.05] }, { opacity: 0, y: ["h", 0.05] }],
    sharedAxisZ: [{ opacity: 0, scale: 1.08 }, { opacity: 0, scale: 0.92 }],
  };
  const REST = { opacity: 1, filter: "blur(0px)", y: 0, x: 0, scale: 1 };
  const staggerOf = (s) => (s === true ? P.stagger : +s || 0);
  // Cut on action: an arrival in a beat's first moments starts half there, so the first frame after a cut (a thumbnail,
  // a scrub, a pause) is never an empty stage. { build: true } builds from nothing on purpose (a black open).
  const CUT = 0.15;
  const onCut = (from, at, build) => (!build && at <= CUT && from.opacity !== undefined && from.opacity < 0.5 ? { ...from, opacity: 0.5 } : from);

  const M = {
    profile: P,
    /** The GSAP ease of a role (a function GSAP takes as `ease`). */
    ease: (r) => role(r).ease,
    /** Seconds a role takes. */
    seconds: (r) => role(r).seconds,
    /** Seconds between grouped items (words, cards, rows). */
    stagger: P.stagger,
    /** In frame code: a role's eased progress at time t for a move that starts at `start` (and lasts `seconds`, default the role's). */
    at(r, t, start = 0, seconds) {
      const d = seconds || role(r).seconds || 1;
      return t <= start ? 0 : role(r).ease(clamp01((t - start) / d));
    },
    /** Any change of properties on a role's curve and length: returns when it lands. */
    tween(tl, targets, from, to, at, r = "move", extra = {}) {
      const R = role(r);
      const st = staggerOf(extra.stagger);
      tl.fromTo(targets, sized(onCut(from, at, extra.build)), { ...sized(to), duration: extra.duration || R.seconds, ease: R.ease, ...(st ? { stagger: st } : {}) }, at);
      return at + (extra.duration || R.seconds);
    },
    /** Bring things in: move is where from (fade, rise, drop, slide-left, slide-right, scale, pop, blur, wipe). */
    enter(tl, targets, at, { move = "rise", role: r = "enter", stagger, build } = {}) {
      const [a, b] = MOVES[move] || MOVES.rise;
      return M.tween(tl, targets, a, b, at, r, { stagger, build });
    },
    /** Take things out: fade, fall, lift, blur, scale. */
    exit(tl, targets, at, { move = "fade", role: r = "exit", stagger } = {}) {
      const R = role(r), st = staggerOf(stagger);
      tl.to(targets, { ...sized(EXITS[move] || EXITS.fade), duration: R.seconds, ease: R.ease, ...(st ? { stagger: st } : {}) }, at);
      return at + R.seconds;
    },
    /** A line's words arriving one by one in the profile's word style (sharpen, greyToInk or typewriter). The element's
     * words are wrapped once in <span class="w">, keeping any markup around them; unsaid words keep their place. */
    words(tl, el, at, { stagger, build } = {}) {
      const node = typeof el === "string" ? document.querySelector(el) : el;
      if (!node) return at;
      const ws = split(node);
      const st = stagger === undefined ? P.stagger : staggerOf(stagger);
      const R = role("textReveal");
      if (P.text === "greyToInk") {
        tl.fromTo(ws, { opacity: 0.25 }, { opacity: 1, duration: R.seconds, ease: R.ease, stagger: st }, at);
      } else if (P.text === "typewriter") {
        tl.fromTo(ws, onCut({ opacity: 0 }, at, build), { opacity: 1, duration: 0.01, stagger: st * 1.5 }, at);
      } else {
        tl.fromTo(ws, onCut({ opacity: 0, filter: "blur(10px)", y: size(["h", 0.02]) }, at, build), { opacity: 1, filter: "blur(0px)", y: 0, duration: R.seconds, ease: R.ease, stagger: st }, at);
      }
      return at + R.seconds + st * (ws.length - 1);
    },
    /** A number counting up to `to` (decimals, prefix, suffix, from), on a role's curve. */
    count(tl, el, to, at, { from = 0, decimals = 0, prefix = "", suffix = "", role: r = "move", duration } = {}) {
      const node = typeof el === "string" ? document.querySelector(el) : el;
      const R = role(r), v = { n: from };
      const show = () => { if (node) node.textContent = prefix + v.n.toLocaleString("en-US", { minimumFractionDigits: decimals, maximumFractionDigits: decimals }) + suffix; };
      show();
      tl.to(v, { n: to, duration: duration || Math.max(R.seconds, 1.2), ease: R.ease, onUpdate: show }, at);
      return at + (duration || Math.max(R.seconds, 1.2));
    },
    /** A slow move over `seconds` on the camera's curve (a push on a picture, a drift). */
    camera(tl, targets, from, to, at, seconds) {
      return M.tween(tl, targets, from, to, at, "camera", { duration: seconds });
    },
    /** One view handing over to the next at `at`, in the profile's scene change (or `kind`: cut, fadeThrough,
     * blurThrough, sharedAxisX, sharedAxisY, sharedAxisZ). Returns its seconds. */
    change(tl, from, to, at, kind) {
      const k = kind || P.viewChange.kind, s = P.viewChange.seconds || 0.6;
      if (k === "cut" || !CHANGES[k]) {
        tl.set(from, { autoAlpha: 0 }, at).set(to, { autoAlpha: 1 }, at);
        return 0;
      }
      const [out, inn] = CHANGES[k];
      if (k !== "fadeThrough" && k !== "blurThrough") tl.to(from, { ...sized(out), duration: s, ease: P.curves.emphasizedAccelerate }, at);
      else tl.set(from, { autoAlpha: 0 }, at + s);
      tl.fromTo(to, { ...sized(inn), autoAlpha: 0 }, { ...Object.fromEntries(Object.keys(inn).map((x) => [x, REST[x]])), autoAlpha: 1, duration: s, ease: P.curves.emphasizedDecelerate }, at);
      return s;
    },
    /** Held things never quite still: a slow float from `at` until `until`, scaled by the profile's idle. */
    idle(tl, targets, at, until) {
      if (!P.idle || until - at < 2) return;
      const period = 1.8, reps = Math.floor((until - at) / period) - 1;
      if (reps >= 1) tl.to(targets, { y: -size(["h", 0.004 * P.idle]), duration: period, ease: "sine.inOut", yoyo: true, repeat: reps }, at);
    },
  };
  // ---------- springs, symbol effects, holds and the container transform (the Remotion kit's apple.ts, hold.ts,
  // M3Transitions.tsx: the same formulas) ----------
  const spring = (s, w, z) => {
    if (s <= 0) return 0;
    if (z < 1) { const wd = w * Math.sqrt(1 - z * z); return 1 - Math.exp(-z * w * s) * (Math.cos(wd * s) + ((z * w) / wd) * Math.sin(wd * s)); }
    if (z === 1) return 1 - Math.exp(-w * s) * (1 + w * s);
    const r = Math.sqrt(z * z - 1), r1 = -w * (z - r), r2 = -w * (z + r);
    return 1 + (r2 * Math.exp(r1 * s) - r1 * Math.exp(r2 * s)) / (r1 - r2);
  };
  const apple = (s, duration, bounce) => spring(s, (2 * Math.PI) / duration, bounce >= 0 ? 1 - bounce : 1 / (1 + bounce));
  const fx = (scale = 1, x = 0, y = 0, rot = 0, opacity = 1, blur = 0) =>
    ({ transform: `translate(${x}px, ${y}px) rotate(${rot}deg) scale(${scale})`, opacity, filter: blur ? `blur(${blur}px)` : "none" });
  /** Symbol effects (Apple's SF Symbols), as functions of s, seconds since the effect started. */
  const SYMBOLS = {
    bounce: (s) => {   // a quick squash and spring back: a tap, a "done"
      if (s < 0) return fx();
      const k = s < 0.09 ? Math.sin((s / 0.09) * (Math.PI / 2)) : 1 - apple(s - 0.09, 0.45, 0.45);
      return fx(1 - 0.18 * k, 0, s < 0.09 ? 0 : -10 * Math.sin(Math.min(1, (s - 0.09) / 0.35) * Math.PI));
    },
    pulse: (s, o) => (s < 0 ? fx() : fx(1, 0, 0, 0, 1 - 0.55 * Math.sin(((s % (o.period || 1.2)) / (o.period || 1.2)) * Math.PI) ** 2)),   // "working on it"
    breathe: (s, o) => {   // presence swells and recedes
      if (s < 0) return fx();
      const p = (1 - Math.cos(((s % (o.period || 2.4)) / (o.period || 2.4)) * 2 * Math.PI)) / 2;
      return fx(1 + 0.1 * p, 0, 0, 0, 0.75 + 0.25 * p);
    },
    wiggle: (s, o) => (s < 0 ? fx() : fx(1, 0, 0, (o.deg || 14) * Math.exp(-5 * s) * Math.sin(2 * Math.PI * 3.2 * s))),   // "look here"
    rotate: (s, o) => fx(1, 0, 0, s < 0 ? 0 : s * 360 * (o.rps || 0.8)),   // in progress
    appear: (s) => fx(Math.max(0, apple(s, 0.4, 0.25)), 0, 0, 0, Math.min(1, Math.max(0, s / 0.12))),   // springs in from nothing
    out: (s) => { if (s < 0) return fx(); const k = Math.min(1, s / 0.16); return fx(1 - 0.5 * k, 0, 0, 0, 1 - k, 6 * k); },   // replace: the old one leaves
    in: (s) => {   // replace: the new one springs up
      if (s < 0.08) return fx(0.5, 0, 0, 0, 0, 6);
      const o = Math.min(1, (s - 0.08) / 0.14);
      return fx(0.5 + 0.5 * apple(s - 0.08, 0.42, 0.3), 0, 0, 0, o, 6 * (1 - o));
    },
  };
  const SYMBOL_SECONDS = { bounce: 0.7, wiggle: 1.2, appear: 0.7, out: 0.2, in: 0.7 };
  const els = (t) => (typeof t === "string" ? Array.from(document.querySelectorAll(t)) : Array.isArray(t) ? t : t ? [t] : []);
  const apply = (targets, f) => els(targets).forEach((el) => Object.assign(el.style, f));

  /** A symbol effect at `at`: bounce, pulse, breathe, wiggle, rotate, appear, or a replace (out on the old, in on the
   * new, at the same moment). pulse, breathe and rotate repeat for `seconds` (default 2.4); opts: period, deg, rps. */
  M.symbol = (tl, targets, at, kind = "bounce", o = {}) => {
    const f = SYMBOLS[kind] || SYMBOLS.bounce, d = o.seconds || SYMBOL_SECONDS[kind] || 2.4, v = { s: 0 };
    const before = f(-1, o);
    if (before.opacity !== 1 || before.transform !== fx().transform) tl.set(els(targets), before, 0);   // appear, in: hidden until then
    tl.to(v, { s: d, duration: d, ease: "none", onUpdate: () => apply(targets, f(v.s, o)) }, at);
    return at + d;
  };
  /** A held shot never quite stops: a slow push from `at` until `until` (the kit's holdPush: 0.25% a frame). */
  M.hold = (tl, targets, at, until, rate = 0.0025) => {
    const d = Math.max(0.1, until - at), end = Math.pow(1 + rate, d * 30);
    tl.fromTo(targets, { scale: 1 }, { scale: end, duration: d, ease: (x) => (Math.pow(1 + rate, d * 30 * x) - 1) / (end - 1) }, at);
    return until;
  };
  /** The container transform: `box` (a card) grows from fromBox to toBox, {x, y, w, h, r} in pixels, its corner
   * radius with it, while what it holds fades through: `from` out in the first 30%, `to` in from 30% to 80%, each
   * scaled to the box's width so nothing reflows (lay `from` out at fromBox's width, `to` at toBox's). On the
   * profile's move curve, over `seconds` (default twice the move's). */
  M.morph = (tl, box, from, to, at, { fromBox, toBox, seconds } = {}) => {
    const R = role("move"), d = seconds || R.seconds * 2, v = { p: 0 };
    const lerp = (a, b, k) => a + (b - a) * k, seg = (p, a, b) => Math.max(0, Math.min(1, (p - a) / (b - a)));
    const draw = () => {
      const e = R.ease(v.p), b = { x: lerp(fromBox.x, toBox.x, e), y: lerp(fromBox.y, toBox.y, e), w: lerp(fromBox.w, toBox.w, e), h: lerp(fromBox.h, toBox.h, e), r: lerp(fromBox.r || 0, toBox.r || 0, e) };
      apply(box, { left: b.x + "px", top: b.y + "px", width: b.w + "px", height: b.h + "px", borderRadius: b.r + "px", overflow: "hidden" });
      apply(from, { transformOrigin: "0 0", transform: `scale(${b.w / fromBox.w})`, opacity: 1 - seg(v.p, 0, 0.3) });
      apply(to, { transformOrigin: "0 0", transform: `scale(${b.w / toBox.w})`, opacity: P.curves.emphasizedDecelerate(seg(v.p, 0.3, 0.8)) });
    };
    tl.set(v, { p: 0, onComplete: draw }, 0);
    tl.to(v, { p: 1, duration: d, ease: "none", onUpdate: draw }, at);
    draw();
    return at + d;
  };
  S.motion = M;

  /** A film grade for footage (the Remotion kit's FilmGrade, without its grain): muted colour, deep blacks, teal
   * shadows, warm highlights, a soft vignette. On pictures and clips only, never type or UI. */
  const GRADES = {
    apple: { saturate: 0.8, r: "0 0.04 0.19 0.45 0.70 0.89 1.0", g: "0 0.06 0.22 0.45 0.67 0.85 0.96", b: "0.01 0.09 0.23 0.43 0.61 0.77 0.88", vignette: 0.28 },
  };
  S.grade = (targets, look = "apple") => {
    const L = GRADES[look] || GRADES.apple, id = "spliced-grade-" + look;
    if (!document.getElementById(id)) {
      const ns = "http://www.w3.org/2000/svg", svg = document.createElementNS(ns, "svg");
      svg.setAttribute("width", "0"); svg.setAttribute("height", "0"); svg.style.position = "absolute";
      svg.innerHTML = `<filter id="${id}" color-interpolation-filters="sRGB"><feColorMatrix type="saturate" values="${L.saturate}"/>`
        + `<feComponentTransfer><feFuncR type="table" tableValues="${L.r}"/><feFuncG type="table" tableValues="${L.g}"/><feFuncB type="table" tableValues="${L.b}"/></feComponentTransfer></filter>`;
      document.body.appendChild(svg);
    }
    els(targets).forEach((el) => {
      el.style.filter = `url(#${id})`;
      if (L.vignette && el.parentElement && !el.parentElement.querySelector(":scope > .spliced-vignette")) {
        const v = document.createElement("div");
        v.className = "spliced-vignette";
        Object.assign(v.style, { position: "absolute", inset: "0", pointerEvents: "none", background: `radial-gradient(120% 90% at 50% 50%, transparent 55%, rgba(0,0,0,${L.vignette}))` });
        el.after(v);
      }
    });
  };

  /** Wrap an element's words in <span class="w">, once. */
  function split(node) {
    if (node.__splicedWords) return node.__splicedWords;
    const walk = document.createTreeWalker(node, NodeFilter.SHOW_TEXT);
    const texts = [];
    while (walk.nextNode()) texts.push(walk.currentNode);
    for (const t of texts) {
      const parts = t.textContent.split(/(\s+)/);
      const frag = document.createDocumentFragment();
      for (const p of parts) {
        if (!p) continue;
        if (/^\s+$/.test(p)) { frag.append(p); continue; }
        const w = document.createElement("span");
        w.className = "w";
        w.style.display = "inline-block";
        w.textContent = p;
        frag.append(w);
      }
      t.replaceWith(frag);
    }
    return (node.__splicedWords = Array.from(node.querySelectorAll(".w")));
  }

  // ---------- 3D: the kit's kit/3d.js, loaded when a film asks for it ----------
  let n = 0;
  /** Load the kit's 3D and run fn(module) with it ({stage, shots, between, finish, onScreen, THREE, ...}). The render
   * waits until fn has finished and every model it asked for is in. */
  S.three = (fn) => {
    const key = "spliced-3d-" + ++n;
    window.__hf = window.__hf || {};
    window.__hf.buildReady = window.__hf.buildReady || {};
    let done;
    window.__hf.buildReady[key] = new Promise((r) => (done = r));
    const timer = setTimeout(() => {
      console.error("Spliced 3D: three.js or a model didn't load in 30 s (offline, or a file that isn't the pinned one), so the 3D is empty");
      done();
    }, 30000);
    return import("spliced/3d.js")
      .then(async (mod) => {
        const before = mod.stages.length;
        await fn(mod);
        await Promise.all(mod.stages.slice(before).map((s) => s.ready()));
      })
      .catch((e) => console.error("Spliced 3D: " + (e && e.message ? e.message : e)))
      .finally(() => { clearTimeout(timer); done(); });
  };
})();
