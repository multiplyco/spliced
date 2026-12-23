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
//   const root = Spliced.fit("open");                    // the beat's root, with the frame in its CSS: calc(96 * var(--u))
//   el.textContent = Spliced.words("open.title", "One place");   // words the person can change in the app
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
   * {w, h, vertical, safe: {top, right, bottom, left}, minText, u, shape} in pixels (minText: 4% of the short side; u: one
   * unit, the short side / 1080; shape: wide, square, portrait or tall).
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
    return { w, h, vertical: h > w, safe, minText: Math.round(Math.min(w, h) * 0.04), u: Math.min(w, h) / 1080,
      shape: h / w > 1.6 ? "tall" : h / w > 1.1 ? "portrait" : w / h > 1.1 ? "wide" : "square" };
  };
  /** A beat's root, by the beat's id, with the frame in its CSS, so the beat is laid out from the frame and fits every shape:
   *   var(--u)       one unit: the short side / 1080. A size is calc(96 * var(--u)), never 96px
   *   var(--safe)    the safe area as padding; --safe-top, --safe-right, --safe-bottom and --safe-left each alone
   *   data-shape     wide, square, portrait or tall, for what can't only scale: #root[data-shape="tall"] .cols { ... }
   * A beat that calls this says it fits every shape. */
  S.fit = (id) => {
    const root = [...document.querySelectorAll("[data-composition-id]")].find((e) => e.getAttribute("data-composition-id") === id);
    if (!root) throw new Error(`Spliced.fit("${id}"): no beat has this id. It is the data-composition-id of the beat's root`);
    const f = S.frame(), px = (n) => n + "px", sides = ["top", "right", "bottom", "left"];
    root.style.setProperty("--u", px(f.u));
    for (const s of sides) root.style.setProperty("--safe-" + s, px(f.safe[s]));
    root.style.setProperty("--safe", sides.map((s) => px(f.safe[s])).join(" "));
    // (the page's host and the beat's own #root are two elements: HyperFrames takes the id off the inner one in a render)
    for (const el of [root, ...root.querySelectorAll(":scope > [data-hf-inner-root], :scope > [data-composition-id]")]) el.setAttribute("data-shape", f.shape);
    return root;
  };
  /** A line of the film's own words, by name ("<beat>.<name>"). The person can change it in the app: theirs shows in place of
   * the text it was written over, until the text here is another one. A plain string: set it with textContent. */
  S.words = (key, text) => {
    const w = (window.SPLICED_WORDS || {})[key];
    return w && w.from === text ? w.to : text;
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
    return Math.round((v[0] === "w" ? f.w : v[0] === "u" ? Math.min(f.w, f.h) / 1080 : f.h) * v[1] * 10) / 10;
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
  S.motion = M;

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
