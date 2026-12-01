/* The stand-in plug-in's web file: it puts a button in the sidebar and one in Build's toolbar. */
window.Standin = { loaded: true, beforeApp: !window.CR?.command };
SP.slot("build.toolbar", ({ film }) => { const b = document.createElement("button"); b.className = "icon-btn sm"; b.dataset.a = "standin"; b.title = `The stand-in's button for ${film}`; b.textContent = "Stand-in"; return b; });
SP.slot("build.about", (f) => (f.brief?.standin ? `standin ${f.brief.standin}` : ""));
KB.add("Everywhere", "standin", "The stand-in's drawer", ["Meta+u"]);
document.addEventListener("DOMContentLoaded", () => SP.sidebarItem({ id: "standin-open", icon: "sparkles", label: "Stand-in", title: "The stand-in plug-in's button", kbd: "⌘U" }));
