/* Keyboard shortcuts: one registry the views read from, so Settings can rebind any of them. A binding is the key as
   the browser reports it (e.key), with modifiers first: "ArrowDown", "Shift+ArrowLeft", "Meta+\\", "k", " " (space).
   Each action can have several bindings; the person's own choice (Settings) replaces the defaults for that action.
   Stored in this browser: localStorage cr.keys = {id: ["binding", ...]}. */
window.KB = (() => {
"use strict";
const DEFS = [
  // group, id, label, default bindings
  ["Everywhere", "search", "Search", ["/"]],
  ["Everywhere", "help", "Keyboard shortcuts", ["?"]],
  ["Everywhere", "settings", "Settings", ["Meta+,"]],
  ["Everywhere", "sidebar", "Hide or show the sidebar", ["Meta+\\"]],
  ["Tabs", "newTab", "New tab", ["Alt+t"]],
  ["Tabs", "closeTab", "Close the tab", ["Alt+w"]],
  ["Tabs", "nextTab", "Next tab", ["Alt+ArrowRight"]],
  ["Tabs", "prevTab", "Previous tab", ["Alt+ArrowLeft"]],
  ["Library", "filter", "Filter", ["f"]],
  ["Library", "zoomOut", "Smaller cards", ["-"]],
  ["Library", "zoomIn", "Bigger cards", ["=", "+"]],
  ["Viewer", "next", "Next item", ["ArrowDown", "]"]],
  ["Viewer", "prev", "Previous item", ["ArrowUp", "["]],
  ["Viewer", "play", "Play / pause", [" "]],
  ["Viewer", "frameBack", "Back one frame", [","]],
  ["Viewer", "frameFwd", "Forward one frame", ["."]],
  ["Viewer", "seekBack", "Back 1 second (Shift: 0.1s)", ["ArrowLeft"]],
  ["Viewer", "seekFwd", "Forward 1 second (Shift: 0.1s)", ["ArrowRight"]],
  ["Viewer", "fav", "Favourite", ["f"]],
  ["Viewer", "sceneNote", "Write a note on the scene", ["n"]],
  ["Viewer", "moment", "Save the frame as a moment", ["k"]],
  ["Viewer", "collect", "Save to a collection", ["s"]],
  ["Viewer", "brief", "Copy the brief", ["c"]],
  ["Viewer", "time", "Copy the time with the ID", ["t"]],
  ["Film", "tlIn", "Zoom in on the timeline", ["=", "+"]],
  ["Film", "tlOut", "Zoom out on the timeline", ["-"]],
  ["Film", "tlFit", "Show the whole film on the timeline", ["0"]],
  ["Film", "export", "Export: save the film as a file", ["Meta+e"]],
  ["Film", "fvUndo", "Undo the last change made by hand", ["Meta+z", "Ctrl+z"]],
  ["Film", "fvRedo", "Redo it", ["Meta+Shift+z", "Ctrl+Shift+z"]],
  ["Film", "fvPlay", "Play or pause", [" "]],
  ["Film", "fvScenePrev", "Previous scene", ["ArrowLeft"]],
  ["Film", "fvSceneNext", "Next scene", ["ArrowRight"]],
  ["Film", "fvFrameBack", "One frame back", ["Shift+ArrowLeft", ","]],
  ["Film", "fvFrameFwd", "One frame forward", ["Shift+ArrowRight", "."]],
  ["Film", "fvFaster", "Faster", ["ArrowUp"]],
  ["Film", "fvSlower", "Slower", ["ArrowDown"]],
  ["Film", "fvLoop", "Loop this scene", ["l"]],
  ["Film", "fvRef", "Show or hide the reference", ["h"]],
  ["Film", "fvInStep", "The reference: in step with the scene, or at its own pace", ["s"]],
  ["Film", "fvBefore", "Before: the last version of this scene", ["b"]],
  ["Film", "fvSwap", "Swap the picture and Before", ["v"]],
  ["Film", "fvNote", "Note at this moment", ["n"]],
  ["Film", "fvTime", "Copy the exact time", ["t"]],
  ["Film", "fvSound", "Sound on or off", ["m"]],
  ["Film", "fvFull", "Full screen", ["f"]],
  ["Film", "fvSide", "Show or hide the right column", ["Meta+j"]],
  ["Sounds", "sPlay", "Play / pause", [" "]],
  ["Sounds", "sNext", "Next sound", ["ArrowDown", "]"]],
  ["Sounds", "sPrev", "Previous sound", ["ArrowUp", "["]],
  ["Sounds", "sBack", "Back 5 seconds (Shift: 1s)", ["ArrowLeft"]],
  ["Sounds", "sFwd", "Forward 5 seconds (Shift: 1s)", ["ArrowRight"]],
  ["Sounds", "sLoop", "Loop the sound / play through the list", ["l"]],
];
const own = () => { try { return JSON.parse(localStorage.getItem("cr.keys") || "{}"); } catch { return {}; } };
const def = (id) => DEFS.find((d) => d[1] === id);
const get = (id) => own()[id] || def(id)?.[3] || [];
// a keydown as a binding string: modifiers, then the key (letters lower case; Shift is implied for "?", "+" and the like)
function of(e) {
  let k = e.key;
  if (e.altKey && /^Key[A-Z]$/.test(e.code)) k = e.code.slice(3);
  else if (e.altKey && /^Digit\d$/.test(e.code)) k = e.code.slice(5);
  if (k.length === 1) k = k.toLowerCase();
  if (k === "Dead" || ["Shift", "Meta", "Control", "Alt"].includes(k)) return "";
  const mods = [e.metaKey && "Meta", e.ctrlKey && "Ctrl", e.altKey && "Alt", e.shiftKey && (k.length > 1 || ((e.metaKey || e.ctrlKey) && /^[a-z]$/.test(k))) && "Shift"].filter(Boolean);
  return [...mods, k].join("+");
}
// does this keydown trigger the action? Shift on arrows counts as the same action (the fine step)
function is(e, id) {
  const b = of(e); if (!b) return false;
  const plain = b.replace(/^Shift\+(?=Arrow)/, "");
  return get(id).some((x) => x === b || x === plain);
}
const NAMES = { " ": "Space", ArrowDown: "↓", ArrowUp: "↑", ArrowLeft: "←", ArrowRight: "→", Escape: "Esc", Meta: "⌘", Ctrl: "Ctrl", Alt: "⌥", Shift: "⇧", Enter: "↵" };
const parts = (b) => b === "+" ? ["+"] : b.endsWith("++") ? [...b.slice(0, -2).split("+"), "+"] : b.split("+");
const label = (b) => parts(b).map((p) => NAMES[p] || (p.length === 1 ? p.toUpperCase() : p)).join(" ");
const keycaps = (id) => get(id).map((b) => `<kbd>${label(b).replace(/&/g, "&amp;").replace(/</g, "&lt;")}</kbd>`).join(" ");
function set(id, bindings) { const o = own(); o[id] = bindings; localStorage.setItem("cr.keys", JSON.stringify(o)); }
function reset(id) { const o = own(); if (id) delete o[id]; else for (const k of Object.keys(o)) delete o[k]; localStorage.setItem("cr.keys", JSON.stringify(o)); }
const custom = (id) => !!own()[id];
// actions in the same group (or Everywhere) that share a binding
function clashes(id) {
  const g = def(id)[0], mine = get(id);
  return DEFS.filter((d) => d[1] !== id && (d[0] === g || d[0] === "Everywhere" || g === "Everywhere") && get(d[1]).some((b) => mine.includes(b))).map((d) => d[2]);
}
// a plug-in's shortcut (spliced/plugins.py): listed in the help and in Settings like the app's own, and rebindable
function add(group, id, label, bindings) { if (!def(id)) DEFS.push([group, id, label, bindings]); }
return { DEFS, of, is, get, set, reset, custom, label, keycaps, clashes, add };
})();
