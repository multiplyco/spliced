/* The Library's views (the Library itself, Films, Moves, Styles, Moments) as one library: what each view's bar holds,
   the orders it can be sorted in, and what the Filter leaves in it. Rules only, nothing drawn (app.js draws the bar,
   barButtons); tests/test_libviews.py runs this file by itself.

   The Filter is always about scenes. A film, a move or a moment stays when one of its scenes passes the whole filter. */
window.LibViews = (() => {
"use strict";
const SORTS = [["best", "Best first"], ["category", "By category"], ["new", "Newest first"], ["old", "Oldest first"], ["film", "Film order"], ["short", "Shortest"], ["long", "Longest"]];
// one: what the view lists. sorts: the orders that mean something there, and first: the one it opens in.
// filter: false where nothing on the page is a scene's (Styles is a written page, in its own order)
const VIEWS = {
  scenes: { one: "scene", filter: true, sorts: ["best", "new", "old", "film", "short", "long"], first: "best" },
  films: { one: "film", having: "with", filter: true, sorts: ["category", "new", "old", "short", "long"], first: "category" },
  moves: { one: "move", having: "with", filter: true, sorts: ["film", "new", "old"], first: "film" },
  moments: { one: "moment", having: "from", filter: true, sorts: ["new", "old", "film"], first: "new" },
  styles: { one: "style", filter: false, sorts: [], first: "" },
};
const has = (view) => Object.hasOwn(VIEWS, view);
const sortsOf = (view) => SORTS.filter(([v]) => VIEWS[view].sorts.includes(v));
/** The order a view opens in: a collection with what was saved last, each view with its own. */
const firstSort = (view, coll) => (view === "scenes" && coll ? "new" : VIEWS[view].first);
/** The order a view is in: the one chosen, in whichever view it was, when this view has it; else its own first one. */
const sortNow = (view, chosen, coll) => (VIEWS[view].sorts.includes(chosen) ? chosen : firstSort(view, coll));

/* A view's items: { x, scenes, text, added, at, length, category, slug }. */
const words = (q) => String(q || "").toLowerCase().split(/\s+/).filter(Boolean);
const said = (item, q) => { const t = item.text.toLowerCase(); return words(q).every((w) => t.includes(w)); };
/** What the filter leaves. passes(scene): whether a scene passes it; null when nothing is chosen, and everything stays,
    a moment whose scene is gone from the library too. */
const kept = (items, passes) => (passes ? items.filter((i) => i.scenes.some((s) => passes(s))) : items);
function order(items, sort) {
  const by = (f) => items.map((x, n) => [x, n]).sort((a, b) => f(a[0], b[0]) || a[1] - b[1]).map(([x]) => x);
  const added = (a, b) => (a.added || "").localeCompare(b.added || "");
  if (sort === "category") return by((a, b) => a.category.localeCompare(b.category) || a.slug.localeCompare(b.slug));
  if (sort === "new") return by((a, b) => added(b, a));
  if (sort === "old") return by(added);
  if (sort === "film") return by((a, b) => a.slug.localeCompare(b.slug) || a.at - b.at);
  if (sort === "short") return by((a, b) => a.length - b.length);
  if (sort === "long") return by((a, b) => b.length - a.length);
  return items.slice();
}
/** How many items hold each value: value -> count. An item counts once for a value, however many of its scenes have it. */
function tally(items, passes, valuesOf) {
  const c = {};
  for (const i of items) {
    const seen = new Set();
    for (const s of i.scenes) if (passes(s)) for (const v of valuesOf(s)) seen.add(v);
    for (const v of seen) c[v] = (c[v] || 0) + 1;
  }
  return c;
}
/** A view's address with the search, the filters and the sort in it (query, as in the address); a collection stays behind. */
function link(view, query, coll = "") {
  const p = new URLSearchParams(query);
  p.delete("collection");
  const rest = p.toString(), own = coll ? `collection=${encodeURIComponent(coll)}` : "";
  const qs = [own, rest].filter(Boolean).join("&");
  return `#/${view}${qs ? `?${qs}` : ""}`;
}
/* What is said when something is added from a collection. Pictures, GIFs and clips go into it as well as into the
   Library; a film (its scenes come later) and a folder go to the Library only. */
const sentences = (...all) => all.filter(Boolean).map((x, i, l) => (i < l.length - 1 ? String(x).replace(/\.$/, "") : String(x))).join(". ");
/** How long a notice stays, in ms: a single sentence its own time (ms), several joined as long as they take to read. */
const staying = (parts, ms) => (parts.filter(Boolean).length > 1 ? Math.min(15000, Math.max(ms, sentences(...parts).length * 56)) : ms);
/** joined of went into the collection; name: said once the person has left it ("this collection" is then another one). */
const added = (joined, went, name = "") => {
  const it = name || "this collection";
  return joined === went ? `Added to ${it}` : `Added to the Library, but not ${joined ? "all " : ""}to ${it}`;
};
const coming = (films) => (films > 1 ? `${films} films on their way to the Library. Add their scenes to this collection once they're in.`
  : "On its way to the Library. Add its scenes to this collection once it's in.");
/** In the Add references sheet, opened in a collection: what will join it. A long name is shortened. */
const joins = (name) => `Images, GIFs and clips also join ${[...name].length > 40 ? `${[...name].slice(0, 39).join("").trimEnd()}…` : name}; films and folders don't.`;
const FOLDER_COMING = "On its way to the Library, not to this collection.";
return { sentences, staying, added, coming, joins, FOLDER_COMING, SORTS, VIEWS, has, sortsOf, firstSort, sortNow, said, kept, order, tally, link };
})();
