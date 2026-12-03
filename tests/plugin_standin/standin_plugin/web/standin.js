/* The stand-in plug-in's web file: a button in the sidebar and one in Build's toolbar, a view of its own, and a way to
   start a film in Build's list. */
window.Standin = { loaded: true, beforeApp: !window.CR?.command };
SP.slot("build.toolbar", ({ film }) => { const b = document.createElement("button"); b.className = "icon-btn sm"; b.dataset.a = "standin"; b.title = `The stand-in's button for ${film}`; b.textContent = "Stand-in"; return b; });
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
