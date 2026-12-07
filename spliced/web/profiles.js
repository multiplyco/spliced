/* Profiles (#/profiles): the looks the project's films are made in. Each keeps a palette, a typeface, a motion (a base
   motion profile and what this look changes about it), the scenes that show it, its own words (PROFILE.md) and the
   rules learned while making films. One can be the default: briefs start in it. Every brief can choose another, or
   none: then the reference is recreated as it is, in its own look.

   The data is the server's (/api/profiles, profiles.py, the same as `spliced profile`); this shows it and edits it.
   Other views use: Profiles.pick (a menu of choices), Profiles.line (what a prompt says about the choice),
   Profiles.splitCopy (a copy button with its profile beside it), Profiles.pinRow (a scene's "shows the look of"). */
window.Profiles = (() => {
"use strict";
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const h = (html) => { const t = document.createElement("template"); t.innerHTML = html.trim(); return t.content.firstElementChild; };
const icon = (n) => window.icon(n);
const toast = (m, ms) => window.crToast?.(m, ms);
const NONE = "none";
let list = [], def = "", motion = {}, knobs = {}, kit = {}, starts = [], fonts = null;
const listeners = new Set();

async function load() {
  try {
    const j = await (await fetch("/api/profiles", { cache: "no-store" })).json();
    list = j.profiles || []; def = j.default || ""; motion = j.motion || {}; knobs = j.knobs || {}; kit = j.kit || {}; starts = j.motions || [];
  } catch {}
  listeners.forEach((fn) => fn());
  return list;
}
const ready = load();
async function post(body) {
  const r = await fetch("/api/profiles", { method: "POST", body: JSON.stringify(body) });
  const j = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(j.error || "Couldn't save it");
  list = j.profiles || list; def = j.default ?? def; starts = j.motions || starts;
  listeners.forEach((fn) => fn());
  if (j.brought?.length) toast(`${j.brought[0]}: your change goes with this branch`, 4200);
  return j;
}
const get = (slug) => list.find((p) => p.slug === slug);
/** A stored choice ("" = the project's default) as a profile's slug, or "none". */
const resolve = (v) => (v === NONE ? NONE : v && get(v) ? v : def || NONE);
const name = (v) => { const r = resolve(v); return r === NONE ? "No profile" : get(r).name; };

/** What a prompt says about the profile it is made in. many: a board (several references) rather than one film or scene. */
function line(v, { many = false } = {}) {
  const r = resolve(v);
  if (r === NONE) return `Profile: none. Recreate what ${many ? "each referenced scene" : "the reference"} shows, in its own look: its framing, palette, type, copy and motion as they are. Don't move it into a profile or house style; follow "A study of one film" in the make-film skill${many ? ", beat by beat" : ""}.`;
  const p = get(r);
  return `Profile: ${p.name}. Make it in this profile: read \`${SP.cmd("profile", "show", r)}\` first. Its look, its motion (built on \`${p.motion.base}\`) and its rules win over the kit's defaults. Recreate the referenced ${many ? "scenes'" : "scene's"} choreography inside it: borrow the move, not the reference's look.`;
}

const remembered = (ctx, fallback) => localStorage.getItem(`cr.profileFor.${ctx}`) ?? fallback;
const remember = (ctx, v) => localStorage.setItem(`cr.profileFor.${ctx}`, v);

/** A menu of the choices: every profile, then none; the current one ticked. */
function pick(anchor, current, onPick) {
  const r = resolve(current);
  CR.menu(anchor, [
    ...list.map((p) => ({ value: p.slug, on: r === p.slug, html: `<span class="pf-dots">${dots(p.palette, 3)}</span><span class="lbl">${esc(p.name)}</span><span class="c">${p.slug === def ? "default" : ""}</span>` })),
    { value: NONE, sep: list.length > 0, on: r === NONE, html: `<span class="pf-dots"><i class="none"></i></span><span class="lbl">No profile</span><span class="c">copy it as it is</span>` },
    { value: "__manage", sep: true, html: `${icon("palette")}<span class="lbl">${list.length ? "Manage profiles" : "Make a profile"}</span>` },
  ], (v) => { if (v === "__manage") location.hash = "#/profiles"; else onPick(v); });
}

/** A copy button with the profile it copies for beside it: the first part copies, the second picks another profile.
    make(choice) gives the text; ctx remembers the choice per kind of brief; fallback is the first choice ("" = default). */
function splitCopy({ ctx, fallback = "", text, title, make, msg }) {
  const el = h(`<span class="pf-split"><button class="icon-btn sm primary" data-a="copy" title="${esc(title)}">${icon("copy")}${esc(text)}</button><button class="pf-for" data-a="for"></button></span>`);
  const paint = () => { const v = remembered(ctx, fallback), r = resolve(v), b = el.querySelector('[data-a="for"]');
    b.innerHTML = `<span class="pf-dots">${r === NONE ? `<i class="none"></i>` : dots(get(r).palette, 3)}</span>${esc(name(v))}${icon("chevron-down")}`;
    b.title = `Copied for: ${name(v)}. Choose another profile, or No profile to copy the reference as it is`; };
  el.querySelector('[data-a="copy"]').onclick = () => CR.copy(make(remembered(ctx, fallback)), msg);
  el.querySelector('[data-a="for"]').onclick = (e) => pick(e.currentTarget, remembered(ctx, fallback), (v) => { remember(ctx, v); paint(); CR.copy(make(v), msg); });
  paint(); ready.then(paint);
  return el;
}
const briefFor = (ctx, fallback, make) => make(remembered(ctx, fallback));

/** A scene's row of profiles it shows the look of: click one to pin the scene to it, or take it out. */
function pinRow(key) {
  const el = h(`<div class="d-sec pf-pins" hidden><h5>Shows the look of</h5><div class="pf-chips"></div></div>`);
  const paint = () => {
    el.hidden = !list.length;
    el.querySelector(".pf-chips").innerHTML = list.map((p) => { const on = p.scenes.includes(key);
      return `<button class="pf-chip ${on ? "on" : ""}" data-p="${esc(p.slug)}" title="${on ? `Take it out of ${esc(p.name)}` : `Add it to ${esc(p.name)}'s scenes: ${esc(SP.ai)} looks at them before building in it`}">${on ? icon("check") : icon("plus")}${esc(p.name)}</button>`; }).join("");
    el.querySelectorAll(".pf-chip").forEach((b) => (b.onclick = async () => {
      const p = get(b.dataset.p), on = p.scenes.includes(key);
      try { await post({ op: on ? "unpin" : "pin", profile: p.slug, scene: key }); toast(on ? `Taken out of ${p.name}` : `Added to ${p.name}`); paint(); } catch (e) { toast(e.message); }
    }));
  };
  ready.then(paint);
  return el;
}

/* ---------- colour ---------- */
const rgb = (hx) => { let s = String(hx).replace("#", ""); if (s.length === 3) s = [...s].map((c) => c + c).join(""); const n = parseInt(s.slice(0, 6), 16); return [(n >> 16) & 255, (n >> 8) & 255, n & 255]; };
const lum = (hx) => { const [r, g, b] = rgb(hx).map((v) => { v /= 255; return v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4; }); return 0.2126 * r + 0.7152 * g + 0.0722 * b; };
const contrast = (a, b) => { const [x, y] = [lum(a), lum(b)].sort((m, n) => n - m); return (x + 0.05) / (y + 0.05); };
const sat = (hx) => { const [r, g, b] = rgb(hx); const mx = Math.max(r, g, b), mn = Math.min(r, g, b); return mx ? (mx - mn) / mx : 0; };
const dist = (a, b) => { const [x, y] = [rgb(a), rgb(b)]; return Math.hypot(x[0] - y[0], x[1] - y[1], x[2] - y[2]); };
const toHex = (c) => "#" + c.map((v) => Math.round(v).toString(16).padStart(2, "0")).join("").toUpperCase();
const dots = (pal, n) => (pal || []).slice(0, n).map((c) => `<i style="background:${esc(c.hex)}"></i>`).join("") || `<i class="none"></i>`;
/** The roles a palette plays on a stage: background (the first colour), ink (most contrast with it), accent (most colourful of the rest). */
function roles(pal) {
  const hx = (pal || []).map((c) => c.hex);
  const bg = hx[0] || "#151517";
  const ink = [...hx.slice(1), "#FFFFFF", "#111111"].sort((a, b) => contrast(b, bg) - contrast(a, bg))[0];
  const rest = hx.filter((x) => x !== bg && x !== ink);
  const accent = rest.sort((a, b) => sat(b) - sat(a))[0] || (lum(bg) > 0.5 ? "#2A2A2E" : "#DFDFE3");
  return { bg, ink, accent, second: rest.find((x) => x !== accent) || accent };
}
/** A palette from scenes' own palettes: their colours clustered, the most common first. */
function paletteFrom(keys) {
  const all = keys.flatMap((k) => { const s = CR.scene(k); return (s?.palette || s?.upload?.palette || []); }).filter((x) => /^#[0-9a-f]{3,8}$/i.test(x));
  const groups = [];
  for (const c of all) { const g = groups.find((x) => dist(x.c, c) < 48); if (g) { g.n++; g.sum = g.sum.map((v, i) => v + rgb(c)[i]); g.c = toHex(g.sum.map((v) => v / g.n)); } else groups.push({ c, n: 1, sum: rgb(c) }); }
  return groups.sort((a, b) => b.n - a.n).slice(0, 6).map((g) => ({ hex: g.c }));
}
/** How close a scene's palette is to the profile's: the mean distance from each of its colours to the nearest of ours. */
function closeness(s, pal) {
  const sp = s.palette || s.upload?.palette || [];
  if (!sp.length || !pal.length) return 999;
  return sp.reduce((t, c) => t + Math.min(...pal.map((p) => dist(c, p.hex))), 0) / sp.length;
}

/* ---------- motion ---------- */
const KNOB = {
  pace: { label: "Pace", min: 0.5, max: 2, step: 0.05, show: (v) => v === 1 ? "as the base" : `${v.toFixed(2)}x ${v > 1 ? "slower" : "brisker"}`, tip: "How long every move takes, against the base. Right is slower" },
  bounce: { label: "Bounce", min: 0, max: 0.5, step: 0.01, show: (v) => v === 0 ? "none" : v < 0.12 ? "a touch" : v < 0.25 ? "a little" : "playful", tip: "Overshoot when UI and emphasis land" },
  stagger: { label: "Stagger", min: 0, max: 0.3, step: 0.01, show: (v) => `${Math.round(v * 1000)} ms`, tip: "Time between grouped items: words, cards, rows" },
  idle: { label: "Float", min: 0, max: 1, step: 0.05, show: (v) => v === 0 ? "still" : v < 0.4 ? "a little" : "drifting", tip: "How much things float while they are held on screen" },
};
const CHOICE = {
  transition: { label: "Scene changes", tip: "How one scene becomes the next. Pick as many as fit the look: the first you pick leads, the others are for the scenes that call for them", opts: [
    ["cut", "Cut", "A straight cut"], ["cut-on-beat", "On the beat", "A cut on the music's beat"], ["match-cut", "Match cut", "The next shot shares a shape, place or motion with the last"],
    ["blur", "Blur", "Blur out of one scene, sharpen into the next"], ["fade", "Fade", "A fade through"], ["dip", "Dip", "A dip through a colour"],
    ["slide", "Slide", "The next scene slides in"], ["push-in", "Push in", "The old scene grows and fades, the new one settles in"], ["whip", "Whip pan", "A fast blurred move into the next scene"],
    ["wipe", "Wipe", "A line wipes the next scene on"], ["colour-wipe", "Colour wipe", "A flat colour sweeps across and carries the cut"], ["iris", "Iris", "A circle closes on one scene and opens the next"],
    ["morph", "Morph", "An element of one scene becomes the next"], ["carry", "Carry", "An element stays while the world changes around it"], ["pull-out", "Pull out", "The old scene shrinks away into the new one"],
    ["one-move", "One move", "One unbroken camera move, the cuts hidden in it"]] },
  text: { label: "Words", tip: "How words arrive. Pick as many as fit the look: the first you pick leads", opts: [
    ["sharpen", "Sharpen", "Words sharpen in from a blur"], ["grey-to-ink", "Grey to ink", "Words land light grey, then darken"], ["word-by-word", "Word by word", "A word at a time, rising"],
    ["typewriter", "Typewriter", "Typed letter by letter"], ["mask-reveal", "Mask reveal", "Lines wipe up out of a mask"], ["highlight", "Highlight", "A line lights up word by word, as if read aloud"],
    ["kinetic", "Kinetic", "Type moves big: scale and tracking"], ["slot-reel", "Slot reel", "A word spins through options and lands"], ["scramble", "Scramble", "Letters scramble, then resolve"],
    ["swap", "Word swap", "One word in a line swaps in place"], ["fly-past", "Fly past", "Type scales past the lens"]] },
};
const OLDNAME = { blurThrough: "blur", fadeThrough: "fade", sharedAxisX: "slide", sharedAxisZ: "push-in", greyToInk: "grey-to-ink" };
const asList = (v) => [].concat(v || []).map((x) => OLDNAME[x] || x);
const baseOf = (m) => kit[m.base] || kit.soft || { pace: 1, bounce: 0, stagger: 0.1, transition: ["cut"], text: ["sharpen"], idle: 0.5, curve: [0.2, 0.8, 0.2, 1], enter: 0.6 };
const val = (m, k) => { const v = k in m ? m[k] : baseOf(m)[k]; return k in CHOICE ? asList(v) : v; };
const labelOf = (k, x) => CHOICE[k].opts.find((o) => o[0] === x)?.[1] || x;

/* Scene changes and word styles, played: the stage at the top and the small pictures beside each setting use these.
   playChange: frame A becomes frame B the way `kind` does it. Returns when it is done (ms from now). */
function playChange(A, B, kind, { dur, delay = 0, curve, w = 1 }) {
  const cut = ["cut", "cut-on-beat", "match-cut"].includes(kind), D = cut ? 1 : kind === "whip" ? dur * 0.7 : kind === "carry" || kind === "one-move" ? dur * 1.3 : dur;
  const out = (frames, o = {}) => A.animate(frames, { duration: D, delay, fill: "forwards", easing: "cubic-bezier(0.4,0,1,1)", ...o });
  const inn = (frames, o = {}) => B.animate(frames, { duration: D, delay, fill: "forwards", easing: curve, ...o });
  const hideA = () => out([{ opacity: 1 }, { opacity: 1, offset: 0.98 }, { opacity: 0 }]);
  const px = (n) => `${n * w}px`;
  switch (kind) {
    case "blur": out([{ filter: "blur(0)", opacity: 1 }, { filter: `blur(${px(14)})`, opacity: 0 }]); inn([{ filter: `blur(${px(14)})`, opacity: 0 }, { filter: "blur(0)", opacity: 1 }], { delay: delay + D * 0.45 }); return delay + D * 1.45;
    case "fade": out([{ opacity: 1 }, { opacity: 0 }]); inn([{ opacity: 0 }, { opacity: 1 }], { delay: delay + D * 0.45 }); return delay + D * 1.45;
    case "dip": out([{ opacity: 1 }, { opacity: 0 }]); inn([{ opacity: 0 }, { opacity: 1 }], { delay: delay + D * 1.1 }); return delay + D * 2.1;
    case "slide": out([{ transform: "none", opacity: 1 }, { transform: "translateX(-30%)", opacity: 0 }]); inn([{ transform: "translateX(30%)", opacity: 0 }, { transform: "none", opacity: 1 }]); break;
    case "push-in": out([{ transform: "none", opacity: 1 }, { transform: "scale(1.15)", opacity: 0 }]); inn([{ transform: "scale(0.88)", opacity: 0 }, { transform: "none", opacity: 1 }]); break;
    case "whip": out([{ transform: "none", filter: "blur(0)" }, { transform: "translateX(-70%)", filter: `blur(${px(10)})` }], { easing: "cubic-bezier(0.7,0,1,1)" });
      inn([{ transform: "translateX(70%)", filter: `blur(${px(10)})`, opacity: 1 }, { transform: "none", filter: "blur(0)", opacity: 1 }], { easing: "cubic-bezier(0,0,0.2,1)" }); break;
    case "wipe": inn([{ clipPath: "inset(0 100% 0 0)", opacity: 1 }, { clipPath: "inset(0 0 0 0)", opacity: 1 }], { easing: "cubic-bezier(0.65,0,0.35,1)" }); hideA(); break;
    case "colour-wipe": inn([{ clipPath: "inset(100% 0 0 0)", opacity: 1 }, { clipPath: "inset(0 0 0 0)", opacity: 1 }], { easing: "cubic-bezier(0.65,0,0.35,1)" }); hideA(); break;
    case "iris": inn([{ clipPath: "circle(0% at 50% 50%)", opacity: 1 }, { clipPath: "circle(75% at 50% 50%)", opacity: 1 }]); hideA(); break;
    case "morph": inn([{ clipPath: "inset(38% 34% round 30%)", opacity: 1 }, { clipPath: "inset(0 0 round 0)", opacity: 1 }]); hideA(); break;
    case "carry": out([{ opacity: 1 }, { opacity: 0 }], { easing: "linear" }); inn([{ opacity: 0 }, { opacity: 1 }], { easing: "linear" }); break;
    case "pull-out": out([{ transform: "none", opacity: 1 }, { transform: "scale(0.35)", opacity: 0 }]); inn([{ transform: "scale(1.25)", opacity: 0 }, { transform: "none", opacity: 1 }]); break;
    case "one-move": out([{ transform: "none" }, { transform: "translateY(-100%)" }], { easing: curve }); inn([{ transform: "translateY(100%)", opacity: 1 }, { transform: "none", opacity: 1 }]); break;
    default: out([{ opacity: 1 }, { opacity: 0 }]); inn([{ opacity: 0 }, { opacity: 1 }]);   // the cuts
  }
  return delay + D;
}
/* playWords: the words arrive the way `kind` does it. Returns when the last has landed (ms from now). */
const GLYPHS = "ABCDEFGHJKLMNPQRSTUVWXYZ0123456789#%&";
function playWords(spans, kind, { pace = 1, stagger = 0.08, delay = 0, curve, grey, ink, w = 1 }) {
  const st = Math.max(stagger, 0.03) * 1000, d = 520 * pace;
  let end = delay;
  const each = (frames, o = {}) => spans.forEach((s, i) => { const t = delay + i * (o.gap ?? st); s.animate(frames, { duration: o.dur ?? d, delay: t, easing: o.easing ?? curve, fill: "both" }); end = Math.max(end, t + (o.dur ?? d)); });
  spans.forEach((s) => { if (s.dataset.t) s.textContent = s.dataset.t; else s.dataset.t = s.textContent; });
  switch (kind) {
    case "grey-to-ink": each([{ opacity: 0, color: grey }, { opacity: 1, color: grey, offset: 0.35 }, { opacity: 1, color: ink }], { dur: d * 1.6 }); break;
    case "word-by-word": each([{ opacity: 0, transform: "translateY(40%)" }, { opacity: 1, transform: "none" }], { gap: st * 2.2 }); break;
    case "typewriter": { let t = delay; spans.forEach((s) => { const n = s.dataset.t.length, dd = 70 * n * pace; s.animate([{ clipPath: "inset(0 100% 0 0)" }, { clipPath: "inset(0 0 0 0)" }], { duration: dd, delay: t, easing: `steps(${n})`, fill: "both" }); t += dd + 60; }); end = t; break; }
    case "mask-reveal": each([{ clipPath: "inset(0 0 100% 0)", transform: "translateY(55%)" }, { clipPath: "inset(0 0 0 0)", transform: "none" }]); break;
    case "highlight": each([{ opacity: 1, color: grey }, { opacity: 1, color: ink }], { gap: st * 3, dur: d * 0.5, easing: "linear" }); break;
    case "kinetic": each([{ opacity: 0, transform: "scale(1.7)", letterSpacing: "0.25em" }, { opacity: 1, transform: "none", letterSpacing: "normal" }], { dur: d * 1.3 }); break;
    case "slot-reel": each([{ transform: "translateY(-160%)", filter: `blur(${2 * w}px)`, opacity: 0 }, { transform: "translateY(60%)", filter: `blur(${2 * w}px)`, opacity: 1, offset: 0.55 }, { transform: "translateY(-15%)", filter: "blur(0)", offset: 0.8 }, { transform: "none", filter: "blur(0)", opacity: 1 }], { dur: d * 1.4 }); break;
    case "scramble": spans.forEach((s, i) => {
      const real = s.dataset.t, t0 = delay + i * st, steps = 8;
      s.animate([{ opacity: 0 }, { opacity: 1 }], { duration: 1, delay: t0, fill: "both" });
      for (let k = 0; k <= steps; k++) setTimeout(() => { if (!s.isConnected) return; s.textContent = k === steps ? real : [...real].map((c, j) => (j < (k / steps) * real.length ? c : GLYPHS[(Math.random() * GLYPHS.length) | 0])).join(""); }, t0 + k * 55 * pace);
      end = Math.max(end, t0 + steps * 55 * pace);
    }); break;
    case "swap": { const last = spans[spans.length - 1]; each([{ opacity: 0 }, { opacity: 1 }], { gap: 0, dur: d * 0.6 });
      if (last) last.animate([{ transform: "none", opacity: 1 }, { transform: "translateY(-60%)", opacity: 0, offset: 0.45 }, { transform: "translateY(60%)", opacity: 0, offset: 0.55 }, { transform: "none", opacity: 1 }], { duration: d * 1.6, delay: delay + d, easing: curve, fill: "both" });
      end = delay + d * 2.6; break; }
    case "fly-past": each([{ opacity: 0, transform: "scale(3.2)", filter: `blur(${4 * w}px)` }, { opacity: 1, transform: "none", filter: "blur(0)" }], { dur: d * 1.2 }); break;
    default: each([{ opacity: 0, filter: `blur(${6 * w}px)`, transform: "translateY(30%)" }, { opacity: 1, filter: "blur(0)", transform: "none" }]);   // sharpen
  }
  return end;
}

/** A small stage that plays the look: its palette and typeface, a card arriving with its motion, words, a scene change. Loops. */
function stage(p, { big: large = false } = {}) {
  const el = h(`<div class="pf-stage ${large ? "big" : ""}"><div class="pf-fr a"><div class="pf-st-card"></div><div class="pf-words"></div></div><div class="pf-fr b"><div class="pf-big"></div></div>
    ${large ? `<button class="pf-replay" title="Play the motion again">${icon("rotate-cw")}</button>` : ""}</div>`);
  let timer = 0, cur = p, turn = 0;
  const paint = () => {
    const r = roles(cur.palette), font = cur.font ? `"${cur.font.replace(/"/g, "")}", ` : "";
    if (cur.font_source === "google") googleFace(cur.font);
    el.style.setProperty("--bg", r.bg); el.style.setProperty("--ink", r.ink); el.style.setProperty("--ac", r.accent); el.style.setProperty("--ac2", r.second);
    el.style.setProperty("--font", `${font}Inter, system-ui, sans-serif`);
    const words = (cur.about && cur.about.split(/\s+/).length <= 6 ? cur.about : cur.name).split(/\s+/).slice(0, 5);
    el.querySelector(".pf-words").innerHTML = words.map((w) => `<span>${esc(w)}</span>`).join(" ");
    el.querySelector(".pf-big").textContent = cur.name;
  };
  const play = () => {
    clearTimeout(timer);
    if (!el.isConnected && timer) return;
    const m = cur.motion, b = baseOf(m), pace = val(m, "pace"), bounce = val(m, "bounce"), stg = val(m, "stagger"), idle = val(m, "idle");
    const enter = b.enter * pace * 1000, ease = bounce > 0.01 ? `cubic-bezier(0.34, ${(1 + bounce * 2.4).toFixed(2)}, 0.64, 1)` : `cubic-bezier(${b.curve.join(",")})`;
    const [A, B] = el.querySelectorAll(".pf-fr"), card = el.querySelector(".pf-st-card"), words = [...el.querySelectorAll(".pf-words span")], big = el.querySelector(".pf-big");
    el.getAnimations({ subtree: true }).forEach((a) => a.cancel());
    A.style.opacity = 1; B.style.opacity = 0;
    card.animate([{ transform: "translateY(26%) scale(0.92)", opacity: 0 }, { transform: "none", opacity: 1 }], { duration: enter, easing: ease, fill: "both", delay: 150 });
    if (idle > 0.01) card.animate([{ transform: "translateY(0)" }, { transform: `translateY(${-3 * idle}%)` }, { transform: "translateY(0)" }], { duration: 2200, iterations: Infinity, delay: 150 + enter, composite: "add", easing: "ease-in-out" });
    const tl = val(m, "text"), trs = val(m, "transition"), wk = tl[turn % tl.length] || "sharpen", tk = trs[turn % trs.length] || "cut", curve = `cubic-bezier(${b.curve.join(",")})`;
    turn++;
    const landed = playWords(words, wk, { pace, stagger: stg, delay: 150 + enter * 0.5, curve, grey: "color-mix(in srgb, var(--ink) 30%, var(--bg))", ink: "var(--ink)", w: large ? 1 : 0.5 });
    const at = Math.max(150 + enter, landed) + 1100 * pace, dur = 520 * pace;
    if (tk === "dip") el.animate([{ background: "var(--bg)" }, { background: "var(--ac2)", offset: 0.5 }, { background: "var(--bg)" }], { duration: dur * 2.1, delay: at });
    const done = playChange(A, B, tk, { dur, delay: at, curve, w: large ? 1 : 0.5 });
    big.animate([{ letterSpacing: "0.04em" }, { letterSpacing: "-0.02em" }], { duration: enter * 1.4, delay: at, fill: "both", easing: curve });
    el.dataset.playing = `${labelOf("text", wk)} · ${labelOf("transition", tk)}`;
    timer = setTimeout(() => { if (el.isConnected) play(); }, done + 1400 * pace);
  };
  el.querySelector(".pf-replay")?.addEventListener("click", play);
  paint(); requestAnimationFrame(play);
  el.update = (q) => { cur = q; paint(); play(); };
  return el;
}

/* ---------- typefaces ---------- */
/* Google Fonts: the names ship with Spliced (google-fonts.json); a face is fetched from Google only when it is shown,
   in the picker's Google tab or for a profile that uses one. spliced.json "google_fonts": false turns all of it off. */
let gfList = null;
const gfLoaded = new Set();
const googleOK = () => fonts?.google !== false && SPLICED.google_fonts !== false;
function googleFace(family, text) {
  if (!family || !googleOK()) return;
  const key = family + (text ? "|t" : "");
  if (gfLoaded.has(key) || gfLoaded.has(family)) return;
  gfLoaded.add(key);
  const l = document.createElement("link");
  l.rel = "stylesheet";
  l.href = `https://fonts.googleapis.com/css2?family=${encodeURIComponent(family).replace(/%20/g, "+")}${text ? `&text=${encodeURIComponent(text)}` : ":wght@400;600;700"}&display=swap`;
  document.head.append(l);
}
async function fontLists() {
  if (!fonts) { try { fonts = await (await fetch("/api/fonts")).json(); } catch { fonts = { installed: [], google: false }; } }
  if (!gfList && googleOK()) { try { gfList = (await (await fetch("google-fonts.json")).json()).families; } catch { gfList = []; } }
  return { installed: fonts.installed || [], google: googleOK() ? gfList || [] : null };
}
const faceCss = (family, source) => family ? `"${family.replace(/"/g, "")}", Inter, system-ui, sans-serif` : "";

/* The typeface sheet: this Mac's families (what Font Book has) or Google Fonts, each shown in its own face. */
async function fontPicker({ title, current, source, sample, allowSame, onPick }) {
  const L = await fontLists();
  const CATS = [["", "All"], ["sans", "Sans"], ["serif", "Serif"], ["display", "Display"], ["hand", "Handwriting"], ["mono", "Mono"]];
  let tab = source === "google" && L.google ? "google" : "local", cat = "";
  const scrim = h(`<div class="pf-scrim"><div class="pf-sheet pf-fonts" role="dialog" aria-label="${esc(title)}">
    <div class="pf-sheet-h"><b>${esc(title)}</b><input type="search" placeholder="Search typefaces" aria-label="Search typefaces" title="Search by name">
      <input class="pf-sample" value="${esc(sample)}" aria-label="Sample text" title="The words each typeface shows"><button class="icon-btn sm" data-a="close" title="Close (Esc)">Close</button></div>
    <div class="pf-font-bar"><div class="seg" data-tab>
      <button data-v="local" title="The typefaces installed on this Mac, as Font Book lists them">On this Mac <span class="c">${L.installed.length}</span></button>
      ${L.google ? `<button data-v="google" title="Free typefaces from Google Fonts. Your AI loads the one you choose when it renders">Google Fonts <span class="c">${L.google.length}</span></button>` : ""}</div>
      <div class="seg pf-cats" data-cat hidden>${CATS.map(([v, t]) => `<button data-v="${v}" title="${t} typefaces">${t}</button>`).join("")}</div>
      ${allowSame ? `<button class="pf-link" data-a="same" title="Use the headline typeface for text too">Same as headlines</button>` : ""}
      <span class="pf-gf-note" hidden>Previews load from Google Fonts while this tab is open.</span></div>
    <div class="pf-font-list" role="listbox"></div></div></div>`);
  document.body.append(scrim);
  const box = scrim.querySelector(".pf-font-list"), q = scrim.querySelector('input[type="search"]'), sm = scrim.querySelector(".pf-sample");
  let shown = 0, items = [];
  const io = new IntersectionObserver((es) => es.forEach((e) => { if (e.isIntersecting && e.target.dataset.g) { googleFace(e.target.dataset.f, sm.value || e.target.dataset.f); io.unobserve(e.target); } }), { root: box, rootMargin: "200px" });
  const row = (f, g) => `<button class="pf-font ${f === current && (g ? "google" : "local") === (source || "local") ? "on" : ""}" role="option" data-f="${esc(f)}" ${g ? 'data-g="1"' : ""} title="${esc(f)}">
      <span class="pf-font-n">${esc(f)}${g ? `<small>${esc({ sans: "Sans", serif: "Serif", display: "Display", hand: "Handwriting", mono: "Mono" }[g[1]] || "")}</small>` : ""}</span>
      <span class="pf-font-s" style="font-family:${esc(faceCss(f))}">${esc(sm.value || f)}</span></button>`;
  const more = () => {
    const next = items.slice(shown, shown + 80);
    box.insertAdjacentHTML("beforeend", next.map(([f, g]) => row(f, g)).join(""));
    [...box.children].slice(shown).forEach((el) => { if (el.dataset.g) io.observe(el); });
    shown += next.length;
  };
  const paint = () => {
    scrim.querySelector("[data-cat]").hidden = tab !== "google";
    scrim.querySelector(".pf-gf-note").hidden = tab !== "google";
    scrim.querySelectorAll("[data-tab] button").forEach((b) => b.classList.toggle("on", b.dataset.v === tab));
    scrim.querySelectorAll("[data-cat] button").forEach((b) => b.classList.toggle("on", b.dataset.v === cat));
    const w = q.value.toLowerCase().trim();
    items = tab === "google" ? L.google.filter((g) => (!cat || g[1] === cat) && (!w || g[0].toLowerCase().includes(w))).map((g) => [g[0], g])
      : L.installed.filter((f) => !w || f.toLowerCase().includes(w)).map((f) => [f, null]);
    box.innerHTML = items.length ? "" : `<p class="meta pf-font-none">${tab === "local" && !L.installed.length ? "Spliced couldn't list this Mac's typefaces." : "No typeface matches."}</p>`;
    shown = 0; box.scrollTop = 0; more();
  };
  box.addEventListener("scroll", () => { if (box.scrollTop + box.clientHeight > box.scrollHeight - 400 && shown < items.length) more(); });
  box.addEventListener("click", (e) => { const b = e.target.closest(".pf-font"); if (!b) return; onPick(b.dataset.f, b.dataset.g ? "google" : "local"); close(); });
  scrim.querySelectorAll("[data-tab] button").forEach((b) => (b.onclick = () => { tab = b.dataset.v; paint(); }));
  scrim.querySelectorAll("[data-cat] button").forEach((b) => (b.onclick = () => { cat = b.dataset.v; paint(); }));
  scrim.querySelector('[data-a="same"]')?.addEventListener("click", () => { onPick("", ""); close(); });
  sm.oninput = () => box.querySelectorAll(".pf-font-s").forEach((el) => (el.textContent = sm.value || el.closest(".pf-font").dataset.f));
  const close = () => { io.disconnect(); scrim.remove(); document.removeEventListener("keydown", onKey); };
  const onKey = (e) => { if (e.key === "Escape") { e.preventDefault(); close(); } };
  document.addEventListener("keydown", onKey);
  scrim.addEventListener("mousedown", (e) => { if (e.target === scrim) close(); });
  scrim.querySelector('[data-a="close"]').onclick = close;
  q.oninput = paint; paint(); q.focus();
}

/* ---------- drafting from what the person drops ---------- */
const DROP_OK = /\.(pdf|png|jpe?g|webp|gif|svg|mp4|mov|m4v|webm|txt|md|key|pptx)$/i;
async function sendSources(slug, files, onEach) {
  let n = 0;
  for (const f of files) {
    if (!DROP_OK.test(f.name)) { toast(`${f.name}: Spliced reads PDFs, images, films, decks and text`); continue; }
    onEach?.(f.name, n, files.length);
    const r = await fetch(`/api/profiles/${slug}/sources`, { method: "POST", headers: { "X-Filename": encodeURIComponent(f.name) }, body: f });
    const j = await r.json().catch(() => ({}));
    if (!r.ok) { toast(`${f.name}: ${j.error || "couldn't add it"}`); continue; }
    n++;
  }
  return n;
}
/* A website, read by Spliced into a profile's sources (website.py): the colours, typefaces and motion its own CSS
   uses, its logo, the pictures it shows, and screenshots. Then the person's AI drafts from it like any other source.
   A site that turns Spliced away, or has no logo or pictures to take, says what to drop in instead. */
const SITE_OK = /^(https?:\/\/)?(([\w-]+\.)+[a-z]{2,}|localhost|\d{1,3}(\.\d{1,3}){3})(:\d+)?([/?#]\S*)?$/i;   // acme.com, localhost:3000
const siteHost = (u) => { try { return new URL(/^https?:\/\//i.test(u) ? u : `https://${u}`).hostname.replace(/^www\./, ""); } catch { return String(u); } };
const siteName = (u) => { const host = siteHost(u); if (host === "localhost" || /^[\d.]+$/.test(host)) return "";   // nothing to guess from
  const p = host.split("."); const w = p.length > 2 && p[p.length - 2].length <= 3 ? p[p.length - 3] : p[p.length - 2] || p[0];
  return (w || "").replace(/-/g, " ").replace(/^./, (c) => c.toUpperCase()); };
async function sendSite(slug, url) {
  try { const site = (await post({ op: "site", profile: slug, url })).site; if (site?.missing) toast(site.missing); return site; } catch (e) { toast(e.message); return null; }
}
// the web address a drag carries, when it is a link from another page and not files
const linkOf = (dt) => { const u = ((dt?.getData("text/uri-list") || dt?.getData("text/plain") || "").split(/\r?\n/).find((l) => l.trim() && !l.startsWith("#")) || "").trim();
  return /^https?:\/\//i.test(u) && !u.startsWith(location.origin) ? u : ""; };
const siteField = (value = "", button = false) => h(`<form class="pf-site" title="A website: Spliced reads the colours, typefaces and motion it uses, takes its logo and pictures and screenshots, for ${esc(SP.ai)} to draft from">
  ${icon("globe")}<input type="text" inputmode="url" autocomplete="url" spellcheck="false" placeholder="Or a website: acme.com" value="${esc(value)}" aria-label="A website" title="A website's address: acme.com, or a page on it">
  ${button ? `<button class="icon-btn sm" title="Read this website into the profile, then ${esc(SP.ai)} drafts from it">Add website</button>` : ""}</form>`);
/* An in-app dialog in place of the browser's: a title, a line, an optional field. Resolves to the field's text (or
   true), or null when it is cancelled. */
function ask({ title, text = "", input = null, ok = "OK", danger = false }) {
  return new Promise((res) => {
    const scrim = h(`<div class="pf-scrim"><form class="pf-dialog" role="dialog" aria-label="${esc(title)}"><b>${esc(title)}</b>${text ? `<p>${esc(text)}</p>` : ""}
      ${input !== null ? `<input value="${esc(input)}" aria-label="${esc(title)}" title="${esc(title)}" spellcheck="false">` : ""}
      <div class="pf-dialog-a"><button type="button" class="icon-btn sm ghost" data-a="no" title="Cancel (Esc)">Cancel</button><button class="icon-btn sm ${danger ? "pf-danger" : "primary"}" title="${esc(ok)}">${esc(ok)}</button></div></form></div>`);
    const done = (v) => { scrim.remove(); document.removeEventListener("keydown", key, true); res(v); };
    const key = (e) => { if (e.key === "Escape") { e.stopPropagation(); done(null); } };
    document.addEventListener("keydown", key, true);
    scrim.addEventListener("mousedown", (e) => { if (e.target === scrim) done(null); });
    scrim.querySelector('[data-a="no"]').onclick = () => done(null);
    const inp = scrim.querySelector("input");
    scrim.querySelector("form").onsubmit = (e) => { e.preventDefault(); if (inp && !inp.value.trim()) return inp.focus(); done(inp ? inp.value.trim() : true); };
    document.body.append(scrim);
    (inp || scrim.querySelector("button.primary, button.pf-danger")).focus(); inp?.select();
  });
}

/* New profile: three ways in, each a click or a drop. Files a person drops, and a website they give, are read by their
   AI, which fills the profile in; a film from the library gives its palette, type and moves; blank is for setting it up
   by hand. */
function newSheet({ film = null, files = null, site = "", how: way = "" } = {}) {
  const films = CR.films();
  let how = files || site ? "files" : film ? "film" : way === "film" && !films.length ? "files" : way || "files", chosen = files ? [...files] : [], pick = film?.slug || "", named = "";
  const scrim = h(`<div class="pf-scrim"><div class="pf-sheet pf-new" role="dialog" aria-label="New profile">
    <div class="pf-sheet-h"><b>New profile</b><span class="spacer"></span><button class="icon-btn sm ghost" data-a="close" title="Close (Esc)">${icon("x")}</button></div>
    <div class="pf-new-body">
      <label class="pf-new-name"><span>Name</span><input placeholder="Your company, or the look you want" aria-label="Name" title="What the app and ${esc(SP.ai)} call it"></label>
      <div class="pf-new-ways">
        <button data-how="files" title="${esc(SP.Ai)} reads a brand book, logo, screenshots, a film or your website and fills the profile in">${icon("link-2")}<b>From a site or files</b><small>A brand book, logo, screenshots, a film, or a website. ${esc(SP.Ai)} fills it in.</small></button>
        <button data-how="film" title="Take a film's palette, type and moves from your library" ${films.length ? "" : "disabled"}>${icon("film")}<b>From a film</b><small>${films.length ? "Its palette, type and moves, from your library." : "Add a reference film first."}</small></button>
        <button data-how="blank" title="Set the colours, typefaces and motion yourself">${icon("plus")}<b>Blank</b><small>Choose everything yourself, or ask ${esc(SP.ai)} later.</small></button>
      </div>
      <div class="pf-new-pane"></div>
    </div>
    <div class="pf-new-foot"><span class="meta pf-new-hint"></span><button class="icon-btn primary" data-a="go" title="Make the profile">Create</button></div></div></div>`);
  document.body.append(scrim);
  const nameEl = scrim.querySelector(".pf-new-name input"), pane = scrim.querySelector(".pf-new-pane"), go = scrim.querySelector('[data-a="go"]'), hint = scrim.querySelector(".pf-new-hint");
  const guess = (f) => f.name.replace(/\.[^.]+$/, "").replace(/[-_]+/g, " ").replace(/\b(brand ?book|guidelines?|brand|final|v\d+)\b/gi, "").trim();
  const siteOk = () => SITE_OK.test(site.trim());
  // a name the sheet gave itself follows the site; one the person typed stays
  const nameFromSite = () => { if (siteOk() && (!nameEl.value || nameEl.value === named)) nameEl.value = named = siteName(site.trim()); };
  const sum = () => {   // the button and the line beside it, for what is chosen so far
    if (how !== "files") return;
    const what = [chosen.length && `${chosen.length > 1 ? "them" : "it"}`, siteOk() && siteHost(site)].filter(Boolean);
    go.textContent = "Create and draft"; go.disabled = !chosen.length && !siteOk();
    hint.textContent = !what.length ? "" : siteOk() && !chosen.length ? `Spliced reads ${siteHost(site)}: its colours, typefaces, motion, logo and pictures. ${SP.Ai} fills the profile in from them.`
      : `${SP.Ai} reads ${chosen.length > 1 ? "them" : "it"}${siteOk() ? ` and ${siteHost(site)}` : ""} and fills in the palette, typefaces, motion and rules. You can change everything after.`;
  };
  const paint = () => {
    scrim.querySelectorAll("[data-how]").forEach((b) => b.classList.toggle("on", b.dataset.how === how));
    if (how === "files") {
      pane.innerHTML = "";
      const dz = dropZone(chosen.length ? `${chosen.length} file${chosen.length > 1 ? "s" : ""}: ${chosen.map((f) => f.name).join(", ")}` : "Drop files or a link here, or click to choose");
      const field = siteField(site), inp = field.querySelector("input");
      wireDrop(dz, (fs) => { chosen = [...chosen, ...[...fs].filter((f) => DROP_OK.test(f.name))]; if (!nameEl.value && chosen[0]) nameEl.value = guess(chosen[0]); paint(); },
        (u) => { site = u; nameFromSite(); paint(); });
      inp.oninput = () => { site = inp.value; nameFromSite(); sum(); };
      field.onsubmit = (e) => { e.preventDefault(); go.click(); };
      pane.append(dz, field);
      sum();
    } else if (how === "film") {
      pane.innerHTML = `<div class="pf-new-films">${films.map((f) => `<button class="pf-new-film ${f.slug === pick ? "on" : ""}" data-f="${esc(f.slug)}" title="${esc(f.title)}">${f.thumb ? `<img alt="" loading="lazy" src="${esc(f.thumb)}">` : "<span></span>"}<small>${esc(f.title)}</small></button>`).join("")}</div>`;
      pane.querySelectorAll("[data-f]").forEach((b) => (b.onclick = () => { const was = films.find((f) => f.slug === pick); pick = b.dataset.f; if (!nameEl.value || (was && nameEl.value === `${was.title} look`)) nameEl.value = `${films.find((f) => f.slug === pick).title} look`; paint(); }));
      go.textContent = "Create from this film"; go.disabled = !pick;
      hint.textContent = pick ? "Its palette, type and signature scenes come with it. You can change everything after." : "";
    } else {
      pane.innerHTML = `<p class="meta pf-new-blank">An empty profile. Choose its colours, typefaces and motion on its page, or tell ${esc(SP.ai)} what it should be.</p>`;
      go.textContent = "Create"; go.disabled = false; hint.textContent = "";
    }
  };
  scrim.querySelectorAll("[data-how]").forEach((b) => (b.onclick = () => { how = b.dataset.how; paint(); }));
  const close = () => { scrim.remove(); document.removeEventListener("keydown", key, true); siteTarget = was; };
  const key = (e) => { if (e.key === "Escape" && !document.querySelector(".pf-dialog")) { e.stopPropagation(); close(); } };
  document.addEventListener("keydown", key, true);
  scrim.addEventListener("mousedown", (e) => { if (e.target === scrim) close(); });
  scrim.querySelector('[data-a="close"]').onclick = close;
  const was = siteTarget;   // a link dropped on the page while the sheet is open is its website
  siteTarget = (u) => { how = "files"; site = u; nameFromSite(); paint(); };
  go.onclick = async () => {
    const f = films.find((x) => x.slug === pick);
    const n = nameEl.value.trim() || (how === "film" && f ? `${f.title} look` : how === "files" && chosen[0] ? guess(chosen[0]) : "");
    if (!n) { nameEl.focus(); nameEl.placeholder = "Give it a name first"; return; }
    go.disabled = true;
    try {
      const j = await post({ op: "new", name: n, from_film: how === "film" ? pick : undefined });
      if (how === "files") {
        let got = 0;
        if (chosen.length) { go.textContent = "Adding files…"; got += await sendSources(j.profile, chosen); }
        if (siteOk()) { go.textContent = `Reading ${siteHost(site)}…`; hint.textContent = "Its colours, typefaces, motion, logo and pictures. This takes a few seconds."; got += (await sendSite(j.profile, site.trim())) ? 1 : 0; }
        if (got) await post({ op: "draft", profile: j.profile });
        window.Imports?.refresh?.();
      }
      close(); toast(`Made the profile ${n}`); location.hash = `#/profiles/${j.profile}`;
    } catch (e) { toast(e.message); go.disabled = false; }
  };
  paint(); nameEl.focus();
}
const draftNew = (files) => newSheet({ files });
let dropTarget = null, siteTarget = null;   // the profile page (or new sheet) open, if any: what is dropped joins its sources
function drop(files) { if (dropTarget) dropTarget(files); else draftNew(files); }
function dropSite(url) { if (siteTarget) siteTarget(url); else newSheet({ site: url }); }
async function jobFor(slug) {
  try { const r = await (await fetch("/api/imports")).json(); return (r.jobs || []).filter((j) => j.type === "profile" && j.slug === slug).pop() || null; } catch { return null; }
}

/* ---------- the list ---------- */
const thumbs = (keys, n) => keys.slice(0, n).map((k) => { const s = CR.scene(k); return s ? `<img alt="" loading="lazy" src="${esc(CR.sceneThumb(s))}">` : ""; }).join("");

/** Make a profile from a film in the Library: the film's page calls this with the film (its library entry, with its
    style_signature and signature_moves). A film without a breakdown opens the New profile sheet on it instead. */
const create = (film) => film && (film.style_signature || film.signature_moves) ? fromFilm(film) : newSheet({ film });
/* The sheet: a name, the film's colours (click one to drop it), its type and its moves as read, then Save. The profile is
   made from the film by the server (profiles.create from_film: palette, type, pace, the moves' scenes and its words); a
   dropped colour is taken out after. It stays on the film's page and says where the profile is. */
function fromFilm(film) {
  const sig = film.style_signature || {}, pal = (sig.palette || []).filter((c) => c && /^#[0-9a-f]{3,8}$/i.test(c.hex || ""));
  const moves = (film.signature_moves || []).map((m) => m && m.name).filter(Boolean), dropped = new Set(), base = film.brand || film.title || film.slug;
  const scrim = h(`<div class="pf-scrim"><form class="pf-sheet pf-from" role="dialog" aria-label="${esc(`Make a profile from ${film.title}`)}">
    <div class="pf-sheet-h"><b>Make a profile from ${esc(film.title)}</b><span class="spacer"></span><button type="button" class="icon-btn sm sq ghost" data-a="close" title="Close (Esc)">${icon("x")}</button></div>
    <div class="pf-from-body">
      <label class="pf-from-row"><span>Name</span><input value="${esc(`Like ${base}`)}" aria-label="Name" title="What the app and ${esc(SP.ai)} call it" spellcheck="false"></label>
      <div class="pf-from-row"><span>Colours</span><div>${pal.length ? `<div class="pf-from-sw">${pal.map((c, i) => `<button type="button" data-i="${i}" style="--c:${esc(c.hex)}" title="${esc(`${c.name ? `${c.name}, ` : ""}${c.hex}: click to drop it from the profile`)}"></button>`).join("")}</div><small>from the film; click one to drop it</small>` : `<small>The film's breakdown names no colours. Add them on the profile's page.</small>`}</div></div>
      <div class="pf-from-row"><span>Type</span><div>${sig.type ? `${esc(sig.type)} <small>read from the film</small>` : `<small>Not read from the film. Choose typefaces on the profile's page.</small>`}</div></div>
      ${moves.length ? `<div class="pf-from-row"><span>Moves</span><div class="pf-from-moves">${moves.map((m) => `<span class="pf-from-move" title="A move the film is known for: its scenes come along as scenes that show the look">${esc(m)}</span>`).join("")}</div></div>` : ""}
      <p class="meta" title="Its pace, the scenes that show its moves and a few lines in its own words come along. You can change everything on the profile's page">The rest comes from the film's breakdown: its pace, the scenes that show its moves, and its own words.</p>
    </div>
    <div class="pf-new-foot"><span class="spacer"></span><button type="button" class="icon-btn sm ghost" data-a="cancel" title="Close without making a profile (Esc)">Cancel</button><button class="icon-btn sm primary" data-a="go" title="Make the profile">Save profile</button></div></form></div>`);
  document.body.append(scrim);
  const form = scrim.querySelector("form"), nameEl = scrim.querySelector(".pf-from-row input"), go = scrim.querySelector('[data-a="go"]');
  scrim.querySelectorAll(".pf-from-sw button").forEach((b) => (b.onclick = () => { const i = +b.dataset.i, off = !dropped.has(i); off ? dropped.add(i) : dropped.delete(i); b.classList.toggle("off", off);
    b.title = `${pal[i].name ? `${pal[i].name}, ` : ""}${pal[i].hex}: ${off ? "dropped. Click to keep it" : "click to drop it from the profile"}`; }));
  const close = () => { scrim.remove(); document.removeEventListener("keydown", key, true); };
  const key = (e) => { if (e.key === "Escape") { e.stopPropagation(); close(); } };
  document.addEventListener("keydown", key, true);
  scrim.addEventListener("mousedown", (e) => { if (e.target === scrim) close(); });
  scrim.querySelector('[data-a="close"]').onclick = close;
  scrim.querySelector('[data-a="cancel"]').onclick = close;
  form.onsubmit = async (e) => {
    e.preventDefault();
    const n = nameEl.value.trim();
    if (!n) { nameEl.focus(); nameEl.placeholder = "Give it a name first"; return; }
    go.disabled = true;
    try {
      const j = await post({ op: "new", name: n, from_film: film.slug });
      if (dropped.size) await post({ op: "set", profile: j.profile, palette: pal.filter((_, i) => !dropped.has(i)) });
      close();
      window.crToast?.(`Saved: ${n}. Use it from any film's Profile panel.`, 4200, [{ label: "Open", run: () => (location.hash = `#/profiles/${j.profile}`) }]);
    } catch (er) { toast(er.message); go.disabled = false; }
  };
  nameEl.focus(); nameEl.select();
}
const dropZone = (label) => h(`<label class="pf-drop" title="Drop a brand book, a logo, screenshots, a film or a link to a website, or click to choose files. ${esc(SP.Ai)} reads them and fills the profile in">
  ${icon("upload")}<span><b>${label}</b><small>A brand book (PDF), a logo, screenshots, a film, a deck, or a link to a website. ${esc(SP.Ai)} reads them and fills in the palette, typefaces, motion and rules.</small></span>
  <input type="file" multiple hidden accept=".pdf,.png,.jpg,.jpeg,.webp,.gif,.svg,.mp4,.mov,.m4v,.webm,.txt,.md,.key,.pptx,.json,.html,.htm"></label>`);
function wireDrop(el, onFiles, onSite) {
  el.querySelector("input").onchange = (e) => { onFiles(e.target.files); e.target.value = ""; };
  el.addEventListener("dragover", (e) => { e.preventDefault(); e.stopPropagation(); el.classList.add("over"); });
  el.addEventListener("dragleave", () => el.classList.remove("over"));
  el.addEventListener("drop", (e) => {
    e.preventDefault(); e.stopPropagation(); el.classList.remove("over");
    if (e.dataTransfer.files.length) return onFiles(e.dataTransfer.files);
    const u = linkOf(e.dataTransfer);   // a link dragged from a browser: the website it points to
    if (u && onSite) onSite(u);
  });
}

async function render(main, slug) {
  main.innerHTML = `<div class="empty">Loading profiles…</div>`;
  await load();
  dropTarget = null; siteTarget = null;
  document.body.dataset.dropProfile = "a new profile";
  if (slug) return detail(main, slug);
  main.innerHTML = "";
  const head = h(`<div class="view-head pf-list-head"><div class="pf-titles"><h1>Profiles</h1><p>The looks your films are made in. Each keeps its colours, type, motion and the rules ${esc(SP.ai)} learned.</p></div><span class="spacer"></span>
    <button class="pf-new-btn" data-a="new" title="A new profile: from a website or files, from a film in the Library, or blank. Or drop a brand book or a link anywhere here">${icon("plus")}New profile</button></div>`);
  head.querySelector('[data-a="new"]').onclick = (e) => newMenu(e.currentTarget);
  main.append(head);
  const dz = dropZone("Drop a brand book, a film or a link to your website to draft a profile");
  wireDrop(dz, draftNew, dropSite);
  if (!list.length) {
    const e = h(`<div class="empty pf-empty"><b>No profiles yet</b><p>A profile is a look your films are made in: your company's own, or one you want to try. It keeps a palette, typefaces, its motion and your rules, and ${esc(SP.ai)} adds what it learns on every film.</p><p>Without one, a brief copies its reference as it is.</p>
      <div class="pf-empty-acts">${SPLICED.brand ? `<button class="icon-btn sm primary" data-a="house" title="Make ${esc(SPLICED.brand)}'s profile from the project's brand and house rules">${icon("palette")}Make ${esc(SPLICED.brand)}'s profile</button>` : ""}<button class="icon-btn sm" data-a="new2" title="A new profile">${icon("plus")}New profile</button></div></div>`);
    e.querySelector('[data-a="new2"]').onclick = () => newSheet();
    const hb = e.querySelector('[data-a="house"]');
    if (hb) hb.onclick = async () => { try { const j = await post({ op: "house" }); location.hash = `#/profiles/${j.profile}`; } catch (err) { toast(err.message); } };
    main.append(e, dz);
    return;
  }
  const grid = h(`<div class="pf-grid pf-cards"></div>`), away = h(`<div class="pf-grid pf-cards"></div>`);
  for (const p of list) {
    const learned = p.rules.length ? `${p.rules.length} rule${p.rules.length === 1 ? "" : "s"} learned` : "No rules yet";
    const c = h(`<a class="pf-card" href="#/profiles/${esc(p.slug)}" title="${esc(`Open ${p.name}${p.about ? `: ${p.about}` : ""}`)}">
      <div class="pf-cover"></div>
      <div class="pf-body"><div class="pf-t"><b>${esc(p.name)}</b>${p.slug === def ? `<span class="pf-badge on" title="Briefs start in this profile">Default</span>` : ""}${p.local ? `<span class="pf-badge" title="Kept in this worktree's own profiles/ only, so other workspaces don't see it. ${esc(SP.cmd("profile", "move-home", p.slug))} moves it to the main checkout, where every workspace shares it">Local</span>` : ""}${awayBadge(p)}</div>
      <div class="pf-meta"><span class="pf-pal">${(p.palette || []).slice(0, 6).map((c) => `<i style="background:${esc(c.hex)}" title="${esc(`${c.hex}${c.name ? ` ${c.name}` : ""}`)}"></i>`).join("")}</span><span class="pf-meta-font" title="${esc(p.font ? `Headlines in ${p.font}` : "No typeface chosen yet")}">${esc(p.font || "")}</span></div>
      <div class="pf-learned" title="${esc(`${learned}. It also keeps ${p.scenes.length} scene${p.scenes.length === 1 ? "" : "s"} that show the look`)}">${esc(learned)}</div></div></a>`);
    if (p.font_source === "google") googleFace(p.font);
    const who = SP.who({ kind: "profile", id: p.slug, where: "card" });   // (a plug-in's, core.js)
    if (who) c.querySelector(".pf-t").append(who);
    c.querySelector(".pf-cover").append(cover(p, c));
    (p.away ? away : grid).append(c);
  }
  main.append(grid);
  if (away.children.length) main.append(h(`<h2 class="bx-group" title="Profiles another copy of this project keeps (a git worktree, such as a Conductor workspace, or the main checkout). A film here can be made in one; changing one brings a copy into this workspace first, and this branch carries it">In other workspaces</h2>`), away);
}
/** A profile's logo, when one of its sources is named as one (acme-logo.png, Logo.svg). */
const logoOf = (p) => (p.sources || []).find((x) => x.kind === "image" && /(^|[^a-z])logo/i.test(x.name));
/* A card's cover: its logo, when it was drafted from one; else three scenes that show the look; else the profile's name
   in its own typeface on its own background. A cover without a picture plays the look while the pointer is on the card. */
function cover(p, card) {
  const logo = logoOf(p);
  if (logo) return h(`<div class="pf-cover-in logo" style="--bg:${esc(roles(p.palette).bg)}"><img alt="" src="${esc(SP.fileUrl(logo.file))}"></div>`);
  if (p.scenes.length >= 3) { const el = h(`<div class="pf-cover-in scenes">${thumbs(p.scenes, 3)}</div>`); return el; }
  const r = roles(p.palette), el = h(`<div class="pf-cover-in still" style="--bg:${esc(r.bg)};--ink:${esc(r.ink)};--ac:${esc(r.accent)}"><span class="pf-cover-n" ${p.font ? `style="font-family:${esc(faceCss(p.font))}"` : ""}>${esc(p.name)}</span><span class="pf-cover-dots">${(p.palette || []).slice(1, 6).map((c) => `<i style="background:${esc(c.hex)}"></i>`).join("")}</span></div>`);
  let st = null;
  card.addEventListener("mouseenter", () => { st?.remove(); st = stage(p); el.append(st); el.classList.add("playing"); });
  card.addEventListener("mouseleave", () => { el.classList.remove("playing"); st?.remove(); st = null; });   // a stage stops once it is out of the page
  return el;
}
/* New profile: a menu of the three ways in, each opening the sheet on its own way. */
function newMenu(anchor) {
  const films = CR.films();
  CR.menu(anchor, [
    { value: "files", html: `${icon("link-2")}<span class="lbl">From a site or files…</span>` },
    { value: "film", html: `${icon("film")}<span class="lbl">From a film in the Library…</span>${films.length ? "" : `<span class="c">add one first</span>`}` },
    { value: "blank", html: `${icon("plus")}<span class="lbl">Blank…</span>` },
  ], (v) => newSheet({ how: v }));
}

/* ---------- motion, seen ---------- */
const curveOf = (m) => `cubic-bezier(${baseOf(m).curve.join(",")})`;
const easeOf = (m) => { const b = val(m, "bounce"); return b > 0.01 ? `cubic-bezier(0.34, ${(1 + b * 2.4).toFixed(2)}, 0.64, 1)` : curveOf(m); };
/* A small picture of one setting, playing the value it has: pace races a dot against the base's, bounce lands a block,
   stagger brings in a row one by one, float bobs, scene change swaps two frames, words arrive their way. */
function knobView(k) {
  const el = h(`<span class="pf-kv" data-k="${k}" aria-hidden="true"></span>`);
  el.innerHTML = {
    pace: `<i class="ghost"></i><i class="dot"></i><b class="rail"></b>`,
    bounce: `<b class="floor"></b><i class="blk"></i>`,
    stagger: `<i></i><i></i><i></i><i></i>`,
    idle: `<i class="blk"></i>`,
    transition: `<i class="fa"></i><i class="fb"></i>`,
    text: `<em>Aa</em><em>Bb</em>`,
  }[k] || "";
  let t = 0, cur = null, turn = 0;
  el.play = (m) => {
    cur = m; clearTimeout(t);
    el.getAnimations({ subtree: true }).forEach((a) => a.cancel());
    const b = baseOf(m), pace = val(m, "pace"), dur = b.enter * 1000;
    const loop = (ms) => { t = setTimeout(() => el.isConnected && el.play(cur), ms); };
    if (k === "pace") {
      el.querySelector(".ghost").animate([{ transform: "translateX(0)" }, { transform: "translateX(46px)" }], { duration: dur, easing: curveOf(m), fill: "both" });
      el.querySelector(".dot").animate([{ transform: "translateX(0)" }, { transform: "translateX(46px)" }], { duration: dur * pace, easing: curveOf(m), fill: "both" });
      loop(dur * Math.max(1, pace) + 900);
    } else if (k === "bounce") {
      el.querySelector(".blk").animate([{ transform: "translateY(-16px)", opacity: 0 }, { transform: "none", opacity: 1 }], { duration: dur * pace, easing: easeOf(m), fill: "both" });
      loop(dur * pace + 1000);
    } else if (k === "stagger") {
      const st = val(m, "stagger") * 1000;
      [...el.children].forEach((c, i) => c.animate([{ transform: "translateY(8px)", opacity: 0 }, { transform: "none", opacity: 1 }], { duration: 380 * pace, delay: i * st, easing: curveOf(m), fill: "both" }));
      loop(3 * st + 380 * pace + 900);
    } else if (k === "idle") {
      const a = val(m, "idle");
      el.querySelector(".blk").animate([{ transform: "translateY(0)" }, { transform: `translateY(${-7 * a}px)` }, { transform: "translateY(0)" }], { duration: 1800, iterations: Infinity, easing: "ease-in-out" });
    } else if (k === "transition") {
      const list = val(m, "transition"), kind = el.pin || list[turn++ % list.length] || "cut";
      el.onturn?.(kind);
      const done = playChange(el.querySelector(".fa"), el.querySelector(".fb"), kind, { dur: 450 * pace, delay: 500, curve: curveOf(m), w: 0.3 });
      loop(done + 1000);
    } else if (k === "text") {
      const list = val(m, "text"), kind = el.pin || list[turn++ % list.length] || "sharpen";
      el.onturn?.(kind);
      const done = playWords([...el.querySelectorAll("em")], kind, { pace, stagger: val(m, "stagger"), delay: 200, curve: curveOf(m), grey: "var(--subtle-foreground)", ink: "var(--foreground)", w: 0.5 });
      loop(done + 1000);
    }
  };
  return el;
}

/* ---------- one profile ---------- */
/** Where a profile is, as a badge: "in kelowna" when another workspace keeps it, "newer in kelowna" when that one changed it since. */
function awayBadge(p) {
  if (p.away) return `<span class="pf-badge" title="${esc(`Kept in ${p.away.label}${p.away.main ? " (the main checkout)" : ""}. A film here can be made in it; changing it brings a copy into this workspace first`)}">${icon("git-branch")}${esc(p.away.name)}</span>`;
  if (p.newer_in) return `<span class="pf-badge" title="${esc(`${p.newer_in.label} changed its copy of this profile since this one was saved. Open the profile to take that one`)}">newer in ${esc(p.newer_in.name)}</span>`;
  return "";
}
/** The note at the top of a profile another workspace keeps, or has changed since: where it is, and what to do. */
function whereNote(p) {
  const ws = p.away || p.newer_in;
  if (!ws) return null;
  const el = h(`<div class="away-note">${icon("git-branch")}<span>${p.away
      ? `Kept in <b>${esc(ws.label)}</b>${ws.main ? ", the main checkout" : ", another workspace of this project"}. A film here can be made in it. Change anything and a copy comes into this workspace first: this branch carries your change, and ${esc(ws.name)}'s stays as it is.`
      : `<b>${esc(ws.label)}</b> changed its copy of this profile since this one was saved.`}</span><span class="spacer"></span>
    <button class="icon-btn sm ghost" data-a="there" title="${esc(`Open ${ws.label} at this profile`)}">Open in ${esc(ws.name)}</button>
    <button class="icon-btn sm ghost" data-a="bring" title="${esc(p.away ? `Copy it into this workspace now` : `Replace this workspace's copy with ${ws.name}'s`)}">${p.away ? "Bring here" : `Take ${esc(ws.name)}'s`}</button></div>`);
  el.querySelector('[data-a="there"]').onclick = () => SP.openIn(ws, `#/profiles/${p.slug}`).catch((e) => toast(e.message, 6000));
  el.querySelector('[data-a="bring"]').onclick = async () => {
    try { await post({ op: "bring", profile: p.slug, from: ws.name, replace: !p.away }); toast(`${p.name} is in this workspace now`); location.hash = `#/profiles/${p.slug}`; window.dispatchEvent(new HashChangeEvent("hashchange")); }
    catch (e) { toast(e.message, 6000); }
  };
  return el;
}
function detail(main, slug) {
  let p = get(slug);
  main.innerHTML = "";
  if (!p) { main.append(h(`<div class="empty">No profile called ${esc(slug)}. <a href="#/profiles">All profiles</a></div>`)); return; }
  SP.context.set("profile", () => { const x = get(slug); return x && { slug, name: x.name, default: x.slug === def }; });
  const timers = {};
  const later = (k, fn, ms = 450) => { clearTimeout(timers[k]); timers[k] = setTimeout(fn, ms); };
  const save = (patch, msg) => post({ op: "set", profile: slug, ...patch }).then(() => { p = get(slug); msg && toast(msg); }).catch((e) => toast(e.message));
  const isDef = p.slug === def;
  /* The crumb back to Profiles, the name (click to change it) with its Default badge, the about line under it; Copy for
     the AI and the ⋯ menu (make it the default, or stop; remove) at the right. */
  const head = h(`<div class="pf-page-head"><a class="pf-crumb" href="#/profiles" title="Back to Profiles">${icon("chevron-left")}Profiles</a>
    <div class="view-head pf-head"><div class="pf-titles"><div class="pf-name-row"><h1><input class="pf-name" data-k="name" value="${esc(p.name)}" title="The profile's name: click to change it" aria-label="Name" spellcheck="false"></h1>
      <span class="pf-badge pf-def" ${isDef ? "" : "hidden"} title="Briefs start in this profile. Change it in the ⋯ menu">Default</span></div>
      <input class="pf-about" data-k="about" value="${esc(p.about)}" placeholder="One line: what this look is" title="One line about this look: click to change it" aria-label="About"></div>
      <span class="spacer"></span>
      <button class="pf-ghost" data-a="show" title="Copy the line that tells ${esc(SP.ai)} to read this profile">${icon("copy")}Copy for ${esc(SP.ai)}</button>
      <button class="pf-ghost sq" data-a="more" title="More: make it the default, remove">${icon("ellipsis")}</button></div></div>`);
  main.append(head);
  const who = SP.who({ kind: "profile", id: slug, where: "page" });
  if (who) head.querySelector(".spacer").before(who);
  const note = whereNote(p);
  if (note) main.append(note);
  const badge = head.querySelector(".pf-def");
  const setDefault = async (on) => {
    try { await post({ op: "default", profile: on ? slug : NONE }); badge.hidden = !on; toast(on ? `Briefs start in ${p.name}` : "No default: briefs start with No profile"); } catch (e) { toast(e.message); }
  };
  head.querySelector('[data-a="show"]').onclick = () => CR.copy(`Read this profile before building a film in it: ${SP.cmd("profile", "show", slug)}`, `Copied: paste it to ${SP.ai}`);
  head.querySelector('[data-a="more"]').onclick = (e) => {
    const on = !badge.hidden;
    CR.menu(e.currentTarget, [
      { value: "default", html: `${icon("star")}<span class="lbl" title="${on ? "Briefs start with No profile, copying the reference as it is" : "Briefs start in this profile"}">${on ? "Stop being the default" : "Make it the default"}</span>` },
      { value: "rm", danger: true, sep: true, html: `${icon("trash-2")}<span class="lbl">Remove profile</span>` }], async (v) => {
      if (v === "default") return setDefault(!on);
      if (!(await ask({ title: `Remove ${p.name}?`, text: "Briefs can't use it any more. Its folder is kept in .cache/profiles-removed/, so nothing is lost.", ok: "Remove", danger: true }))) return;
      try { await post({ op: "remove", profile: slug }); toast(`Removed ${p.name}`); location.hash = "#/profiles"; } catch (e2) { toast(e2.message); }
    });
  };

  /* The look (its stage, palette and typefaces) beside what it is (its own words, then the rules it learned); the ask
     bar, the scenes pinned to its look, its motion and what it was drafted from below. */
  const page = h(`<div class="pf-page">
    <div class="pf-drafting" hidden></div>
    <section class="pf-top">
      <div class="pf-look"><h3 class="pf-h">Look</h3><div class="pf-hero-stage"></div>
        <div class="pf-block"><div class="pf-found-pal"></div><div class="pf-pal"></div><span class="pf-acts"></span></div>
        <div class="pf-block"><div class="pf-faces"></div><div class="pf-found-type"></div></div></div>
      <div class="pf-side">
        <section class="pf-words-sec"><h3 class="pf-h">In its own words</h3><div class="pf-said" hidden role="button" tabindex="0" title="In its own words, as PROFILE.md says it: click to write. ${esc(SP.Ai)} reads this first"></div>
          <textarea class="pf-md" data-k="md" rows="9" placeholder="Write it like a brief to a designer: what this look is, what its films always do and never do" title="The profile in your own words: the voice, the stage, what its films always do and never do. ${esc(SP.Ai)} reads this first. Saved as you type, in profiles/${esc(slug)}/PROFILE.md" aria-label="In its own words">${esc(p.md)}</textarea></section>
        <section class="pf-rules-sec"><h3 class="pf-h" title="What came up while making films: ${esc(SP.ai)} offers to keep a lasting preference here, and you can add your own">Rules learned</h3>
          <ol class="pf-rules"></ol>
          <div class="pf-add">${icon("plus")}<input placeholder="Add a rule. For example: never centre the logo" title="Add a rule to this profile (Enter)" aria-label="New rule"><button class="pf-ghost" data-a="learn" title="Keep this rule in the profile (Enter)">Add</button></div></section>
      </div></section>
    <form class="pf-askbar" title="Tell ${esc(SP.ai)} what to change in this profile, in your own words">${icon("sparkles")}
      <input placeholder="Tell ${esc(SP.ai)} what to change: warmer colours, calmer motion, the logo never on white…" aria-label="Tell ${esc(SP.ai)} what to change">
      <button class="pf-ghost" title="${esc(SP.Ai)} makes the change in this profile">Ask ${esc(SP.ai)}</button></form>
    <section class="pf-sec"><div class="pf-sec-h"><h3>Scenes pinned to its look</h3><p>${esc(SP.Ai)} looks at these before it builds in ${esc(p.name)}.</p><button class="pf-ghost" data-a="add-scenes" title="Choose scenes from the library that show this look. A scene's page can pin it too (Shows the look of)">${icon("plus")}Add scenes</button></div>
      <div class="pf-mood"></div></section>
    <section class="pf-sec"><div class="pf-sec-h"><h3>Motion</h3><p>Pick a motion, then change what this look does differently. The preview under Look plays it.</p><span class="pf-mhead"></span></div>
      <div class="pf-starts"></div><div class="pf-motion"></div></section>
    <section class="pf-sec"><div class="pf-sec-h"><h3>Drafted from</h3><p>Drop files or a link to a website here, or anywhere on this page. ${esc(SP.Ai)} reads them and fills the profile in.</p><button class="pf-ghost" data-a="redraft" hidden title="Have ${esc(SP.ai)} read the sources again and fill the profile in">${icon("rotate-cw")}Draft again</button></div>
      <div class="pf-sources"></div></section>
  </div>`);
  main.append(page);
  const st = stage(p, { big: true });
  page.querySelector(".pf-hero-stage").append(st);
  const live = () => st.update(p);
  const nameEl = head.querySelector(".pf-name"), sizeName = () => { nameEl.style.width = `${Math.max(4, (nameEl.value || slug).length + 1)}ch`; };
  sizeName();
  nameEl.onkeydown = (e) => { if (e.key === "Enter" || e.key === "Escape") nameEl.blur(); };

  [...head.querySelectorAll("input[data-k]"), ...page.querySelectorAll("input[data-k], textarea[data-k]")].forEach((el) => (el.oninput = () => {
    const k = el.dataset.k; p = { ...p, [k]: el.value };
    if (k === "name") sizeName();
    if (["name", "about"].includes(k)) later("live", live, 250);
    later(k, () => save({ [k]: el.value }));
  }));

  /* In its own words: a text that is only a title, a few lines and its Always and Never lists reads as those two lists
     side by side; click them to write. Any other shape stays the text to write in. */
  const wordsEl = page.querySelector(".pf-said"), mdEl = page.querySelector(".pf-md");
  const parseWords = (t) => {
    const lines = String(t || "").split("\n"), w = { intro: [], always: null, never: null };
    let sec = null, para = [];
    const flush = () => { if (para.length) w.intro.push(para.join(" ")); para = []; };
    for (const [i, raw] of lines.entries()) {
      const l = raw.trim();
      if (!l) { flush(); continue; }
      const hd = l.match(/^#{1,3}\s+(.+?)\s*:?$/);
      if (hd && hd[0].startsWith("# ") && !sec && !w.intro.length && !para.length && lines.slice(0, i).every((x) => !x.trim())) continue;   // its title
      if (hd) { flush(); sec = hd[1].toLowerCase(); if (!["always", "never"].includes(sec) || w[sec]) return null; w[sec] = []; continue; }
      if (sec) { const it = l.match(/^[-*•]\s+(.+)$/); if (!it) return null; w[sec].push(it[1]); }
      else para.push(l);
    }
    flush();
    return w.always || w.never ? w : null;
  };
  const paintWords = () => {
    const w = parseWords(mdEl.value);
    wordsEl.hidden = !w; mdEl.hidden = !!w;
    if (!w) return;
    const col = (k, xs) => `<div><span class="pf-k">${k}</span>${(xs || []).map((x) => `<p>${esc(x)}</p>`).join("") || `<p class="pf-quiet">Nothing yet</p>`}</div>`;
    wordsEl.innerHTML = `${w.intro.map((x) => `<p class="pf-w-intro">${esc(x)}</p>`).join("")}<div class="pf-aw">${col("Always", w.always)}${col("Never", w.never)}</div>`;
  };
  const writeWords = () => { wordsEl.hidden = true; mdEl.hidden = false; mdEl.focus(); };
  wordsEl.onclick = writeWords;
  wordsEl.onkeydown = (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); writeWords(); } };
  mdEl.addEventListener("blur", paintWords);
  paintWords();

  // palette
  const pal = page.querySelector(".pf-pal"), palActs = page.querySelector(".pf-acts");
  const savePal = (next) => { p = { ...p, palette: next }; paintPal(); live(); later("palette", () => save({ palette: next })); };
  const paintPal = () => {
    pal.innerHTML = p.palette.map((c, i) => `<span class="pf-sw" style="--c:${esc(c.hex)}"><label title="Change this colour"><input type="color" value="${esc(c.hex.length === 4 ? "#" + [...c.hex.slice(1)].map((x) => x + x).join("") : c.hex.slice(0, 7))}" data-i="${i}" aria-label="Colour ${i + 1}"></label>
      <input class="pf-sw-n" data-n="${i}" value="${esc(c.name || "")}" placeholder="${esc(c.hex)}" title="This colour's name, ${esc(c.hex)}" aria-label="Name of colour ${i + 1}"><button class="pf-sw-copy" data-c="${esc(c.hex)}" title="Copy ${esc(c.hex)}" aria-label="Copy ${esc(c.hex)}">${icon("copy")}</button><button data-x="${i}" title="Take this colour out">${icon("x")}</button></span>`).join("")
      + `<button class="pf-sw-add" title="Add a colour">${icon("plus")}</button>`;
    pal.querySelectorAll("input[type=color]").forEach((inp) => (inp.oninput = () => { const next = p.palette.map((c, i) => (i === +inp.dataset.i ? { ...c, hex: inp.value.toUpperCase() } : c)); p = { ...p, palette: next }; inp.closest(".pf-sw").style.setProperty("--c", inp.value); live(); later("palette", () => save({ palette: next })); }));
    pal.querySelectorAll("[data-n]").forEach((inp) => (inp.oninput = () => { const next = p.palette.map((c, i) => (i === +inp.dataset.n ? { ...c, name: inp.value } : c)); p = { ...p, palette: next }; later("palette", () => save({ palette: next })); }));
    pal.querySelectorAll("[data-c]").forEach((b) => (b.onclick = () => { const hex = p.palette[[...pal.querySelectorAll("[data-c]")].indexOf(b)]?.hex || b.dataset.c; navigator.clipboard.writeText(hex).then(() => toast(`Copied ${hex}`), () => toast(hex)); }));
    pal.querySelectorAll("[data-x]").forEach((b) => (b.onclick = () => savePal(p.palette.filter((_, i) => i !== +b.dataset.x))));
    pal.querySelector(".pf-sw-add").onclick = () => savePal([...p.palette, { hex: p.palette.length ? roles(p.palette).accent : "#151517" }]);
    palActs.innerHTML = p.scenes.length ? `<button class="pf-link" data-a="from" title="Take the colours from this profile's scenes">From its scenes</button>` : "";
    const fb = palActs.querySelector('[data-a="from"]');
    if (fb) fb.onclick = () => { const next = paletteFrom(p.scenes); if (!next.length) return toast("Its scenes carry no colours yet"); savePal(next); toast("Palette taken from its scenes"); };
  };
  paintPal();

  // typefaces: headlines and text, each chosen from this Mac or Google Fonts
  const faces = page.querySelector(".pf-faces");
  const paintFaces = () => {
    // a row each: the typeface in its own face (headlines larger), its role at the right; where it comes from in the title
    const slot = (role, label, f, src) => `<button class="pf-trow${f ? "" : " none"}" data-role="${role}" title="${esc(`${f ? `${f}, ${src === "google" ? "from Google Fonts" : "on this Mac"}. ` : ""}Choose the ${label.toLowerCase()} typeface, from this Mac or Google Fonts`)}">
      <b style="${f || (role === "text" && p.font) ? `font-family:${esc(faceCss(f || p.font))}` : ""}">${esc(f || (role === "text" ? (p.font || "As headlines") : "Choose a typeface"))}</b><span>${label}</span></button>`;
    faces.innerHTML = slot("font", "Headlines", p.font, p.font_source) + slot("text", "Text", p.text_font, p.text_font_source);
    [[p.font, p.font_source], [p.text_font, p.text_font_source]].forEach(([f, s]) => s === "google" && googleFace(f));
    faces.querySelectorAll(".pf-trow").forEach((b) => (b.onclick = () => {
      const text = b.dataset.role === "text";
      fontPicker({ title: text ? "Typeface for text" : "Typeface for headlines", current: text ? p.text_font : p.font, source: text ? p.text_font_source : p.font_source,
        sample: text ? "The quick brown fox jumps over the lazy dog" : p.name, allowSame: text,
        onPick: (f, src) => {
          const patch = text ? { text_font: f, text_font_source: src } : { font: f, font_source: src };
          p = { ...p, ...patch }; paintFaces(); live(); save(patch, f ? `${text ? "Text" : "Headlines"} in ${f}` : "Text in the headline typeface");
        } });
    }));
  };
  paintFaces();

  // what its words already say: colours and typefaces, offered in one click while the profile has none
  const foundPal = page.querySelector(".pf-found-pal"), foundType = page.querySelector(".pf-found-type");
  const paintFound = async () => {
    const cols = (p.found?.palette || []).filter((c) => !p.palette.some((x) => x.hex === c.hex));
    const fresh = !p.palette.length || p.palette.every((c) => !c.name);   // an empty palette, or one with only unnamed swatches: replace it
    foundPal.innerHTML = cols.length ? `<div class="pf-suggest">${icon("sparkles")}<span>Its words name ${cols.length} colour${cols.length > 1 ? "s" : ""}${p.palette.length ? " not in the palette" : ""}</span><span class="pf-dots">${dots(cols, 8)}</span>
      <button class="icon-btn sm" data-a="use-pal" title="${fresh ? "Make these colours the palette" : "Add these colours to the palette"}">${fresh ? "Use them" : "Add them"}</button><button class="icon-btn sm sq ghost" data-a="no-pal" title="Not now">${icon("x")}</button></div>` : "";
    foundPal.querySelector('[data-a="use-pal"]')?.addEventListener("click", () => { savePal(fresh ? cols : [...p.palette, ...cols]); foundPal.innerHTML = ""; toast("Colours taken from its words"); });
    foundPal.querySelector('[data-a="no-pal"]')?.addEventListener("click", () => { foundPal.innerHTML = ""; });
    foundType.innerHTML = "";
    if (p.font || !p.md.trim()) return;
    const L = await fontLists(), names = new Map();
    for (const g of L.google || []) if (g[0].length > 3) names.set(g[0], "google");
    for (const f of L.installed) if (f.length > 3 && !names.has(f)) names.set(f, "local");
    const hits = [...names.keys()].map((n) => [n, p.md.search(new RegExp(`(^|[^\\w])${n.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")}([^\\w]|$)`))]).filter(([, i]) => i >= 0).sort((a, b) => a[1] - b[1]).map(([n]) => n).slice(0, 2);
    if (!hits.length || p.font) return;
    foundType.innerHTML = `<div class="pf-suggest">${icon("sparkles")}<span>Its words name ${hits.map(esc).join(" and ")}</span><button class="icon-btn sm" data-a="use-type" title="${hits.length > 1 ? `${esc(hits[0])} for headlines, ${esc(hits[1])} for text` : `${esc(hits[0])} for headlines`}">Use ${hits.length > 1 ? "them" : "it"}</button></div>`;
    foundType.querySelector('[data-a="use-type"]').onclick = () => {
      const patch = { font: hits[0], font_source: names.get(hits[0]), ...(hits[1] ? { text_font: hits[1], text_font_source: names.get(hits[1]) } : {}) };
      p = { ...p, ...patch }; paintFaces(); live(); save(patch, "Typefaces taken from its words"); foundType.innerHTML = "";
    };
  };
  paintFound();

  // the mood board
  const mood = page.querySelector(".pf-mood");
  function openPicker() { scenePicker(p, async (key, on) => { await post({ op: on ? "pin" : "unpin", profile: slug, scene: key }); p = get(slug); paintMood(); paintPal(); return p; }); }
  const paintMood = () => {
    mood.innerHTML = p.scenes.map((k) => { const s = CR.scene(k); return `<span class="pf-scene"><a href="#/scene/${esc(k)}" title="${esc(s?.title || k)}">${s ? `<img alt="" loading="lazy" src="${esc(CR.sceneThumb(s))}">` : `<span class="pf-gone">Not in the library</span>`}<small>${esc(s?.title || k)}</small></a><button class="icon-btn sm sq ghost" data-k="${esc(k)}" title="Take it out of this profile">${icon("x")}</button></span>`; }).join("")
      || `<button class="pf-mood-empty" title="Choose scenes from the library">${icon("plus")}<span>Add the scenes that show this look</span></button>`;
    mood.querySelectorAll(".pf-scene [data-k]").forEach((b) => (b.onclick = () => post({ op: "unpin", profile: slug, scene: b.dataset.k }).then(() => { p = get(slug); paintMood(); paintPal(); })));
    mood.querySelector(".pf-mood-empty")?.addEventListener("click", openPicker);
  };
  paintMood();
  page.querySelector('[data-a="add-scenes"]').onclick = openPicker;

  // motion: where it starts, what it changes, and a way back
  const startsEl = page.querySelector(".pf-starts"), mot = page.querySelector(".pf-motion"), mhead = page.querySelector(".pf-mhead");
  const own = (m) => Object.keys(KNOB).concat(Object.keys(CHOICE)).filter((k) => k in m);
  const startOf = (m) => starts.find((x) => x.slug === (m.from || m.base)) || { slug: m.base, name: m.base, base: m.base, kind: "kit" };
  const edited = (m) => { const s = startOf(m); return [...Object.keys(KNOB), ...Object.keys(CHOICE)].some((k) => JSON.stringify(k in m ? m[k] : null) !== JSON.stringify(k in s ? s[k] : null)) || s.base !== m.base; };
  const views = [];
  const playAll = () => views.forEach((v) => v.play(p.motion));
  const commit = (patch) => later("motion", () => save({ motion: patch }).then(paintHead), 350);
  const startFrom = (slugM) => { p = { ...p, motion: { ...(starts.find((x) => x.slug === slugM) || { base: slugM }), from: slugM } }; delete p.motion.name; delete p.motion.slug; delete p.motion.kind; delete p.motion.about;
    live(); save({ motion: { from: slugM } }).then(() => { paintStarts(); paintMotion(); paintHead(); }); };
  const paintHead = () => {
    const m = p.motion, s = startOf(m), ed = edited(m);
    mhead.innerHTML = ed ? `<span class="pf-edited">Changed from ${esc(s.name)}</span>
      ${s.kind === "saved" ? `<button class="icon-btn sm" data-a="keep" title="Keep these changes in the motion ${esc(s.name)}, for every profile that starts from it next">Save to ${esc(s.name)}</button>` : ""}
      <button class="icon-btn sm ghost" data-a="reset" title="Undo every change and go back to ${esc(s.name)}">${icon("rotate-cw")}Reset</button>` : "";
    mhead.querySelector('[data-a="reset"]')?.addEventListener("click", () => startFrom(s.slug));
    mhead.querySelector('[data-a="keep"]')?.addEventListener("click", async () => {
      try { await post({ op: "motion-save", profile: slug, name: s.name }); toast(`Saved to ${s.name}`); startFrom(s.slug); } catch (e) { toast(e.message); }
    });
  };
  const newMotion = async () => {
    const n = await ask({ title: "New motion", text: `It starts as this profile's motion as it is now. Tune it with the settings below, and any profile can use it.`, input: `${p.name} motion`, ok: "Create" });
    if (!n) return;
    try { await post({ op: "motion-save", profile: slug, name: n }); const key = starts.find((x) => x.name === n)?.slug; toast(`Made the motion ${n}`); if (key) startFrom(key); else paintStarts(); } catch (e) { toast(e.message); }
  };
  const paintStarts = () => {
    const cur = startOf(p.motion).slug;
    startsEl.innerHTML = starts.map((s) => `<button class="pf-sb ${s.slug === cur ? "on" : ""}" data-s="${esc(s.slug)}" title="${esc(s.about || `${s.name}: a motion of your own, on ${s.base}`)}">${esc(s.name)}${s.kind === "saved" ? `<span class="pf-sb-x" data-x="${esc(s.slug)}" title="Delete the motion ${esc(s.name)}">${icon("x")}</span>` : ""}</button>`).join("")
      + `<button class="pf-sb pf-sb-new" data-a="new-motion" title="Make a motion of your own, starting from this one">${icon("plus")}New</button>`;
    startsEl.querySelector('[data-a="new-motion"]').onclick = newMotion;
    startsEl.querySelectorAll("[data-s]").forEach((b) => (b.onclick = async (e) => {
      const s = starts.find((x) => x.slug === b.dataset.s);
      if (e.target.closest("[data-x]")) {
        if (await ask({ title: `Delete the motion ${s.name}?`, text: "Profiles that use it keep their motion as it is.", ok: "Delete", danger: true })) post({ op: "motion-remove", motion: s.slug }).then(paintStarts).catch((er) => toast(er.message));
        return;
      }
      if (s.slug === cur && !edited(p.motion)) return;
      if (edited(p.motion) && !(await ask({ title: `Switch to ${s.name}?`, text: "This profile's changes to its motion go.", ok: "Switch" }))) return;
      startFrom(s.slug);
    }));
  };
  const paintMotion = () => {
    const m = p.motion, b = baseOf(m);
    views.length = 0;
    mot.innerHTML = "";
    const rows = [...Object.entries(KNOB).map(([k, d]) => [k, d, "range"]), ...Object.entries(CHOICE).map(([k, d]) => [k, d, "choice"])];
    for (const [k, d, kind] of rows) {
      const v = val(m, k), mine = k in m;
      const short = d.tip.split(".")[0];
      const row = h(`<div class="pf-mrow ${kind === "choice" ? "wide" : ""}"><span class="pf-ml"><span class="pf-kv-slot"></span><span><b>${d.label}</b><small>${esc(kind === "choice" ? `${short}. Pick as many as fit; the first leads.` : d.tip)}</small></span></span>
        ${kind === "range" ? `<input type="range" data-knob="${k}" min="${d.min}" max="${d.max}" step="${d.step}" value="${v}" title="${esc(d.tip)}" aria-label="${d.label}" class="${mine ? "own" : ""}">`
          : `<div class="pf-pills ${mine ? "own" : ""}" data-choice="${k}">${d.opts.map(([o, t, tip]) => { const n = v.indexOf(o) + 1;
              return `<button data-v="${o}" class="${n ? "on" : ""}" aria-pressed="${!!n}" title="${esc(tip)}. ${n ? (n === 1 && v.length > 1 ? "Leads. Click to take it out" : "Click to take it out") : "Click to add it"}">${n && v.length > 1 ? `<span class="pf-n">${n}</span>` : ""}${t}</button>`; }).join("")}</div>`}
        <span class="pf-mv"><span class="pf-mv-t">${kind === "range" ? esc(d.show(+v)) : mine ? "" : "as the base"}</span>${mine ? `<button class="pf-reset" data-reset="${k}" title="Back to what the base does">reset</button>` : ""}</span></div>`);
      const kv = knobView(k); row.querySelector(".pf-kv-slot").append(kv); views.push(kv);
      row.addEventListener("mouseenter", () => kv.play(p.motion));
      if (kind === "choice") {
        const pills = row.querySelector(".pf-pills");
        kv.onturn = (x) => pills.querySelectorAll("button").forEach((y) => y.classList.toggle("playing", y.dataset.v === x));
        pills.querySelectorAll("button").forEach((y) => {   // hovering a style plays it, picked or not
          y.addEventListener("mouseenter", () => { kv.pin = y.dataset.v; kv.play(p.motion); });
          y.addEventListener("mouseleave", () => { kv.pin = null; });
        });
      }
      mot.append(row);
    }
    mot.querySelectorAll("[data-knob]").forEach((r) => (r.oninput = () => {
      const k = r.dataset.knob; r.classList.add("own"); r.closest(".pf-mrow").querySelector(".pf-mv-t").textContent = KNOB[k].show(+r.value);
      p = { ...p, motion: { ...p.motion, [k]: +r.value } }; live(); views.find((v) => v.dataset.k === k)?.play(p.motion); commit({ [k]: +r.value });
    }));
    mot.querySelectorAll("[data-choice] button").forEach((x) => (x.onclick = () => {
      const k = x.parentElement.dataset.choice, cur = val(p.motion, k), o = x.dataset.v;
      const next = cur.includes(o) ? cur.filter((y) => y !== o) : [...cur, o];
      const m2 = { ...p.motion };
      if (next.length) m2[k] = next; else delete m2[k];   // none picked: back to the base's own
      p = { ...p, motion: m2 }; live();
      save({ motion: { [k]: next.length ? next : "base" } }).then(() => { paintMotion(); paintHead(); });
    }));
    mot.querySelectorAll("[data-reset]").forEach((x) => (x.onclick = () => {
      const k = x.dataset.reset, m2 = { ...p.motion }; delete m2[k]; p = { ...p, motion: m2 }; live();
      save({ motion: { [k]: "base" } }).then(() => { paintMotion(); paintHead(); });
    }));
    requestAnimationFrame(playAll);
  };
  paintStarts(); paintMotion(); paintHead();

  // rules
  const rules = page.querySelector(".pf-rules");
  const paintRules = () => {
    const when = (at) => { const d = at && new Date(at); return d && !isNaN(d) ? d.toLocaleDateString(undefined, { day: "numeric", month: "short" }) : ""; };
    rules.innerHTML = p.rules.map((r, i) => { const said = [r.from && `from ${r.from}`, when(r.at)].filter(Boolean).join(", ");
      return `<li><span>${esc(r.text)}${said ? `<small>${esc(said)}</small>` : ""}</span><button class="icon-btn sm sq ghost" data-n="${i + 1}" title="Forget this rule">${icon("x")}</button></li>`; }).join("")
      || `<li class="pf-none">None yet. When ${esc(SP.ai)} learns a lasting preference on a film, it offers to keep it here.</li>`;
    rules.querySelectorAll("[data-n]").forEach((b) => (b.onclick = () => post({ op: "forget", profile: slug, n: +b.dataset.n }).then(() => { p = get(slug); paintRules(); }).catch((e) => toast(e.message))));
  };
  paintRules();
  const add = page.querySelector(".pf-add input"), learn = () => { const v = add.value.trim(); if (!v) return add.focus(); post({ op: "learn", profile: slug, text: v, from: "the person" }).then(() => { p = get(slug); add.value = ""; add.parentElement.classList.remove("has"); paintRules(); }).catch((e) => toast(e.message)); };
  page.querySelector('[data-a="learn"]').onclick = learn;
  add.onkeydown = (e) => { if (e.key === "Enter") learn(); };
  add.oninput = () => add.parentElement.classList.toggle("has", !!add.value.trim());   // Add shows once there is a rule to add

  // drafted from: the sources, and the reading of them by the person's AI
  const srcEl = page.querySelector(".pf-sources"), banner = page.querySelector(".pf-drafting"), redraft = page.querySelector('[data-a="redraft"]');
  const kindIcon = { video: "film", image: "image", document: "file-text", site: "globe" };
  const paintSources = () => {
    // a website is one tile: its first screen, with the pictures Spliced took from it folded in (they stay files in sources/)
    const sites = p.sources.filter((x) => x.kind === "site").map((x) => ({ ...x, site: x.name.replace(/\.site\.md$/, "") }));
    const ofSite = (x) => sites.find((st) => x.kind !== "site" && x.name.startsWith(`${st.site} `));
    const tile = (x) => {
      if (x.kind === "site") {
        const parts = p.sources.filter((y) => ofSite(y) === sites.find((st) => st.file === x.file)), shot = parts.find((y) => / first screen\.png$/.test(y.name));
        return `<span class="pf-src site" title="${esc(`${x.site}: what Spliced read on this website (${[x, ...parts].map((y) => y.name).join(", ")}), for ${SP.ai} to draft from`)}">${shot ? `<img alt="" src="${esc(SP.fileUrl(shot.file))}">` : `<span class="pf-src-i">${icon("globe")}</span>`}<small>${icon("globe")}${esc(x.site)}</small></span>`;
      }
      return `<span class="pf-src">${x.kind === "image" && !/\.svg$/i.test(x.name) ? `<img alt="" src="${esc(SP.fileUrl(x.file))}">` : `<span class="pf-src-i">${icon(kindIcon[x.kind] || "file-text")}</span>`}<small title="${esc(x.file)}">${esc(x.name)}</small></span>`;
    };
    srcEl.innerHTML = `<div class="pf-src-list">${[...sites, ...p.sources.filter((x) => x.kind !== "site" && !ofSite(x))].map(tile).join("")}</div>`;
    const dz = dropZone(p.sources.length ? "Add more" : "Drop files or a link to draft this profile"); dz.classList.add("small");
    wireDrop(dz, addFiles, addSite);
    const field = siteField("", true), inp = field.querySelector("input");
    field.onsubmit = (e) => { e.preventDefault(); const v = inp.value.trim(); if (!SITE_OK.test(v)) { inp.focus(); return toast("That isn't a website's address: acme.com, or a page on it"); } addSite(v); };
    srcEl.append(dz, field);
    redraft.hidden = !p.sources.length;
  };
  const addSite = async (url) => {
    const host = siteHost(url);
    banner.hidden = false; banner.dataset.was = "";
    banner.innerHTML = `<span class="dk-load"><img class="on-dark" src="brand/splice-loader-white.svg" alt=""><img class="on-light" src="brand/splice-loader-black.svg" alt=""></span><span><b>Reading ${esc(host)}</b><small>Its colours, typefaces, motion, logo and pictures, for ${esc(SP.ai)} to draft from</small></span>`;
    const got = await sendSite(slug, url);
    banner.hidden = true;
    if (!got) return;
    if (!got.missing) toast(`Read ${host}: its logo and ${got.pictures || "no"} picture${got.pictures === 1 ? "" : "s"}`);
    await post({ op: "draft", profile: slug }).catch((e) => toast(e.message));
    await load(); p = get(slug); paintSources(); watch();
    window.Imports?.refresh?.();
  };
  const addFiles = async (files) => {
    files = [...files]; if (!files.length) return;
    toast(`Adding ${files.length} file${files.length > 1 ? "s" : ""}…`);
    const n = await sendSources(slug, files);
    if (!n) return;
    await post({ op: "draft", profile: slug }).catch((e) => toast(e.message));
    await load(); p = get(slug); paintSources(); watch();
    window.Imports?.refresh?.();
  };
  redraft.onclick = async () => { try { await post({ op: "draft", profile: slug }); toast(`${SP.Ai} will read the sources again`); watch(); window.Imports?.refresh?.(); } catch (e) { toast(e.message); } };
  dropTarget = addFiles; siteTarget = addSite;
  document.body.dataset.dropProfile = p.name;
  let watchT = 0;
  const watch = async () => {
    clearTimeout(watchT);
    if (!page.isConnected) return;
    const j = await jobFor(slug);
    const run = j && ["queued", "running"].includes(j.status), wait = j && j.status === "waiting";
    banner.hidden = !(run || wait);
    if (run) banner.innerHTML = `<span class="dk-load"><img class="on-dark" src="brand/splice-loader-white.svg" alt=""><img class="on-light" src="brand/splice-loader-black.svg" alt=""></span><span><b>${esc(SP.Ai)} is ${j.request ? "changing" : "drafting"} this profile</b><small>${esc(j.request ? `“${j.request.split("\n").pop()}”` : j.activity || "Reading the sources")}</small></span>`;
    else if (wait) { banner.innerHTML = `${icon("info")}<span><b>${j.request ? "Your request is" : "The sources are"} waiting for ${esc(SP.ai)}</b><small>${j.request ? `“${esc(j.request.split("\n").pop())}”. ` : ""}Paste the line to ${esc(SP.ai)} and it picks it up.</small></span><button class="icon-btn sm" data-a="pickup" title="Copy the line that tells ${esc(SP.ai)} to draft this profile">${icon("copy")}Copy for ${esc(SP.ai)}</button>`;
      banner.querySelector('[data-a="pickup"]').onclick = () => CR.copy(`Run \`${SP.cmd("imports", "next")}\` and do what it prints.`, `Copied: paste it to ${SP.ai}`); }
    if (run || wait) watchT = setTimeout(watch, run ? 3000 : 15000);
    else if (j && j.status === "done" && banner.dataset.was === "run") { await load(); detail(main, slug); toast(`${p.name} is updated`); return; }
    banner.dataset.was = run ? "run" : wait ? "wait" : "";
  };
  const askbar = page.querySelector(".pf-askbar");
  askbar.onsubmit = async (e) => {
    e.preventDefault();
    const inp = askbar.querySelector("input"), v = inp.value.trim();
    if (!v) return inp.focus();
    try { await post({ op: "draft", profile: slug, request: v }); inp.value = ""; toast(`Sent to ${SP.ai}`); watch(); window.Imports?.refresh?.(); } catch (er) { toast(er.message); }
  };
  paintSources(); watch();
}

/* A sheet of library scenes to add to a profile: search, closest to its palette first, click to add or take out. */
function scenePicker(p, toggle) {
  const scrim = h(`<div class="pf-scrim"><div class="pf-sheet" role="dialog" aria-label="Add scenes to ${esc(p.name)}">
    <div class="pf-sheet-h"><b>Scenes that show ${esc(p.name)}</b><input type="search" placeholder="Search the library" aria-label="Search the library" title="Search titles, films and how scenes move"><button class="icon-btn sm primary" data-a="done" title="Done (Esc)">Done</button></div>
    <p class="meta">${p.palette.length ? "Closest to its palette first." : "Add a palette and the closest scenes come first."} Click a scene to add it; click again to take it out.</p>
    <div class="pf-pick-grid"></div></div></div>`);
  document.body.append(scrim);
  const grid = scrim.querySelector(".pf-pick-grid"), q = scrim.querySelector("input");
  const order = CR.scenes().map((s) => [s, closeness(s, p.palette)]).sort((a, b) => a[1] - b[1]).map(([s]) => s);
  const paint = () => {
    const words = q.value.toLowerCase().split(/\s+/).filter(Boolean);
    const hits = order.filter((s) => words.every((w) => (s.text || s.title.toLowerCase()).includes(w))).slice(0, 80);
    grid.innerHTML = hits.map((s) => `<button class="pf-pick ${p.scenes.includes(s.key) ? "on" : ""}" data-k="${esc(s.key)}" title="${esc(s.title)}"><img alt="" loading="lazy" src="${esc(CR.sceneThumb(s))}"><small>${esc(s.title)}</small><i>${icon("check")}</i></button>`).join("") || `<p class="meta">Nothing matches.</p>`;
    grid.querySelectorAll(".pf-pick").forEach((b) => (b.onclick = async () => { const on = !b.classList.contains("on"); b.classList.toggle("on", on); try { p = await toggle(b.dataset.k, on); } catch (e) { b.classList.toggle("on", !on); toast(e.message); } }));
  };
  const close = () => { scrim.remove(); document.removeEventListener("keydown", esc_); };
  const esc_ = (e) => { if (e.key === "Escape") { e.preventDefault(); close(); } };
  document.addEventListener("keydown", esc_);
  scrim.addEventListener("mousedown", (e) => { if (e.target === scrim) close(); });
  scrim.querySelector('[data-a="done"]').onclick = close;
  q.oninput = paint; paint(); q.focus();
}

return { ready, load, get, resolve, name, line, pick, splitCopy, briefFor, pinRow, render, create, fromFilm, drop, dropSite, googleFace, remembered, remember, NONE, all: () => list, default: () => def, onChange: (fn) => listeners.add(fn) };
})();
