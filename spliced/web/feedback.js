/* Share feedback: what the person writes, where they are, and what tells us what happened (the versions, the page's
   recent errors and, in the Mac app, the end of its logs), with a picture of the window in the Mac app. The sheet shows
   every line that goes before anything is sent, and nothing goes until the person presses Send.

   Every copy sends it the same way: to this server (POST /api/feedback, feedback.py), which sends it on to the people
   who make Spliced, who file it in their issue tracker. GET /api/feedback says what the server adds (how this copy was
   installed, and who sends it when a plug-in knows: an account) and where it goes, so the sheet shows that too. An
   email address is optional, for an answer. When it can't be sent (offline), the report can be copied instead.
   Home folders are written ~ and anything that looks like a key is blanked here, before the sheet shows it. */
window.Feedback = (() => {
"use strict";
const $ = (s, el = document) => el.querySelector(s);
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const h = (html) => { const t = document.createElement("template"); t.innerHTML = html.trim(); return t.content.firstElementChild; };
const ico = (n) => (window.icon ? window.icon(n) : "");
const say = (m, ms = 4000) => window.crToast?.(m, ms);

/** A line as it may leave this Mac: no home folder, nothing that looks like a key, a token or a password. */
function scrub(s) {
  return String(s ?? "")
    .replace(/\/Users\/[^/\s"']+/g, "~")
    .replace(/\b(?:sk|pk|rk|ghp|gho|ghs|github_pat|glpat|xox[abpr]|AKIA)[-_A-Za-z0-9]{12,}/g, "[hidden]")
    .replace(/\b(Bearer|Basic)\s+[-A-Za-z0-9._~+/=]{12,}/g, "$1 [hidden]")
    .replace(/\b(\w*(?:key|token|secret|password|passwd|cookie|auth)\w*)(["']?\s*[=:]\s*["']?)[^\s"',;&]{6,}/gi, "$1$2[hidden]");
}
const SEND_WAIT = 90_000;   // the longest Send waits for this server's answer
const tail = (text, n) => String(text || "").replace(/\s+$/, "").split("\n").slice(-n).join("\n");

/** What goes with what the person writes: [[label, value]], the page's errors, the logs ({name: text}), the picture. */
async function gather(about) {
  const here = SP.context();
  const wait = (p, ms) => Promise.race([p.catch(() => null), new Promise((r) => setTimeout(() => r(null), ms))]);
  // the Mac app: its version, macOS, where it is, the end of its logs, and a picture of the window (taken now, before
  // the sheet is drawn over it). An app older than this answers null.
  const app = SP.native ? await wait(SP.native.ask("feedback"), 3000) : null;
  const info = await wait(fetch("/api/info").then((r) => (r.ok ? r.json() : null)), 2000);
  const ours = (await wait(fetch("/api/feedback").then((r) => (r.ok ? r.json() : null)), 2000)) || {};   // feedback.py: what the server adds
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
    ...Object.entries(ours.details || {}),
    about && ["About", about],
  ].filter(Boolean).map(([k, v]) => [k, scrub(v)]);
  const logs = {};
  if (app?.server_log) logs["Server log"] = scrub(tail(app.server_log, 80));
  if (app?.update_log) logs["update.log"] = scrub(tail(app.update_log, 40));
  return { details, errors: SP.errors().map(scrub), logs, screenshot: app?.screenshot || null, from: ours.from || "", to: ours.to || "" };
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

let opening = false;
async function open({ about = "" } = {}) {
  if (opening || $(".fb-scrim")) return;
  opening = true;
  let g;
  try { g = await gather(about); } finally { opening = false; }
  const note = `Goes to the people who make Spliced${g.to ? ` (through ${g.to})` : ""}, with what is shown here and nothing else from your project.`;
  let withShot = !!g.screenshot;
  const scrim = h(`<div class="fb-scrim"><form class="fb-sheet" role="dialog" aria-label="Share feedback">
    <div class="fb-head"><b>Share feedback</b><span class="spacer"></span><button type="button" class="icon-btn sm ghost sq" data-a="close" title="Close without sending (Esc)" aria-label="Close">${ico("x")}</button></div>
    <textarea rows="5" placeholder="What happened, or what would make Spliced better?" aria-label="Your feedback" title="What happened, or what would make Spliced better"></textarea>
    ${g.from ? `<p class="fb-from" title="Who it comes from, so an answer can reach you">From ${esc(g.from)}</p>`
      : `<input class="fb-email" type="email" autocomplete="email" spellcheck="false" placeholder="Your email, if you'd like an answer (optional)" aria-label="Your email" title="Where an answer goes. Leave it empty to send it without one">`}
    ${g.screenshot ? `<label class="fb-shot" title="A picture of this window as it was when you opened this. Untick to leave it out"><input type="checkbox" checked><span>Include a picture of the window</span><img src="${esc(g.screenshot)}" alt="This window"></label>` : ""}
    <details class="fb-more"><summary title="Everything that goes with what you write, exactly as it will be sent">What's included</summary><pre></pre></details>
    <div class="fb-foot"><span class="fb-note">${esc(note)}</span><button type="button" class="icon-btn sm ghost" data-a="copy" title="Copy all of it, to paste wherever you report problems" hidden>Copy the report</button><button type="button" class="icon-btn sm ghost" data-a="close" title="Close without sending (Esc)">Cancel</button><button class="icon-btn sm primary" data-a="go" title="${esc(note)}" disabled>Send</button></div>
  </form></div>`);
  const ta = $("textarea", scrim), go = $('[data-a="go"]', scrim), copyB = $('[data-a="copy"]', scrim), noteEl = $(".fb-note", scrim), form = $("form", scrim), mail = $(".fb-email", scrim);
  $("pre", scrim).textContent = detailsText(g);
  const close = () => { scrim.remove(); document.removeEventListener("keydown", key, true); };
  const key = (e) => { if (e.key === "Escape") { e.stopPropagation(); e.preventDefault(); close(); } };
  document.addEventListener("keydown", key, true);
  scrim.querySelectorAll('[data-a="close"]').forEach((b) => (b.onclick = close));
  scrim.addEventListener("mousedown", (e) => { if (e.target === scrim) close(); });
  ta.oninput = () => (go.disabled = !ta.value.trim());
  $(".fb-shot input", scrim)?.addEventListener("change", (e) => { withShot = e.target.checked; $(".fb-shot", scrim).classList.toggle("off", !withShot); });
  const make = () => {
    const text = ta.value.trim();
    const r = { text, title: titleOf(text, about), email: mail ? mail.value.trim() : "", where: SP.context().hash, details: Object.fromEntries(g.details),
      errors: g.errors, logs: g.logs, screenshot: withShot ? g.screenshot : null };
    return r;
  };
  copyB.onclick = () => {
    const r = make();
    navigator.clipboard?.writeText(`# ${r.title}\n\n${r.text}\n\n${detailsMd(g)}`).then(() => { close(); say("Copied. Paste it wherever you report problems"); },
      () => { noteEl.textContent = "Couldn't copy: select the text under What's included and copy it."; noteEl.classList.add("bad"); });
  };
  form.onsubmit = async (e) => {
    e.preventDefault();
    if (!ta.value.trim()) return ta.focus();
    if (mail && mail.value.trim() && !mail.checkValidity()) { noteEl.textContent = "That email address doesn't look right. Fix it, or leave it empty."; noteEl.classList.add("bad"); return mail.focus(); }
    go.disabled = true; go.textContent = "Sending…"; noteEl.classList.remove("bad");
    // never Sending… for good: the server gives up on where reports go well before this (feedback.py, TIMEOUT), so this
    // only ends a request that hangs on the way (a network that drops it without a word)
    const stop = new AbortController(), late = setTimeout(() => stop.abort(), SEND_WAIT);
    let res = null, a = {};
    try {
      res = await fetch("/api/feedback", { method: "POST", cache: "no-store", headers: { "Content-Type": "application/json" }, body: JSON.stringify(make()), signal: stop.signal });
      a = await res.json().catch(() => ({}));
    } catch { res = null; } finally { clearTimeout(late); }
    if (res?.ok && a.ok) { close(); say(a.message || "Sent. Thank you"); return; }
    if (!scrim.isConnected) return say("Your feedback couldn't be sent. Share feedback again to retry", 6000);   // closed while it went
    go.disabled = false; go.textContent = "Send again";
    noteEl.textContent = a.error || (stop.signal.aborted ? "It took too long to send. Send it again, or copy it." : "It couldn't be sent just now. Send it again, or copy it."); noteEl.classList.add("bad");
    copyB.hidden = false;
  };
  document.body.append(scrim);
  ta.focus();
}

return { open, scrub };
})();
