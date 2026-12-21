/* The stand-in plug-in's web file: a button in the sidebar and one in Studio's toolbar, a view of its own, a second view
   the app opens on (at the top of the sidebar), the Welcome sheet off, an error toast, what Spliced allows here, a
   reference's build brief, and a way to start a film in Studio's list. */
window.Standin = { loaded: true, beforeApp: !window.CR?.command };
SP.slot("build.toolbar", ({ film }) => { const b = document.createElement("button"); b.className = "icon-btn sm"; b.dataset.a = "standin"; b.title = `The stand-in's button for ${film}`; b.textContent = "Stand-in";
  b.onclick = () => SP.toast(`The stand-in has nothing to do for ${film}`, { kind: "error" }); return b; });
SP.welcome(false);   // the stand-in has its own way in: the first-run Welcome sheet never opens by itself
SP.slot("build.about", (f) => (f.brief?.standin ? `standin ${f.brief.standin}` : ""));
KB.add("Everywhere", "standin", "The stand-in's drawer", ["Meta+u"]);
document.addEventListener("DOMContentLoaded", () => SP.sidebarItem({ id: "standin-open", icon: "sparkles", label: "Stand-in", title: "The stand-in plug-in's button", kbd: "⌘U" }));
SP.view({ id: "standin", label: "Stand-in", icon: "sparkles", title: "The stand-in plug-in's own view",
  explain: ["The stand-in's view", ["A plug-in's own view, with its own explainer."]],
  render: (main, parts) => {
    main.innerHTML = `<div class="view-head"><h1>Stand-in</h1><span class="meta"></span></div><div class="standin-body"></div>`;
    main.querySelector(".meta").textContent = parts.length ? `at ${parts.join(" / ")}` : "its first page";
    window.Standin.drawn = (window.Standin.drawn || 0) + 1;
  },
  stop: () => { window.Standin.stopped = (window.Standin.stopped || 0) + 1; } });
window.Standin.refused = SP.view({ id: "build", label: "Not mine", render: () => {} }) === null;
SP.slot("build.new", () => ({ label: "From the stand-in", icon: "sparkles", title: "Start a film the stand-in's way", onclick: () => { window.Standin.started = true; } }));
SP.slot("build.new", () => { throw new Error("a starter that fails"); });
// the view the app opens on, at the top of the sidebar: what Spliced allows here, and a reference film's build brief
SP.view({ id: "standin-home", label: "Start", icon: "layout-grid", title: "The stand-in's start page: the view the app opens on", home: true, top: true,
  explain: ["The stand-in's start page", ["Where the app opens when the stand-in is installed."]],
  render: (main) => {
    main.innerHTML = `<div class="view-head"><h1>Start</h1><span class="meta"></span></div>`;
    const ref = (window.CR?.films?.() || [])[0];
    window.Standin.home = { allows: { stock: SP.allows("stock"), voice: SP.allows("voice") }, ref: ref?.slug || "", brief: ref ? SP.filmBrief(ref.slug) : "" };
    main.querySelector(".meta").textContent = `stock ${SP.allows("stock") ? "allowed" : "off"}`;
  } });
// a tab in the film screen's right column, with its own buttons in the column's header
SP.filmTab({ id: "standin-chat", label: "Stand-in", title: "The stand-in's tab beside a film", sketch: true,
  render: (box) => { box.innerHTML = `<p class="dim">The stand-in's tab.</p>`; },
  actions: (film) => [
    { icon: "history", label: "Earlier chats", title: "The stand-in's earlier chats", run: () => { window.Standin.acted = film.sketch ? "sketch" : film.slug; } },
    { label: "New", title: "A new chat with the stand-in", run: (button) => button.classList.add("on") },
  ] });
// its own entry for a collection, and its own way to take a job that waits for an AI
SP.slot("collection.menu", (c) => [{ label: "Stand-in: a film in this look", icon: "sparkles", title: "Make a film in this collection's look", run: () => { window.Standin.collection = `${c.name}:${c.scenes.length}`; } }]);
// what it says when the person removes a thing: a sentence in the dialog, that this person can't, or a promise: it doesn't know yet (once a test asks)
SP.slot("remove", ({ kind, id, file }) => (window.Standin.asks ? window.Standin.asks : window.Standin.keeps ? { no: window.Standin.keeps } : window.Standin.loses ? { line: window.Standin.loses === true ? `The stand-in loses ${kind} ${file || id} too.` : window.Standin.loses } : null));
SP.slot("remove", () => { if (window.Standin.keeps || window.Standin.loses) throw new Error("one that fails"); return null; });
SP.slot("job.ai", (j) => (j.type === "standin" ? { label: "Give it to the stand-in", title: "Hand the waiting job to the stand-in", run: () => {} } : null));
// the Export sheet: a locked size, a row of cards and a line of text (only once a test asks, so Export elsewhere is as it is)
SP.slot("film.export", async (film) => (!window.Standin.exportExtras ? null : {
  lock: { "4k": { reason: "On the stand-in's paid plan", url: "https://example.com/plans", link: "See plans" } },
  rows: [{ id: "watermark", label: "Watermark", options: [
    { id: "marked", label: "With watermark", note: "Free" },
    { id: "clean", label: "Clean", note: "Paid plan", lock: { reason: `${film.title}: clean exports are on the paid plan` } }] }],
  note: { text: "3 of 3 exports left.", url: "javascript:alert(1)" } }));
