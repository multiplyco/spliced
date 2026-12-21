/* Loaded first. Where the app gets things from: the one place that builds a URL for a file of the project.

   The server (toolbox.py) serves three kinds of URL:
     /app/...            this app's own files
     /project/<path>     a picture, clip or sound of the project, by its project-relative path
     /api/...            data and actions
   Files are written down everywhere (breakdowns, storyboards, uploads.json, assets) as project-relative paths
   like "reference/Film [id].mp4"; SP.fileUrl turns one into a URL. Nothing else in the app should build one. */
// The project, as the server describes it (/api/boot.js): its name, whose films these are, its motion profiles.
window.SPLICED = Object.assign({ project: "", brand: "", profiles: {}, default_profile: "soft", cli: "spliced" }, window.SPLICED);

// What the project calls its AI: its own name for it, "Claude" when it has Claude read its imports, otherwise nothing.
// SP.whoName says it, for who did a thing. SP.ai (in the middle of a sentence) and SP.Ai (at the start of one) are what
// the app says to the person about their AI: the same name, unless a plug-in words it (plugins.py AI_NAME); "your AI" without one.
const AI = String(window.SPLICED.ai || "").trim();
const SAID = String(window.SPLICED.ai_said || AI || "your AI").trim();

// The Mac app (mac/ in the repo) runs this same page in its own window and offers a few things a browser can't: a
// real folder picker, Finder. SP.native is null in a browser; in the app, SP.native.ask("pickFolder") resolves with
// the native side's answer (the app calls SP.native.answer(id, value) back).
const NATIVE = window.webkit?.messageHandlers?.spliced ? (() => {
  let n = 0; const waiting = new Map();
  return {
    app: "mac",
    ask: (type, body = {}) => new Promise((resolve) => { const id = ++n; waiting.set(id, resolve); window.webkit.messageHandlers.spliced.postMessage({ id, type, ...body }); }),
    answer: (id, value) => { const r = waiting.get(id); waiting.delete(id); if (r) r(value); },
  };
})() : null;

window.SP = {
  /** The Mac app's bridge, or null in a browser. */
  native: NATIVE,
  ai: SAID,
  Ai: SAID.charAt(0).toUpperCase() + SAID.slice(1),
  /** Who made a change, as shown beside it: a change is signed "claude", "agent" (over MCP), "chat", "browser" or a name. */
  whoName: (by) => (by === "claude" ? "Claude" : by === "agent" || by === "chat" ? AI || "Your AI" : by),
  /** A Spliced command as the person or their AI would type it: SP.cmd("film", "status", slug) -> "spliced film status <slug>".
      Every command the app shows or copies goes through here, so the day the tool is installed on its own they all change at once. */
  cmd: (...a) => [SPLICED.cli, ...a].join(" "),
  /** A value in such a command, held whole by any shell: a film's title or folder may have a space, an & or a $ in it. */
  q: (v) => `'${String(v).replace(/'/g, "'\\''")}'`,
  /** One usage event: SP.track("command picked", { id: "app.settings" }). Only names from the app (a view, a command's
      id), never what the person typed or made. Sent only while they share usage (analytics.py, web/analytics.js). */
  track: (event, props = {}) => {
    if (!window.SPLICED.analytics) return;
    fetch("/api/analytics", { method: "POST", body: JSON.stringify({ event, props }), keepalive: true }).catch(() => {});
  },
  /** Open another checkout of this project (a git worktree, a Conductor workspace, or the main checkout), at a route
      such as "#/boards/Launch": its own window in the Mac app, this tab in a browser (its server is started if needed).
      `ws` is {path, label} as /api/elsewhere and the lists marked "in <workspace>" give it. */
  openIn: async (ws, route = "") => {
    if (NATIVE) { if (await NATIVE.ask("openProject", { path: ws.path, route })) return; }
    const r = await fetch("/api/projects/open", { method: "POST", body: JSON.stringify({ root: ws.path }) });
    const j = await r.json().catch(() => ({}));
    if (!r.ok || !j.url) throw new Error(j.error || `${ws.label || ws.name} didn't open`);
    location.href = j.url.replace(/#.*$/, "") + route;
  },
  /** A project file's URL: "reference/a b.mp4" -> "/project/reference/a%20b.mp4". */
  fileUrl: (f) => "/project/" + String(f || "").split("/").map(encodeURIComponent).join("/"),
  /** The same file, saved rather than played: the server sends it as an attachment under its own name (Export). */
  downloadUrl: (f) => SP.fileUrl(f) + "?download=1",
  /** Whether something Spliced offers may be used here: "stock", "voice" (a voice made by a service) or "keys" (a person's own service keys). A plug-in can
      turn one off (plugins.py allows); with none, everything is allowed. */
  allows: (capability) => window.SPLICED.allows?.[capability] !== false,
  /** Served to a team from elsewhere (hosted mode, the server's hosted.py): there is no Finder, folder picker, other
      workspace on this machine or chat app to connect, so controls for them are hidden. */
  hosted: window.SPLICED.hosted === true,
  /** A scene's strip of frames (library/references/<film>/scenes/<id>.jpg, cut by the library build). */
  stripUrl: (film, id) => SP.fileUrl(`library/references/${film}/scenes/${id}.jpg`),
  /** One frame of a video, cut by the server and cached: v is anything that changes when the file does (its mtime). */
  frameUrl: (file, t, w = 320, v) => `/api/frame?file=${encodeURIComponent(file)}&t=${(+t || 0).toFixed(3)}&w=${w}${v ? `&v=${Math.round(v)}` : ""}`,
};

/* Plug-ins (spliced/plugins.py): an installed plug-in's web files are loaded before app.js, and reach the app only
   through these. SP.slot(name, fn) adds to a place the app leaves open; SP.slots(name) is what the app reads:
     "build.toolbar"  fn({film, notes, notesPrompt}) -> an element for Build's toolbar, before Copy notes prompt
                      (Build says when the count of open notes changes: the "sp:build-notes" event, {film, notes})
     "build.about"    fn(film) -> a few words for the film's menu ("template feature video"), or ""
     "build.prompt"   fn(film) -> a sentence every prompt Build copies for the film carries, or ""
     "build.new"      fn() -> {label, title, icon, onclick} for a button on the empty film, beside its other ways
                      to start (New film), or null
     "film.new"       fn() -> true when the plug-in takes New film itself (Studio's button, ⌘K): the app then
                      opens nothing. SP.newFilm() is what the app calls
     "film.build"     fn({film, title, board, engine, dir, prompt}) -> true when the plug-in hands Build the film's
                      prompt to its own AI (a chat): film is the new film's slug, board the storyboard it was made
                      from. The film is already open; with nothing taking it, the prompt is copied
     "collection.menu" fn({name, scenes: [{key, t}], prompt}) -> [{label, icon, title, run}] for a collection: at the
                      top of its ⋯ menu and in ⌘K while it is on screen. prompt is what Copy for your AI copies
     "job.ai"         fn({job, type, title, prompt}) -> {label, icon, title, run} when the plug-in hands a job that
                      waits for an AI (an import, an upload's analysis, a profile draft) to its own, or null: it takes
                      the place of Copy for your AI in Add reference and in ⌘K
     "who"            fn({kind, id, where}) -> an element saying who added a thing and who changed it last, or null.
                      kind is "film" (a reference film, id its slug), "profile" (id its slug) or "styles" (the
                      library's STYLES.md, id ""); where is "card" (a film's card in Films, a profile's in Profiles)
                      or "page" (its page's heading, and the Styles view's). SP.who(...) is what the app calls
     "remove"         fn({kind, id, file}) -> {line} for a sentence in the dialog that asks before the person removes a thing from
                      the library ("Your team loses it too"), {no: "why"} when this person can't remove it: it isn't offered,
                      and the thing's menu says why in a quiet line ({no: true} says nothing), or null. kind is "upload" (id
                      its id, file its project path) or "film" (a reference film, id its slug). Answer at once: a promise means
                      "not known yet", so the thing isn't offered, and what it resolves to isn't read (the slot is asked again).
                      Both are shown as text. Only what a person clicks asks it: what an AI asks to delete goes to its card
                      (asks.js), whatever this says, and the server doesn't ask it. SP.removing(...) is what the app calls
     "asks"           fn(card) -> true when the plug-in shows the card of what the person's AI asked to delete (asks.js) in
                      a place of its own (its chat); else it floats over the app. card is null when nothing waits
   (SP.context(), below, says where the person is: the view, and the scene, film, board or beat on screen.)
   SP.sidebarItem({id, icon, label, title, kbd, onclick}) puts a button in the sidebar's bottom section, after What's
   new and above the settings (a status, a panel: not a view),
   SP.view({id, label, icon, title, render(main, parts), stop(), explain: [title, [lines]], home, top}) a view of the
   plug-in's own: a link at the end of the sidebar's Make group (top: true puts it at the top of the sidebar, above
   the Library), its address #/<id> (and #/<id>/<more>, given to render as parts), a Go to command and a place in ⌘K,
   and its own name and icon on its tab. home: true makes it the view the app opens on (SP.home()): with no address,
   in a new tab and when the last tab is closed; the first plug-in to ask has it. render(main, parts) draws it into
   the main area, as the app's views draw theirs (a .view-head first, which takes the "?" that opens its
   explainer, `explain`); stop() is called when another view takes its place. Its id is lower case letters and dashes, and never
   one of the app's own views,
   SP.welcome(false) keeps the first-run Welcome sheet from opening by itself (Settings and ⌘K still open it),
   SP.toast(message, {kind: "done" | "error", ms, actions}) a toast like the app's own (an error looks like one),
   SP.topItem({id, icon, label, title, onclick, after}) one at the right end of the top row (the tab strip), in every
   view; after: "export" or "side" puts it right after that button of an open film, "film.renamed" ({film, title, before})
   is a slot told when the person renames a film,
   and KB.add(group, id, label, bindings) a keyboard shortcut the person sees in the help and can rebind in Settings.
   The "sp:escape" event says Esc was pressed with nothing of the app's own open to close (a menu, the scene). */
const SLOTS = {};
SP.slot = (name, fn) => { (SLOTS[name] ||= []).push(fn); };
SP.slots = (name) => (SLOTS[name] || []).slice();
/** New film: an empty film to lay out scene by scene (#/new, sketch.js), unless a plug-in takes it ("film.new").
    SP.newFilm({prompt, profile, template}) starts it with those: they go to the "film.prompt" slot, fn({prompt,
    profile, template, becomes}) -> true when taken (a chat sends the prompt); else the prompt waits in the screen's
    own composer. Returns {becomes(slug)} ("this empty film is now film <slug>": the screen turns into that film's),
    or null when a plug-in took New film. */
SP.newFilm = (opts) => {
  const o = {};
  for (const k of ["prompt", "profile", "template"]) if (typeof opts?.[k] === "string" && opts[k]) o[k] = opts[k];
  for (const fn of SP.slots("film.new")) { try { if (fn(o) === true) return null; } catch (e) { console.error(e); } }
  SP.sketch.pending = Object.keys(o).length ? o : null;
  SP.film.status(null, "");   // (a new film: nothing is being done to it yet)
  if (location.hash === "#/new") document.dispatchEvent(new CustomEvent("sp:new-film"));
  else location.hash = "#/new";
  return { becomes: (slug) => SP.sketch.becomes(slug) };
};
/* SP.who({kind, id, where}): what the "who" slot fills in for a thing, in one <span class="sp-who">, or null when
   nothing does (with no plug-in, the app shows nothing there). */
SP.who = (spec) => {
  const els = [];
  for (const fn of SP.slots("who")) { try { const el = fn(spec); if (el) els.push(el); } catch (e) { console.error(e); } }
  if (!els.length) return null;
  const w = document.createElement("span");
  w.className = `sp-who sp-who-${spec.where || "card"}`;
  w.append(...els);
  return w;
};
/* SP.removing({kind, id, file}): what the "remove" slot says about removing a thing: {no, why, lines}, all of it text to
   escape. While a plug-in doesn't know yet (a promise) it is a no, and `later` a promise of when to ask again. */
SP.removing = (spec) => {
  const out = { no: false, why: "", lines: [], later: null }, waits = [];
  for (const fn of SP.slots("remove")) {
    try {
      const a = fn(spec);
      if (typeof a?.then === "function") waits.push(a);
      else if (a?.no) { out.no = true; if (typeof a.no === "string") out.why ||= a.no; }
      if (typeof a?.line === "string" && a.line) out.lines.push(a.line);
    } catch (e) { console.error(e); }
  }
  if (waits.length) {
    if (!out.no) out.why = "Checking whether you can remove it. Try again in a moment";
    out.no = true; out.later = Promise.allSettled(waits);
  }
  return out;
};
/* While a question is open (el covers the page), the keyboard is its own: Esc is `esc`, Tab goes round inside it, and no
   shortcut of the app's reaches the page behind (it listens on the window, before everything else). Returns what ends it. */
SP.hold = (el, esc) => {
  const key = (e) => {
    e.stopPropagation();
    if (e.key === "Escape") { e.preventDefault(); esc(); return; }
    if (e.key !== "Tab") return;
    const all = [...el.querySelectorAll("a[href], button, input, select, textarea")].filter((x) => !x.disabled && x.offsetParent), at = all.indexOf(document.activeElement);
    const to = at < 0 ? (e.shiftKey ? all.length - 1 : 0) : e.shiftKey && at === 0 ? all.length - 1 : !e.shiftKey && at === all.length - 1 ? 0 : -1;
    if (to >= 0) { e.preventDefault(); all[to]?.focus(); }
  };
  window.addEventListener("keydown", key, true);
  return () => window.removeEventListener("keydown", key, true);
};
const escHtml = (x) => String(x ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
/* SP.ask({title, text, input, ok, danger}): the app's own dialog in place of the browser's: a title, a line (or a list
   of them), an optional field. Resolves to the field's text (or true), or null when it is cancelled. With `danger` the
   button is red and Cancel has the focus, so a stray Enter removes nothing. */
SP.ask = ({ title, text = "", input = null, ok = "OK", danger = false }) => new Promise((res) => {
  const t = document.createElement("template");
  t.innerHTML = `<div class="pf-scrim"><form class="pf-dialog" role="${danger ? "alertdialog" : "dialog"}" aria-modal="true" aria-label="${escHtml(title)}"><b>${escHtml(title)}</b>${[].concat(text).filter(Boolean).map((x) => `<p>${escHtml(x)}</p>`).join("")}
    ${input !== null ? `<input value="${escHtml(input)}" aria-label="${escHtml(title)}" title="${escHtml(title)}" spellcheck="false">` : ""}
    <div class="pf-dialog-a"><button type="button" class="icon-btn sm ghost" data-a="no" title="Cancel (Esc)">Cancel</button><button class="icon-btn sm ${danger ? "pf-danger" : "primary"}" data-a="yes" title="${escHtml(ok)}">${escHtml(ok)}</button></div></form></div>`;
  const scrim = t.content.firstElementChild, no = scrim.querySelector('[data-a="no"]'), inp = scrim.querySelector("input");
  const free = SP.hold(scrim, () => done(null)), done = (v) => { free(); scrim.remove(); res(v); };
  scrim.addEventListener("mousedown", (e) => { if (e.target === scrim) done(null); });
  no.onclick = () => done(null);
  scrim.querySelector("form").onsubmit = (e) => { e.preventDefault(); if (inp && !inp.value.trim()) return inp.focus(); done(inp ? inp.value.trim() : true); };
  document.body.append(scrim);
  (inp || (danger ? no : scrim.querySelector('[data-a="yes"]'))).focus(); inp?.select();
});
// HTML made from a file's Markdown (STYLES.md), with only what Markdown makes in it. The file may be anybody's (a teammate's,
// an AI's), so nothing in it runs: any other tag goes and its words stay, any other attribute goes, and a link or a picture
// leads to the web, to the project or to a place in the app. What comes back is nodes, to put in the page as they are: never
// read them back as HTML text to change it or show it again. An older engine (Safari before 26) writes a "<" in an attribute as
// it is, so text made from clean nodes isn't clean.
const PROSE = { A: ["href", "title"], IMG: ["src", "alt", "title"], OL: ["start"], ...Object.fromEntries(
  "P BR HR H1 H2 H3 H4 H5 H6 UL LI STRONG B EM I DEL S SUP SUB CODE PRE BLOCKQUOTE TABLE THEAD TBODY TR TH TD".split(" ").map((t) => [t, []])) };
const proseUrl = (u) => { try { return ["http:", "https:", "mailto:"].includes(new URL(u, location.href).protocol); } catch { return false; } };
SP.prose = (html) => {
  const body = new DOMParser().parseFromString(String(html ?? ""), "text/html").body;   // (a page of its own: nothing in it runs or loads)
  body.querySelectorAll("script, style, template").forEach((el) => el.remove());
  for (const el of [...body.querySelectorAll("*")]) {
    const keep = Object.hasOwn(PROSE, el.tagName) && PROSE[el.tagName];
    if (!keep) { el.replaceWith(...el.childNodes); continue; }
    const align = /^(TD|TH)$/.test(el.tagName) && /^text-align: (left|center|right);?$/.exec(el.getAttribute("style") || "")?.[1];
    for (const { name, value } of [...el.attributes]) if (!keep.includes(name) || (/^(href|src)$/.test(name) && !proseUrl(value))) el.removeAttribute(name);
    if (align) el.style.textAlign = align;
  }
  const out = document.createDocumentFragment();
  out.append(...body.childNodes);
  return out;
};
SP.sidebarItem = ({ id, icon = "", label, title, kbd = "", onclick }) => {
  const nav = document.getElementById("sb-end") || document.getElementById("views");
  if (!nav || (id && document.getElementById(id))) return null;
  const b = document.createElement("button");
  b.type = "button"; b.className = "nav-act"; if (id) b.id = id; b.title = title || label;
  b.innerHTML = `${icon && window.icon ? window.icon(icon) : ""}<span>${escHtml(label)}</span>${kbd ? `<kbd>${escHtml(kbd)}</kbd>` : ""}`;
  if (onclick) b.onclick = onclick;
  const last = document.getElementById("nav-feedback");   // Share feedback stays the last of them
  if (last && last.parentElement === nav) nav.insertBefore(b, last); else nav.append(b);
  return b;
};
// A plug-in's views: each a link in the sidebar's Make group and an address of its own (app.js draws them, explain.js
// places their explainers, palette.js lists them)
const OWN_VIEWS = new Set(["scenes", "scene", "moments", "moves", "films", "film", "styles", "collection", "settings", "setup", "boards", "board",
  "studio", "new", "build", "classic", "assets", "profiles", "sound", "recent"]);
const PLUG_VIEWS = {};
let HOME = null;   // the plug-in view the app opens on (SP.view's home), or null: the Library
SP.view = ({ id, label, icon = "", title, render, stop, explain, home = false, top = false } = {}) => {
  if (!/^[a-z][a-z-]{0,23}$/.test(String(id || "")) || OWN_VIEWS.has(id) || PLUG_VIEWS[id] || typeof render !== "function" || !label) {
    console.error(`SP.view: ${JSON.stringify(id)} can't be a view (lower case letters and dashes, a label, a render, and not one of the app's own)`);
    return null;
  }
  PLUG_VIEWS[id] = { id, label: String(label), icon, title: title || label, render, stop, explain, home: !!home, top: !!top };
  if (home && !HOME) HOME = id;
  else if (home) console.error(`SP.view: ${id} asked to be the view the app opens on, but ${HOME} already is`);
  const link = () => {
    const nav = document.getElementById("views");
    if (!nav || nav.querySelector(`a[data-view="${id}"]`)) return;
    const a = document.createElement("a");
    a.dataset.view = id; a.href = `#/${id}`; a.title = title || label;
    a.innerHTML = `${icon && window.icon ? window.icon(icon) : ""}${escHtml(label)}`;
    if (top) { a.dataset.top = "1"; nav.insertBefore(a, [...nav.children].find((x) => x.dataset.top !== "1") || null); }   // (after the tops before it)
    else nav.append(a);
  };
  if (document.getElementById("views")) link(); else document.addEventListener("DOMContentLoaded", link);
  window.CR?.command?.({ id: `plugin.go.${id}`, title: `Go to ${label}`, group: "Go to", run: () => (location.hash = `#/${id}`) });
  return PLUG_VIEWS[id];
};
SP.viewOf = (id) => PLUG_VIEWS[id] || null;
SP.views = () => Object.values(PLUG_VIEWS);
/** The view the app opens on: a plug-in's view that asked for it (SP.view's home), or the Library. */
SP.home = () => HOME || "scenes";
SP.homeHash = () => `#/${SP.home()}`;
/** SP.welcome(false): the first-run Welcome sheet never opens by itself. SP.welcome() says whether it may. */
let WELCOME = true;
SP.welcome = (on) => { if (on !== undefined) WELCOME = !!on; return WELCOME; };
/** A toast like the app's own: {kind: "error"} for something that went wrong, "done" for something finished (the
    app tells most apart by their words when no kind is given), ms how long, actions [{label, run}]. */
SP.toast = (msg, { kind, ms, actions } = {}) => window.crToast?.(msg, ms, actions, kind);
/* Saving a file in the Mac app (a render, an export): the app saves it into Downloads and says how it went (SP.saved,
   called by mac/Sources/Spliced/ProjectWindow.swift). macOS may not let the app into Downloads (Privacy & Security,
   Files and Folders): that is said with the way to allow it, Save somewhere else, and the file where it is in the
   project. SP.saving(name, file) tells it which project file a save is, for Show the file. In a browser the browser
   saves it and none of this runs. */
const SAVING = new Map();   // name -> the project file being saved
SP.saving = (name, file) => { if (name && file) SAVING.set(name, file); };
const privacy = { label: "Open Privacy Settings", title: "Privacy & Security, Files and Folders: let the app into your Downloads folder", run: () => NATIVE?.ask("openPrivacy") };
SP.saved = (r = {}) => {
  const file = SAVING.get(r.name);
  SAVING.delete(r.name);
  if (r.ok) { SP.toast(`Saved ${r.saved || r.name} to ${r.folder || "Downloads"}`, { kind: "done", ms: 3200 }); return; }
  const actions = [...(r.why === "permission" ? [privacy] : []),
    ...(r.url ? [{ label: "Save somewhere else…", title: "Choose a folder to save it in", run: () => NATIVE?.ask("saveAs", { url: r.url, name: r.name }) }] : []),
    ...(file && !SP.hosted ? [{ label: "Show the file", title: `Show ${file} in Finder: it is in your project`, run: () => fetch("/api/reveal", { method: "POST", body: JSON.stringify({ path: file }) }) }] : [])];
  SP.toast(r.why === "permission" ? `Couldn't save ${r.name || "the file"}: macOS hasn't let ${r.app || "the app"} into your Downloads folder`
    : `Couldn't save ${r.name || "the file"}: ${r.message || "it stopped"}`, { kind: "error", ms: 20000, actions });
};
/** Before a save that comes later (Export renders first): may the app save into Downloads? Asking now brings macOS's
    question up while the person is here, not minutes later; a no is said now, with the way to allow it. */
SP.canSave = async () => {
  if (!NATIVE) return true;
  const r = await NATIVE.ask("downloadsAccess");
  if (r && r.ok === false) SP.toast(`macOS hasn't let ${r.app || "the app"} into your Downloads folder. Allow it, or choose where to save when the film is ready`, { kind: "error", ms: 12000, actions: [privacy] });
  return !r || r.ok !== false;
};
// The top row's own buttons: made once, and put back each time the app draws its tabs (SP.topItems(), app.js)
const TOP = [];
SP.topItem = ({ id, icon = "", label = "", title, onclick, after = "" }) => {
  if (id && TOP.some((b) => b.id === id)) return null;
  const b = document.createElement("button");
  b.type = "button"; b.className = "top-act" + (label ? "" : " sq"); if (id) b.id = id; b.title = title || label;
  b.innerHTML = `${icon && window.icon ? window.icon(icon) : ""}${label ? `<span>${escHtml(label)}</span>` : ""}`;
  if (!label) b.setAttribute("aria-label", title || id || "");
  if (onclick) b.onclick = onclick;
  if (after === "export" || after === "side") b.dataset.after = after;
  TOP.push(b);
  document.dispatchEvent(new CustomEvent("sp:top-items"));   // (the app puts it in the tab strip it has drawn)
  return b;
};
SP.topItems = () => TOP.slice();

/* ---------- the film screen (filmview.js): places a plug-in may add to, and the film on screen ----------
   SP.filmTab({id, label, icon, title, render(box, film), stop(), first, replaces, actions(film)})
     A tab in the right column, beside the screen's own Notes and Controls. render(box, film) draws into box each
     time the tab is shown and each time the film on screen changes while it is (film is SP.film.current()); stop()
     when it stops being shown. first: true puts it before the screen's own tabs, and it is the tab a film opens on
     until the person picks another. sketch: true shows it on the empty film too (New film), where film is
     {sketch: true, slug: "", title, board, profile, scenes: [{n, id, title, copy, refs}]} and "ai" is the screen's own
     tab that replaces: "notes" takes away there. replaces: "notes" takes the screen's own Notes tab away (a plug-in that lists
     the waiting notes itself, such as a chat). actions(film) -> [{icon, label, title, on, run(button, film)}] puts
     buttons at the right end of the column's header while the tab is shown: the icon alone (label says it to a screen
     reader), or the label when there is no icon. title is its tooltip, on: true draws it pressed. They are asked again
     each time the tab is drawn; SP.film.openTab(id) draws it again.
   SP.filmFoldout({id, label, icon, title, render(box, film), stop(), after})
     A foldout on the rail at the left: an icon with a short label, and a panel beside the rail. after: the id of the
     foldout it follows ("words", "assets", "music", "profile", "notes", "versions"); with none, after "profile".
   Both return the spec, or null with a sentence in the console (an id taken, or not lower case letters and dashes).
   SP.film: the film on screen, filled in by the screen (each function is safe to call with no film open):
     current()        {slug, title, engine, dir, profile, motion, duration, fps, render, scenes: [...]} or null.
                      A scene: {n, id, title, start, end, status, locked, building, refs, copy}
     scene()          the scene under the playhead;  time()  the playhead in seconds;  stamp(t)  the exact place, as
                      "<slug>/<scene> @ 0:07.20 (f216) in <render>"
     notes(which)     the film's notes: "waiting" (saved, not handed to an AI yet), "open" (waiting or with an AI),
                      "done". A note: {id, t, end, frame, version, scene, x, y, note, by, at, sent, status, replies,
                      done, done_in}. With them, what else waits for an AI, each with kind and an id by what it is
                      on: "scene:<beat>" (a note on a scene), "words:<beat>" (words changed here), "sound:<id>" (a
                      sound note); their n is 0, and DELETE /api/productions/<slug>/pins/<id> takes one back
     notesPrompt(ids) the prompt Copy notes prompt copies, for those notes (all open ones when left out)
     markSent(ids)    Promise: the notes are with an AI now (their pins turn hollow)
     seek(t), play(), pause(), openTab(id), openFoldout(id), refresh()
   Events on document: "sp:film" (detail: current(), or null when the screen closes), "sp:film-notes" (detail:
   {slug, waiting, open}) when the notes change, "sp:film-scene" (detail: the scene) when the playhead enters another.
   Slots: "film.menu" fn(film) -> [{label, icon, title, run} | {sep: true}], items for the film's ⋯ menu;
          "film.scene-menu" fn(film, scene) -> items for a scene's menu;
          "film.export" fn(film) -> {lock: {sizeId: {reason, url, link}}, rows: [{id, label, options: [{id, label, note, image,
            selected, lock}]}], note: text or {text, url, link}} (or a promise of it, or null): the Export sheet;
          "film.compose" fn({film, t, scene, x, y}) -> true when the plug-in takes the new note into its own composer
          (the screen then opens none; the plug-in saves it, POST /api/productions/<slug>/pins);
          "film.make-like" fn({film, profile, about, title}) -> true when the plug-in starts the new film itself: film is
          the reference's slug, profile a profile's slug or "none" for a study, about what the person wrote (may be
          empty), title the reference's title (with none, Make one like this copies the prompt for the person's AI). */
const FILM_TABS = [], FILM_FOLDS = [];
const okId = (id) => /^[a-z][a-z-]{0,23}$/.test(String(id || ""));
const FILM_OWN = new Set(["notes", "controls", "words", "assets", "music", "profile", "versions"]);
/* the buttons a tab asked for (actions), at the right end of the column's header: both screens draw them here */
SP.filmTabActions = (head, tab, film) => {
  if (!head) return;
  head.querySelector(".fv-side-acts")?.remove();
  if (typeof tab?.actions !== "function") return;
  let list = [];
  try { list = (tab.actions(film) || []).filter((a) => a && typeof a.run === "function" && (a.label || a.title)); } catch (e) { console.error(e); }
  if (!list.length) return;
  const box = document.createElement("div"); box.className = "fv-side-acts";
  for (const a of list) {
    const b = document.createElement("button"), ico = a.icon && window.icon ? window.icon(a.icon) : "";
    b.type = "button"; b.className = `${ico ? "icon-btn" : "fv-side-act"}${a.on ? " on" : ""}`;
    b.title = a.title || a.label; b.setAttribute("aria-label", a.label || a.title);
    if (ico) b.innerHTML = ico; else b.textContent = a.label || a.title;
    b.onclick = () => { try { a.run(b, film); } catch (e) { console.error(e); } };
    box.append(b);
  }
  head.append(box);
};
SP.filmTab = (spec = {}) => {
  if (!okId(spec.id) || FILM_OWN.has(spec.id) || FILM_TABS.some((x) => x.id === spec.id) || typeof spec.render !== "function" || !spec.label) {
    console.error(`SP.filmTab: ${JSON.stringify(spec.id)} can't be a tab (lower case letters and dashes, a label, a render, and not one of the screen's own)`);
    return null;
  }
  const t = { icon: "", title: spec.label, first: false, replaces: "", ...spec };
  FILM_TABS.push(t);
  document.dispatchEvent(new CustomEvent("sp:film-places"));
  return t;
};
SP.filmFoldout = (spec = {}) => {
  if (!okId(spec.id) || FILM_OWN.has(spec.id) || FILM_FOLDS.some((x) => x.id === spec.id) || typeof spec.render !== "function" || !spec.label) {
    console.error(`SP.filmFoldout: ${JSON.stringify(spec.id)} can't be a foldout (lower case letters and dashes, a label, a render, and not one of the screen's own)`);
    return null;
  }
  const f = { icon: "", title: spec.label, after: "profile", ...spec };
  FILM_FOLDS.push(f);
  document.dispatchEvent(new CustomEvent("sp:film-places"));
  return f;
};
SP.filmTabs = () => FILM_TABS.slice();
SP.filmFoldouts = () => FILM_FOLDS.slice();
/* SP.sketch.save({title, brief}) -> Promise: the empty film's storyboard (a board), saved now if nothing has been put
   in it yet, so a plug-in's AI can write into it with `spliced board add`. Resolves with the board's name once the
   server has it; null when the empty film is not on screen; rejects when it couldn't be saved. title (the name, made
   unique) and brief (a board's brief, such as {notes}) are used only when this call is what saves it. The screen stays,
   its address becomes #/new/<name>, and the right column's tab is drawn again with the board. (Filled in by sketch.js.) */
SP.sketch = { save: async () => null, becomes: () => false, pending: null };
// filled in by filmview.js; until then (and with no film open) every call answers "nothing"
const STATUS = {};
SP.film = {
  // a plug-in's own line under a film being made (making.js): SP.film.status(slug, "Reading the website"); "" takes it
  // away: the work has stopped. With null for the slug it is New film's, before the film has a name, and goes with it
  // when it becomes one
  status(slug, text) { const k = slug || ""; STATUS[k] = { text: String(text || "").slice(0, 200), at: Date.now() }; document.dispatchEvent(new CustomEvent("sp:film-status", { detail: { slug: k, text: STATUS[k].text } })); },
  statusOf: (slug) => STATUS[slug || ""]?.text || "",
  statusEntry: (slug) => STATUS[slug || ""] || null,   // ({text, at}; null when none was ever set)
  current: () => null, scene: () => null, time: () => 0, stamp: () => "", notes: () => [], notesPrompt: () => "",
  markSent: async () => [], seek() {}, play() {}, pause() {}, openTab() {}, openFoldout() {}, refresh() {},
};

/* ---------- the person at the foot of the sidebar: whose app this is, and a menu (Settings, the theme, the keys,
   Welcome). With no plug-in it is the project: its name, and "Settings and appearance". SP.person({name, detail, initials}) puts a
   person there instead (an account); the "person.menu" slot adds rows to the menu:
   fn() -> [{label, icon, run} | {sep: true}]. The rows carry no hover tip, so a title is not shown. ---------- */
let PERSON = null;
SP.person = (p) => { if (p !== undefined) { PERSON = p ? { ...p } : null; document.dispatchEvent(new CustomEvent("sp:person")); } return PERSON; };

/* Where the person is, for anything that acts on "this": SP.context() is a plain object the views fill with what they
   already show. Nothing is fetched for it. Always there:
     view             the view's name, as the address has it: scenes (the Library), scene (a scene open beside the
                      view under it), films, film (a reference film's page), boards, build, assets, profiles, ...
     hash             the address in the app, "#/studio/launch?beat=b2"
     project          the project's name
     default_profile  the profile a new film is made in unless it names another ("" when the project has none, so a
                      film copies its references as they are); default_motion  the motion profile a new board gets
   And each view adds its own parts while it is on screen (SP.context.set(part, value, scope)):
     scene            the scene open beside the view: {key, film, film_title, n, title, start, end, at, still}
     reference        the reference film on its page: {film, title, brand, duration, scenes, at}
     library          the Library's filters and search, when there are any: {query, shown}
     board            the storyboard on a new film: {name, beats, profile ("" for the default)}
     film             the film open on the film screen: {slug, title, engine, dir, profile, motion, board, beat: {n,
                      id, title, start, end, refs, locked}, playhead, frame, render, notes (how many are open)}
     asset            the asset open or playing in Assets: {file, name, kind, film}
     profile          the profile open in Profiles: {slug, name, default}
   A value may be a function, read each time SP.context() is: the time a video is at, without an event for every frame.
   A part belongs to a scope: "view" (the default) is dropped when the main view changes, "detail" when the scene beside
   it closes. "sp:context" (on document) says the parts or the address changed; it carries SP.context() as detail. */
const HERE = {};
let hereT = 0;
const hereChanged = () => { clearTimeout(hereT); hereT = setTimeout(() => document.dispatchEvent(new CustomEvent("sp:context", { detail: SP.context() })), 60); };
SP.context = () => {
  const path = location.hash.replace(/^#\/?/, "").split("?")[0];
  const out = { view: path.split("/")[0] || SP.home(), hash: location.hash || SP.homeHash(), project: SPLICED.project || "",
    default_profile: window.Profiles?.default?.() || "", default_motion: SPLICED.default_profile || "" };
  for (const [k, [v]] of Object.entries(HERE)) {
    try { const x = typeof v === "function" ? v() : v; if (x != null) out[k] = x; } catch { /* a view that has gone: left out */ }
  }
  return out;
};
SP.context.set = (part, value, scope = "view") => {
  if (value == null) { if (!(part in HERE)) return; delete HERE[part]; } else HERE[part] = [value, scope];
  hereChanged();
};
SP.context.reset = (scope = "view") => {
  let n = 0;
  for (const k of Object.keys(HERE)) if (HERE[k][1] === scope) { delete HERE[k]; n++; }
  if (n) hereChanged();
};
window.addEventListener("hashchange", hereChanged);

/* The page's recent errors (an uncaught one, a promise nobody caught, console.error), newest last: Share feedback
   (web/feedback.js) shows them with what it sends, so a report says what went wrong without anyone opening the
   inspector. Only the message and where, never what the page holds. */
const ERRORS = [];
const noteError = (msg) => {
  msg = String(msg || "").trim().slice(0, 400);
  if (!msg) return;
  ERRORS.push(`${new Date().toISOString().slice(11, 19)} ${msg}`);
  if (ERRORS.length > 20) ERRORS.shift();
};
window.addEventListener("error", (e) => noteError(`${e.message || e.error || "error"}${e.filename ? ` (${e.filename.split("/").pop()}:${e.lineno})` : ""}`));
window.addEventListener("unhandledrejection", (e) => noteError(`unhandled: ${e.reason?.message || e.reason}`));
{ const err = console.error.bind(console);
  console.error = (...a) => { noteError(a.map((x) => (x instanceof Error ? x.message : typeof x === "string" ? x : (() => { try { return JSON.stringify(x); } catch { return String(x); } })())).join(" ")); err(...a); }; }
SP.errors = () => ERRORS.slice();

// Spliced runs through its server. Opened as a file there is no library, no boards and no media to show: say so.
if (location.protocol === "file:") {
  document.addEventListener("DOMContentLoaded", () => {
    document.body.innerHTML = `<div style="position:fixed;inset:0;display:grid;place-items:center;font:500 15px/1.6 Inter,system-ui,sans-serif;text-align:center;padding:24px">
      <div><p style="font-size:18px;font-weight:600;margin:0 0 8px">Spliced runs through its server</p>
      <p style="margin:0;opacity:.7">Start it with <code>spliced open</code>, then open the address it prints.</p></div></div>`;
  });
}
