// Put into the page of a film's copy by `spliced film check --shapes` (hfshapes.py), never into a film: what words are on
// screen, where, and how large. HyperFrames asks the page for its elements at each time it is given; this answers with one entry
// that holds the measures, because its own list has no size of type and stops at the frame's edge.
(() => {
  "use strict";
  const LET = "[data-layout-ignore], [data-layout-check='ignore'], [data-layout-allow-safe-zone], [data-layout-allow-overflow]";
  const INLINE = /^(inline|inline-block|inline-flex|inline-grid|contents|ruby)$/, SKIP = /^(script|style|template|noscript|title)$/i;
  const up = (e, fn) => { for (let n = e; n && n !== document.documentElement; n = n.parentElement) fn(n, getComputedStyle(n)); };
  const about = (e) => {   // seen, and how much its type is scaled
    let opacity = 1, scale = 1;
    up(e, (n, s) => {
      opacity *= parseFloat(s.opacity);
      if (s.transform !== "none") { const m = new DOMMatrix(s.transform); scale *= Math.sqrt(Math.abs(m.a * m.d - m.b * m.c)); }
      if (s.scale && s.scale !== "none") scale *= Math.abs(parseFloat(s.scale));
    });
    if (e.ownerSVGElement) { const m = e.getScreenCTM(); scale = Math.sqrt(Math.abs(m.a * m.d - m.b * m.c)); }
    return { opacity: getComputedStyle(e).visibility === "visible" ? opacity : 0, scale };
  };
  const PLAN = "section.scene[data-scene]";   // a scene of a film made from a plan, which has no page of its own (hf.py)
  const named = (n) => n.getAttribute("data-composition-id") || (n.matches(PLAN) ? n.getAttribute("data-scene") : "");
  const ids = (e) => { const out = []; up(e, (n) => { const id = named(n); if (id) out.push(id); }); return out; };
  const path = (e) => { const out = []; for (let n = e; n.parentElement; n = n.parentElement) out.push([...n.parentElement.children].indexOf(n)); return out.join("."); };
  const measure = () => {
    // scenes: every scene in the page, with how many lines of text it holds, on screen or not; gone: how many of them aren't all there now
    const frame = window.Spliced.frame(), blocks = new Map(), scenes = {}, gone = {};
    for (const e of document.querySelectorAll("[data-composition-id], " + PLAN)) scenes[named(e)] = 0;
    for (const w = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT); w.nextNode();) {
      const t = w.currentNode, e = t.parentElement;
      if (!t.data.trim() || SKIP.test(e.tagName) || e.closest(LET)) continue;
      const inside = ids(e);
      for (const id of new Set(inside)) { scenes[id]++; gone[id] = (gone[id] || 0) + 1; }
      const range = document.createRange(), style = getComputedStyle(e), { opacity, scale } = about(e);
      range.selectNodeContents(t);
      if (opacity < 0.05) continue;
      const line = parseFloat(style.lineHeight) * scale;   // (NaN for "normal")
      const rects = [...range.getClientRects()].filter((r) => r.width > 0.5 && r.height > 0.5).map((r) => {
        const over = r.height > line ? (r.height - line) / 2 : 0;   // a tight line's box, not the taller one of its typeface
        return { l: r.left, t: r.top + over, r: r.right, b: r.bottom - over };
      });
      up(e, (n, s) => {   // what a box inside the scene cuts off isn't seen; the frame's own edge is no such box
        if (s.overflowX === "visible" && s.overflowY === "visible") return;
        const c = n.getBoundingClientRect();
        if (c.left <= 1 && c.top <= 1 && c.right >= frame.w - 1 && c.bottom >= frame.h - 1) return;
        for (const r of rects) { r.l = Math.max(r.l, c.left); r.t = Math.max(r.t, c.top); r.r = Math.min(r.r, c.right); r.b = Math.min(r.b, c.bottom); }
      });
      const left = rects.filter((r) => r.r - r.l > 0.5 && r.b - r.t > 0.5);
      if (!left.length) continue;
      if (opacity >= 0.98 && left.some((r) => r.r > 1 && r.b > 1 && r.l < frame.w - 1 && r.t < frame.h - 1)) for (const id of new Set(inside)) gone[id]--;
      let block = e;
      while (block.parentElement && !named(block) && INLINE.test(getComputedStyle(block).display)) block = block.parentElement;
      const b = blocks.get(block) || { scenes: inside, key: path(block), opacity: 1, words: "", size: Infinity, l: Infinity, t: Infinity, r: -Infinity, b: -Infinity };
      b.words += (b.words && (e !== block || /^\s/.test(t.data)) ? " " : "") + t.data.trim();
      b.opacity = Math.min(b.opacity, opacity);
      b.size = Math.min(b.size, parseFloat(style.fontSize) * scale);
      for (const r of left) { b.l = Math.min(b.l, r.l); b.t = Math.min(b.t, r.t); b.r = Math.max(b.r, r.r); b.b = Math.max(b.b, r.b); }
      blocks.set(block, b);
    }
    return { frame, scenes, gone, blocks: [...blocks.values()].slice(0, 400).map((b) => ({ ...b, words: b.words.replace(/\s+/g, " ").slice(0, 120) })) };
  };
  const rect = { left: 0, top: 0, right: 9, bottom: 9, width: 9, height: 9 };
  Object.defineProperty(window, "__hyperframesGeometryCandidates", {
    set() {},
    get: () => () => {
      let said;
      try { said = measure(); } catch (e) { said = { error: String(e).slice(0, 200) }; }
      return [{ kind: "text", tag: "spliced", text: "measures", selector: JSON.stringify(said), sourceFile: "index.html", dataAttributes: {}, rect, elementRect: rect }];
    },
  });
})();
