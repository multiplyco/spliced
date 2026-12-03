/* Share feedback: what the person writes, where they are, and what tells us what happened (the versions, the page's
   recent errors and, in the Mac app, the end of its logs), with a picture of the window in the Mac app. The sheet shows
   every line that goes before anything is sent, and nothing goes until the person presses the button.

   Where it goes: a plug-in's SP.slot("feedback.send", {label, note, send}) (core.js) sends it on. Otherwise a new issue
   on Spliced's GitHub (SPLICED.issues, from package.json's "bugs") opens filled in, for the person to read and post
   from their own account, with the picture on the clipboard to paste there. With neither, the report is copied.
   Home folders are written ~ and anything that looks like a key is blanked here, before the sheet shows it. */
window.Feedback = (() => {
"use strict";
const $ = (s, el = document) => el.querySelector(s);
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const h = (html) => { const t = document.createElement("template"); t.innerHTML = html.trim(); return t.content.firstElementChild; };
const ico = (n) => (window.icon ? window.icon(n) : "");
const say = (m, ms = 4000) => window.crToast?.(m, ms);
const URL_MAX = 7000;   // a new GitHub issue's address, body and all: the logs are cut from the top until it fits

/** A line as it may leave this Mac: no home folder, nothing that looks like a key, a token or a password. */
function scrub(s) {
  return String(s ?? "")
    .replace(/\/Users\/[^/\s"']+/g, "~")
    .replace(/\b(?:sk|pk|rk|ghp|gho|ghs|github_pat|glpat|xox[abpr]|AKIA)[-_A-Za-z0-9]{12,}/g, "[hidden]")
    .replace(/\b(Bearer|Basic)\s+[-A-Za-z0-9._~+/=]{12,}/g, "$1 [hidden]")
    .replace(/\b(\w*(?:key|token|secret|password|passwd|cookie|auth)\w*)(["']?\s*[=:]\s*["']?)[^\s"',;&]{6,}/gi, "$1$2[hidden]");
}
const tail = (text, n) => String(text || "").replace(/\s+$/, "").split("\n").slice(-n).join("\n");

/** What goes with what the person writes: [[label, value]], the page's errors, the logs ({name: text}), the picture. */
async function gather(about) {
  const here = SP.context();
  const wait = (p, ms) => Promise.race([p.catch(() => null), new Promise((r) => setTimeout(() => r(null), ms))]);
  // the Mac app: its version, macOS, where it is, the end of its logs, and a picture of the window (taken now, before
  // the sheet is drawn over it). An app older than this answers null.
  const app = SP.native ? await wait(SP.native.ask("feedback"), 3000) : null;
  const info = await wait(fetch("/api/info").then((r) => (r.ok ? r.json() : null)), 2000);
  const details = [
    ["Spliced", `${SPLICED.version || "?"}${SPLICED.build ? ` (${SPLICED.build})` : ""}`],
    app?.app && ["Mac app", `${app.app}${app.build ? ` (${app.build})` : ""}${app.kind ? `, ${app.kind}` : ""}`],
    app?.macos && ["macOS", app.macos],
    !SP.native && ["Browser", navigator.userAgent],
    ["Where", `${here.view} (${here.hash})`],
    ["Window", `${innerWidth} × ${innerHeight}, ${document.documentElement.classList.contains("dark") ? "dark" : "light"}`],
    info?.plugins?.loaded?.length && ["Plug-ins", info.plugins.loaded.join(", ")],
    info?.plugins?.problems?.length && ["Plug-in problems", info.plugins.problems.join(" ")],
    app?.where && ["The app's folder", app.where],
    about && ["About", about],
  ].filter(Boolean).map(([k, v]) => [k, scrub(v)]);
  const logs = {};
  if (app?.server_log) logs["Server log"] = scrub(tail(app.server_log, 80));
  if (app?.update_log) logs["update.log"] = scrub(tail(app.update_log, 40));
  return { details, errors: SP.errors().map(scrub), logs, screenshot: app?.screenshot || null };
}

/** Everything but the words and the picture, as Markdown; `lines` cuts each log to its last lines (0: no logs). */
function detailsMd(g, lines = 80) {
  const fence = (t) => "```\n" + t.replace(/```/g, "``​`") + "\n```";
  const fold = (name, t) => `<details><summary>${name}</summary>\n\n${fence(t)}\n\n</details>`;
  const out = [g.details.map(([k, v]) => `- **${k}:** ${v.replace(/\n/g, " ")}`).join("\n")];
  if (g.errors.length) out.push(fold(`Recent errors in the page (${g.errors.length})`, g.errors.join("\n")));
  if (lines > 0) for (const [name, t] of Object.entries(g.logs)) out.push(fold(`${name} (the end)`, tail(t, lines)));
  return out.join("\n\n");
}

/** The same, as the sheet shows it: plain lines, each log under its name. */
function detailsText(g) {
  const out = [g.details.map(([k, v]) => `${k}: ${v}`).join("\n")];
  if (g.errors.length) out.push(`Recent errors in the page\n${g.errors.join("\n")}`);
  for (const [name, t] of Object.entries(g.logs)) out.push(`${name} (the end)\n${tail(t, 80)}`);
  return out.join("\n\n");
}

const titleOf = (text, about) => {
  const first = (text.split("\n").find((l) => l.trim()) || about || "Feedback from the app").trim();
  return first.length > 80 ? first.slice(0, 77).trimEnd() + "…" : first;
};

/** A new issue on GitHub, filled in, in an address short enough to open: the logs shrink until it fits. */
function githubUrl(r, g) {
  const url = (body) => `${SPLICED.issues}/new?title=${encodeURIComponent(r.title)}&body=${encodeURIComponent(body)}`;
  for (const lines of [80, 40, 20, 10, 0]) {
    const u = url(`${r.text}\n\n${detailsMd(g, lines)}`);
    if (u.length <= URL_MAX) return u;
  }
  return url(`${r.text}\n\n${g.details.map(([k, v]) => `- **${k}:** ${v}`).join("\n")}`).slice(0, URL_MAX);
}

let opening = false;
async function open({ about = "" } = {}) {
  if (opening || $(".fb-scrim")) return;
  opening = true;
  let g;
  try { g = await gather(about); } finally { opening = false; }
  const dest = SP.slots("feedback.send").find((x) => x && typeof x.send === "function");
  const github = !dest && /^https:\/\//.test(SPLICED.issues || "");
  const verb = dest ? dest.label || "Send" : github ? "Continue on GitHub" : "Copy the report";
  const note = dest ? dest.note || "" : github
    ? `Opens a new issue on GitHub with all of this filled in, for you to read and post from your GitHub account. Issues there are public.${g.screenshot ? " The picture is copied: paste it into the issue with ⌘V." : ""}`
    : "Copies all of this, to paste wherever you report problems.";
  let withShot = !!g.screenshot;
  const scrim = h(`<div class="fb-scrim"><form class="fb-sheet" role="dialog" aria-label="Share feedback">
    <div class="fb-head"><b>Share feedback</b><span class="spacer"></span><button type="button" class="icon-btn sm ghost sq" data-a="close" title="Close without sending (Esc)" aria-label="Close">${ico("x")}</button></div>
    <textarea rows="5" placeholder="What happened, or what would make Spliced better?" aria-label="Your feedback" title="What happened, or what would make Spliced better"></textarea>
    ${g.screenshot ? `<label class="fb-shot" title="A picture of this window as it was when you opened this. Untick to leave it out"><input type="checkbox" checked><span>Include a picture of the window</span><img src="${esc(g.screenshot)}" alt="This window"></label>` : ""}
    <details class="fb-more"><summary title="Everything that goes with what you write, exactly as it will be sent">What's included</summary><pre></pre></details>
    <div class="fb-foot"><span class="fb-note">${esc(note)}</span><button type="button" class="icon-btn sm ghost" data-a="close" title="Close without sending (Esc)">Cancel</button><button class="icon-btn sm primary" data-a="go" title="${esc(note || verb)}" disabled>${esc(verb)}</button></div>
  </form></div>`);
  const ta = $("textarea", scrim), go = $('[data-a="go"]', scrim), noteEl = $(".fb-note", scrim), form = $("form", scrim);
  $("pre", scrim).textContent = detailsText(g);
  const close = () => { scrim.remove(); document.removeEventListener("keydown", key, true); };
  const key = (e) => { if (e.key === "Escape") { e.stopPropagation(); e.preventDefault(); close(); } };
  document.addEventListener("keydown", key, true);
  scrim.querySelectorAll('[data-a="close"]').forEach((b) => (b.onclick = close));
  scrim.addEventListener("mousedown", (e) => { if (e.target === scrim) close(); });
  ta.oninput = () => (go.disabled = !ta.value.trim());
  $(".fb-shot input", scrim)?.addEventListener("change", (e) => { withShot = e.target.checked; $(".fb-shot", scrim).classList.toggle("off", !withShot); });
  form.onsubmit = async (e) => {
    e.preventDefault();
    const text = ta.value.trim();
    if (!text) return ta.focus();
    const report = { text, title: titleOf(text, about), where: SP.context().hash, details: Object.fromEntries(g.details), errors: g.errors,
      logs: g.logs, screenshot: withShot ? g.screenshot : null };
    report.body = `${text}\n\n${detailsMd(g)}`;
    if (dest) {
      go.disabled = true; go.textContent = "Sending…"; noteEl.classList.remove("bad");
      const r = await Promise.resolve().then(() => dest.send(report)).catch((err) => ({ ok: false, message: String(err?.message || err || "") }));
      if (r?.ok) { close(); say(r.message || "Sent. Thank you"); return; }
      go.disabled = false; go.textContent = verb;
      noteEl.textContent = r?.message || "It didn't go through. Try again in a moment."; noteEl.classList.add("bad");
      return;
    }
    if (github) {
      window.open(githubUrl(report, g), "_blank", "noopener");   // first, while the click still counts as one
      if (withShot) SP.native?.ask("copyImage", { data: g.screenshot });
      close();
      say(withShot ? "The issue is open on GitHub. Paste the picture into it with ⌘V" : "The issue is open on GitHub", 6000);
      return;
    }
    navigator.clipboard?.writeText(`# ${report.title}\n\n${report.body}`).then(() => { close(); say("Copied. Paste it wherever you report problems"); },
      () => { noteEl.textContent = "Couldn't copy: select the text under What's included and copy it."; noteEl.classList.add("bad"); });
  };
  document.body.append(scrim);
  ta.focus();
}

return { open, scrub };
})();
