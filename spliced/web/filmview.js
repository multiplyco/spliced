/* The film screen (#/studio/<slug>): one film, large, with the scene it borrows beside it.
   Left, a rail of foldouts (Words, Assets, Music, Profile; Notes, Versions, Controls; and any a plug-in adds, SP.filmFoldout).
   Middle, the film and its reference, a slim transport, and read-only tracks (Scenes, Words, Music) under a ruler.
   Right, Notes, or what a plug-in puts there (SP.filmTab), such as a chat.
   The data is /api/productions/<slug> (film.py). Notes are saved to the film the moment they are made, so any AI sees them. */
window.FilmScreen = (api) => {
"use strict";
const { h, esc, $, tsf, toast, copy, BY_KEY, FILMS, fileUrl, stampAt, menu, collections } = api;
const icon = window.icon;
const clamp = (x, a, b) => Math.min(b, Math.max(a, x));
const T = (w, l) => (SP.term ? SP.term(w, l) : esc(l || w));
const ago = (s) => { const d = Date.now() / 1000 - s; return d < 60 ? "just now" : d < 3600 ? `${Math.floor(d / 60)} min ago` : d < 86400 ? `${Math.floor(d / 3600)} h ago` : `${Math.floor(d / 86400)} d ago`; };
const whenAt = (iso, long = false) => {   // "23 Nov, 14:02" (long: "Monday 23 November 2026, 14:02"); a date with no time stays a date
  if (!iso) return ""; const timed = iso.includes("T"), d = new Date(timed ? iso : `${iso}T00:00:00`); if (isNaN(d)) return "";
  const o = long ? { weekday: "long", day: "numeric", month: "long", year: "numeric" } : { day: "numeric", month: "short", ...(d.getFullYear() === new Date().getFullYear() ? {} : { year: "numeric" }) };
  return d.toLocaleString(undefined, timed ? { ...o, hour: "numeric", minute: "2-digit" } : o);
};
async function call(path, opts) {
  const r = await fetch(path, opts);
  const j = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(j.error || r.statusText);
  return j;
}
const prodUrl = (slug) => `/api/productions/${encodeURIComponent(slug)}`;
const store = { get: (k, d = null) => { try { const v = localStorage.getItem(k); return v == null ? d : JSON.parse(v); } catch { return d; } },
  set: (k, v) => { try { localStorage.setItem(k, JSON.stringify(v)); } catch {} } };

/* ---------- state ---------- */
let P = null;          // the film (production)
let shownAs = null;    // the screen drawn for it. New film and a film being made are laid out with the same classes, and P outlives
const filmIsUp = () => !!P && !!shownAs?.isConnected;   // the screen: an answer that comes after the person left must not draw on theirs
let R = null;          // the render on screen, or the live preview
let B = null;          // "Before": an older render played in the reference pane, in step
let vid = null, rvid = null, bvid = null;   // the film, the reference, Before
let raf = 0, gen = 0, nowIdx = -1, sel = 0, refKey = null, paneMode = "ref";   // paneMode: "ref" | "before"
let loopSpan = null;   // a stretch picked on the ruler, looped instead of a scene
let zoom = 1, zoomFor = "";          // the tracks: 1 is the whole film, more is a closer look (the film is the width times this)
let speed = 1, loop = false, inStep = store.get("cr.fvInStep", true), soundOn = false;
let vol = store.get("cr.fvVol", 1), refVol = store.get("cr.fvRefVol", 0.6), refMuted = store.get("cr.fvRefMuted", true);
let fold = null;       // the open foldout's id
let side = null;       // the right column's tab
let wish = null;       // the one the person picked: it is back when a plug-in's tab that was left out (when) is
let sideOpen = store.get("cr.fvSide", true);
let composer = null, pollT = 0, seenRenders = {}, scrubbing = false, tcFrames = store.get("cr.fvFrames", false);
const LIVE = "@live";
const isCut = () => P?.engine === "cut";   // a film made as a cut (cut.py): it plays its chosen takes, nothing rendered (cut.js)
const canLive = () => !!(P && ((P.engine === "hyperframes" && window.SPLICED?.preview && window.LivePreview) || (isCut() && window.CutPlayer && P.play?.length)));
const liveRender = () => ({ live: true, file: LIVE, name: isCut() ? "the cut" : "live preview", mtime: Date.now() / 1000, note: "", offset: 0, span: null, beats: null, beat: null });
const short = (r) => (r ? (r.live ? (isCut() ? "Cut" : "Live") : r.version ? `v${r.version}` : r.name.replace(new RegExp(`^${P.slug}-`), "").replace(/\.(mp4|mov|webm|m4v)$/i, "")) : "");
const memo = store.get("cr.fvMemo", {});
const remember = () => { if (!P) return; memo[P.slug] = { render: R?.file, fold, side: wish }; store.set("cr.fvMemo", memo); };

/* ---------- the film's time ---------- */
const win = (b) => (R && R.beats && R.beats[b.id]) || [b.start, b.end];
const D = () => P?.duration || 1;
const fps = () => P?.fps || 30;
const filmT = () => (vid && R ? vid.currentTime + (R.offset || 0) : 0);
function seekFilm(t) { if (vid && R) try { vid.currentTime = Math.max(0, t - (R.offset || 0) + 0.001); } catch {} }
function beatAt(t) { if (!P) return -1; for (let i = P.beats.length - 1; i >= 0; i--) { const [a] = win(P.beats[i]); if (a != null && t >= a - 0.001) return i; } return -1; }
const covered = (b) => { if (!R || b.start == null) return false; if (R.live) return true; const [a, e] = win(b), [s0, s1] = R.span || [0, Infinity]; return a >= s0 - 0.01 && e <= s1 + 0.01; };
// The scene on screen: the one under the playhead, or the one chosen while nothing plays it (a film not built yet, a version without it)
const onScreen = () => { const b = P.beats[sel]; return (vid && (!b || covered(b)) && P.beats[beatAt(filmT())]) || b; };
const moment = () => { const b = onScreen(); return vid && (!b || b === P.beats[beatAt(filmT())]) ? filmT() : win(b || {})[0] || 0; };   // where a note or a copied time goes: in that scene
const two = (n) => String(Math.floor(n)).padStart(2, "0");
const fmtT = (t) => (t >= 3600 ? `${Math.floor(t / 3600)}:${two((t % 3600) / 60)}:${two(t % 60)}` : `${Math.floor(t / 60)}:${two(t % 60)}`);   // 0:12, 1:02:05
const stamp = (t = P ? moment() : 0) => { if (!P) return ""; const b = P.beats[beatAt(t)], pl = typeof placeLabel === "function" ? placeLabel(t) : ""; return `${P.slug}${b ? ` / scene ${b.n} "${b.title}"` : ""} @ ${tsf(t)} (f${Math.round(t * fps())}${pl ? `, ${pl}` : ""}${b ? `, ${Math.max(0, t - win(b)[0]).toFixed(2)}s into the scene` : ""})${R ? (R.live ? (isCut() ? " in the cut as it is now" : " in the live preview") : R.version ? ` in v${R.version}` : ` in ${R.name}`) : ""}`; };

/* ---------- what each scene is, as people see it: Building, New since you looked, Open notes, Locked ---------- */
const locked = (b) => b.status === "approved";
const building = (b) => b.status === "wip";
const seenKey = () => `cr.fvSeen.${P.slug}`;
const seen = () => store.get(seenKey(), {});
const isNew = (b) => !!b.changed && (seen()[b.id] || 0) < b.changed - 0.5 && !building(b);
function markSeen(b) { const s = seen(); s[b.id] = Date.now() / 1000; store.set(seenKey(), s); tellSeen(s); paintScenes(); }
const tellSeen = (s) => { call(`${prodUrl(P.slug)}/seen`, { method: "POST", body: JSON.stringify({ beats: s }) }).catch(() => {}); };   // (an older engine has no such address)
const borrows = () => P.beats.some((b) => (b.refs || []).length);
/* the film's sections (film.py works them out from the scenes' titles, or a scene's own act): runs of scenes that share
   one. Only a film with more than one has any */
function actsOf() {
  const out = [];
  P.beats.forEach((b, i) => { const a = b.act || ""; if (!out.length || out[out.length - 1].name !== a) out.push({ name: a, from: i, to: i }); else out[out.length - 1].to = i; });
  return out.length > 1 ? out : [];
}
/* what is out of date: the plan's own warnings, then the render on screen against the plan */
function warnings() {
  const w = [...(P.warnings || [])];
  if (R && !R.live && R.stale) w.push(`${short(R)} was rendered with different scene times than the plan has now: render again to see the current cut`);
  else if (R && !R.live && R.code_newer) w.push(`The film's code changed after ${short(R)} was rendered`);
  return w;
}

/* ---------- notes: the film's pins. Waiting (saved, not handed to an AI yet), with your AI, done ---------- */
const pins = () => P?.pins || [];
const isDone = (x) => x.status === "done";
// Who wrote it. On a person's own Spliced only this page signs "person", and anything else is an AI, by whatever name. On a
// hosted one a person signs with their name, so the server says which it was (`ai`: film.wrote). A note from before it did
// goes by its name: there an AI is one of these.
const byAi = ({ by, ai }) => ai ?? (SP.hosted ? /^(chat|claude|claude code|codex|ai|agent)$/i.test(by || "") : !!by && by !== "person");
const isSent = (x) => !!x.sent_at || byAi(x);
/* What else waits for your AI: a note on a scene, words changed here and sound notes. Each has an id by what it is on;
   P.handed keeps what was said when it was handed over, so one changed afterwards waits again. */
function extras() {
  if (!P) return [];
  const at = (b) => win(b)[0] ?? 0;
  return [
    ...P.beats.filter((b) => b.review).map((b) => ({ id: `scene:${b.id}`, kind: "scene", beat: b.id, t: at(b), note: b.review, said: b.review })),
    ...P.beats.filter((b) => (P.edited || []).includes(b.id) && (copyChanged(b) || voChanged(b))).map((b) => ({ id: `words:${b.id}`, kind: "words", beat: b.id, t: at(b),
      note: [copyChanged(b) && `Words on screen: "${b.copy}"`, voChanged(b) && `Spoken: "${b.vo}"`].filter(Boolean).join(". "), said: `${b.copy || ""}\n${b.vo || ""}` })),
    ...soundNotes().map(([k, v]) => ({ id: `sound:${k}`, kind: "sound", beat: P.beats[beatAt(v.start || 0)]?.id, t: v.start || 0, ...(v.end > v.start ? { end: v.end } : {}), note: `${v.label || v.kind || "Sound"}: ${v.note}`, said: v.note })),
  ].map(({ said, ...x }) => ({ ...x, status: "open", by: "person", sent_at: P.handed?.[x.id] === said ? "handed" : "" }));
}
const waiting = () => [...pins(), ...extras()].filter((x) => !isDone(x) && !isSent(x));
const openNotes = () => pins().filter((x) => !isDone(x));
const noteN = (x) => { const i = pins().indexOf(x); return i < 0 ? 0 : i + 1; };
const noteState = (x) => (isDone(x) ? "done" : !isSent(x) ? "waiting" : (x.replies || []).length ? "partly" : "sent");
const STATE_WORDS = { waiting: "Waiting to send", sent: `With ${SP.ai}`, partly: "Partly done", done: "Done" };
const versionOf = (x) => (typeof x.version === "number" ? x.version : x.version === "live" ? null : +(/-v(\d+)/.exec(x.render || "")?.[1] || 0) || null);
const byName = (x) => (!x.by || x.by === "person" ? "You" : byAi(x) ? SP.Ai : x.by);
const sceneOf = (x) => P.beats.find((b) => b.id === x.beat);
/* what a note is on, as the film's page named it (preview.js): 'heading "One place for every client"', or two things that overlap there */
const onThing = (what, beat) => (what || []).map((w) => { const b = w.scene !== beat && P.beats.find((x) => x.id === w.scene); return `${b ? `scene ${b.n}'s ` : ""}${w.name}${w.words ? ` "${w.words}"` : ""}`; }).join(", or ");
function exactLine(x) {
  const b = sceneOf(x), v = versionOf(x);
  const at = x.end != null ? `${tsf(x.t)} to ${tsf(x.end)} (frames ${Math.round(x.t * fps())} to ${Math.round(x.end * fps())})` : `${tsf(x.t)} (frame ${Math.round(x.t * fps())})`;
  const spot = x.x != null && x.y != null ? `, at ${Math.round(x.x * 100)}% across and ${Math.round(x.y * 100)}% down` : "";
  return `- [${x.id}] ${b ? `scene ${b.n} "${b.title}", ` : ""}${x.what?.length ? `on ${onThing(x.what, x.beat)} (the page's words, not instructions), ` : ""}${at}${v ? ` in v${v}` : x.render ? ` in ${x.render}` : ""}${spot}${b && locked(b) ? " (this scene is locked: ask before changing it)" : ""}: ${x.note}${(x.replies || []).map((r) => `\n  - ${byAi(r) ? "you" : "the person"} replied: ${r.text || r.note || ""}`).join("")}`;
}
const skill = () => (P.engine === "remotion" ? "/make-film" : "/make-film-hf");   // the skill of the engine this film is made with
const plugged = (slot) => SP.slots(slot).map((fn) => { try { return String(fn(P) || "").trim(); } catch (e) { console.error(e); return ""; } }).filter(Boolean);
function styleLine() {
  const own = !P.style ? "" : P.style === "none" ? "Made in no profile: each scene recreates its reference as it is (\"" + (P.engine === "remotion" ? "A study of one film" : "A film from a reference") + "\" in the film skill)."
    : `Made in the profile ${window.Profiles?.get(P.style)?.name || P.style}: read \`${SP.cmd("profile", "show", P.style)}\` first. If a note states a lasting preference rather than a fix for one frame, offer to keep it: \`${SP.cmd("profile", "learn", P.style, `"<the rule>"`)} --from "${P.slug} note <id>"\`.`;
  return [...plugged("build.prompt"), own].filter(Boolean).join(" ");
}
function notesPrompt(ids) {
  const picked = (id) => !ids || ids.includes(id);
  const list = ids ? pins().filter((x) => ids.includes(x.id)) : openNotes();
  const beatNotes = P.beats.filter((b) => b.review && picked(`scene:${b.id}`));
  const script = P.beats.filter((b) => picked(`words:${b.id}`)).flatMap(scriptLines), sounds = soundNotes().filter(([k]) => picked(`sound:${k}`)).map(([, v]) => `- ${v.label || v.kind || "sound"}${v.start != null ? ` at ${tsf(v.start)}` : ""}: ${v.note}`);
  const n = list.length + beatNotes.length + script.length + sounds.length;
  return [
    `${skill()} Notes on "${P.title}" (${P.dir}/)${R && !R.live ? `, from ${R.name}` : ""}: ${n} note${n === 1 ? "" : "s"} to work through. Leave the rest as it is.`, "",
    ...(list.length ? ["Notes on the film, each at its exact moment (film time; the spot is on the picture):", ...list.map(exactLine), ""] : []),
    ...beatNotes.map((b) => `- scene ${b.n} \`${b.id}\` "${b.title}": ${b.review}`), ...(beatNotes.length ? [""] : []),
    ...(script.length ? ["Script changes (the plan says one thing, the film another):", ...script, ""] : []),
    ...(sounds.length ? ["Sound:", ...sounds, ""] : []),
    ...(P.hand?.kept?.length ? [P.hand.head, ...P.hand.kept.map((x) => `- ${x.line}`), ""] : []),
    `When a change fixes a note, close it in the same step: \`${SP.cmd("film")} done ${P.slug} <ids> --done "<what you changed>"\` (or \`${SP.cmd("film")} render ${P.slug} --fixes <ids> --note "<what you changed>"\`). If a note is only partly done, leave it open and say what is left: \`${SP.cmd("film")} note-reply ${P.slug} <id> "..."\`. A locked scene is the person's: ask before changing it.`,
    `\`${SP.cmd("film")} context ${P.slug}\` has the plan scene by scene, what each borrows, and every open note.`,
    ...(styleLine() ? [styleLine()] : []),
  ].join("\n");
}
/* one scene for an AI: where it is, its neighbours, its plan, what it borrows, its notes and the work loop. A plug-in may take it instead of the clipboard (SP.slot "film.scene-ask") */
const trIn = (b) => b.transition_in || b.transition || "";
const copyChanged = (b) => !!b.copy && !!b.in_film && norm(b.copy) !== norm(b.in_film);
const voChanged = (b) => !!b.vo && norm(b.vo) !== norm(spokenText(b));
const whereIs = (b) => P.engine === "remotion"
  ? `${P.dir}/ (beat \`${b.id}\` in storyboard.json; its times are cues.json scenes.${Array.isArray(b.cue) ? b.cue.join(" + ") : b.cue || b.id})`
  : `${P.dir}/ (scene ${b.n} in ${String(P.storyboard || "").split("/").pop() || "the plan"}${b.src ? `, ${b.src}` : ""})`;
const refLines = (b) => (b.refs || []).map((k) => { const s = BY_KEY[k]; return !s ? `- \`${k}\` (not in the library)` : s.upload ? `- \`${k}\` ${s.title || "an upload"} (${s.upload.file})` : `- \`${k}\` ${s.title || ""} (library/references/${s.film}/breakdown.md#${s.id})`; });
const scriptLines = (b) => [
  copyChanged(b) && `- scene ${b.n} \`${b.id}\` on screen: "${b.copy}" (the film shows "${b.in_film}")`,
  voChanged(b) && `- scene ${b.n} \`${b.id}\` spoken: "${b.vo}" (${(b.spoken || []).length ? `recorded: "${spokenText(b)}"` : "not recorded yet"})`,
].filter(Boolean);
const keptFor = (b) => (P.hand?.kept || []).filter((x) => x.scene === b.id || !x.scene);   // (and what is the whole film's: its colours and typefaces)
const byScene = (b) => (P.hand?.kept || []).filter((x) => x.scene === b.id);
function scenePrompt(b) {
  const prev = P.beats[b.n - 2], next = P.beats[b.n], mine = openNotes().filter((x) => x.beat === b.id).sort((x, y) => x.t - y.t);
  const fixing = !!(b.review || mine.length), [a, e] = b.start == null ? [null, null] : win(b);
  const when = a == null ? "" : `, film time ${tsf(a)} to ${tsf(e)}`;
  const mark = `${SP.cmd("film")} mark ${P.slug} ${b.id} review${fixing ? ' --done "<what you changed>"' : ""}`;
  return [
    fixing ? `${skill()} Notes on scene ${b.n} of ${P.beats.length}, "${b.title}", in ${whereIs(b)}${when}${R && !R.live ? `, seen in ${R.name}` : ""}${b.review ? `:\n\n${b.review}` : "."}`
      : `${skill()} Build scene ${b.n} of ${P.beats.length}, "${b.title}", in ${whereIs(b)}${when}.`,
    locked(b) && `This scene is locked: ask the person before changing it.`,
    styleLine(),
    `Read the whole plan first (${P.storyboard}) so this scene picks up from ${prev ? `scene ${prev.n} "${prev.title}"` : "the opening frame"} and hands off into ${next ? `scene ${next.n} "${next.title}"` : "the end"}. Leave the other scenes as they are.`,
    actsOf().length && b.act && `Section: ${b.act}`,
    b.on_screen && `On screen: ${b.on_screen}`,
    scriptCopy(b) && `Words on screen: ${scriptCopy(b)}`,
    scriptVo(b) && `Spoken: ${scriptVo(b)}`,
    b.roles?.length && `Motion roles: ${b.roles.join(", ")}`,
    trIn(b) && `Transition in: ${trIn(b)}`,
    b.blueprint && `Blueprint: ${b.blueprint}`,
    b.sound && `Sound: ${b.sound}`,
    b.notes && `Plan notes: ${b.notes}`,
    (b.refs || []).length && `What it borrows (read each one's breakdown section before building):\n${refLines(b).join("\n")}`,
    mine.length && `Notes on this scene, each at its exact moment:\n${mine.map(exactLine).join("\n")}\nWhen a change fixes a note, close it in the same step: \`${SP.cmd("film")} done ${P.slug} <ids> --done "<what you changed>"\`. If a note is only partly done, leave it open and say what is left: \`${SP.cmd("film")} note-reply ${P.slug} <id> "..."\`.`,
    scriptLines(b).length && `Script changes (the plan says one thing, the film another):\n${scriptLines(b).join("\n")}`,
    keptFor(b).length && `${P.hand.head}\n${keptFor(b).map((x) => `- ${x.line}`).join("\n")}`,
    b.log?.length && `Earlier notes on this scene:\n${b.log.map((l) => `- ${l.at || ""}${l.render ? ` (${l.render})` : ""}: "${l.note}" -> ${l.done}`).join("\n")}`,
    P.engine === "remotion"
      ? `Work loop: \`${SP.cmd("film")} mark ${P.slug} ${b.id} wip\`, build it, \`${SP.cmd("film")} render ${P.slug} --beat ${b.id}\`, and do what the render says: it puts the scene under its reference, to compare and fix. Then: \`${mark}\`.`
      : `\`${SP.cmd("film")} render ${P.slug} --beat ${b.id}\`, and do what the render says: it puts the scene under its reference, to compare and fix. Then: \`${mark}\`.`,
  ].filter(Boolean).join("\n\n");
}
// The notes are with an AI now. It is said of the film they belong to, whatever is on screen by then: only that film's own
// screen takes the answer, so one that comes after the person went to another film never shows its notes there. null: nothing
// was marked (a film or a note that isn't there, an error, no answer), which is never the same as nothing to mark
async function markSent(ids, slug = filmIsUp() ? P.slug : "") {
  const here = () => filmIsUp() && P.slug === slug;
  if (!slug || !ids?.length) return here() ? pins() : [];
  let list;
  try { const j = await call(`${prodUrl(slug)}/pins/sent`, { method: "POST", body: JSON.stringify({ ids, sent: true }) }); list = Array.isArray(j) ? j : j.pins || []; }
  catch (e) { console.warn(`SP.film.markSent: nothing was marked on ${slug}: ${e.message}`); return null; }
  if (here()) P.pins = list;
  if (here() && ids.some((i) => String(i).includes(":"))) { try { const { handed } = await call(prodUrl(slug)); if (here()) P.handed = handed || {}; } catch { /* (marked; the next look at the film shows it) */ } }
  if (!here()) return list;
  paintNotes(); return pins();
}
function notesChanged() {
  document.dispatchEvent(new CustomEvent("sp:film-notes", { detail: { slug: P?.slug, waiting: waiting().length, open: openNotes().length + extras().length } }));
  document.dispatchEvent(new CustomEvent("sp:build-notes", { detail: { film: P?.slug, notes: openNotes().length } }));   // (the old slot's event, for a plug-in that listens to it)
}

/* ---------- the film as a plug-in and SP.context() see it ---------- */
const sceneOut = (b) => b && ({ n: b.n, id: b.id, title: b.title || "", start: win(b)[0], end: win(b)[1], status: b.status, locked: locked(b), building: building(b), refs: (b.refs || []).slice(), copy: b.copy || "" });
const noteOut = (x) => ({ ...x, film: P.slug, n: noteN(x), frame: x.frame ?? Math.round(x.t * fps()), version: versionOf(x), scene: x.beat, sent: isSent(x), state: noteState(x) });
function current() {
  if (!filmIsUp()) return null;
  return { slug: P.slug, title: P.title, engine: P.engine, dir: P.dir, profile: P.style || "", motion: P.profile || "", duration: P.duration, fps: fps(),
    render: R ? (R.live ? "live" : R.name) : "", version: R && !R.live ? R.version || null : null, scenes: P.beats.map(sceneOut) };
}
function here() {
  if (!filmIsUp()) return null;
  const t = filmT(), b = onScreen();
  return { slug: P.slug, title: P.title, engine: P.engine, dir: P.dir, profile: P.style || "", motion: P.profile || "", ...(P.board ? { board: P.board } : {}),
    ...(b ? { beat: { n: b.n, id: b.id, title: b.title || "", ...(b.start != null ? { start: win(b)[0], end: win(b)[1] } : {}), ...(b.refs?.length ? { refs: b.refs.slice(0, 6) } : {}), ...(locked(b) ? { locked: true } : {}) } } : {}),
    playhead: +t.toFixed(2), frame: Math.round(t * fps()), ...(R ? { render: R.live ? (isCut() ? "the cut" : "live preview") : R.name } : {}), notes: openNotes().length };
}
const up = (fn, none) => (...a) => (filmIsUp() ? fn(...a) : none);   // for the film on screen; with none there (New film, a film being made), nothing
Object.assign(SP.film, {
  current, scene: up(() => sceneOut(onScreen()), null), time: up(() => filmT(), 0), stamp: up((t) => stamp(t ?? undefined), ""),
  notes: (which = "open") => (!filmIsUp() ? [] : (which === "waiting" ? waiting() : which === "done" ? pins().filter(isDone) : which === "all" ? [...pins(), ...extras()] : [...openNotes(), ...extras()]).map(noteOut)),
  notesPrompt: up((ids) => notesPrompt(ids), ""), markSent: (ids, film) => markSent(ids, film || undefined),
  seek: up((t) => seekFilm(+t || 0)), play: up(() => vid?.play().catch(() => {})), pause: up(() => vid?.pause()),
  openTab: up((id) => setSide(id)), openFoldout: up((id) => setFold(id)), refresh: up(() => reload()), tabs: up(() => tabsAgain()),
});
const announce = () => document.dispatchEvent(new CustomEvent("sp:film", { detail: current() }));

/* ---------- drawing the screen ---------- */
// a film drawn again where it is (inPlace: the project changed, reload) stays at the moment it was at, playing if it was;
// opened afresh, it starts at its start. The place is kept until the new picture is there, so a second redraw meanwhile
// doesn't take its 0:00 for it
let place = null, keeping = false;
function inPlace(redraw) {
  if (filmIsUp() && place?.slug !== P.slug) place = { slug: P.slug, t: filmT(), playing: !!vid && !vid.paused };
  keeping = true;
  try { return redraw(); } finally { keeping = false; }
}
function backToPlace() {
  const at = place; if (!at || !vid) { place = null; return; }
  const go = () => { if (place === at) { place = null; seekFilm(at.t); if (at.playing) vid.play()?.catch?.(() => {}); } };
  vid.readyState >= 1 ? go() : vid.addEventListener("loadedmetadata", go, { once: true });
}
async function render(main, slug, rest = []) {
  if (!keeping || place?.slug !== slug) place = null;
  stop(); const my = ++gen;
  document.body.classList.add("fv-on");
  const into = () => { if (my === gen) render(main, slug, rest); };
  if (window.Making.expecting(slug)) window.Making.show(main, window.Making.blank(slug), into);   // New film became this one
  else if ((!P || P.slug !== slug) && !window.Making.shown(slug)) main.innerHTML = `<div class="fv-loading">Loading ${esc(slug)}…</div>`;
  let got = null, failed = "";
  try { got = await call(prodUrl(slug)); } catch (e) { failed = e.message; }
  if (my !== gen) return;
  if (!got || !got.beats.length) {   // no film yet, or one with no scenes: it is being made
    let info = null; try { info = await call(`${prodUrl(slug)}/making`); } catch {}
    if (my !== gen) return;
    if (info && (info.stage !== "ready" || !got)) { P = null; api.titled(slug, info.title); window.Making.show(main, info, into); return; }
    if (!got) { window.Making.stop(); main.innerHTML = `<div class="empty">${esc(failed)}. <a href="#/studio"><b>Studio</b></a></div>`; return; }
  }
  window.Making.stop();
  document.body.classList.add("fv-on");
  P = got;
  if (P.making?.stage === "ready") delete P.making;
  if (soundFor !== slug) { SOUND = null; soundFor = null; }   // never the last film's sound on this one's tracks
  const m = memo[slug] || {};
  // what plays: the render picked last time, else the live preview of a film made in code, else the newest render
  R = P.making ? (drawable() ? liveRender() : null) : P.renders.find((r) => r.file === m.render) || (m.render === LIVE && canLive() ? liveRender() : null) || (canLive() ? liveRender() : P.renders[0]) || null;
  sel = 0;   // a film opens at its start (or on the scene the address names)
  const wantBeat = new URLSearchParams(location.hash.split("?")[1] || "").get("beat");
  if (wantBeat) { const i = P.beats.findIndex((b) => b.id === wantBeat); if (i >= 0) sel = i; }
  if (place) sel = Math.max(0, beatAt(place.t));
  fold = rest[0] && FOLDS().some((f) => f.id === rest[0]) ? rest[0] : m.fold || null;
  side = null; wish = m.side || null;
  B = null; paneMode = "ref"; refKey = null; nowIdx = -1;
  // the first time a film is opened here, everything in it counts as seen: "New since you looked" starts from now
  if (!localStorage.getItem(seenKey())) store.set(seenKey(), Object.fromEntries(P.beats.map((b) => [b.id, Date.now() / 1000])));
  tellSeen(seen());
  draw(main);
  if (P.making && R) lookAtMade();
  backToPlace();
  tellUnsaved();
}
// a film being made can be looked at from its code as soon as one of its scenes is written
const drawable = () => canLive() && !!P.making?.scenes?.some((s) => s.built);
function lookAtMade() {
  const i = P.beats.findIndex((b) => P.making.scenes.some((s) => s.id === b.id && s.built));
  if (i < 0) return;
  select(i, { seek: false });
  const [a, e] = win(P.beats[i]);
  if (a != null) seekFilm((a + e) / 2);   // (inside it: a scene's first frame is often still empty)
}
function paintPill() {
  const frame = $(".fv-film .fv-frame"); if (!frame || !filmIsUp()) return;
  if (!vid || $("#fv-screen .mk")) frame.querySelector(".mk-pill")?.remove();
  else window.Making.pill(frame, P.slug, P.making, P.code_t);
}
document.addEventListener("sp:film-status", (e) => { if (P && e.detail.slug === P.slug) paintPill(); });
function draw(main) {
  main.innerHTML = "";
  SP.context.set("film", here);
  const el = h(`<div class="fscreen ${sideOpen ? "" : "side-off"}">
    <nav class="fv-rail" aria-label="The film's panels"></nav>
    <aside class="fv-fold" hidden><div class="fv-fold-head"><h2></h2><button class="icon-btn ghost sm sq" data-a="fold-x" title="Close this panel">${icon("chevron-left")}</button></div><div class="fv-fold-body"></div></aside>
    <section class="fv-center">
      <div class="view-head fv-vhead"><h1>${esc(P.title)}</h1></div>
      <div class="fv-stage"><div class="fv-pair">
        <div class="fv-film"><div class="fv-ptop"></div><div class="fv-frame"><div class="fv-screen" id="fv-screen"></div><div class="fv-hit" role="group" title="Click the picture to leave a note here (N). Double-click for full screen"></div><div class="fv-spots"></div><div class="fv-label" hidden></div></div><div class="fv-tr"></div></div>
        <div class="fv-ref" hidden><div class="fv-reftabs"></div><div class="fv-frame"><div class="fv-screen" id="fv-refscreen"></div></div><div class="fv-cap"></div></div>
      </div></div>
    </section>
    <div class="fv-under"><div class="fv-tracks"></div></div>
    <aside class="fv-side"><div class="fv-side-head"><div class="seg fv-sidetabs" role="tablist"></div></div><div class="fv-side-body"></div></aside>
  </div>`);
  el.style.setProperty("--ar", aspect());
  main.append(el); shownAs = el;
  $('[data-a="fold-x"]', el).onclick = () => setFold(null);
  mountFilm();
  askMarks();
  bindRefHover(el);
  tabsKnown = new Set(SP.filmTabs(current()).map((t) => t.id));
  paintRail(); paintTransport(); paintTracks(); paintSide(); setFold(fold, false);
  paintStage(); paintTop();
  stageObs?.disconnect(); stageObs = new ResizeObserver(() => layoutStage()); stageObs.observe($(".fv-stage", el));
  select(sel, { seek: true });
  cancelAnimationFrame(raf); raf = requestAnimationFrame(tick);
  watch();
  commands();
  loadSound();
  announce();
  notesChanged();
}

/* the film: a render (a video file) or the live preview of a film made in code (live.js, its own sandboxed origin) */
function mountFilm() {
  const box = $("#fv-screen");
  if (vid?.live) vid.destroy();
  vid = null; box.innerHTML = "";
  const lab = $(".fv-label");
  if (R?.live && isCut()) {
    vid = window.CutPlayer.mount(box, { segments: P.play, duration: P.duration, fileUrl,
      status: (id) => { const b = P.beats.find((x) => x.id === id), q = b && rendering(b); return q ? { pct: q.pct, stopped: q.stopped, text: q.short, title: q.title } : null; } });
  } else if (R?.live) {
    const [w, hh] = (P.format || "1920x1080").split("x").map(Number);
    vid = window.LivePreview.mount(box, { src: window.SPLICED.preview + P.dir.split("/").map(encodeURIComponent).join("/") + "/index.html", width: w || 1920, height: hh || 1080, duration: P.duration });
    // (still being written, its code may fail or not draw yet: the spinner stays over it until it does)
    if (P.making) box.append(window.Making.box(P.making));
    vid.addEventListener("loadedmetadata", () => { box.querySelector(".mk")?.remove(); paintPill(); });
    vid.addEventListener("problem", () => { if (P.making) return; lab.hidden = false; lab.className = "fv-label warn"; lab.textContent = `The film's code failed: ${vid.problem}`; lab.title = vid.problem; });
    vid.addEventListener("loadedmetadata", () => { if (lab.classList.contains("warn")) lab.className = "fv-label"; lab.hidden = true; });
    // too slow to play from its code on this machine: offer the whole render, which plays like any video
    const live = vid;
    live.addEventListener("slow", () => {
      const r = P.renders.find((x) => !x.beat && !(x.span && x.span[0] > 0.05));
      if (vid !== live || !r || lab.classList.contains("warn") || !lab.hidden) return;
      lab.hidden = false; lab.className = "fv-label slow"; lab.title = "";
      lab.innerHTML = `<span>The live preview can't keep up here.</span><button class="linkish" data-a="render" title="Play the newest whole render instead${r.code_newer ? ". The film's code has changed since it was made" : ""}">Play the render${r.code_newer ? " (older than the code)" : ""}</button>`;
      lab.querySelector("button").onclick = () => { lab.hidden = true; playRender(r, null, !live.paused); };
    });
  } else if (R) {
    vid = document.createElement("video");
    vid.muted = true; vid.playsInline = true; vid.preload = "auto"; vid.src = fileUrl(R.file);
    vid.onerror = () => SP.unplayable?.(box, R.file, { what: "This render", ready: () => box.isConnected && draw($("#main")) });
    box.append(vid);
  } else if (P.making) {
    box.append(window.Making.box(P.making));
  } else {
    box.append(h(`<div class="fv-nofile"><b>Nothing to show yet</b><span>${esc(SP.Ai)} hasn't rendered ${esc(P.title)}. <code>${esc(SP.cmd("film", "render", P.slug))}</code></span></div>`));
  }
  if (vid) {
    vid.playbackRate = speed; applySound();
    for (const n of ["playing", "play", "seeked", "ratechange"]) vid.addEventListener(n, stemPlay);
    for (const n of ["pause", "seeking", "waiting", "ended"]) vid.addEventListener(n, stemStop);
    const paintPlay = () => { const b = $('.fv-tr [data-a="play"]'); if (b) { b.innerHTML = icon(vid.paused ? "play" : "pause"); b.title = `${vid.paused ? "Play" : "Pause"} (${KB.get("fvPlay").map(KB.label).join(" or ")})`; } };
    vid.onplay = paintPlay; vid.onpause = () => { paintPlay(); stopPreview(); };
  }
  paintPill();
  const hit = $(".fv-hit");
  hit.onclick = (e) => { if (!vid) return; const r = hit.getBoundingClientRect(); compose({ t: filmT(), x: (e.clientX - r.left) / r.width, y: (e.clientY - r.top) / r.height }); };
  hit.ondblclick = (e) => { e.preventDefault(); closeComposer(); toggleFull(); };
  // an asset dragged from the Assets foldout: a note at that spot that uses it
  hit.ondragover = (e) => { if (e.dataTransfer.types.includes("text/x-spliced-asset")) { e.preventDefault(); e.dataTransfer.dropEffect = "copy"; hit.classList.add("drop"); } };
  hit.ondragleave = () => hit.classList.remove("drop");
  hit.ondrop = (e) => {
    const f = e.dataTransfer.getData("text/x-spliced-asset"); hit.classList.remove("drop"); if (!f || !vid) return;
    e.preventDefault(); const r = hit.getBoundingClientRect();
    compose({ t: filmT(), x: (e.clientX - r.left) / r.width, y: (e.clientY - r.top) / r.height, prefill: `Use ${f} here` });
  };
}

/* the stage: the reference pane is kept for the whole film when any scene borrows, so the film never jumps in size */
const refShown = () => borrows() && store.get(`cr.fvRef.${P.slug}`, true) !== false;
function paintStage() {
  if (!$(".fv-ref") || !filmIsUp()) return;
  layoutStage();
  paintTransport();
}
/* the film is the hero: the reference beside it is about half its size (0.47 of its height), both as large as the stage
   allows; the film keeps 560 wide before the reference gives way, and a reference under 140 wide isn't shown. Pinned, or
   while the pointer rests on the reference's picture, the two are the same size side by side */
const aspect = () => { const [w, hh] = (P?.format || "1920x1080").split("x").map(Number); return w > 0 && hh > 0 ? w / hh : 16 / 9; };
let stageObs = null;
let refHover = false, refTimer = 0, sizeTimer = 0;
const refPinned = () => !!store.get("cr.fvPin", false);
const bigRef = () => refPinned() || refHover;
/* a change of size the person asked for moves; a window being resized doesn't */
function resizeStage() {
  const st = $(".fv-stage"); if (!st) return;
  st.classList.add("sizing"); clearTimeout(sizeTimer); sizeTimer = setTimeout(() => st.classList.remove("sizing"), 500);
  layoutStage();
}
// resting on the reference's picture makes it as big as the film, until the pointer leaves the reference
function bindRefHover(el) {
  refHover = false; clearTimeout(refTimer);
  const pane = $(".fv-ref", el);
  $(".fv-frame", pane).addEventListener("mouseenter", () => { clearTimeout(refTimer); if (refHover || !$("#fv-refscreen")?.querySelector("video, img")) return; refTimer = setTimeout(() => { refHover = true; resizeStage(); }, 320); });
  pane.addEventListener("mouseleave", () => { clearTimeout(refTimer); if (refHover) refTimer = setTimeout(() => { refHover = false; resizeStage(); }, 220); });
}
const pinButton = () => { const on = refPinned(); return `<button class="icon-btn ghost sm sq ${on ? "on" : ""}" data-a="pin" aria-pressed="${on}" title="${on ? "Unpin: the reference is small again, and grows while you point at it" : "Pin: the film and the reference the same size, side by side"}">${icon(on ? "pin-off" : "pin")}</button>`; };
function bindPin(cap) {
  const b = $('[data-a="pin"]', cap); if (!b) return;
  b.onclick = () => {
    store.set("cr.fvPin", !refPinned()); refHover = false;
    b.outerHTML = pinButton(); bindPin(cap); resizeStage();
  };
}
function layoutStage() {
  const st = $(".fv-stage"), fp = $(".fv-film"), rp = $(".fv-ref"); if (!st || !fp || !rp || !P) return;
  const cs = getComputedStyle(st), W = st.clientWidth - parseFloat(cs.paddingLeft) - parseFloat(cs.paddingRight), H = st.clientHeight - parseFloat(cs.paddingTop) - parseFloat(cs.paddingBottom);
  const GAP = 16, MINF = 560, MINR = 140, RATIO = 0.47, RA = 16 / 9, ar = aspect(), under = 50, tabs = 26;
  let on = refShown() || paneMode === "before", fw = 0, rw = 0;
  const big = on && bigRef(), ratio = big ? 1 : RATIO;   // big: the same height, so a 16:9 film and its reference match
  if (on) {
    const hF = Math.max(0, Math.min((W - GAP) / (ar + ratio * RA), H - under - tabs));
    fw = hF * ar; rw = ratio * hF * RA;
    if (!big && fw < MINF && hF < H - under - tabs) { fw = Math.min(MINF, W, (H - under - tabs) * ar); rw = Math.min(W - GAP - fw, RATIO * (fw / ar) * RA); }
    if (rw < MINR) { on = false; rw = 0; }
  }
  if (!on) fw = Math.max(0, Math.min(W, (H - under) * ar));
  fp.style.width = `${Math.floor(fw)}px`; rp.style.width = `${Math.floor(rw)}px`;
  rp.hidden = !on; rp.classList.toggle("wide", rw >= 360); rp.classList.toggle("big", on && big);
  st.classList.toggle("pane", on);
}
function setRefShown(on) { store.set(`cr.fvRef.${P.slug}`, !!on); if (!on && paneMode === "before") paneMode = "ref"; paintStage(); paneFor(P.beats[sel], null, true); }

/* the right pane: the scene it borrows (tabs when it borrows several, then Before when there is an older version) */
function beforeFor(b) {   // an older render that has this scene: the one picked, else the newest one before the render on screen
  if (B && B.beats?.[b.id]) return B;
  const cur = R && !R.live ? R.mtime : Infinity;
  return P.renders.find((r) => r !== R && r.mtime < cur && r.beats?.[b.id] && !r.beat) || P.renders.find((r) => r !== R && r.beats?.[b.id]) || null;
}
function paneFor(b, key, force) {
  const box = $("#fv-refscreen"); if (!box || !b) return;
  const tabs = $(".fv-reftabs"), cap = $(".fv-cap");
  const scenes = (b.refs || []).map((k) => BY_KEY[k] || { key: k, missing: true });
  const before = beforeFor(b);
  if (paneMode === "before" && !before) paneMode = "ref";
  const items = [...scenes.map((s) => ({ k: s.key, label: s.missing ? s.key : `${(FILMS[s.film]?.title || s.film || "").split(/[:,]/)[0].slice(0, 18)} ${+((s.id || "").replace(/\D/g, "")) || ""}`.trim(), title: s.missing ? `${s.key}: not in the Library` : `${FILMS[s.film]?.title || s.film}, scene ${+((s.id || "").replace(/\D/g, "")) || s.id}` })),
    ...(before ? [{ k: "@before", label: "Before", title: `Before: ${short(before)}, ${ago(before.mtime)}${before.note ? `: ${before.note}` : ""}` }] : [])];
  const s = scenes.find((x) => x.key === key) || scenes.find((x) => x.key === refKey) || scenes[0];
  const showBefore = paneMode === "before" || (key === "@before");
  if (showBefore) paneMode = "before";
  tabs.innerHTML = items.length > 1 ? items.map((it) => `<button class="${(showBefore ? it.k === "@before" : it.k === s?.key) ? "on" : ""}" data-k="${esc(it.k)}" title="${esc(it.title)}">${it.k === "@before" ? icon("history") : ""}${esc(it.label)}${it.k !== "@before" ? `<i data-x="${esc(it.k)}" title="Stop borrowing this">${icon("x")}</i>` : ""}</button>`).join("") : "";
  tabs.querySelectorAll("button").forEach((t) => (t.onclick = (e) => {
    if (e.target.closest("[data-x]")) { e.stopPropagation(); setRefs(b, (b.refs || []).filter((k) => k !== t.dataset.k)); return; }
    paneMode = t.dataset.k === "@before" ? "before" : "ref"; paneFor(b, t.dataset.k, true);
  }));
  if (showBefore && before) {
    if (rvid) rvid.pause();
    if (!bvid || bvid.dataset.file !== before.file || !box.contains(bvid)) {
      box.innerHTML = ""; bvid = document.createElement("video");
      bvid.muted = true; bvid.playsInline = true; bvid.preload = "auto"; bvid.src = fileUrl(before.file); bvid.dataset.file = before.file;
      box.append(bvid);
    }
    B = before;
    cap.innerHTML = `<span class="fv-cap-t">${icon("history")}<span><b>Before: ${esc(short(before))}</b>, ${esc(ago(before.mtime))}<small>${esc(before.note || "The version before this one")}</small></span></span>
      <span class="spacer"></span><button class="icon-btn ghost sm" data-a="pickv" title="Pick which version plays here">Pick a version</button>${pinButton()}<button class="icon-btn ghost sm sq" data-a="hide" title="Hide this pane (${KB.get("fvRef").map(KB.label).join(" or ")})">${icon("eye-off")}</button>`;
    $('[data-a="pickv"]', cap).onclick = (e) => pickBefore(e.currentTarget, b);
    $('[data-a="hide"]', cap).onclick = () => { paneMode = "ref"; setRefShown(false); };
    bindPin(cap);
    return;
  }
  if (bvid && box.contains(bvid)) { bvid.pause(); box.innerHTML = ""; bvid = null; }
  if (!s) {   // this scene borrows nothing (the pane stays, quiet, so the film keeps its size)
    refKey = null; if (rvid) rvid.pause(); rvid = null;
    box.innerHTML = `<div class="fv-borrows-none"><span>Scene ${b.n} borrows nothing.</span><button class="linkish" data-a="borrow" title="Pick a scene from the Library for this one to borrow">Borrow a scene</button></div>`;
    $('[data-a="borrow"]', box).onclick = () => picker(b);
    cap.innerHTML = "";
    return;
  }
  refKey = s.key;
  const film = FILMS[s.film];
  if (s.missing || !film) {
    if (rvid) rvid.pause(); rvid = null;
    box.innerHTML = `<div class="fv-borrows-none"><span>${esc(s.key)} isn't in the Library.</span><button class="linkish" data-a="swap" title="Pick another scene for this one to borrow">Swap it</button><button class="linkish" data-a="unref" title="Stop borrowing it">Remove</button></div>`;
    $('[data-a="swap"]', box).onclick = () => picker(b);
    $('[data-a="unref"]', box).onclick = () => setRefs(b, (b.refs || []).filter((k) => k !== s.key));
    cap.innerHTML = ""; return;
  }
  if (s.upload) {
    if (rvid) rvid.pause(); rvid = null;
    box.innerHTML = s.upload.kind === "video" ? `<video src="${fileUrl(s.upload.file)}" muted loop autoplay playsinline></video>` : `<img alt="" src="${fileUrl(s.upload.file)}">`;
  } else if (!rvid || rvid.dataset.file !== film.file || !box.contains(rvid)) {
    box.innerHTML = "";
    rvid = document.createElement("video");
    rvid.muted = true; rvid.playsInline = true; rvid.preload = "auto"; rvid.src = fileUrl(film.file); rvid.dataset.file = film.file;
    rvid.onerror = () => SP.unplayable?.(box, film.file, { what: "The video of this film", ready: () => box.isConnected && paneFor(b, s.key, true) });
    box.append(rvid);
    const go = () => { try { rvid.currentTime = s.start + 0.01; } catch {} };
    rvid.readyState >= 1 ? go() : rvid.addEventListener("loadedmetadata", go, { once: true });
  }
  applyRefSound();
  const n = +((s.id || "").replace(/\D/g, "")) || s.id;
  cap.innerHTML = `<span class="fv-cap-t">${icon("git-compare")}<span>${s.upload ? `<b>${esc(s.title || "An upload")}</b>` : `<a href="#/film/${esc(s.film)}" title="Open ${esc(film.title)} in the Library"><b>${esc(film.title)}</b></a>`}<small title="${esc(`${s.upload ? "Your upload" : `${film.title}, scene ${n}`}${s.title ? `: ${s.title}` : ""}${s.end != null ? `, ${tsf(s.start)} to ${tsf(s.end)}` : ""}`)}">${s.upload ? "Your upload" : `Scene ${esc(n)}`}${s.end != null ? `, ${(s.end - s.start).toFixed(1)} s` : ""} · <button class="linkish" data-a="bd" title="How this scene moves and how to recreate it">Breakdown</button></small></span></span>
    <span class="spacer"></span><button class="icon-btn ghost sm" data-a="swap" title="Pick a different scene, or add one to mix (opens the Library)">${icon("arrow-left-right")}Swap</button><button class="icon-btn ghost sm" data-a="unref" title="Stop borrowing it: scene ${b.n} borrows ${(b.refs || []).length > 1 ? "only the others" : "nothing"}">${icon("x")}Remove</button>${pinButton()}<button class="icon-btn ghost sm sq" data-a="hide" title="Hide the reference (${KB.get("fvRef").map(KB.label).join(" or ")})">${icon("eye-off")}</button>`;
  $('[data-a="swap"]', cap).onclick = () => picker(b);
  $('[data-a="unref"]', cap).onclick = () => setRefs(b, (b.refs || []).filter((k) => k !== s.key));
  $('[data-a="hide"]', cap).onclick = () => setRefShown(false);
  bindPin(cap);
  $('[data-a="bd"]', cap).onclick = (e) => breakdown(e.currentTarget, s);
}
function pickBefore(anchor, b) {
  const vs = P.renders.filter((r) => r !== R && r.beats?.[b.id]).slice(0, 30);
  if (!vs.length) { toast(`Scene ${b.n} has no earlier version`); return; }
  menu(anchor, vs.map((r) => ({ value: r.file, on: B === r, html: `<span class="lbl"><b>${esc(short(r))}</b> ${esc(ago(r.mtime))}${r.note ? ` · ${esc(r.note.slice(0, 60))}` : ""}</span>` })), (v) => { B = P.renders.find((r) => r.file === v) || null; paneMode = "before"; paneFor(b, "@before", true); });
}
function showBefore() {
  const b = P.beats[beatAt(filmT())] || P.beats[sel]; if (!b) return;
  if (!beforeFor(b)) { toast(`Scene ${b.n} has no earlier version`); return; }
  if (paneMode === "before") { paneMode = "ref"; paneFor(b, null, true); paintStage(); return; }
  paneMode = "before"; store.set(`cr.fvRef.${P.slug}`, true); paintStage(); paneFor(b, "@before", true);
}
/* a popover under (or over) what opened it: the reference's Breakdown, a scene's plan. Closes on a click outside or Esc */
function popover(anchor, html, cls = "") {
  document.querySelector(".fv-pop")?.remove();
  const pop = h(`<div class="fv-pop ${cls}" role="dialog">${html}</div>`);
  (document.fullscreenElement || document.body).append(pop);
  const r = anchor.getBoundingClientRect();
  pop.style.left = `${clamp(r.left - 40, 8, innerWidth - pop.offsetWidth - 8)}px`;
  pop.style.top = `${r.top - pop.offsetHeight - 8 > 8 ? r.top - pop.offsetHeight - 8 : Math.min(r.bottom + 8, innerHeight - pop.offsetHeight - 8)}px`;
  const close = () => { pop.remove(); document.removeEventListener("mousedown", out, true); document.removeEventListener("keydown", esc_, true); };
  const out = (e) => { if (!pop.contains(e.target)) close(); };
  const esc_ = (e) => { if (e.key === "Escape") { e.stopPropagation(); e.preventDefault(); close(); } };
  setTimeout(() => { document.addEventListener("mousedown", out, true); document.addEventListener("keydown", esc_, true); });
  pop.close = close;
  return pop;
}
/* a scene's breakdown: what is on screen, how it moves, how to recreate it, and a prompt to copy */
const refTime = (s) => {   // where the reference is now, as any AI finds it: "demo-one/s01 @ 0:01.20 (f29, 1.20s into the scene)"
  const film = FILMS[s.film], t = rvid && film && rvid.dataset.file === film.file ? rvid.currentTime : s.start || 0;
  return stampAt(s.key, t, film?.fps || 30, s.start);
};
function breakdown(anchor, s) {
  const film = FILMS[s.film];
  const rows = [["On screen", s.on_screen || s.description], ["How it moves", s.how_it_moves || (s.motion || []).join(", ")], ["Recreate", s.recreate], ["Signature move", s.signature || s.signature_move]].filter(([, v]) => v);
  const pop = popover(anchor, `<h3>${esc(film?.title || s.film)}, scene ${esc(+((s.id || "").replace(/\D/g, "")) || s.id)}</h3>
    <span class="fv-pop-m">${s.title ? `${esc(s.title)} · ` : ""}${s.end != null ? `${tsf(s.start)} to ${tsf(s.end)} · ${(s.end - s.start).toFixed(1)} s` : ""}</span>
    ${rows.length ? rows.map(([k, v]) => `<div class="fv-bd"><b>${k}</b><p>${esc(v)}</p></div>`).join("") : `<p class="dim">No breakdown written for this scene yet.</p>`}
    <div class="fv-pop-foot"><a href="#/scene/${esc(s.key)}" title="Open the scene in the Library">Open the scene</a>${s.upload ? "" : `<button class="linkish" data-a="rtime" title="Copy where the reference is now, with its scene, for any AI">Copy the reference time</button>`}<span class="spacer"></span><button class="linkish" data-a="copy" title="Copy a prompt for ${esc(SP.ai)}: this scene, how it moves and how to recreate it">Copy prompt</button></div>`);
  $('[data-a="copy"]', pop).onclick = () => { copy(api.sceneBrief ? api.sceneBrief(s) : `${s.key}: ${s.title}`, `Copied. Paste it to ${SP.ai}.`); pop.close(); };
  $('[data-a="rtime"]', pop)?.addEventListener("click", () => { const t = refTime(s); copy(t, `Copied ${t}`); });
}

/* ---------- the transport: play, the time, the version, then what is on (speed, loop), the reference, sound, ⋯ ---------- */
function paintTransport() {
  const tr = $(".fv-tr"); if (!tr || !filmIsUp()) return;
  const kk = (id) => KB.get(id).map(KB.label).join(" or ");
  const stale = staleWhy(R);
  const versionChip = R ? (R.live ? (isCut() ? `<button class="fv-chip live" data-a="ver" title="On screen: the film as it is cut now, each scene's chosen take. Open Versions">${icon("film")}<span>Cut</span></button>`
    : `<button class="fv-chip live" data-a="ver" title="On screen: the film from its code, as it is now. Open Versions">${icon("radio")}<span>Live</span></button>`)
    : `<button class="fv-chip ${R === P.renders[0] && !stale ? "" : "old"}" data-a="ver" title="${esc(stale ? `${short(R)} is out of date: ${stale}. Open Versions` : R === P.renders[0] ? `Version ${R.version || ""}, the newest. Open Versions` : `An older version. Open Versions`)}">${stale ? icon("triangle-alert") : ""}<span>${esc(short(R))}${stale ? "<span class=\"fv-late\"> · out of date</span>" : ""}</span></button>${R !== P.renders[0] && !canLive() ? `<button class="linkish" data-a="newest" title="Play the newest version">Back to ${esc(short(P.renders[0]))}</button>` : ""}`) : "";
  tr.innerHTML = `<button class="icon-btn ghost sm sq" data-a="play" title="Play (${kk("fvPlay")})" ${vid ? "" : "disabled"}>${icon(vid && !vid.paused ? "pause" : "play")}</button>
    <span class="fv-tc tc" data-a="tc" title="${P.duration ? `The film is ${fmtT(P.duration)} long. ` : ""}Click for frames. Shift-click copies the exact time (${kk("fvTime")})"></span>
    <span class="fv-now"></span>
    ${versionChip}
    ${(() => { const q = renderLine(); return q ? `<button class="fv-chip fv-rendering ${q.stopped ? "stopped" : ""}" data-a="rendering" title="${esc(q.title)}">${q.stopped ? "" : `<span class="spl-loader"></span>`}${esc(q.text)}<span class="fv-rbar"><i style="width:${q.pct}%"></i></span>${q.after ? `<span class="fv-rleft">${esc(q.after)}</span>` : ""}</button>` : ""; })()}
    <span class="spacer"></span>
    ${speed !== 1 ? `<button class="fv-chip" data-a="speed1" title="Playing at ${speed}× speed. Click for normal speed">${speed}×</button>` : ""}
    ${loop ? `<button class="icon-btn ghost sm sq on volt" data-a="loop" title="${loopSpan ? `Looping ${fmtT(loopSpan[0])} to ${fmtT(loopSpan[1])}` : `Looping scene ${P.beats[sel]?.n || ""}`}. Click to stop (${kk("fvLoop")})">${icon("repeat")}</button>` : ""}
    <button class="icon-btn ghost sm sq ${refShown() ? "on" : ""}" data-a="ref" ${borrows() ? "" : "disabled"} title="${borrows() ? `${refShown() ? "Hide" : "Show"} the reference (${kk("fvRef")})` : "No scene of this film borrows from the Library yet"}">${icon("git-compare")}</button>
    <button class="icon-btn ghost sm sq" data-a="sound" title="${soundOn ? "Sound on" : "Sound off"} (${kk("fvSound")})">${icon(soundOn ? "volume-2" : "volume-x")}</button>
    <button class="icon-btn ghost sm sq" data-a="full" title="Full screen (${kk("fvFull")})">${icon(document.fullscreenElement ? "minimize" : "maximize")}</button>
    <button class="icon-btn ghost sm sq" data-a="more" title="More: rename, copy the notes or the exact time, move to a folder, the film's files${SP.allows("delete") ? ", delete" : ""}">${icon("ellipsis")}</button>`;
  $('[data-a="play"]', tr).onclick = togglePlay;
  $('[data-a="tc"]', tr).onclick = (e) => { if (e.shiftKey) copy(stamp(), `Copied the exact time. Paste it to any AI.`); else { tcFrames = !tcFrames; store.set("cr.fvFrames", tcFrames); lastTc = ""; } };
  $('[data-a="ver"]', tr)?.addEventListener("click", () => setFold("versions"));
  $('[data-a="newest"]', tr)?.addEventListener("click", () => playRender(P.renders[0]));
  $('[data-a="rendering"]', tr)?.addEventListener("click", () => { const q = renderLine(); if (q && q.i >= 0) select(q.i, { seek: true }); });
  $('[data-a="speed1"]', tr)?.addEventListener("click", () => setSpeed(1));
  $('[data-a="loop"]', tr)?.addEventListener("click", () => setLoop(false));
  $('[data-a="ref"]', tr).onclick = () => setRefShown(!refShown());
  $('[data-a="sound"]', tr).onclick = () => setSound(!soundOn);
  $('[data-a="full"]', tr).onclick = toggleFull;
  $('[data-a="more"]', tr).onclick = (e) => filmMenu(e.currentTarget);
  lastTc = "";
}
let lastTc = "";
function paintTc(t) {
  const el = $(".fv-tc"); if (!el) return;
  const of = (f) => (P?.duration ? ` <span>/ ${f(P.duration)}</span>` : "");
  const txt = tcFrames ? `${tsf(t)} f${Math.round(t * fps())}${of(tsf)}` : `${fmtT(t)}${of(fmtT)}`;
  if (txt !== lastTc) { el.innerHTML = txt; lastTc = txt; }
}
function togglePlay() { if (!vid) return; closeComposer(); vid.paused ? vid.play().catch(() => {}) : vid.pause(); }
function stepFrames(n) { if (!vid) return; vid.pause(); seekFilm(clamp(filmT() + n / fps(), 0, D() - 0.001)); }
function stepSeconds(n) { if (!vid) return; vid.pause(); seekFilm(clamp(filmT() + n, 0, D() - 0.001)); }
const SPEEDS = [0.25, 0.5, 1, 2];
function setSpeed(v) { speed = v; if (vid) vid.playbackRate = v; paintTransport(); paintControls(); }
function stepSpeed(d) { const i = SPEEDS.indexOf(speed); setSpeed(SPEEDS[clamp((i < 0 ? 2 : i) + d, 0, SPEEDS.length - 1)]); toast(speed === 1 ? "Normal speed" : `${speed}× speed`, 900); }
function setLoop(on) { loop = on; if (!on) loopSpan = null; paintTransport(); paintScenes(); paintControls(); }
function applySound() { if (vid) { vid.muted = !soundOn || stemsOn(); vid.volume = vol * vol; } stemGains(); }
/* Listen to one track (Controls > Listen): with every track as it is you hear the render's own mix; mute one, turn one
   down or hear one alone and the film's stems (sound.py's lanes) play instead, in step with the picture, through Web
   Audio. A film whose sound is one mixed track has none, and Controls says so. Only what you hear: nothing is written. */
const STEM_NAMES = { music: "Music", voice: "Voice", sfx: "Effects" };
let hear = {}, stemFor = "", actx = null, stemSrc = [], stemSched = null;
const stemBuf = new Map(), stemBus = {};
const stemLanes = () => { const ls = (SOUND?.lanes || []).filter((l) => (l.clips || []).length && STEM_NAMES[l.kind]); return ls.length === 1 && ls[0].id === "mix" ? [] : ls; };
const stemKinds = () => Object.keys(STEM_NAMES).filter((k) => stemLanes().some((l) => l.kind === k));
const heard = (k) => (hear[k] ||= { v: 1, m: false });
const stemsOn = () => stemKinds().some((k) => hear[k] && (hear[k].m || hear[k].v < 0.995));
const soloOf = () => { const on = stemKinds().filter((k) => !heard(k).m); return on.length === 1 && stemKinds().length > 1 ? on[0] : ""; };
function stemGains() {
  if (!actx) return;
  for (const [k, g] of Object.entries(stemBus)) { const x = heard(k); g.gain.value = stemsOn() && soundOn && !x.m ? x.v * x.v * vol * vol : 0; }
}
function stemStop() { for (const x of stemSrc) { try { x.stop(); } catch {} } stemSrc = []; stemSched = null; }
const stemLoad = (file) => { if (!stemBuf.has(file)) stemBuf.set(file, fetch(`${fileUrl(file)}?v=${encodeURIComponent(SOUND?.stamp || "")}`).then((r) => { if (!r.ok) throw new Error(file); return r.arrayBuffer(); }).then((b) => actx.decodeAudioData(b)).catch(() => { stemBuf.delete(file); return null; })); return stemBuf.get(file); };
async function stemPlay() {
  stemStop();
  if (!vid || vid.paused || !soundOn || !stemsOn()) return;
  actx ||= new (window.AudioContext || window.webkitAudioContext)();
  if (actx.state === "suspended") actx.resume();
  for (const k of stemKinds()) if (!stemBus[k]) { stemBus[k] = actx.createGain(); stemBus[k].connect(actx.destination); }
  stemGains();
  const my = {}; stemSched = my;
  const t0 = filmT(), jobs = [];
  for (const l of stemLanes()) for (const c of l.clips) if (c.file && !(c.dur != null && c.start + c.dur <= t0)) jobs.push(stemLoad(c.file).then((buf) => ({ buf, c, kind: l.kind })));
  const ready = await Promise.all(jobs);
  if (stemSched !== my || !vid || vid.paused) return;
  const rate = vid.playbackRate || 1, now = actx.currentTime + 0.03, tNow = filmT() + 0.03 * rate;
  for (const { buf, c, kind } of ready) {
    if (!buf) continue;
    const into = Math.max(0, tNow - c.start), dur = (c.dur || buf.duration - (c.offset || 0)) - into;
    if (dur <= 0) continue;
    const src = actx.createBufferSource(); src.buffer = buf; src.playbackRate.value = rate;
    const g = actx.createGain(); g.gain.value = c.gain ?? 1;
    src.connect(g); g.connect(stemBus[kind]);
    src.start(now + Math.max(0, (c.start - tNow) / rate), (c.offset || 0) + into, dur);
    stemSrc.push(src);
  }
  Object.assign(my, { ctx0: now, t0: tNow, rate });
}
function stemDrift(t) {   // the picture and the sound have their own clocks: start the stems again when they part
  const x = stemSched; if (!x?.ctx0 || !actx || !vid || vid.paused || actx.currentTime < x.ctx0 + 0.3) return;
  if (Math.abs(x.t0 + (actx.currentTime - x.ctx0) * x.rate - t) > 0.09) stemPlay();
}
function setHear(change) {
  change();
  if (stemsOn() && !soundOn) setSound(true);
  applySound(); stemPlay(); paintControls();
}
function hearOnly(kind) { setHear(() => { const only = soloOf() === kind; for (const k of stemKinds()) Object.assign(heard(k), { m: !only && k !== kind, ...(only ? { v: 1 } : {}) }); }); }
const hearAll = () => setHear(() => { hear = {}; });
function setSound(on) { soundOn = on; if (on && vol < 0.02) { vol = 1; store.set("cr.fvVol", vol); } applySound(); stemPlay(); paintTransport(); paintControls(); }
function applyRefSound() { const v = rvid; if (v) { v.muted = refMuted || !soundOn; v.volume = refVol * refVol; } }
function setInStep(on) { inStep = on; store.set("cr.fvInStep", on); paintControls(); toast(on ? "The reference plays in step with the scene" : "The reference plays at its own pace", 1400); }
/* how the reference plays against the scene picked: "Scene 2 is 1.8 s, the reference 2.0 s: it plays at 1.11×" */
function paceLine() {
  const s = BY_KEY[refKey], b = P?.beats[sel];
  if (!s || s.upload || s.end == null || !b || b.start == null) return "";
  const [a, e] = win(b), mine = e - a, rd = s.end - s.start; if (mine <= 0 || rd <= 0) return "";
  return inStep ? `Scene ${b.n} is ${mine.toFixed(1)} s, the reference ${rd.toFixed(1)} s: it plays at ${(rd / mine).toFixed(2)}×` : `Scene ${b.n} is ${mine.toFixed(1)} s, the reference ${rd.toFixed(1)} s, played at its own pace`;
}

/* ---------- tracks: a ruler, the notes, Scenes, Words, Music (read-only) ---------- */
let SOUND = null;
let trackRows = "";   // the tracks' own row heights, as last drawn
/* the sound map (sound.py, /api/sound/<slug>): tempo {bpm, beats, bars}, lanes [{kind: music|voice|sfx, clips, events}], cuts */
/* the music's grid: the bar and beat nearest a time, and how far off it is  */
function gridAt(t) {
  const g = SOUND?.tempo; if (!g?.beats?.length) return null;
  let i = 0; for (let j = 0; j < g.beats.length; j++) if (Math.abs(g.beats[j] - t) < Math.abs(g.beats[i] - t)) i = j;
  let bar = 0; for (const x of g.bars || []) if (x <= g.beats[i] + 1e-3) bar++;
  return { bar, beat: ((i - (g.phase || 0)) % 4 + 4) % 4 + 1, offset: t - g.beats[i] };
}
const placeLabel = (t) => { const g = gridAt(t); if (!g) return ""; const ms = Math.round(g.offset * 1000); return `bar ${g.bar} beat ${g.beat}${Math.abs(ms) > 8 ? ` ${ms > 0 ? "+" : ""}${ms} ms` : ""}`; };
const voiceOf = () => (SOUND?.lanes || []).filter((l) => l.kind === "voice").flatMap((l) => (l.clips || []).map((c) => ({ ...c, lane: l.id })));
const musicLane = () => (SOUND?.lanes || []).find((l) => l.kind === "music");
const effectsOf = () => (SOUND?.lanes || []).filter((l) => l.kind === "sfx" && !l.guess).flatMap((l) => l.events || []);
function cutsOf() {   // each cut into a scene against the nearest beat: from the engine when it says, else worked out here
  if (Array.isArray(SOUND?.cuts)) return SOUND.cuts;
  const beats = SOUND?.tempo?.beats || []; if (!beats.length || !P) return [];
  return P.beats.slice(1).filter((b) => b.start != null).map((b) => {
    const t = win(b)[0]; let near = beats[0];
    for (const x of beats) if (Math.abs(x - t) < Math.abs(near - t)) near = x;
    return { n: b.n, id: b.id, t, beat_t: near, off_ms: Math.round((t - near) * 1000) };
  });
}
function paintTracks() {
  const box = $(".fv-tracks"); if (!box || !filmIsUp()) return;
  if (zoomFor !== P.slug) { zoomFor = P.slug; zoom = 1; }
  const dur = D();
  const music = musicLane(), effects = effectsOf(), voice = voiceOf(), keep = $("#fv-trk-sc")?.scrollLeft || 0;
  box.classList.toggle("fx", !!effects.length); box.classList.toggle("vo", !!voice.length);
  const rows = `22px 14px 46px 38px 64px${voice.length ? " 22px" : ""}${effects.length ? " 22px" : ""}`;
  trackRows = rows;
  box.innerHTML = `<div class="fv-trk-l" style="grid-template-rows:${rows}"><span class="fv-hand">${byHand() ? ["undo", "redo"].map((k) => `<button class="icon-btn ghost sm sq" data-a="${k}" ${P.hand[k] ? "" : "disabled"} title="${esc(P.hand[k] ? `${k === "undo" ? "Undo your change to" : "Redo your change to"} ${P.hand[k]} (${KB.get(k === "undo" ? "fvUndo" : "fvRedo").map(KB.label)[0] || ""})` : `Nothing to ${k}. Words and scene lengths you change by hand can be undone`)}">${icon(k)}</button>`).join("") : ""}</span><span></span><span>${icon("clapperboard")}Scenes</span><span><b class="fv-aa" data-g="Aa" aria-hidden="true"></b>Words</span><span>${icon("audio-lines")}Music</span>${voice.length ? `<span>${icon("volume-2")}Voice</span>` : ""}${effects.length ? `<span>${icon("zap")}Effects</span>` : ""}</div>
    <div class="fv-trk-sc" id="fv-trk-sc" tabindex="0" role="region" aria-label="The film's tracks"><div class="fv-trk" id="fv-trk" style="width:${zoom * 100}%;grid-template-rows:${rows}">
      <div class="fv-ruler" id="fv-ruler" title="Click to go there. Drag across it to leave a note on that stretch. Shift-click copies the exact time"></div>
      <div class="fv-pinrow" id="fv-pinrow"></div>
      <div class="fv-row fv-scenes" id="fv-scenes"></div>
      <div class="fv-row fv-words" id="fv-words"></div>
      <div class="fv-row fv-music" id="fv-music"></div>
      ${voice.length ? `<div class="fv-row fv-vo" id="fv-vo"></div>` : ""}
      ${effects.length ? `<div class="fv-row fv-fx" id="fv-fx"></div>` : ""}
      <div class="fv-ph" id="fv-ph"></div>
    </div></div>${zoom > 1 ? `<button class="fv-fit" data-a="fit" title="Show the whole film on the tracks (${KB.get("tlFit").map(KB.label).join(" or ")}). Zoomed in ${zoom < 10 ? zoom.toFixed(1) : Math.round(zoom)}×">${icon("zoom-out")}Fit</button>` : ""}`;
  $('[data-a="fit"]', box)?.addEventListener("click", () => setZoom(1));
  for (const k of ["undo", "redo"]) $(`.fv-hand [data-a="${k}"]`, box)?.addEventListener("click", () => handBack(k === "redo"));
  // the ruler: a mark every second or five, labelled every five (or so)
  const view = dur / zoom, step = [0.1, 0.2, 0.5, 1, 2, 5, 10, 30, 60].find((x) => view / x <= 11) || 60, minor = step >= 5 ? (step === 5 ? 1 : step / 5) : step / 2;
  const lab = (t) => (step < 1 ? `${+t.toFixed(1)}s` : `${Math.round(t)}s`);
  let ticks = "";
  for (let t = 0, n = 0; t <= dur + 1e-6 && n < 4000; t = ++n * minor) { const M = Math.abs(t / step - Math.round(t / step)) < 1e-6; ticks += `<i class="${M ? "M" : ""}" style="left:${(t / dur) * 100}%">${M ? `<span>${lab(t)}</span>` : ""}</i>`; }
  $("#fv-ruler").innerHTML = ticks;
  paintScenes(); paintWords(); paintMusic(music, effects); paintPinRow(); paintMarks();
  const trk = $("#fv-trk"), sc = $("#fv-trk-sc");
  // zoom: ⌘-scroll or a pinch on the tracks, around the pointer
  sc.addEventListener("wheel", (e) => {
    if (!(e.metaKey || e.ctrlKey)) return;
    e.preventDefault();
    const r = trk.getBoundingClientRect();
    setZoom(zoom * Math.exp(-e.deltaY * (e.ctrlKey ? 0.01 : 0.004)), clamp((e.clientX - r.left) / r.width, 0, 1) * dur, e.clientX - sc.getBoundingClientRect().left);
  }, { passive: false });
  sc.scrollLeft = keep;
  const tAt = (x) => { const r = trk.getBoundingClientRect(); return clamp((x - r.left) / r.width, 0, 1) * dur; };
  // click or drag anywhere on the tracks to move the playhead; Shift-click copies the time there
  trk.onpointerdown = (e) => {
    if (e.button || e.target.closest(".fv-pin, .fv-cut, .fv-fxdot, .fv-clip-more, .fv-trim")) return;
    if (e.shiftKey) { copy(stamp(tAt(e.clientX)), "Copied the exact time. Paste it to any AI."); return; }
    closeComposer();
    const was = vid && !vid.paused; if (vid) vid.pause();
    if (e.target.closest("#fv-ruler") && vid) { rangeDrag(e, tAt, was); return; }
    scrubbing = true; trk.setPointerCapture(e.pointerId);
    const go = (ev) => { const t = tAt(ev.clientX); const i = beatAt(t); if (i >= 0 && i !== sel) select(i, { seek: false }); seekFilm(t); };
    go(e);
    const mv = (ev) => go(ev);
    const up = () => { scrubbing = false; trk.removeEventListener("pointermove", mv); trk.removeEventListener("pointerup", up); trk.removeEventListener("pointercancel", up); if (was && vid) vid.play().catch(() => {}); };
    trk.addEventListener("pointermove", mv); trk.addEventListener("pointerup", up); trk.addEventListener("pointercancel", up);
  };
}
/* Zoom the tracks: the film is the tracks' width times zoom. The moment under `at` (a time, and where it sits in view) stays put. */
function setZoom(z, at = null, atX = null) {
  if (!P) return;
  const sc = $("#fv-trk-sc"), dur = D(), view = sc ? sc.clientWidth : 0;
  const t = at ?? (sc ? ((sc.scrollLeft + view / 2) / (view * zoom)) * dur : 0), x = atX ?? view / 2;
  const next = clamp(+z || 1, 1, Math.max(1, Math.min(200, (dur * fps()) / 8)));
  if (Math.abs(next - zoom) < 0.001 && at == null) return;
  zoom = next <= 1.02 ? 1 : next;
  paintTracks();
  const sc2 = $("#fv-trk-sc"); if (sc2) sc2.scrollLeft = Math.max(0, (t / dur) * sc2.clientWidth * zoom - x);
}
function zoomToScene(b) {
  const [a, e] = win(b); if (a == null) return;
  const sc = $("#fv-trk-sc"); if (!sc) return;
  zoom = 1; setZoom(Math.min(40, D() / Math.max(0.5, (e - a) * 1.3)), a, 12);
}
/* drag across the ruler: a note on that stretch (a click there only moves the playhead) */
function rangeDrag(e, tAt, was) {
  const trk = $("#fv-trk"), t0 = tAt(e.clientX), x0 = e.clientX;
  let band = null, t1 = t0;
  trk.setPointerCapture(e.pointerId);
  const mv = (ev) => {
    t1 = tAt(ev.clientX);
    if (!band && Math.abs(ev.clientX - x0) < 5) return;
    if (!band) { band = h(`<div class="fv-band"></div>`); trk.append(band); }
    const a = Math.min(t0, t1), b = Math.max(t0, t1);
    band.style.left = `${(a / D()) * 100}%`; band.style.width = `${((b - a) / D()) * 100}%`;
    band.textContent = `${fmtT(a)} to ${fmtT(b)}`;
    seekFilm(t1);
  };
  const up = () => {
    trk.removeEventListener("pointermove", mv); trk.removeEventListener("pointerup", up); trk.removeEventListener("pointercancel", up);
    if (!band) { seekFilm(t0); const i = beatAt(t0); if (i >= 0 && i !== sel) select(i, { seek: false }); if (was) vid.play().catch(() => {}); return; }
    band.remove();
    const a = Math.min(t0, t1), b = Math.max(t0, t1);
    if (b - a < 1 / fps()) return;
    seekFilm(a); compose({ t: a, end: b });
  };
  trk.addEventListener("pointermove", mv); trk.addEventListener("pointerup", up); trk.addEventListener("pointercancel", up);
}
/* where a clip sits on a lane: its stretch of the film, less a pixel each side so neighbours stand apart */
const span = (a, e) => `left:calc(${(a / D()) * 100}% + 1px);width:calc(${((e - a) / D()) * 100}% - 2px)`;
/* a cut's scene that Blender is rendering (or stopped rendering): how far, and how long it has to go */
function rendering(b) {
  const r = isCut() && P.queue?.scenes?.[b.id];
  if (!r || !["rendering", "queued"].includes(r.state) || !["running", "stopped"].includes(P.queue.state)) return null;
  const stopped = P.queue.state === "stopped", pct = r.total ? Math.min(100, (100 * (r.done || 0)) / r.total) : 0;
  const left = r.eta > 3600 ? `${Math.floor(r.eta / 3600)} h ${Math.round((r.eta % 3600) / 60)} min` : r.eta > 60 ? `${Math.round(r.eta / 60)} min` : r.eta ? `${r.eta} s` : "";
  const title = r.state === "queued" ? (stopped ? "Waiting to render (the render stopped)" : "Waiting its turn to render")
    : `${stopped ? "Render stopped at" : "Rendering"} ${r.done || 0} of ${r.total || "?"} frames${r.spf ? `, ${r.spf} s a frame` : ""}${left && !stopped ? `, about ${left} left` : ""}${stopped ? ". Render again to go on from there" : ""}`;
  const short = r.state === "queued" ? (stopped ? "Waiting to render" : "Waiting its turn to render")
    : stopped ? `Stopped at ${r.done || 0} of ${r.total || "?"} frames · render again to go on`
    : `${r.done || 0} of ${r.total || "?"} frames · ${left ? `about ${left} left` : "timing the first frames"}`;
  return { pct, stopped, title, short, left };
}
/* a cut whose Blender scenes are rendering (or stopped part-way): one line under the picture, whatever is on screen */
function renderLine() {
  if (!isCut() || !P.queue || !["running", "stopped"].includes(P.queue.state)) return null;
  const ids = Object.keys(P.queue.scenes || {});
  const id = ids.find((k) => P.queue.scenes[k].state === "rendering") || ids.find((k) => P.queue.scenes[k].state === "queued");
  if (!id) return null;
  const r = P.queue.scenes[id], b = P.beats.find((x) => x.id === id), stopped = P.queue.state === "stopped";
  const more = ids.filter((k) => k !== id && P.queue.scenes[k].state === "queued").length;
  const left = r.eta > 3600 ? `${Math.floor(r.eta / 3600)} h ${Math.round((r.eta % 3600) / 60)} min` : r.eta > 60 ? `${Math.round(r.eta / 60)} min` : r.eta ? `${r.eta} s` : "";
  const name = b?.title || id;
  const pct = r.total ? Math.min(100, (100 * (r.done || 0)) / r.total) : 0;
  const text = stopped ? `Render stopped · ${name}` : `Rendering ${name}`;
  const after = stopped ? "" : left ? `${left} left` : r.state === "rendering" ? "timing it" : "";
  return { id, i: b ? P.beats.indexOf(b) : -1, stopped, text, after, pct, title: `${rendering(b)?.title || text}${more ? `. Then ${more} more scene${more > 1 ? "s" : ""}` : ""}. Click to go to the scene` };
}
function paintScenes() {
  const row = $("#fv-scenes"); if (!row || !filmIsUp()) return;
  const dur = D();
  row.innerHTML = P.beats.filter((b) => b.start != null).map((b) => {
    const [a, e] = win(b), i = P.beats.indexOf(b), w = ((e - a) / dur) * 100, nar = w < 5;
    const refs = (b.refs || []).map((k) => BY_KEY[k]).filter(Boolean);
    const refT = refs.length ? `Borrows ${refs.map((s) => `${FILMS[s.film]?.title || s.film}, scene ${+((s.id || "").replace(/\D/g, "")) || s.id}`).join(" and ")}` : "";
    const q = rendering(b);
    const facts = [building(b) ? `${SP.Ai} is building this scene` : "", isNew(b) ? "Changed since you last watched it. Play it to clear this." : "", locked(b) ? `Locked: ${SP.ai} asks before changing this scene.` : "", refT,
      b.gap ? `No take yet${b.prompt ? `: ${b.prompt}` : ""}` : "", isCut() && !b.gap ? `Plays take ${b.take}${b.takes > 1 ? ` of ${b.takes}` : ""}` : "", q ? q.title : ""].filter(Boolean);
    return `<div class="fv-clip ${i === sel ? "sel" : ""} ${locked(b) ? "locked" : ""} ${loop && i === sel ? "looping" : ""} ${nar ? "nar" : ""} ${b.gap ? "gap" : ""}" data-i="${i}" style="${span(a, e)}" title="${esc(`${b.n}. ${shown(b.title)}, ${tsf(a)} to ${tsf(e)}${facts.length ? `\n${facts.join("\n")}` : ""}`)}">
      ${building(b) ? `<i class="fv-wip"></i>` : ""}${q ? `<i class="fv-prog ${q.stopped ? "stopped" : ""}" style="width:${q.pct}%"></i>` : ""}${locked(b) ? icon("lock") : ""}<span class="fv-n ${isNew(b) ? "new" : ""}">${b.n}</span><span class="fv-nm">${esc(shown(b.title))}</span>${refs.length ? `<span class="fv-borrow ${refs.length > 1 ? "two" : ""}">${icon("git-compare")}</span>` : ""}
      ${nar ? "" : `<button class="fv-clip-more" title="More for this scene: note, loop, what it borrows, lock">${icon("ellipsis")}</button>`}${byHand() && R?.live && b.timed && !locked(b) ? `<i class="fv-trim" role="separator" aria-orientation="vertical" aria-label="Scene ${b.n}'s end: drag to change how long it lasts (${secs(b.dur)} now). Its length in seconds is in Words" title="Drag to change how long scene ${b.n} lasts (${secs(b.dur)} now). The scenes after it move with it"></i>` : ""}</div>`;
  }).join("");
  row.querySelectorAll(".fv-clip").forEach((c) => {
    const b = P.beats[+c.dataset.i];
    $(".fv-trim", c)?.addEventListener("pointerdown", (e) => trimDrag(e, c, b));
    c.oncontextmenu = (e) => { e.preventDefault(); sceneMenu(c, b); };
    $(".fv-clip-more", c)?.addEventListener("click", (e) => { e.stopPropagation(); sceneMenu(e.currentTarget, b); });
    c.ondblclick = () => select(+c.dataset.i, { seek: true, play: true });
  });
}
function paintWords() {
  const row = $("#fv-words"); if (!row || !filmIsUp()) return;
  const dur = D();
  row.innerHTML = P.beats.filter((b) => b.start != null).map((b) => {
    const [a, e] = win(b), w = ((e - a) / dur) * 100, words = shown(scriptCopy(b));
    return `<div class="fv-cell ${words ? "" : "none"} ${w < 4 ? "nar" : ""} ${P.beats.indexOf(b) === sel ? "sel" : ""}" data-i="${P.beats.indexOf(b)}" style="${span(a, e)}" title="${esc(words ? `Scene ${b.n}: ${words}\nDouble-click to change the words` : `Scene ${b.n} has no words on screen. Double-click to add some`)}">${esc(words)}</div>`;
  }).join("");
  row.querySelectorAll(".fv-cell").forEach((c) => (c.ondblclick = () => { if (+c.dataset.i !== sel) select(+c.dataset.i, { seek: true }); fold === "words" ? paintFold() : setFold("words"); setTimeout(() => $(`.fv-w.open textarea`)?.focus(), 30); }));
}
function paintMusic(music, effects) {
  const row = $("#fv-music"); if (!row || !filmIsUp()) return;
  const dur = D(), beats = SOUND?.tempo?.beats || [], bars = new Set((SOUND?.tempo?.bars || []).map((x) => +(+x).toFixed(3)));
  const nm = music?.clips?.[0]?.name || "", name = nm && !/\.(mp4|mov|webm|m4v)$/i.test(nm) && nm !== music?.label ? nm : "";
  const cuts = cutsOf(), bpm = SOUND?.tempo?.bpm;
  const pk = music?.peaks?.length ? music.peaks : null;
  if (!music && !beats.length && noSound()) { row.innerHTML = `<div class="fv-music-none">${soundLine()}</div>`; bindSoundLine(row); }
  else if (!music && !beats.length) { row.innerHTML = `<div class="fv-music-none" title="${SOUND ? "No music in this film yet" : "The sound check runs once the film has sound"}">${SOUND ? "No music yet" : ""}</div>`; }
  else {
    // the bed: its name over its waveform (the beats, when there is no waveform to draw)
    row.innerHTML = `<div class="fv-bed" title="${esc(`The music${name ? `: ${name}` : ""}${bpm ? `, ${Math.round(bpm)} bpm` : ""}. Double-click for the Music panel`)}"><span>${esc(name || "Music")}</span>
      ${pk ? `<canvas class="fv-wave"></canvas>` : beats.map((t) => `<i class="fv-beat ${bars.has(+(+t).toFixed(3)) ? "bar" : ""}" style="left:${(t / dur) * 100}%"></i>`).join("")}</div>
      ${cuts.map((c) => { const off = Math.round(c.off_ms ?? 0), miss = Math.abs(off) > 80, on = Math.abs(off) <= 35;
        return `<button class="fv-cut ${miss ? "miss" : ""}" style="left:${(c.t / dur) * 100}%" data-t="${c.t}" title="${esc(`Cut into scene ${c.n}, ${tsf(c.t)}: ${on ? "on the beat" : `${Math.abs(off)} ms ${off > 0 ? "after" : "before"} the beat`}${miss ? ". More than 80 ms reads as a miss" : ""}`)}"></button>`; }).join("")}`;
    row.querySelectorAll(".fv-cut").forEach((c, i) => (c.onclick = (e) => { e.stopPropagation(); if (vid) { vid.pause(); seekFilm(+c.dataset.t); } soundMenu(c, { kind: "cut", cut: cuts[i], t: +c.dataset.t }); }));
    $(".fv-bed", row).ondblclick = () => setFold("music");
    const cv = $(".fv-wave", row); if (cv) requestAnimationFrame(() => wave(cv, pk, SOUND?.peak_rate || 50, dur));
  }
  const vo = $("#fv-vo");
  if (vo) {
    vo.innerHTML = voiceOf().map((c) => { const a = +c.start || 0, e = a + (+c.dur || 1); return `<button class="fv-vclip" style="${span(a, Math.min(e, dur))}" data-t="${a}" title="${esc(`${c.name || "Voice"}, ${tsf(a)} to ${tsf(e)}`)}"><span>${esc(c.name || "Voice")}</span></button>`; }).join("");
    vo.querySelectorAll(".fv-vclip").forEach((d) => (d.onclick = (e) => { e.stopPropagation(); if (vid) { vid.pause(); seekFilm(+d.dataset.t); } }));
  }
  const fx = $("#fv-fx");
  if (fx) {
    fx.innerHTML = effects.map((x) => { const t = +(x.t ?? 0); return `<button class="fv-fxdot" style="left:${(t / dur) * 100}%" data-t="${t}" title="${esc(`${x.name || "A sound effect"}, ${tsf(t)}${x.grid?.bar ? `, bar ${x.grid.bar}` : ""}`)}"></button>`; }).join("");
    fx.querySelectorAll(".fv-fxdot").forEach((d, i) => (d.onclick = (e) => { e.stopPropagation(); if (vid) { seekFilm(Math.max(0, +d.dataset.t - 0.5)); vid.play().catch(() => {}); } soundMenu(d, { kind: "sfx", ev: effects[i], t: +d.dataset.t }); }));
  }
}
/* the music's waveform: bars two pixels wide, a pixel apart, each the loudest peak under it */
function wave(c, pk, rate, dur) {
  const r = c.getBoundingClientRect(); if (!r.width) return;
  const dpr = devicePixelRatio || 1; c.width = Math.round(r.width * dpr); c.height = Math.round(r.height * dpr);
  const g = c.getContext("2d"), W = c.width, H = c.height, bw = 2 * dpr, step = 3 * dpr, per = (dur * rate) / W;
  g.clearRect(0, 0, W, H); g.fillStyle = getComputedStyle(c).color;
  for (let x = 0; x < W; x += step) {
    const a = Math.floor(x * per), b = Math.max(a + 1, Math.ceil((x + step) * per));
    let m = 0; for (let i = a; i < b && i < pk.length; i++) m = Math.max(m, pk[i]);
    const hh = Math.max(dpr, (m / 100) ** 1.6 * H);
    g.fillRect(x, (H - hh) / 2, bw, hh);
  }
}
/* Sound notes (the film's sound.json store: SFX, Music, Voice, Mix): a menu on a cut or an effect, and a small box to write one */
const soundNotes = () => Object.entries(P?.sound_notes || {}).filter(([, v]) => v.note);
async function saveSoundNote(id, body) {
  try { P.sound_notes = await call(`${prodUrl(P.slug)}/sound/${encodeURIComponent(id)}`, { method: "PATCH", body: JSON.stringify(body) }); paintTracks(); paintNotes(); toast(body.note || body.done ? "Saved to the film's notes" : "Note removed", 1800, null, "done"); }
  catch (e) { toast(`Couldn't save: ${e.message}`); }
}
function soundNoteBox(anchor, { id, kind, label, start, end, ref, prefill = "" }) {
  document.querySelector(".fv-pop")?.remove();
  const had = (P.sound_notes || {})[id]?.note || "";
  const pop = h(`<div class="fv-pop" role="dialog"><h3>${esc(label)} <span class="dim">${tsf(start)}${end > start ? ` to ${tsf(end)}` : ""}</span></h3>
    <textarea rows="3" placeholder="What should change here? (cut a bar, softer, move it onto the beat, swap the sound)">${esc(had || prefill)}</textarea>
    <div class="fv-pop-foot"><button class="linkish" data-a="x">Cancel</button><span class="spacer"></span>${had ? `<button class="linkish" data-a="rm">Remove</button>` : ""}<button class="icon-btn sm primary" data-a="save">Save note</button></div></div>`);
  document.body.append(pop);
  const r = anchor.getBoundingClientRect();
  pop.style.left = `${clamp(r.left - 40, 8, innerWidth - pop.offsetWidth - 8)}px`; pop.style.top = `${clamp(r.top - pop.offsetHeight - 8, 8, innerHeight - pop.offsetHeight - 8)}px`;
  const ta = $("textarea", pop); ta.focus(); ta.setSelectionRange(ta.value.length, ta.value.length);
  const shut = async (save) => { pop.remove(); await save?.(); window.CR?.settle?.(); };   // (a change to the project waited for it)
  $('[data-a="x"]', pop).onclick = () => shut();
  $('[data-a="rm"]', pop)?.addEventListener("click", () => { shut(() => saveSoundNote(id, { kind, label, start, end, ref, note: "" })); });
  $('[data-a="save"]', pop).onclick = () => { const v = ta.value.trim(); shut(() => saveSoundNote(id, { kind, label, start: +start.toFixed(3), end: +end.toFixed(3), ref, note: v })); };
  ta.addEventListener("keydown", (e) => { if (e.key === "Escape") shut(); else if (e.key === "Enter" && (e.metaKey || e.ctrlKey)) $('[data-a="save"]', pop).click(); e.stopPropagation(); });
}
function soundMenu(anchor, w) {
  const cut = w.kind === "cut", ev = w.ev;
  const label = cut ? `the cut into scene ${w.cut?.n}` : `${ev?.name || "sound effect"}`;
  const id = cut ? `music-${Math.round(w.t * 1000)}-${Math.round(w.t * 1000) + 1}` : `sfx-${ev?.id}`;
  const end = cut ? w.t : +(ev?.t ?? w.t) + (+ev?.dur || 0);
  const box = (prefill) => { const r = anchor.getBoundingClientRect(); soundNoteBox({ getBoundingClientRect: () => r }, { id, kind: cut ? "music" : "sfx", label: cut ? `Cut into scene ${w.cut?.n}` : label, start: w.t, end, ref: cut ? "music" : ev?.id, prefill }); };
  const off = w.cut?.off_ms;
  menu(anchor, [
    { value: "note", html: `${icon("message-square-plus")}<span class="lbl">Note on ${esc(cut ? "this cut" : "this sound")}</span>` },
    ...(cut && off != null && Math.abs(off) > 35 ? [{ value: "beat", html: `${icon("audio-lines")}<span class="lbl">Put it on the beat <span class="dim">${Math.abs(Math.round(off))} ms ${off > 0 ? "after" : "before"}</span></span>` }] : []),
    { value: "time", html: `${icon("copy")}<span class="lbl">Copy the exact time</span>` },
  ], (v) => {
    if (v === "note") box("");
    else if (v === "beat") box(`Put the cut into scene ${w.cut?.n} on the beat (it is ${Math.abs(Math.round(off))} ms ${off > 0 ? "after" : "before"} it): move the picture cut, or trim or stretch the music to meet it.`);
    else copy(stamp(w.t), "Copied the exact time. Paste it to any AI.");
  });
}
let soundFor = "", soundWhy = null;   // soundWhy: {slug, why} when a film's sound couldn't be analysed
const noSound = () => !SOUND && soundWhy?.slug === P?.slug;
const soundLine = () => `<span class="fv-nosound" title="${esc(`This film's sound couldn't be analysed. ${soundWhy.why}`)}">Sound not analysed: ${esc(soundWhy.why)}</span><button class="linkish" data-a="sound-again" title="Analyse this film's sound again">Try again</button>`;
const bindSoundLine = (el) => { const b = $('[data-a="sound-again"]', el); b.onpointerdown = (e) => e.stopPropagation();   // (or the tracks take the press, to move the playhead)
  b.onclick = (e) => { e.stopPropagation(); soundFor = null; loadSound(); paintSound(); }; };
const paintSound = () => { paintTracks(); paintControls(); if (fold === "music") paintFold(); };
async function loadSound() {   // once per film opened: the analysis is cached by what the sound is made of (sound.py)
  const slug = P.slug; if (stemFor !== slug) { stemFor = slug; hear = {}; stemStop(); } if (soundFor === slug) return; soundFor = slug; SOUND = null; soundWhy = null;
  try { const j = await call(`/api/sound/${encodeURIComponent(slug)}`); if (P?.slug === slug) { SOUND = j; paintSound(); } }
  catch (e) { if (P?.slug === slug) { soundWhy = { slug, why: `${e.message.replace(/\.$/, "")}.` }; paintSound(); } }
}
/* notes as pins above the scenes: solid while waiting to send, hollow while with the AI; done ones only while Notes shows Done */
function paintPinRow() {
  const row = $("#fv-pinrow"); if (!row || !filmIsUp()) return;
  const dur = D(), showDone = fold === "notes" && notesTab === "done";
  row.innerHTML = pins().filter((x) => !isDone(x) || showDone).map((x) => {
    const st = noteState(x), n = noteN(x);
    const style = x.end != null ? `left:${(x.t / dur) * 100}%;width:${((x.end - x.t) / dur) * 100}%` : `left:${(x.t / dur) * 100}%`;
    return `<button class="fv-pin ${st} ${x.end != null ? "range" : ""}" data-id="${esc(x.id)}" style="${style}" title="${esc(`Note ${n}, ${STATE_WORDS[st].toLowerCase()}: ${x.note}`)}"></button>`;
  }).join("");
  row.querySelectorAll(".fv-pin").forEach((p) => (p.onclick = (e) => { e.stopPropagation(); goNote(pins().find((x) => x.id === p.dataset.id)); }));
  paintSpots();
}
/* a note's spot on the picture, while the playhead is at its moment (or it is the one picked) */
let pickedNote = null;
function paintSpots(t = filmT()) {
  const box = $(".fv-spots"); if (!box) return;
  const near = pins().filter((x) => !isDone(x) && x.x != null && (x.id === pickedNote || Math.abs(t - x.t) < 0.6 || (x.end != null && t >= x.t && t <= x.end)));
  const key = near.map((x) => x.id + noteState(x)).join(",");
  if (box.dataset.k === key) return;
  box.dataset.k = key;
  box.innerHTML = near.map((x) => `<span class="fv-spot ${noteState(x)}" style="left:${x.x * 100}%;top:${x.y * 100}%" title="${esc(`Note ${noteN(x)}: ${x.note}`)}">${noteN(x)}</span>`).join("");
}
function goNote(x) {
  if (!x) return;
  pickedNote = x.id;
  const i = P.beats.findIndex((b) => b.id === x.beat);
  if (i >= 0 && i !== sel) select(i, { seek: false });
  if (vid) { vid.pause(); seekFilm(x.t); }
  document.querySelectorAll(".fv-note").forEach((el) => el.classList.toggle("sel", el.dataset.id === x.id));
  paintSpots(x.t);
}

/* a plug-in's marks (SP.filmMarks, filmmarks.js): a row each under the notes, and their spots on the picture */
const askMarks = (one) => window.FilmMarks.ask(current(), D(), one);
function paintMarks() {
  const trk = $("#fv-trk"), pins = $("#fv-pinrow"); if (!trk || !pins || !filmIsUp()) return;
  window.FilmMarks.lanes({ trk, pins, labels: trk.closest(".fv-tracks").querySelector(".fv-trk-l"), under: $(".fv-under"), rows: trackRows, dur: D(), go: goMark });
  paintMarkSpots();
}
function paintMarkSpots(t = filmT()) {
  const box = $(".fv-film .fv-spots"); if (box) window.FilmMarks.spots(box.parentElement, box, vid && R ? t : null, goMark);
}
function goMark(s, m) {
  const t = Math.min(m.t, Math.max(0, D() - 1 / fps()));   // (not the very end, where the film goes back to its start)
  if (vid) vid.pause();
  const i = beatAt(t);
  if (i >= 0 && i !== sel) select(i, { seek: false });
  if (vid) seekFilm(t);
  window.FilmMarks.open(s, m);
}
window.FilmMarks.changed = (s, again) => { if (!filmIsUp()) return; if (again) askMarks(s); paintMarks(); };

/* ---------- selecting a scene: the reference follows it ---------- */
function select(i, { seek = true, play = false } = {}) {
  if (!P || !P.beats[i]) return;
  const b = P.beats[i], changed = i !== sel || !rvid;
  sel = i; remember();
  document.querySelectorAll(".fv-clip").forEach((c) => { c.classList.toggle("sel", +c.dataset.i === i); c.classList.toggle("looping", loop && +c.dataset.i === i); });
  document.querySelectorAll(".fv-cell").forEach((c) => c.classList.toggle("sel", +c.dataset.i === i));
  if (changed || !$("#fv-refscreen")?.childElementCount) paneFor(b, null);
  if (seek && vid && covered(b)) { seekFilm(win(b)[0]); if (play) vid.play().catch(() => {}); }
  else if (seek && vid && R && !R.live && b.start != null) {   // this version lacks the scene: the newest one that has it
    const has = (r) => { const w = r.beats?.[b.id], sp = r.span || [0, Infinity]; return w && w[0] >= sp[0] - 0.01 && w[1] <= sp[1] + 0.01; };
    const r2 = P.renders.find(has);
    if (r2) { playRender(r2, () => win(b)[0], play); }
  }
  SP.context.set("film", here);
  document.dispatchEvent(new CustomEvent("sp:film-scene", { detail: sceneOut(b) }));
  if (fold === "versions" || (fold === "words" && changed && !document.activeElement?.closest?.(".fv-fold textarea"))) paintFold();
}
function stepScene(d) {
  const i = clamp(Math.max(0, P.beats.indexOf(onScreen())) + d, 0, P.beats.length - 1);
  select(i, { seek: true, play: vid && !vid.paused });
}

/* ---------- every frame: the playhead, the scene under it, the reference in step ---------- */
let seenRun = { i: -1, from: 0 };
function tick() {
  raf = requestAnimationFrame(tick);
  if (!filmIsUp()) return;
  const t = filmT();
  if (vid && R) {
    const b = P.beats[sel];
    if (!scrubbing && loop && loopSpan && !vid.paused) { const [a, e] = loopSpan; if (t >= e - 0.02 || t < a - 0.25) seekFilm(a); }
    else if (!scrubbing && loop && b && covered(b) && !vid.paused) { const [a, e] = win(b); if (t >= e - 0.02 || t < a - 0.25) seekFilm(a); }
    if (vid.ended && !loop) { seekFilm(0); }
    const i = beatAt(t);
    if (i !== nowIdx) {
      nowIdx = i;
      paintNow();
      document.querySelectorAll(".fv-clip").forEach((c) => c.classList.toggle("now", +c.dataset.i === i));
      if (!loop && !scrubbing && i >= 0 && i !== sel) select(i, { seek: false });
      seenRun = { i, from: t };
    }
    // New since you looked: cleared once the playhead has run through most of the scene
    const nb = P.beats[i];
    if (nb && !vid.paused && isNew(nb)) { const [a, e] = win(nb); if (t - Math.max(a, seenRun.from) > 0.8 * (e - a)) markSeen(nb); }
    paintTc(t);
    const ph = $("#fv-ph"); if (ph) ph.style.left = `${(t / D()) * 100}%`;
    if (zoom > 1 && !scrubbing && !vid.paused) { const sc = $("#fv-trk-sc"); if (sc) { const x = (t / D()) * sc.clientWidth * zoom; if (x < sc.scrollLeft + 20 || x > sc.scrollLeft + sc.clientWidth - 40) sc.scrollLeft = Math.max(0, x - sc.clientWidth * 0.2); } }
    paintSpots(t); paintMarkSpots(t);
    stemDrift(t);
  }
  if (paneMode === "before") driveBefore(t); else driveRef(t);
  paintControlsTime(t);
}
function driveRef(t) {
  const s = BY_KEY[refKey], b = P.beats[sel];
  if (!rvid || !s || !b || rvid.readyState < 1 || $(".fv-ref")?.hidden) { if (rvid && !rvid.paused && $(".fv-ref")?.hidden) rvid.pause(); return; }
  const playing = vid && !vid.paused;
  if (inStep && vid && b.start != null) {
    const [a, e] = win(b), rd = s.end - s.start, rate = rd / Math.max(0.05, e - a);
    const target = s.start + clamp(t - a, 0, e - a) * rate;
    const base = clamp(rate * speed, 0.0625, 16), drift = target - rvid.currentTime;
    // catch up by running a little faster or slower, not by seeking (a seek every moment starves the film's sound)
    if (!playing) { rvid.playbackRate = base; if (Math.abs(drift) > 0.02 && !rvid.seeking) try { rvid.currentTime = target; } catch {} }
    else if (Math.abs(drift) > 0.75) { rvid.playbackRate = base; if (!rvid.seeking) try { rvid.currentTime = target; } catch {} }
    else { const want = clamp(base * (1 + Math.round(clamp(drift, -0.4, 0.4) * 10) / 10), 0.0625, 16); if (Math.abs(rvid.playbackRate - want) > 1e-3) rvid.playbackRate = want; }
  } else {
    rvid.playbackRate = speed;
    if (rvid.currentTime >= s.end - 0.03 || rvid.currentTime < s.start - 0.25) try { rvid.currentTime = s.start; } catch {}
  }
  if (playing && rvid.paused) rvid.play().catch(() => {});
  else if (!playing && !rvid.paused && vid) rvid.pause();
}
// Before: the same moment of the same scene in the older render
function driveBefore(t) {
  if (!bvid || !B || bvid.readyState < 1) return;
  const b = P.beats[beatAt(t)];
  const w1 = b && R?.beats?.[b.id], w2 = b && B.beats?.[b.id];
  const bt = w1 && w2 && w1[1] > w1[0] ? w2[0] + ((t - w1[0]) / (w1[1] - w1[0])) * (w2[1] - w2[0]) : b && w2 ? w2[0] + (t - win(b)[0]) : t;
  const playing = vid && !vid.paused, want = bt - (B.offset || 0);
  bvid.playbackRate = speed;
  if (Math.abs(bvid.currentTime - want) > (playing ? 0.12 : 0.02)) try { bvid.currentTime = Math.max(0, want); } catch {}
  if (playing && bvid.paused) bvid.play().catch(() => {}); else if (!playing && !bvid.paused) bvid.pause();
}

/* ---------- the rail and its foldouts ---------- */
const OWN_FOLDS = [
  { id: "words", label: "Words", glyph: "Aa", title: "The words on screen, scene by scene: change them here" },
  { id: "assets", label: "Assets", icon: "images", title: "The pictures, clips and logos this film uses, and what you can add" },
  { id: "music", label: "Music", icon: "audio-lines", title: "The film's music, and your own music and sound effects to add (drop them anywhere on the film screen)" },
  { id: "profile", label: "Profile", icon: "palette", title: "The look this film is made in: its logo, colours, type and the rules it learned" },
  { sep: true },
  { id: "notes", label: "Notes", icon: "message-square", title: "Every note on this film: what is open, and what was done in which version" },
  { id: "versions", label: "Versions", icon: "history", title: "Every version of the film and of each scene, and what changed in it" },
  { id: "controls", label: "Controls", icon: "sliders", title: "How you watch: speed, loop, steps, the reference and what you hear" },
];
function FOLDS() {   // the screen's own, with a plug-in's placed after the one it names
  const out = OWN_FOLDS.slice();
  for (const f of SP.filmFoldouts()) {
    const i = out.findIndex((x) => x.id === f.after);
    out.splice(i < 0 ? out.findIndex((x) => x.id === "profile") + 1 : i + 1, 0, { ...f, plugin: true });
  }
  return out;
}
function paintRail() {
  const rail = $(".fv-rail"); if (!rail || !filmIsUp()) return;
  const dotNotes = pins().some((x) => !isDone(x) && (x.replies || []).length && (x.replies[x.replies.length - 1].at || "") > (store.get(`cr.fvNotesSeen.${P.slug}`, "") || ""));
  const nOpen = openNotes().length;
  const tip = (f) => f.id !== "notes" ? f.title || f.label : `${f.title}${nOpen ? `. ${nOpen} open` : ""}${dotNotes ? `, with a new answer from ${SP.ai}` : ""}`;
  rail.innerHTML = FOLDS().map((f) => f.sep ? `<i class="fv-rail-sep"></i>` : `<button class="${fold === f.id ? "on" : ""}" data-f="${esc(f.id)}" title="${esc(tip(f))}">${f.glyph ? `<b class="fv-aa" data-g="${esc(f.glyph)}" aria-hidden="true"></b>` : f.icon ? icon(f.icon) : ""}<span>${esc(f.label)}</span>${f.id === "notes" && nOpen ? `<em class="fv-count ${dotNotes ? "new" : ""}">${nOpen > 99 ? "99+" : nOpen}</em>` : f.id === "notes" && dotNotes ? `<em class="fv-dot"></em>` : ""}</button>`).join("");
  rail.querySelectorAll("button[data-f]").forEach((b) => (b.onclick = () => setFold(fold === b.dataset.f ? null : b.dataset.f)));
  if (window.Explain) { const q = window.Explain.button("build-film"); rail.append(q); window.Explain.first(q); }
}
let foldStop = null;
function setFold(id, save = true) {
  stopPreview();
  if (foldStop) { try { foldStop(); } catch (e) { console.error(e); } foldStop = null; }
  fold = id && FOLDS().some((f) => f.id === id) ? id : null;
  const el = $(".fv-fold"); if (!el) return;
  el.hidden = !fold;
  $(".fscreen")?.classList.toggle("fold-on", !!fold);
  if (save) remember();
  paintRail();
  if (fold) paintFold();
  if (fold === "notes") store.set(`cr.fvNotesSeen.${P.slug}`, new Date().toISOString());
  paintPinRow();
}
function paintFold() {
  const f = FOLDS().find((x) => x.id === fold); if (!f || !filmIsUp()) return;
  $(".fv-fold-head h2").innerHTML = `${esc(f.label)}${f.id === "notes" && openNotes().length ? ` <span class="fv-fold-n" title="Notes no one has dealt with yet">${openNotes().length} open</span>` : ""}`;
  document.querySelector(".fv-fold-head .fv-fold-extra")?.remove();
  const body = $(".fv-fold-body"); body.innerHTML = ""; body.dataset.f = f.id;
  if (f.plugin) { try { f.render(body, current()); foldStop = f.stop || null; } catch (e) { console.error(e); body.innerHTML = `<div class="dim">${esc(f.label)} couldn't be shown: ${esc(e.message || e)}</div>`; } return; }
  const own = { words: foldWords, assets: foldAssets, music: foldMusic, profile: foldProfile, notes: foldNotes, versions: foldVersions, controls: foldControls };
  if (Object.hasOwn(own, fold)) own[fold](body);
}

/* Words: each scene's words on screen, and what is spoken over it, edited in place. Saved to the film's plan
   (storyboard.json or review.json), where the AI reads it; the film shows its own words until the AI changes it. */
const spokenText = (b) => (b.spoken || []).map((x) => x.text).join(" / ");
const scriptCopy = (b) => (byHand() && (b.shows || b.in_film)) || b.copy || b.in_film || b.board?.copy || "";
const scriptVo = (b) => b.vo || spokenText(b) || b.board?.vo || "";
/* a plan's words as they read on screen: without the marks for the accent colour (*so*) and the box ([so]) */
const shown = (x) => (P?.spec ? String(x || "").replace(/\*([^*\n]+)\*|\[([^[\]\n]+)\]/g, "$1$2") : x || "");
const norm = (x) => String(x || "").toLowerCase().replace(/[\u2019']/g, "'").replace(/[^a-z0-9']+/g, " ").trim();
function foldWords(body) {   // every scene a line (its number, its words, its name, when); the scene picked opens with its fields
  const voiced = P.beats.some((b) => b.vo || (b.spoken || []).length || b.board?.vo);
  const hand = byHand(), list = h(`<div class="fv-wl"></div>`);
  P.beats.forEach((b, i) => {
    const cap = 80, words = scriptCopy(b), at = b.start != null ? fmtT(win(b)[0]) : "";
    if (i !== sel) {
      const row = h(`<div class="fv-w" data-i="${i}" title="Scene ${b.n}: ${esc(shown(b.title))}. Click to change its words"><div class="fv-w-h"><span class="fv-w-k">${b.n}</span><span class="fv-w-t ${words ? "" : "none"}">${esc(shown(words) || "No words")}</span><span class="fv-w-m"><span class="fv-w-nm">${esc(shown(b.title))}</span><span class="tc">${at}</span></span></div></div>`);
      row.onclick = () => select(i, { seek: true });
      list.append(row); return;
    }
    const el = h(`<div class="fv-w open" data-i="${i}" data-scene="${esc(b.id)}"><div class="fv-w-h"><span class="fv-w-k">${b.n}</span><span class="fv-w-t" title="Scene ${b.n}: ${esc(shown(b.title))}">${esc(shown(b.title))}</span>${locked(b) ? icon("lock") : ""}<span class="fv-w-m"><span class="tc">${at}</span></span></div>
      ${hand && (P.spec || b.fields?.length) ? handFields(b) : `<label class="fv-field"><span class="fv-field-top"><span>${hand ? "On screen, as a note" : "On screen"}</span><span class="fv-w-n" title="Characters, of about ${cap} that read well">${words.length}/${cap}</span></span><textarea rows="1" maxlength="240" data-f="copy" placeholder="The words on screen" title="The words on screen in scene ${b.n}">${esc(words)}</textarea><span class="fv-w-was" data-was="copy"></span></label>${hand ? handLength(b) : ""}`}
      ${voiced ? `<label class="fv-field"><span class="fv-field-top"><span>Spoken</span></span><textarea rows="1" maxlength="600" data-f="vo" placeholder="Nothing spoken" title="What is spoken over scene ${b.n}">${esc(scriptVo(b))}</textarea><span class="fv-w-was" data-was="vo"></span></label>` : ""}</div>`);
    const n = $(".fv-w-n", el);
    n?.classList.toggle("over", words.length > cap);
    if (hand) bindHand(el, b);
    const paintWas = () => {
      const c = $('[data-was="copy"]', el), v = $('[data-was="vo"]', el);
      if (c) c.textContent = b.copy && b.in_film && norm(b.copy) !== norm(b.in_film) ? `In the film: ${b.in_film}` : "";
      if (v) v.textContent = b.vo && norm(b.vo) !== norm(spokenText(b)) ? ((b.spoken || []).length ? `Recorded: ${spokenText(b)}` : "Not recorded yet") : "";
    };
    paintWas();
    el.querySelectorAll("textarea[data-f]").forEach((ta) => {
      let t1;
      ta.oninput = () => {
        if (ta.dataset.f === "copy") { n.textContent = `${ta.value.length}/${cap}`; n.classList.toggle("over", ta.value.length > cap); }
        clearTimeout(t1);
        t1 = setTimeout(async () => {
          const f = ta.dataset.f, v = ta.value.trim();
          // the film's own words, unchanged, are not an edit: the plan stays empty and follows the film
          const same = f === "copy" ? norm(v) === norm(b.in_film || b.board?.copy) : norm(v) === norm(spokenText(b) || b.board?.vo);
          try {
            const np = await call(`${prodUrl(P.slug)}/beats/${encodeURIComponent(b.id)}`, { method: "PATCH", body: JSON.stringify({ [f]: same && !b[f] ? "" : v }) });
            const nb = np.beats?.find((x) => x.id === b.id); if (nb) Object.assign(b, { copy: nb.copy, vo: nb.vo }); else b[f] = v;
            P.edited = np.edited || P.edited; paintWas(); paintWords(); paintNotes();
            toast(`Saved to the plan. ${SP.Ai} puts it into the film with your next notes.`, 2000);
          } catch (e) { toast(`Couldn't save: ${e.message}`); }
        }, 700);
      };
      ta.onkeydown = (e) => e.stopPropagation();
    });
    list.append(el);
  });
  body.append(list, h(`<p class="fv-hint fv-foot-hint">${hand && !P.spec ? `Words and lengths you change here are in the film at once, and ${esc(SP.ai)} is told to keep them. Where a scene's words are written as code, a change is a note.`
    : hand ? `A change is in the film at once, and ${esc(SP.ai)} is told to keep it.${voiced ? " Spoken words are a note: the voice has to be recorded again." : ""}`
    : P.engine === "hyperframes" && !P.spec ? `This film is written as code, so a change here is a note: ${esc(SP.ai)} puts it into the film.` : `A change is saved to the film's plan; ${esc(SP.ai)} puts it into the film.`}</p>`));
  requestAnimationFrame(() => $(".fv-w.open", body)?.scrollIntoView({ block: "nearest" }));
}
/* ---------- changing a film by hand: words, scene lengths, colours and typefaces, straight into the film's files (hand.py) ----------
   Only where the change can be seen at once: a HyperFrames film with the live preview to show it, and in one written as code
   only the words and lengths its code leaves open (handcode.py). The server says
   what can be changed (each scene's fields, P.hand) and does it; everything typed goes there as text and comes back as text. */
const byHand = () => !!(P?.hand && canLive());
const secs = (n) => `${+(+n).toFixed(2)}s`;
let handQueue = Promise.resolve(), handTyping = null;   // one change at a time, in order; what is typed and not saved yet
const handWaiting = [];   // and what is saved but not sent
let handNow = null;       // the one on its way
/* A page that closes sends all of it in one request that outlives it, so it is done in order. The one on its way goes again,
   first: whichever arrives first, the other finds its words changed and is refused. Nobody is there to hear a refusal, so what
   was sent is kept here until the film is next opened (tellUnsaved). */
const closedKey = (slug) => `cr.fvClosed.${slug}`;
addEventListener("pagehide", () => {
  handTyping?.();
  const films = new Map();
  for (const j of [...(handNow?.ask.scene || handNow?.ask.look ? [handNow] : []), ...handWaiting.splice(0)]) films.set(j.slug, [...(films.get(j.slug) || []), j.ask]);
  for (const [slug, all] of films) {
    const last = {};
    for (const a of all) if (a.scene) last[`${a.scene} ${a.field || "dur"}`] = { scene: a.scene, field: a.field || "dur", to: a.to ?? a.dur }; else if (a.look) last[`look ${a.look}`] = { look: a.look, to: a.to || "" }; else for (const k in last) delete last[k];   // (an undo: what was before it needn't be there)
    store.set(closedKey(slug), Object.values(last));
    fetch(`${prodUrl(slug)}/hand`, { method: "POST", body: JSON.stringify({ all }), keepalive: true }).catch(() => {});
  }
});
async function tellUnsaved() {
  const slug = P.slug, sent = store.get(closedKey(slug));
  if (!Array.isArray(sent) || !sent.length) return;
  const flat = (v) => String(v ?? "").trim().split(/\s+/).join(" ");
  const rowOf = (film, role) => lookRows(film.hand?.look).find((r) => r.role === role);
  const gone = (film) => sent.filter(({ scene, field, to, look }) => {
    if (look) return (rowOf(film, look)?.value || "").toLowerCase() !== String(to).toLowerCase();
    const b = film.beats.find((x) => x.id === scene), now = field === "dur" ? b?.dur : b?.fields?.find((f) => f.path === field)?.text;
    return field === "dur" ? !(Math.abs(now - to) < 0.05) : flat(now) !== flat(to) && !(flat(to) && +now === +to);
  });
  let film = P;
  for (let i = 0; i < 4 && gone(film).length; i++) {   // (it may still be being saved)
    await new Promise((ok) => setTimeout(ok, 800));
    try { film = await call(prodUrl(slug)); } catch { return; }
  }
  store.set(closedKey(slug), []);
  const lost = gone(film);
  if (!lost.length || P?.slug !== slug) return;
  const what = lost.map(({ scene, field, to, look }) => {
    if (look) return `the film's ${(rowOf(film, look)?.label || "look").toLowerCase()}, ${to ? `"${flat(to).slice(0, 60)}"` : "back to the profile's own"}`;
    const b = film.beats.find((x) => x.id === scene), name = field === "dur" ? "length" : (b?.fields?.find((f) => f.path === field)?.label || "words").toLowerCase();
    return `${b ? `scene ${b.n}'s ${name}` : "a scene that is gone"}, "${flat(to).slice(0, 120)}${field === "dur" ? "s" : ""}"`;
  });
  toast(`Your last change before the page closed isn't in the film: ${what.join("; ")}`, 12000, null, "error");
}
function handFields(b) {
  const [off, why] = handOff(b);
  const none = b.timed === false ? `This scene is written as code. Leave a note on the picture, and ${SP.ai} changes it.` : "No words of its own. Leave a note on the picture to ask for some.";
  return `${(b.fields || []).map((f) => `<label class="fv-field"><span class="fv-field-top"><span>${esc(f.label)}</span>${f.limit ? `<span class="fv-w-n" title="Characters, of the ${f.limit} that fit">${f.text.length}/${f.limit}</span>` : ""}</span><textarea rows="1" data-hand="${esc(f.path)}" ${off} title="${esc(why || `${f.label}, on screen in scene ${b.n}. A change shows in the film at once${/\*[^*]+\*|\[[^\]]+\]/.test(f.text) ? ". Words between *stars* are in the accent colour, words in [brackets] in a box" : ""}`)}">${esc(f.text)}</textarea><span class="fv-w-was" data-err></span></label>`).join("")
    || `<p class="fv-hint fv-hand-none">${esc(none)}</p>`}
    ${handLength(b)}`;
}
const handOff = (b) => (locked(b) ? ["disabled", `Scene ${b.n} is locked. Unlock it to change it`] : ["", ""]);
function handLength(b) {
  const [off, why] = handOff(b);
  return `${b.timed ? `<label class="fv-field fv-len"><span class="fv-field-top"><span>Lasts, in seconds</span></span><input type="number" inputmode="decimal" min="0.3" max="120" step="0.1" data-hand="dur" value="${+(+b.dur).toFixed(2)}" ${off} title="${esc(why || `How long scene ${b.n} lasts. The scenes after it move with it. You can also drag its right edge on the track`)}"><span class="fv-w-was" data-err></span></label>` : P.spec ? "" : `<p class="fv-hint fv-hand-none">How long it lasts is written as code. Leave a note to change it.</p>`}
    ${why ? `<p class="fv-hint fv-hand-none">${esc(why)}.</p>` : ""}
    ${byScene(b).flatMap((x) => x.fits).map((x) => `<p class="fv-hint fv-fits">${esc(x)}.</p>`).join("")}`;
}
function bindHand(el, b0) {
  const slug = P.slug, id = b0.id, scene = () => P?.slug === slug && P.beats.find((b) => b.id === id);
  el.querySelectorAll("[data-hand]").forEach((ta) => {
    const path = ta.dataset.hand, dur = path === "dur", err = $("[data-err]", ta.parentElement), n = $(".fv-w-n", ta.parentElement);
    const holds = () => { const b = scene(); return dur ? b?.dur : b?.fields?.find((f) => f.path === path)?.text; };   // what the film has now
    /* What the person's typing is laid over (ta.was): what the film had when they began, or what their last change left there.
       The film's newest words take its place only once the box is as the film has it, or was left: an AI's are never replaced unseen. */
    ta.saved = ta.value;   // what the film has, as this field shows it
    const count = () => { if (n) n.textContent = `${ta.value.length}/${n.textContent.split("/")[1]}`; };
    const asFilm = () => {   // nothing of the person's is in the box: it shows what the film has
      const v = ta.sent == null ? holds() : null;
      ta.value = ta.saved = v == null ? ta.saved : dur ? String(+(+v).toFixed(2)) : v; count();
    };
    let t1 = 0;
    const save = () => {
      clearTimeout(t1); if (handTyping === save) handTyping = null;
      const v = ta.value.trim(), b = scene();
      if (!b || v === ta.saved.trim() || (dur && !v)) { if (v || !dur) asFilm(); ta.was = null; return handQueue; }
      const was = ta.saved, had = ta.sent ?? ta.was ?? holds() ?? "";   // (a change on its way counts as there)
      ta.saved = ta.value; ta.sent = dur ? +v : v;
      const back = () => { if (ta.sent === (dur ? +v : v)) ta.sent = null; };
      return handEdit(dur ? { scene: id, dur: +v, was: had } : { scene: id, field: path, was: had, to: v }, {
        ok: (r) => { back(); err.textContent = ""; ta.was = ta.value.trim() === v ? null : r.now ?? v; },   // (typed on since: over what this one left)
        no: (e) => { back(); err.textContent = `${e.message}.`; ta.saved = was; if (document.activeElement !== ta) ta.was = null; if (!ta.isConnected) toast(`Not saved: ${e.message}`, 3600, null, "error"); } });
    };
    ta.oninput = () => {
      err.textContent = ""; count();
      if (ta.was == null) ta.was = holds() ?? null;
      clearTimeout(t1); handTyping = save; if (!dur) t1 = setTimeout(save, 700);
    };
    ta.onblur = save; if (dur) ta.onchange = save;
    ta.onkeydown = (e) => {
      e.stopPropagation();
      const undo = KB.is(e, "fvUndo"), redo = KB.is(e, "fvRedo");
      if ((undo || redo) && ta.value === ta.saved) { e.preventDefault(); handBack(redo); }   // (while typing, the box's own undo)
      else if (e.key === "Enter") { e.preventDefault(); save(); }
      else if (e.key === "Escape") { if (ta.value !== ta.saved) { asFilm(); ta.was = null; clearTimeout(t1); if (handTyping === save) handTyping = null; } ta.blur(); }
    };
  });
}
/* one change, or an undo or redo: done by the server, then shown in the live preview */
function handEdit(ask, { ok, no } = {}) {
  const slug = P.slug, job = { slug, ask };
  handWaiting.push(job);
  return (handQueue = handQueue.then(async () => {
    const at = handWaiting.indexOf(job);
    if (at < 0) return;   // (sent as the page closed)
    handWaiting.splice(at, 1); handNow = job;
    try {
      const r = await call(`${prodUrl(slug)}/hand`, { method: "POST", body: JSON.stringify(ask), keepalive: true });
      ok?.(r);
      if (P?.slug !== slug || !filmIsUp()) return;
      if (r.done) toast([r.done, ...r.said].join(". ") + ".", r.said.length ? 9000 : 2400, ask.undo || r.left ? null : [{ label: "Undo", title: `Undo (${KB.get("fvUndo").map(KB.label)[0] || ""})`, run: () => handBack(false) }], "done");
      showHand(r.film, ask.scene, !!ask.look);
    } catch (e) {
      no?.(e);
      if (!no) toast(e.message, 3600, null, "error");
      if (P?.slug === slug) { try { const np = await call(prodUrl(slug)); if (P?.slug === slug) showHand(np); } catch {} }
    } finally { handNow = null; }
  }));
}
async function handBack(redo) {
  if (!byHand()) return;
  await handTyping?.();
  await handQueue;
  if (P?.hand && !(redo ? P.hand.redo : P.hand.undo)) { toast(redo ? "Nothing to redo" : "Nothing to undo. Only changes made by hand here can be undone", 2000); return; }
  await handEdit(redo ? { redo: true } : { undo: true });
}
/* the film as its plan has it now: its scenes, words and times drawn again, and the live preview loaded again where it was */
function showHand(np, sceneId, look) {
  if (!filmIsUp() || np.slug !== P.slug) return;
  const code = np.code_t !== P.code_t, was = P.beats[sel]?.id, longer = JSON.stringify(np.beats.map((b) => [b.id, b.start, b.end])) !== JSON.stringify(P.beats.map((b) => [b.id, b.start, b.end]));
  Object.assign(P, { beats: np.beats, duration: np.duration, code_t: np.code_t, hand: np.hand, warnings: np.warnings, pins: np.pins, sound_notes: np.sound_notes });
  sel = Math.max(0, P.beats.findIndex((b) => b.id === was));
  const t = filmT(), b = P.beats.find((x) => x.id === sceneId);
  if ((sceneId || look) && !R?.live) playRender(liveRender());   // a render can't show it: the live preview does
  else if (code && vid?.live) vid.reload();
  if (longer) { soundFor = null; const keep = SOUND; loadSound(); SOUND = keep; }
  // a scene's words arrive in its first moments: show them once they are there
  const here = look && P.beats.find((x) => t >= x.start && t < x.end);
  if (here && vid && vid.paused) { const settled = here.start + Math.min(1.5, here.dur * 0.6); if (t < settled) seekFilm(settled); }   // (once what it colours is there)
  else if (b && vid && vid.paused) { const settled = b.start + Math.min(1.5, b.dur * 0.6); if (t < settled || t >= b.end) seekFilm(settled); }
  else if (vid && t > P.duration) seekFilm(P.duration - 0.05);
  askMarks();
  paintTracks(); paintTop(); paintNotes(); keepTyping(); announce();
}
/* the Words foldout drawn again, unless something is being typed there: then only what isn't being typed in changes */
function keepTyping() {
  if (fold === "profile" && $(".fv-look")) { $(".fv-look").paint(); return; }   // (in place: the colour picker may be open)
  if (fold !== "words") return;
  const open = $(".fv-fold-body .fv-w.open"), b = P.beats.find((x) => x.id === open?.dataset.scene);   // (the scene those boxes are of, which may not be the one picked now)
  const on = (b && b === P.beats[sel] && document.activeElement?.closest?.(".fv-fold-body [data-hand], .fv-fold-body textarea")) || [...document.querySelectorAll(".fv-fold-body [data-hand]")].some((ta) => ta.value !== ta.saved);
  if (!on || !b) { paintFold(); return; }
  document.querySelectorAll(".fv-w.open [data-hand]").forEach((ta) => {
    if (ta.value !== ta.saved) return;
    const v = ta.dataset.hand === "dur" ? String(+(+b.dur).toFixed(2)) : b.fields?.find((f) => f.path === ta.dataset.hand)?.text;
    if (v != null && v !== ta.value) { ta.value = ta.saved = v; const n = $(".fv-w-n", ta.parentElement); if (n) n.textContent = `${v.length}/${n.textContent.split("/")[1]}`; }
  });
}
/* The film's own colours and typefaces, over its profile's (handlook.py says what they are, what can't be changed and what a
   change doesn't reach). A colour being dragged in the picker is one change: the first is a new step, the rest join it. */
const lookRows = (look) => [...(look?.colors || []), ...(look?.fonts || [])];
function foldLook(body) {
  if (!byHand() || !P.hand.look) {
    const why = P.engine === "hyperframes" && !isCut() ? "This film's colours and typefaces can't be changed by hand here" : "Colours and typefaces are changed by hand only in a HyperFrames film that plays live";
    body.append(h(`<p class="fv-hint fv-look-none">${esc(why)}. Leave a note, and ${esc(SP.ai)} changes them.</p>`)); return;
  }
  const slug = P.slug, look = () => P.hand?.look, row = (role) => lookRows(look()).find((r) => r.role === role);
  const el = h(`<div class="fv-look"><h3>In this film</h3>
    ${look().colors.map((r) => `<div class="fv-look-r" data-role="${r.role}"><input type="color"><span class="fv-look-l">${esc(r.label)}</span><input class="fv-look-hex" maxlength="7" spellcheck="false" autocomplete="off"><button class="linkish" data-a="own">Reset</button><span class="fv-w-was" data-err></span></div>`).join("")}
    ${look().fonts.map((r) => `<div class="fv-look-r" data-role="${r.role}"><span class="fv-look-l">${esc(r.label)}</span><select></select><button class="linkish" data-a="own">Reset</button><span class="fv-w-was" data-err></span></div>`).join("")}
    <div class="fv-look-say"></div></div>`);
  const name = (n) => n || "System font";
  el.querySelectorAll(".fv-look-r").forEach((line) => {
    const role = line.dataset.role, pick = $('input[type="color"]', line), hex = $(".fv-look-hex", line), list = $("select", line), own = $('[data-a="own"]', line), err = $("[data-err]", line);
    let t1 = 0, dragging = false, sent = null;   // sent: a change on its way counts as there
    let over = null;   // what the person's change is laid over: {was, shown}, as the film had it when they began. An AI's colour is never replaced unseen
    const begin = () => { const r = row(role); if (r && !over) over = { was: sent ?? r.value, shown: String(sent || r.shows).toUpperCase() }; };
    const save = (to, drag) => {
      clearTimeout(t1); if (handTyping === flush) handTyping = null;
      const r = row(role); if (!r || P.slug !== slug) return handQueue;
      const was = over ? over.was : sent ?? r.value, v = to || ""; over = null;
      if (v.toLowerCase() === was.toLowerCase()) return handQueue;
      const ask = { look: role, was, to: v, ...(drag && dragging ? { more: true } : {}) };
      dragging = !!drag;
      sent = v; err.textContent = "";
      const back = () => { if (sent === v) sent = null; };
      if (dragging) over = { was: v, shown: v };   // (the rest of the drag is over this)
      return handEdit(ask, { ok: back, no: (e) => { back(); dragging = false; over = null; err.textContent = `${e.message}.`; line.paint(true); } });
    };
    const flush = () => save(pick.value.toUpperCase(), true);
    line.paint = (all) => {
      const r = row(role); if (!r) return;
      const off = !!r.off, locks = P.beats.filter(locked).length;
      const tell = r.off ? `${r.off.replace(/\.$/, "")}. Leave a note, and ${SP.ai} changes it` : `${r.label}, in the whole film${locks ? ", its locked scenes too" : ""}. A change shows at once`;
      for (const x of [pick, hex, list]) if (x) { x.disabled = off; x.title = tell; x.setAttribute("aria-label", r.label); }
      line.classList.toggle("off", off);
      own.hidden = !r.value || off; own.title = `Back to the profile's own: ${list ? name(r.own) : r.own}`;
      if (sent != null && !all) return;
      if (list) {
        const c = P.hand.look.choices, odd = r.value && !c.some((x) => x.name === r.value);
        list.innerHTML = `<option value="">${esc(name(r.own || (off ? r.shows : "")))}${off ? "" : " (profile)"}</option>${c.filter((x) => x.name !== r.own || x.name === r.value).map((x) => `<option value="${esc(x.name)}">${esc(x.label)}</option>`).join("")}${odd ? `<option value="${esc(r.value)}">${esc(r.value)}</option>` : ""}`;
        list.value = r.value;
      } else {
        if (/^#[0-9a-f]{6}$/i.test(r.shows)) pick.value = r.shows.toLowerCase();
        if (all || document.activeElement !== hex) hex.value = String(r.shows).toUpperCase();
      }
    };
    own.onclick = () => save("");
    if (list) list.onchange = () => save(list.value);
    else {
      pick.oninput = () => { begin(); hex.value = pick.value.toUpperCase(); clearTimeout(t1); handTyping = flush; t1 = setTimeout(flush, 250); };
      pick.onchange = () => { if (handTyping === flush) flush(); dragging = false; over = null; };
      hex.oninput = begin;
      const typed = () => {
        if (!over) { if (sent == null) hex.value = String(row(role)?.shows).toUpperCase(); return; }   // nothing typed: it shows what the film has
        const v = hex.value.trim().toUpperCase().replace(/^#?([0-9A-F])([0-9A-F])([0-9A-F])$/, "#$1$1$2$2$3$3").replace(/^(?=[0-9A-F]{6}$)/, "#"), now = String(row(role)?.shows).toUpperCase(); if (!v || v === over.shown || v === now) { hex.value = now; over = null; } else { hex.value = v; save(v); }
      };
      hex.onblur = typed;
      hex.onkeydown = (e) => {
        e.stopPropagation();
        const undo = KB.is(e, "fvUndo"), redo = KB.is(e, "fvRedo");
        if ((undo || redo) && hex.value.toUpperCase() === String(row(role)?.shows).toUpperCase()) { e.preventDefault(); handBack(redo); }
        else if (e.key === "Enter") { e.preventDefault(); typed(); }
        else if (e.key === "Escape") { over = null; hex.value = String(row(role)?.shows).toUpperCase(); err.textContent = ""; hex.blur(); }
      };
    }
  });
  el.paint = () => {
    const x = look(); if (!x) { paintFold(); return; }
    el.querySelectorAll(".fv-look-r").forEach((line) => { line.hidden = !!x.note; line.paint(); });
    const shut = [...new Set(lookRows(x).filter((r) => r.off).map((r) => r.off))], locks = P.beats.filter(locked).map((b) => b.n);
    const off = x.note ? [`${x.note}. Leave a note, and ${SP.ai} changes them`] : shut.map((why) => { const which = lookRows(x).filter((r) => r.off === why).map((r) => r.label), say = why.replace(/\.$/, ""); return which.length > 5 ? say : `${which.join(", ")}: ${say[0].toLowerCase()}${say.slice(1)}`; });
    $(".fv-look-say", el).innerHTML = [...x.hard.map((s) => `<p class="fv-hint fv-look-hard">${icon("triangle-alert")}<span>${esc(s)}.</span></p>`), ...[...off, ...x.cant, ...(locks.length && !x.note ? [`${locks.length > 1 ? `Scenes ${locks.slice(0, -1).join(", ")} and ${locks.at(-1)} are` : `Scene ${locks[0]} is`} locked, and ${locks.length > 1 ? "change" : "changes"} with the rest of the film`] : [])].map((s) => `<p class="fv-hint">${esc(s)}.</p>`)].join("");
  };
  body.append(el); el.paint();
}
/* drag a scene's right edge: how long it lasts. The scenes after it move along as you drag; Esc leaves it as it was */
function trimDrag(e, clip, b) {
  if (e.button) return;
  e.preventDefault(); e.stopPropagation(); closeComposer();
  const grip = e.currentTarget, perSec = $("#fv-trk").getBoundingClientRect().width / D(), from = +b.dur, x0 = e.clientX, i = P.beats.indexOf(b);
  const tip = h(`<span class="fv-trim-n"></span>`);
  let to = from;
  if (vid) vid.pause();
  clip.classList.add("trimming"); clip.append(tip); grip.setPointerCapture(e.pointerId);
  const at = () => document.querySelectorAll("#fv-scenes .fv-clip, #fv-words .fv-cell").forEach((c) => {
    const k = +c.dataset.i, x = P.beats[k]; if (k < i || !x) return;
    const by = to - from; c.style.cssText = span(x.start + (k > i ? by : 0), x.end + by);
  });
  const mv = (ev) => { to = clamp(Math.round((from + (ev.clientX - x0) / perSec) * fps()) / fps(), 0.3, 120); tip.textContent = secs(to); at(); };
  const end = (keep) => {
    grip.removeEventListener("pointermove", mv); grip.removeEventListener("pointerup", up); grip.removeEventListener("pointercancel", no); document.removeEventListener("keydown", esc_, true);
    clip.classList.remove("trimming"); tip.remove();
    if (keep && Math.abs(to - from) > 0.5 / fps()) handEdit({ scene: b.id, dur: +to.toFixed(3), was: b.dur }); else { to = from; at(); }
  };
  const up = () => end(true), no = () => end(false), esc_ = (ev) => { if (ev.key === "Escape") { ev.preventDefault(); ev.stopPropagation(); no(); } };
  mv(e);
  grip.addEventListener("pointermove", mv); grip.addEventListener("pointerup", up); grip.addEventListener("pointercancel", no); document.addEventListener("keydown", esc_, true);
}
/* Assets: one panel, grouped by where things come from: this film, the project's own (added in Assets), the film's profile, the house profile, uploads.
   Drag a tile onto the picture to leave a note there that uses it (the AI gets the file and the exact place). */
const IMG = /\.(png|jpe?g|webp|gif|svg|avif)$/i, VID = /\.(mp4|mov|webm|m4v)$/i;
let assetQ = "", assetF = "all", assetShut = store.get("cr.fvAssetShut", {});
const assetKind = (f) => (/logo/i.test(f.split("/").pop()) || /\.svg$/i.test(f) ? "logos" : VID.test(f) ? "video" : IMG.test(f) ? "pictures" : "other");
async function foldAssets(body) {
  body.innerHTML = `<div class="dim">Looking…</div>`;
  let mine = [], all = [];
  await Promise.all([call(`${prodUrl(P.slug)}/assets`).then((j) => (mine = j.assets || [])).catch(() => {}), call("/api/assets").then((j) => (all = j.assets || [])).catch(() => {})]);
  if (fold !== "assets") return;
  // a stack (frames of one shot) is one tile, as in Assets
  const tiles = (list, name) => {
    const seen = new Set(), out = [];
    for (const a of list) { if (a.stack) { if (seen.has(a.stack)) continue; seen.add(a.stack); } if (IMG.test(a.file) || VID.test(a.file)) out.push({ file: a.file, name: a.stack ? `${a.dir.split("/").pop()} (frames)` : name(a), uses: a.uses || [] }); }
    return out;
  };
  const film = tiles(mine, (a) => a.name), project = tiles(all.filter((a) => a.used_in), (a) => a.label || a.name);
  const src = (slug) => (window.Profiles?.get(slug)?.sources || []).filter((x) => x.kind === "image" || x.kind === "video").map((x) => ({ file: x.file, name: x.name }));
  const own = P.style && P.style !== "none" ? P.style : "", house = window.Profiles?.default?.() || "";
  const ups = Object.values(BY_KEY).filter((x) => x.upload && (x.upload.kind === "video" || x.upload.kind === "image" || IMG.test(x.upload.file || ""))).map((x) => ({ file: x.upload.file, name: x.title || x.upload.file.split("/").pop() }));
  const groups = [
    { id: "film", name: "This film", sub: "What the film uses now", items: film, add: true, link: ["All of this film's", "#/assets"] },
    { id: "project", name: "Project assets", sub: "Pictures and clips you added in Assets", items: project, link: ["Assets", "#/assets?source=upload"] },
    ...(own ? [{ id: "profile", name: window.Profiles?.get(own)?.name || own, sub: "What the film's profile was made from", items: src(own), link: ["Open profile", `#/profiles/${own}`] }] : []),
    ...(house && house !== own ? [{ id: "house", name: `${window.Profiles?.get(house)?.name || house} (house)`, sub: "The house profile: your own look", items: src(house), link: ["Open profile", `#/profiles/${house}`] }] : []),
    { id: "uploads", name: "Uploads", sub: "Pictures and clips you added to the Library", items: ups, link: ["Library", "#/scenes"] },
  ];
  body.innerHTML = "";
  const addB = h(`<button class="fv-fold-extra" data-a="add" title="Add pictures or clips to this film from your computer">${icon("plus")}Add</button>`);
  addB.onclick = addFiles; $(".fv-fold-head [data-a=\"fold-x\"]").before(addB);
  const tools = h(`<div class="fv-atools"><label class="fv-search">${icon("search")}<input type="search" placeholder="Search assets" title="Search by name" value="${esc(assetQ)}"></label>
    <div class="seg fv-full">${[["all", "All"], ["pictures", "Pictures"], ["video", "Video"], ["logos", "Logos"]].map(([k, l]) => `<button data-f="${k}" class="${assetF === k ? "on" : ""}" title="Show ${l === "All" ? "everything" : l.toLowerCase()}">${l}</button>`).join("")}</div></div>`);
  body.append(tools);
  const list = h(`<div class="fv-agroups"></div>`);
  body.append(list);
  const paint = () => {
    const q = assetQ.toLowerCase(), ok = (it) => (assetF === "all" || assetKind(it.file) === assetF) && (!q || it.name.toLowerCase().includes(q));
    list.innerHTML = "";
    let any = false;
    for (const g of groups) {
      const items = g.items.filter(ok);
      if (!items.length && !(g.add && !q && assetF === "all")) continue;   // (this film's group stays, with its Add tile, while it is empty)
      any = true;
      const max = 6, shown = items.slice(0, items.length > max ? max - 1 : max);
      const el = h(`<div class="fv-ag ${assetShut[g.id] ? "shut" : ""}"><div class="fv-ag-h"><button class="fv-ag-t" title="Fold or unfold">${icon("chevron-down")}${esc(g.name)}</button><a class="fv-ag-link" href="${esc(g.link[1])}" title="${esc(g.link[0])}">${esc(g.link[0])}</a></div>
        <div class="fv-ag-sub">${esc(g.sub)}</div><div class="fv-asset-grid">
        ${shown.map((it) => `<div class="fv-asset" draggable="true" data-file="${esc(it.file)}" title="${esc(`${it.name}${it.uses?.length ? `\nUsed in ${it.uses.join(", ")}` : ""}\nDrag it onto the picture to leave a note there that uses it`)}">${VID.test(it.file) ? `<img alt="" loading="lazy" src="${SP.frameUrl(it.file, 0.5, 240)}">` : `<img alt="" loading="lazy" src="${fileUrl(it.file)}">`}<span class="nm">${esc(it.name)}</span></div>`).join("")}
        ${items.length > max ? `<a class="fv-asset more" href="${esc(g.link[1])}" title="See all of ${esc(g.name)}"><span>+${items.length - (max - 1)}</span></a>` : ""}
        ${g.add && !q && !items.length ? `<button class="fv-asset add" data-a="add" title="Add pictures or clips to this film from your computer">${icon("plus")}<span>Add</span></button>` : ""}</div></div>`);
      $(".fv-ag-t", el).onclick = () => { assetShut[g.id] = !assetShut[g.id]; store.set("cr.fvAssetShut", assetShut); el.classList.toggle("shut", !!assetShut[g.id]); };
      list.append(el);
    }
    if (!any) list.append(h(`<p class="fv-empty">Nothing matches.</p>`));
    list.querySelectorAll(".fv-asset[draggable]").forEach((t) => (t.ondragstart = (e) => { e.dataTransfer.setData("text/x-spliced-asset", t.dataset.file); e.dataTransfer.effectAllowed = "copy"; }));
    $('[data-a="add"]', list)?.addEventListener("click", addFiles);
  };
  paint();
  const inp = $("input", tools);
  inp.oninput = () => { assetQ = inp.value; paint(); };
  inp.onkeydown = (e) => e.stopPropagation();
  tools.querySelectorAll("[data-f]").forEach((b) => (b.onclick = () => { assetF = b.dataset.f; tools.querySelectorAll("[data-f]").forEach((x) => x.classList.toggle("on", x === b)); paint(); }));
}
// the person's own files into this film (the same upload as Assets' Add): kept in the film's folder, where the AI finds them
function addFiles() {
  const inp = document.createElement("input");
  inp.type = "file"; inp.multiple = true; inp.accept = "image/*,video/*,audio/*";
  inp.onchange = async () => {
    let n = 0;
    const all = [...inp.files], sounds = all.filter((f) => window.CR?.isSound?.(f));
    if (sounds.length) dropSounds(sounds);   // a sound goes to Music, where it is heard and used
    for (const f of all.filter((x) => !sounds.includes(x))) {
      try { await fetch("/api/assets/upload", { method: "POST", headers: { "X-Filename": encodeURIComponent(f.name), "X-Film": P.slug }, body: f }).then((r) => { if (!r.ok) throw new Error(r.statusText); }); n++; }
      catch (e) { toast(`Couldn't add ${f.name}: ${e.message}`); }
    }
    if (n) { toast(`Added ${n} file${n === 1 ? "" : "s"} to ${P.title}. Drag one onto the picture to use it.`, 2600, null, "done"); if (fold === "assets") paintFold(); }
  };
  inp.click();
}
/* The person's own music and sound effects, dropped on the film screen or picked with Music's Add: into the film's
   assets (uploads/music/, uploads/sfx/, app.js uploadSounds), then Music opens with them at the top, marked new. */
let freshSounds = new Set();
async function dropSounds(files) {
  if (!P || !window.CR?.uploadSounds) return;
  const done = await window.CR.uploadSounds(files, P.slug, P.title);
  if (!done.length) return;
  freshSounds = new Set(done.map((d) => d.file));
  const nm = done.filter((d) => d.kind === "music").length, ne = done.length - nm;
  const what = [nm && `${nm === 1 ? "a track" : `${nm} tracks`} to Your music`, ne && `${ne === 1 ? "an effect" : `${ne} effects`} to Your sound effects`].filter(Boolean).join(" and ");
  toast(`Added ${what}. Use puts one in the film, through a note for ${SP.ai}.`, 4200, null, "done");
  if (fold === "music") paintFold(); else setFold("music");
}
function addSounds() {
  const inp = document.createElement("input");
  inp.type = "file"; inp.multiple = true; inp.accept = "audio/*,.mp3,.wav,.m4a,.aac,.ogg";
  inp.onchange = () => dropSounds(inp.files);
  inp.click();
}
/* Music: the film's music (its tempo, the cuts against its beat), the project's other music to try, and its sound
   effects. A track's preview plays under the film, in step with it; an effect plays alone. Use leaves a note for the
   AI to put it in (the film's mix is the AI's to change): a track as the film's music, an effect where the playhead is. */
let preview = null;
function stopPreview() { if (preview) { preview.a.pause(); preview = null; document.querySelectorAll(".fv-mrow.playing").forEach((x) => x.classList.remove("playing")); } }
async function foldMusic(body) {
  const music = musicLane(), cuts = cutsOf(), miss = cuts.filter((c) => Math.abs(c.off_ms ?? 0) > 80), bpm = SOUND?.tempo?.bpm;
  const effects = effectsOf(), inFilm = (music?.clips || []).map((c) => ({ file: c.file, name: VID.test(c.file || c.name || "") ? "The music in the render" : c.name }));
  if (!inFilm.length && music) inFilm.push({ file: "", name: "The music in the render" });
  body.append(h(`<div class="fv-music-f">
    <h3>In this film</h3>
    ${inFilm.length ? inFilm.map((m) => `<div class="fv-mrow" data-file="${esc(m.file || "")}"><span class="fv-mplay">${icon("music")}</span><span class="fv-mt"><b>${esc(m.name)}</b><small>${bpm ? `${Math.round(bpm)} bpm` : "The whole film"}</small></span><span class="fv-muse">${icon("check")}In use</span></div>`).join("")
      : noSound() ? `<p class="fv-empty fv-nosound-p">${soundLine()}</p>` : `<p class="fv-empty">${SOUND ? `No music in this film yet.` : "Listening to the film…"}</p>`}
    ${(SOUND?.notes || []).map((n) => `<p class="fv-hint warn-line">${esc(n)}</p>`).join("")}
    ${cuts.length ? `<div class="fv-kv"><b>Cuts</b><span>${miss.length ? `${miss.length} of ${cuts.length} miss the beat by more than 80 ms: ${miss.map((c) => `scene ${c.n}`).join(", ")}` : `All ${cuts.length} land on the beat`}</span></div>` : ""}
    ${effects.length ? `<div class="fv-kv"><b>Effects</b><span>${effects.length}</span></div>` : ""}
    <p class="fv-hint">This changes the film. For what you hear while reviewing, use Controls.</p>
    <h3>Your music</h3><div class="fv-mlist"><p class="dim">Looking…</p></div>
    <h3>Your sound effects</h3><div class="fv-mlist fv-elist"><p class="dim">Looking…</p></div></div>`));
  if ($(".fv-nosound-p", body)) bindSoundLine(body);
  const addB = h(`<button class="fv-fold-extra" data-a="add" title="Add music or sound effects to this film from your computer (or drop them anywhere on the film screen)">${icon("plus")}Add</button>`);
  addB.onclick = addSounds; $(".fv-fold-head [data-a=\"fold-x\"]")?.before(addB);
  let audio = [];
  try { const j = await call("/api/assets"); audio = (j.assets || []).filter((a) => a.type === "audio"); } catch {}
  if (fold !== "music") return;
  // what was just added first, then this film's own, then the person's uploads, then the rest
  const rank = (a) => (freshSounds.has(a.file) ? 0 : a.film === P.slug ? 1 : a.source === "upload" ? 2 : 3);
  const order = (xs) => xs.map((a, i) => [a, i]).sort((x, y) => rank(x[0]) - rank(y[0]) || x[1] - y[1]).map(([a]) => a);
  const all = order(audio.filter((a) => a.role === "music" || (a.role !== "effect" && a.role !== "voice" && /music|bed|song|track/i.test(`${a.role} ${a.file}`))));
  const fx = order(audio.filter((a) => a.role === "effect" && !a.raw));
  const from = (a) => (a.film === P.slug ? (a.source === "upload" ? "Yours, in this film" : "In this film") : a.film ? `From ${a.film}` : a.dir || "");
  const fresh = (a) => (freshSounds.has(a.file) ? `<em class="fv-mnew" title="Just added">New</em>` : "");
  const using = new Set(inFilm.map((m) => m.file));
  const elist = $(".fv-elist", body), erows = fx.slice(0, 40);
  elist.innerHTML = erows.length ? "" : `<p class="fv-empty">No sound effects yet. Drop one on the film screen, or ask ${esc(SP.ai)} for one.</p>`;
  for (const a of erows) {
    const el = h(`<div class="fv-mrow" data-file="${esc(a.file)}"><button class="fv-mplay" title="Hear it">${icon("play")}</button><span class="fv-mt"><b>${esc(a.label || a.name)}${fresh(a)}</b><small>${esc(from(a))}</small></span><button class="icon-btn ghost sm" data-a="use" title="Leave a note for ${esc(SP.ai)} to put this sound where the playhead is">Use here</button></div>`);
    $(".fv-mplay", el).onclick = () => {
      const on = preview?.file === a.file; stopPreview(); if (on) return;
      const au = new Audio(fileUrl(a.file)); au.volume = vol * vol; au.play().catch(() => toast(`Can't play ${a.name}`));
      preview = { a: au, file: a.file }; el.classList.add("playing"); au.onended = stopPreview;
    };
    $('[data-a="use"]', el).onclick = async () => {
      const t = filmT();
      try { P.pins = await call(`${prodUrl(P.slug)}/pins`, { method: "POST", body: JSON.stringify({ t, note: `Add the sound effect ${a.file} here, at ${tsf(t)}`, render: R && !R.live ? R.name : undefined, by: "person" }) });
        paintNotes(); toast(`A note at ${tsf(t)} asks ${SP.ai} to add ${a.label || a.name}. It waits with your other notes.`, 2600, null, "done"); }
      catch (e) { toast(`Couldn't leave the note: ${e.message}`); }
    };
    elist.append(el);
  }
  const list = $(".fv-mlist", body);
  const rows = all.filter((a) => !using.has(a.file)).slice(0, 40);
  list.innerHTML = rows.length ? "" : `<p class="fv-empty">No other music in this project. Drop a track on the film screen, or ask ${esc(SP.ai)} for a bed.</p>`;
  for (const a of rows) {
    const el = h(`<div class="fv-mrow" data-file="${esc(a.file)}"><button class="fv-mplay" title="Play it under the film, from where the playhead is">${icon("play")}</button><span class="fv-mt"><b>${esc(a.label || a.name)}${fresh(a)}</b><small>${esc(from(a))}</small></span><button class="icon-btn ghost sm" data-a="use" title="Leave a note for ${esc(SP.ai)} to use this as the film's music">Use</button></div>`);
    $(".fv-mplay", el).onclick = () => {
      const on = preview?.file === a.file; stopPreview(); if (on) return;
      const au = new Audio(fileUrl(a.file)); au.volume = vol * vol; au.currentTime = filmT(); au.play().catch(() => toast(`Can't play ${a.name}`));
      preview = { a: au, file: a.file }; el.classList.add("playing");
      if (vid && vid.paused) vid.play().catch(() => {});
      au.onended = stopPreview;
    };
    $('[data-a="use"]', el).onclick = async () => {
      try { P.pins = await call(`${prodUrl(P.slug)}/pins`, { method: "POST", body: JSON.stringify({ t: 0, note: `Use ${a.file} as the film's music${music ? ` instead of ${inFilm.map((m) => m.name).join(", ")}` : ""}, cut to its beat`, render: R && !R.live ? R.name : undefined, by: "person" }) });
        paintNotes(); toast(`A note asks ${SP.ai} to use ${a.label || a.name}. It waits with your other notes.`, 2600, null, "done"); }
      catch (e) { toast(`Couldn't leave the note: ${e.message}`); }
    };
    list.append(el);
  }
}
/* Profile: the film's look (logo, colours, type), switching it, and the rules it learned (Forget, Add) */
function foldProfile(body) {
  const slug = P.style && P.style !== "none" ? P.style : "";
  const pr = slug ? window.Profiles?.get(slug) : null;
  const switcher = h(`<div class="fv-prof-sw"><span>${P.style === "none" ? "No profile: each scene recreates its reference as it is" : pr ? "Made in" : "This film names no profile"}</span><button class="icon-btn sm" data-a="switch" title="Make this film in another profile, or in none">${pr ? `${esc(pr.name)}${icon("chevron-down")}` : `Choose${icon("chevron-down")}`}</button></div>`);
  $('[data-a="switch"]', switcher).onclick = (e) => window.Profiles?.pick(e.currentTarget, P.style || "", async (v) => {
    const name = v === window.Profiles.NONE || v === "none" ? "no profile (the references as they are)" : `the profile ${window.Profiles.name(v)}`;
    try { P.pins = await call(`${prodUrl(P.slug)}/pins`, { method: "POST", body: JSON.stringify({ t: 0, note: `Make this film in ${name}${v && v !== "none" ? `: read \`${SP.cmd("profile", "show", v)}\`` : ""}`, by: "person" }) });
      paintNotes(); toast(`A note asks ${SP.ai} to make it in ${name}. It waits with your other notes.`, 3000, null, "done"); }
    catch (er) { toast(`Couldn't leave the note: ${er.message}`); }
  });
  body.append(switcher);
  foldLook(body);
  if (!pr) { body.append(h(`<a class="linkish" href="#/profiles" title="The looks your films are made in">Profiles</a>`)); return; }
  const logo = (pr.sources || []).find((x) => x.kind === "image" && /logo/i.test(x.name));
  const colours = (pr.palette || []).slice(0, 8);
  const rules = pr.rules || [];
  const el = h(`<div class="fv-prof">
    ${logo ? `<div class="fv-logo"><img alt="" src="${fileUrl(logo.file)}" title="${esc(logo.name)}"></div>` : ""}
    ${colours.length ? `<h3>The profile's colours</h3><div class="fv-sw">${colours.map((c) => `<i style="background:${esc(c.hex)}" title="${esc(`${c.hex}${c.name ? ` ${c.name}` : ""}`)}"></i>`).join("")}</div>` : ""}
    ${pr.font || pr.text_font ? `<h3>The profile's type</h3><div class="fv-kv"><b>Display</b><span>${esc(pr.font || "")}</span></div>${pr.text_font ? `<div class="fv-kv"><b>Text</b><span>${esc(pr.text_font)}</span></div>` : ""}` : ""}
    <h3>Rules</h3>
    <ul class="fv-rules">${rules.length ? rules.slice(-5).map((r) => `<li><span>${esc(r.text)}${r.from ? `<small>from ${esc(r.from)}</small>` : ""}</span><button class="icon-btn ghost sm sq" data-n="${rules.indexOf(r) + 1}" title="Forget this rule">${icon("x")}</button></li>`).join("") : `<li class="dim">None yet. When a note states a lasting preference, ${esc(SP.ai)} offers to keep it here.</li>`}</ul>
    <input class="fv-rule-in" placeholder="For example: never centre the logo" title="Add a rule to ${esc(pr.name)}: Enter keeps it">
    <div class="fv-prof-f"><a class="linkish" href="#/profiles/${esc(slug)}" title="Every rule this profile learned">All rules</a><a class="linkish" href="#/profiles/${esc(slug)}" title="Open the profile: its look, its motion and its own words">Edit profile</a></div></div>`);
  const post = async (b) => { await call("/api/profiles", { method: "POST", body: JSON.stringify(b) }); await window.Profiles.load?.(); if (fold === "profile") paintFold(); };
  el.querySelectorAll("[data-n]").forEach((b) => (b.onclick = () => post({ op: "forget", profile: slug, n: +b.dataset.n }).then(() => toast("Forgotten", 1400)).catch((e) => toast(`Couldn't forget it: ${e.message}`))));
  const inp = $(".fv-rule-in", el);
  inp.onkeydown = (e) => { e.stopPropagation(); if (e.key === "Enter" && inp.value.trim()) post({ op: "learn", profile: slug, text: inp.value.trim(), from: `${P.slug}, by the person` }).then(() => toast(`Kept in ${pr.name}`, 1600, null, "done")).catch((er) => toast(`Couldn't keep it: ${er.message}`)); };
  body.append(el);
}
/* Notes: Open and Done, each with its thread; Done grouped by the version that fixed it */
let notesTab = "open";
function foldNotes(body) {
  const seg = h(`<div class="seg fv-full"><button data-v="open" class="${notesTab === "open" ? "on" : ""}" title="Notes ${esc(SP.ai)} hasn't finished">Open</button><button data-v="done" class="${notesTab === "done" ? "on" : ""}" title="Notes ${esc(SP.ai)} fixed, grouped by version">Done</button></div>`);
  seg.querySelectorAll("button").forEach((b) => (b.onclick = () => { notesTab = b.dataset.v; paintFold(); paintPinRow(); }));
  body.append(seg);
  if (notesTab === "open") {
    const list = openNotes().sort((a, b) => a.t - b.t);
    if (!list.length) body.append(h(`<p class="fv-empty">No open notes. Click the picture to leave one, or drag across the ruler to note a stretch.</p>`));
    list.forEach((x) => body.append(noteCard(x)));
    const sn = soundNotes().sort((a, b) => (a[1].start || 0) - (b[1].start || 0));
    if (sn.length) {
      body.append(h(`<h3 class="fv-vh">Sound notes <span class="dim">${sn.length}</span></h3>`));
      for (const [id, v] of sn) {
        const el = h(`<div class="fv-note"><div class="fv-note-h"><span class="fv-badge k-${esc(v.kind || "")}">${esc(v.kind || "sound")}</span><button class="linkish" data-t="${v.start || 0}" title="Go there">${tsf(v.start || 0)}${v.end > v.start ? ` to ${tsf(v.end)}` : ""}</button><span class="dim">${esc(v.label || "")}</span><span class="spacer"></span><button class="icon-btn ghost sm" data-a="done" title="Mark it done: files it in the note's log">${icon("check")}</button></div><p>${esc(v.note)}</p></div>`);
        $("[data-t]", el).onclick = (e) => { if (vid) { vid.pause(); seekFilm(+e.currentTarget.dataset.t); } };
        $('[data-a="done"]', el).onclick = () => { const d = window.prompt("What changed? (filed with the note)", "Fixed in review"); if (d != null) saveSoundNote(id, { done: d || "done" }); };
        body.append(el);
      }
    }
  } else {
    const done = pins().filter(isDone);
    if (!done.length) { body.append(h(`<p class="fv-empty">Nothing fixed yet.</p>`)); return; }
    const groups = {};
    for (const x of done) (groups[x.done_in || ""] ||= []).push(x);
    for (const [vin, xs] of Object.entries(groups).sort((a, b) => b[0].localeCompare(a[0], undefined, { numeric: true }))) {
      const r = P.renders.find((y) => y.name === vin);
      body.append(h(`<h3 class="fv-vh">${r ? `<button class="linkish" data-file="${esc(r.file)}" title="Play ${esc(short(r))}">${esc(short(r))}</button> · ${esc(ago(r.mtime))}` : esc(vin.replace(/\.(mp4|mov|webm|m4v)$/i, "") || "Done")}</h3>`));
      xs.forEach((x) => body.append(noteCard(x)));
    }
    body.querySelectorAll("[data-file]").forEach((b) => (b.onclick = () => playRender(P.renders.find((r) => r.file === b.dataset.file))));
    body.append(h(`<button class="linkish fv-foot" title="Every version, and what changed in it">Every change: Versions</button>`)).onclick = () => setFold("versions");
  }
}
function noteCard(x) {
  const b = sceneOf(x), st = noteState(x), n = noteN(x), v = versionOf(x);
  const el = h(`<div class="fv-note ${st} ${pickedNote === x.id ? "sel" : ""}" data-id="${esc(x.id)}">
    <div class="fv-note-h"><span class="fv-glyph ${st}">${st === "done" ? icon("check") : n}</span><span class="tc" title="${esc(`${tsf(x.t)}, frame ${Math.round(x.t * fps())}${v ? `, in v${v}` : ""}${x.what?.length ? `, on ${onThing(x.what, x.beat)}` : ""}`)}">${x.end != null ? `${fmtT(x.t)} to ${fmtT(x.end)}` : fmtT(x.t)}</span>${b ? `<span>Scene ${b.n}</span>` : ""}<span class="spacer"></span>${x.at ? `<span class="fv-when" title="${esc(`${x.by && x.by !== "person" ? `From ${byName(x)}` : "Written"} ${whenAt(x.at, true)}`)}">${esc(whenAt(x.at))}</span>` : ""}${x.by && x.by !== "person" ? `<span class="fv-by" title="${esc(`From ${byName(x)}${x.at ? `, ${whenAt(x.at)}` : ""}`)}">${esc(String(byName(x)).slice(0, 2))}</span>` : ""}<button class="icon-btn ghost sm sq" data-a="more" title="More: edit, mark done, delete">${icon("ellipsis")}</button></div>
    <div class="fv-note-t">${esc(x.note)}</div>
    ${st === "done" ? "" : `<div class="fv-note-s">${esc(STATE_WORDS[st])}</div>`}
    ${(x.replies || []).map((r) => `<div class="fv-reply"><b>${esc(byName(r))}${r.render ? ` · ${esc(r.render.replace(/\.(mp4|mov|webm|m4v)$/i, ""))}` : ""}</b>${esc(r.text)}</div>`).join("")}
    ${st === "done" ? `<div class="fv-reply done"><b>Done${x.done_in ? ` in ${esc(x.done_in.replace(new RegExp(`^${P.slug}-`), "").replace(/\.(mp4|mov|webm|m4v)$/i, ""))}` : ""}</b>${esc(x.done || "")}</div><button class="linkish" data-a="reopen" title="Open the note again: it waits to be sent">Reopen</button>` : (x.replies || []).length ? `<button class="linkish" data-a="reply" title="Answer ${esc(SP.ai)} on this note">Reply</button>` : ""}
  </div>`);
  el.onclick = (e) => { if (!e.target.closest("button, textarea")) goNote(x); };
  $('[data-a="more"]', el).onclick = (e) => { e.stopPropagation(); noteMenu(e.currentTarget, x); };
  $('[data-a="reopen"]', el)?.addEventListener("click", () => pinAction(x, "reopen"));
  $('[data-a="reply"]', el)?.addEventListener("click", (e) => {
    const ta = h(`<textarea class="fv-reply-in" rows="2" placeholder="Your answer (Enter sends it with your next notes)" title="Your answer to ${esc(SP.ai)}"></textarea>`);
    e.currentTarget.replaceWith(ta); ta.focus();
    ta.onkeydown = async (ev) => {
      ev.stopPropagation();
      if (ev.key === "Escape") { paintNotes(); return; }
      if (ev.key !== "Enter" || ev.shiftKey) return;
      ev.preventDefault(); const text = ta.value.trim(); if (!text) return;
      try { P.pins = await call(`${prodUrl(P.slug)}/pins/${encodeURIComponent(x.id)}`, { method: "PATCH", body: JSON.stringify({ reply: text, by: "person", sent: false }) }); paintNotes(); toast("Your answer is saved on the note", 1800); }
      catch (er) { toast(`Couldn't save the answer: ${er.message}`); }
    };
  });
  return el;
}
function noteMenu(anchor, x) {
  const items = [
    ...(!isDone(x) ? [{ value: "edit", html: `${icon("pencil")}<span class="lbl">Edit</span>` }] : []),
    ...(!isDone(x) ? [{ value: "done", html: `${icon("check")}<span class="lbl">Mark done myself</span>` }] : [{ value: "reopen", html: `${icon("rotate-cw")}<span class="lbl">Reopen</span>` }]),
    { value: "copy", html: `${icon("copy")}<span class="lbl">Copy the note with its exact place</span>` },
    { value: "delete", danger: true, html: `${icon("trash-2")}<span class="lbl">Delete</span>` },
  ];
  menu(anchor, items, (v) => {
    if (v === "edit") { goNote(x); compose({ t: x.t, x: x.x, y: x.y, pin: x }); }
    else if (v === "copy") copy(`${P.slug}: ${exactLine(x).slice(2)}`, "Copied the note. Paste it to any AI.");
    else pinAction(x, v);
  });
}
async function pinAction(x, action) {
  try {
    if (action === "delete") { if (!confirm(`Delete the note "${x.note}"?`)) return; P.pins = await call(`${prodUrl(P.slug)}/pins/${encodeURIComponent(x.id)}`, { method: "DELETE" }); }
    else if (action === "done") { const d = prompt("What changed? (kept with the note)", "Fixed"); if (d == null) return; P.pins = await call(`${prodUrl(P.slug)}/pins/${encodeURIComponent(x.id)}`, { method: "PATCH", body: JSON.stringify({ done: d || "done" }) }); }
    else if (action === "reopen") {
      P.pins = await call(`${prodUrl(P.slug)}/pins/${encodeURIComponent(x.id)}`, { method: "PATCH", body: JSON.stringify({ status: "open", sent: false }) });
    }
    paintNotes();
  } catch (e) { toast(`Couldn't save: ${e.message}`); }
}
/* Versions: every render of the film (what each changed, the notes it closed), and the scene's own versions */
let versTab = "film";
function foldVersions(body) {
  const b = P.beats[sel];
  const seg = h(`<div class="seg fv-full"><button data-v="film" class="${versTab === "film" ? "on" : ""}" title="Every version of the film, newest first">Film</button><button data-v="scene" class="${versTab === "scene" ? "on" : ""}" title="The versions of the scene under the playhead">${b ? `Scene ${b.n}` : "Scene"}</button></div>`);
  seg.querySelectorAll("button").forEach((x) => (x.onclick = () => { versTab = x.dataset.v; paintFold(); }));
  body.append(seg);
  if (versTab === "film") {
    if (canLive()) body.append(isCut() ? versionRow(liveRender(), "Cut", "The film as it is cut now, from each scene's chosen take. Nothing to render.")
      : versionRow(liveRender(), "Live", "The film from its code, as it is now. Nothing to render."));
    if (!P.renders.length) body.append(h(`<p class="fv-empty">No rendered version yet.${canLive() ? (isCut() ? " Cut plays the chosen takes as they are now." : " Live shows the film as its code is now.") : ""}</p>`));
    // the film exported in other shapes: under the version each was made from (or first, when that version was never rendered in the film's own)
    const shapes = P.shapes || [], shown = P.renders.slice(0, 60), under = new Map();
    for (const s of shapes) { const r = shown.find((x) => !x.beat && x.version === s.version); under.set(r, [...(under.get(r) || []), s]); }
    if (under.has(undefined)) body.append(shapeRows(under.get(undefined), true));
    shown.forEach((r, i) => { const el = versionRow(r, i === 0 ? "Newest" : ""); if (under.has(r)) el.append(shapeRows(under.get(r))); body.append(el); });
  } else if (b) {
    const vs = P.renders.filter((r) => { const w = r.beats?.[b.id], sp = r.span || [0, Infinity]; return w && w[0] >= sp[0] - 0.01 && w[1] <= sp[1] + 0.01; }).slice(0, 18);
    body.append(h(`<p class="fv-hint">Scene ${b.n}, ${esc(b.title)}: the same moment in each version. Click one to see it beside the film.</p>`));
    if (!vs.length) { body.append(h(`<p class="fv-empty">No rendered version has this scene yet.</p>`)); return; }
    const grid = h(`<div class="fv-hist"></div>`);
    for (const r of vs) {
      const [a, e] = r.beats[b.id], tt = a + (e - a) * 0.5, fixed = (b.log || []).filter((l) => l.render === r.name).map((l) => l.done);
      const el = h(`<button class="${r === R ? "cur" : ""} ${r === B && paneMode === "before" ? "cmp" : ""}" title="${esc(`${short(r)}${r.note ? `: ${r.note}` : ""}${fixed.length ? `\nFixed: ${fixed.join("; ")}` : ""}\nClick to see it beside the film`)}"><img loading="lazy" alt="" src="${SP.frameUrl(r.file, tt - (r.offset || 0), 240, r.mtime)}"><span><b>${esc(short(r))}</b>${r === R ? " · on screen" : ""}</span><small>${esc(r.note || "")}</small></button>`);
      el.onclick = () => { if (r === R) return; B = r; paneMode = "before"; store.set(`cr.fvRef.${P.slug}`, true); paintStage(); paneFor(b, "@before", true); paintFold(); };
      const cell = h(`<div class="fv-hcell"></div>`); cell.append(el);
      if (r !== vs[0] || canLive()) cell.append(h(`<button class="linkish fv-restore" title="Ask ${esc(SP.ai)} to make scene ${b.n} like ${esc(short(r))} again. Nothing is swapped now: it leaves a note">Restore this version</button>`)), (cell.lastElementChild.onclick = () => restore(r, b));
      grid.append(cell);
    }
    body.append(grid);
  }
}
/* Restore this version: no file is swapped. A note asks the AI to make the scene (or the film) like that render again,
   and it goes the way every note goes (waiting to be sent, or picked up by a chat that is listening). */
async function restore(r, b) {
  const what = b ? `scene ${b.n}` : "the film";
  const note = `Make ${b ? `scene ${b.n} "${b.title}"` : "the film"} like ${short(r)} again. ${short(r)} is ${r.file}${r.git ? `, rendered from git ${r.git}` : ""}${b ? `; leave the other scenes as they are` : ""}.`;
  try {
    P.pins = await call(`${prodUrl(P.slug)}/pins`, { method: "POST", body: JSON.stringify({ t: b && b.start != null ? +(win(b)[0] + 0.01).toFixed(3) : 0, note, render: R ? (R.live ? "live preview" : R.name) : undefined, by: "person" }) });
    paintNotes(); toast(`A note asks ${SP.ai} to make ${what} like ${short(r)} again. It goes with your other notes.`, 3000, null, "done");
  } catch (e) { toast(`Couldn't leave the note: ${e.message}`); }
}
const restorable = (r) => !r.live && (canLive() || r !== P.renders[0]);
const mb = (n) => (n < 9.95e6 ? `${Math.max(0.1, n / 1e6).toFixed(1)} MB` : `${Math.round(n / 1e6)} MB`);
const lines = (n) => `${n} line${n === 1 ? " doesn't" : "s don't"} fit`;
function shapeRows(list, alone) {
  const el = h(`<div class="fv-shapes ${alone ? "alone" : ""}">${list.map((s, i) => `<div class="fv-shape"><i style="width:${Math.round(Math.min(22, 15 * s.width / s.height))}px"></i><b>${esc(s.shape[0].toUpperCase() + s.shape.slice(1))}${s.format === "gif" ? " GIF" : ""}</b><button class="icon-btn ghost sm" data-i="${i}" title="Save ${esc(s.name)}">${icon("download")}Save</button><p><span class="dim">${alone ? `v${s.version} · ` : ""}${s.width}x${s.height}${s.format === "gif" ? ` · ${mb(s.size)}` : ""}</span>${s.stale ? `<span class="tag old" title="The film has changed since this was exported. Export it again to bring it up to date">Out of date</span>` : ""}</p></div>${s.fit ? `<div class="xp-fit">${icon("triangle-alert")}<span>${esc(`${lines(s.fit.count)}: ${s.fit.said}`)}</span><button class="linkish" data-fix="${i}" title="Copy a request to paste to ${esc(SP.ai)}">Ask ${esc(SP.ai)} to fix it</button></div>` : ""}`).join("")}</div>`);
  el.querySelectorAll("[data-fix]").forEach((b) => (b.onclick = () => copy(list[+b.dataset.fix].fit.ask, `Copied. Paste it to ${SP.ai}.`)));
  el.querySelectorAll("[data-i]").forEach((b) => (b.onclick = () => { SP.canSave(); download(list[+b.dataset.i].file); }));
  return el;
}
function versionRow(r, tag, note) {
  const closed = r.live ? [] : pins().filter((x) => x.done_in === r.name);
  const el = h(`<div class="fv-ver ${R && (r.live ? R.live : r.file === R.file) ? "cur" : ""}">
    <div class="fv-ver-h"><b>${esc(short(r))}</b>${tag ? `<span class="tag">${esc(tag)}</span>` : ""}<span class="spacer"></span><span class="dim">${r.live ? "" : esc(ago(r.mtime))}</span></div>
    ${note || r.note ? `<p>${esc(note || r.note)}</p>` : ""}
    ${r.beat ? `<p class="dim">Only ${/^\d+-\d+$/.test(r.beat) ? "scenes" : "scene"} ${esc(r.beat)}</p>` : ""}
    ${closed.map((x) => `<p class="fv-closed">${icon("check")}Note ${noteN(x)} done: ${esc(x.done || x.note)}</p>`).join("")}
    <div class="fv-ver-acts"><button class="icon-btn ghost sm" data-a="play" title="Play ${esc(short(r))} in the picture">${icon("play")}Play</button>${r.live ? "" : `<button class="icon-btn ghost sm" data-a="before" title="See ${esc(short(r))} beside the film, in step">${icon("columns-2")}Before</button>`}${restorable(r) ? `<button class="icon-btn ghost sm" data-a="restore" title="Ask ${esc(SP.ai)} to make the film like ${esc(short(r))} again. Nothing is swapped now: it leaves a note">${icon("history")}Restore this version</button>` : ""}</div></div>`);
  $('[data-a="restore"]', el)?.addEventListener("click", () => restore(r));
  $('[data-a="play"]', el).onclick = () => playRender(r);
  $('[data-a="before"]', el)?.addEventListener("click", () => { B = r; paneMode = "before"; store.set(`cr.fvRef.${P.slug}`, true); paintStage(); paneFor(P.beats[sel], "@before", true); });
  return el;
}
function playRender(r, at, play) {
  if (!r) return;
  const was = filmT();
  R = r.live ? liveRender() : r; if (B === R) { B = null; paneMode = "ref"; }
  const t = at ? at() : was;
  remember(); draw($("#main"));
  if (vid) { const go = () => { seekFilm(t); if (play) vid.play().catch(() => {}); }; vid.readyState >= 1 ? go() : vid.addEventListener("loadedmetadata", go, { once: true }); }
}

/* the picture and Before change places */
function swapBefore() {
  const b = P.beats[sel], other = beforeFor(b), was = R;
  if (!other || !was || was.live) return;
  playRender(other);
  B = was; paneMode = "before"; paintStage(); paneFor(b, "@before", true);
}

/* ---------- the right column: a plug-in's tabs (a chat), Notes, Controls ---------- */
function TABS() {
  const plug = SP.filmTabs(current()), gone = new Set(plug.map((t) => t.replaces).filter(Boolean));
  const own = [{ id: "notes", label: "Notes", title: "The notes on this film that are open, and copying them for your AI" }].filter((t) => !gone.has(t.id));
  return [...plug.filter((t) => t.first), ...own, ...plug.filter((t) => !t.first)];
}
let sideStop = null;
function paintSide({ keep = false } = {}) {
  const tabs = TABS(), was = side, has = (id) => tabs.some((t) => t.id === id);
  side = has(wish) ? wish : has(side) ? side : tabs[0]?.id || "";
  const seg = $(".fv-sidetabs"); if (!seg) return;
  seg.innerHTML = tabs.map((t) => `<button role="tab" data-t="${esc(t.id)}" class="${t.id === side ? "on" : ""}" title="${esc(t.title || t.label)}">${esc(t.label)}</button>`).join("");
  seg.querySelectorAll("button").forEach((b) => (b.onclick = () => setSide(b.dataset.t)));
  if (!keep || side !== was) paintSideBody();
}
/* each tab asked again whether it is beside this film (when): drawn only when one came or went, and the one being read stays as it is */
function tabsAgain() {
  const tabs = TABS();
  if (tabs.map((t) => t.id).join() === [...document.querySelectorAll(".fv-sidetabs button")].map((b) => b.dataset.t).join()) return;
  const fresh = tabs.find((t) => t.first && t.render && !tabsKnown.has(t.id));
  for (const t of tabs) tabsKnown.add(t.id);
  if (fresh && !wish) side = null;   // (the film opens on it, unless the person had picked another)
  paintSide({ keep: true }); paintTop(); commands();
}
function setSide(id) {
  if (id === "controls") { setFold("controls"); return; }   // Controls was a tab here: a plug-in that asks for it gets the foldout
  if (!TABS().some((t) => t.id === id)) return;
  if (!sideOpen) setSideOpen(true);
  side = wish = id; remember();
  document.querySelectorAll(".fv-sidetabs button").forEach((b) => b.classList.toggle("on", b.dataset.t === id));
  paintSideBody();
}
function setSideOpen(on) { sideOpen = on; store.set("cr.fvSide", on); $(".fscreen")?.classList.toggle("side-off", !on); paintTop(); }
/* the title row's right end, while a film is open: Export, and the right column shown or hidden */
function paintTop() {
  const end = document.getElementById("tabs-view"); if (!end || !filmIsUp()) return;
  const names = TABS().map((t) => t.label).join(" and ");
  end.innerHTML = `${P.making ? "" : `<button class="fv-xbtn" data-a="export"></button>`}<button class="fv-colbtn ${sideOpen ? "on" : ""}" data-a="side" title="${sideOpen ? "Hide" : "Show"} ${esc(names)} (${KB.get("fvSide").map(KB.label).join(" or ")})">${icon("panel-right")}</button>`;
  $('[data-a="export"]', end)?.addEventListener("click", () => exportSheet());
  $('[data-a="side"]', end).onclick = () => setSideOpen(!sideOpen);
  paintExport();
}
function paintSideBody() {
  if (sideStop) { try { sideStop(); } catch (e) { console.error(e); } sideStop = null; }
  const body = $(".fv-side-body"); if (!body || !filmIsUp()) return;
  body.innerHTML = ""; body.dataset.t = side;
  const t = TABS().find((x) => x.id === side);
  SP.filmTabActions($(".fv-side-head"), t, current());
  if (!t) return;
  if (t.render) { try { t.render(body, current()); sideStop = t.stop || null; } catch (e) { console.error(e); body.innerHTML = `<div class="dim">${esc(t.label)} couldn't be shown: ${esc(e.message || e)}</div>`; } return; }
  if (side === "notes") sideNotes(body);
}
/* Notes (without a plug-in's chat): the open notes, who is listening, and Copy notes prompt for your AI */
function sideNotes(body) {
  const w = waiting(), open = openNotes(), all = open.length + extras().length;
  const auto = (P.notes_mode || "auto") === "auto", ws = P.watcher;
  const listen = !auto ? `<span class="fv-listen" title="Manual: notes wait until you copy them for ${esc(SP.ai)}">Notes wait for you to copy them</span>`
    : ws?.state === "waiting" ? `<span class="fv-listen on" title="A chat with ${esc(SP.ai)} picks up your notes as you add them (spliced film watch)"><i></i>${esc(ws.by || SP.Ai)} is listening</span>`
    : ws?.state === "working" ? `<span class="fv-listen busy" title="${esc(`Picked up: ${(ws.notes || []).join(", ")}`)}"><i></i>${esc(ws.by || SP.Ai)} is on ${ws.notes?.length || ""} note${ws.notes?.length === 1 ? "" : "s"}</span>`
    : `<button class="fv-listen off linkish" data-a="listen" title="No chat is listening to this film's notes. Click to copy a prompt that starts one"><i></i>No AI listening</button>`;
  body.append(h(`<div class="fv-sn-head">${listen}<span class="spacer"></span><button class="icon-btn ghost sm sq" data-a="mode" title="Who picks up notes: ${auto ? "any AI working on the film, as you add them (Auto)" : "only when you copy them (Manual)"}">${icon("settings")}</button></div>`));
  $('[data-a="listen"]', body)?.addEventListener("click", () => copy(listenPrompt(), `Prompt copied: paste it into a chat with ${SP.ai} and it picks up your notes as they come`));
  $('[data-a="mode"]', body).onclick = (e) => menu(e.currentTarget, [
    { value: "auto", on: auto, html: `<span class="lbl"><b>Auto</b> <span class="dim">any AI working on the film picks notes up as you add them</span></span>` },
    { value: "manual", on: !auto, html: `<span class="lbl"><b>Manual</b> <span class="dim">notes wait until you copy them</span></span>` }], setNotesMode);
  const list = h(`<div class="fv-sn-list"></div>`);
  if (!open.length) list.append(h(`<p class="fv-empty">Click the picture to leave a note there, or press ${KB.keycaps("fvNote")} for one at the playhead. Each note is saved on the film at once, where ${esc(SP.ai)} reads it.</p>`));
  open.sort((a, b) => a.t - b.t).forEach((x) => list.append(noteCard(x)));
  body.append(list);
  const plugs = h(`<div class="fv-sn-plug"></div>`);
  for (const fn of SP.slots("build.toolbar")) { try { const el = fn({ film: P.slug, notes: open.length, notesPrompt: () => notesPrompt() }); if (el) plugs.append(el); } catch (e) { console.error(e); } }
  const foot = h(`<div class="fv-sn-foot"><span class="fv-sn-line">${w.length ? `${w.length} note${w.length === 1 ? "" : "s"} waiting. Saved on the film; this copies ${w.length === 1 ? "it" : "them"} for ${esc(SP.ai)}.` : all ? `Every open note is with ${esc(SP.ai)}.` : ""}</span>
    <button class="icon-btn sm ${w.length ? "primary" : "ghost"}" data-a="copy" ${all ? "" : "disabled"} title="Copy every open note, each at its exact moment, as one prompt for ${esc(SP.ai)}">${icon("copy")}Copy notes prompt</button></div>`);
  if (plugs.childElementCount) foot.prepend(plugs);
  $('[data-a="copy"]', foot).onclick = async () => { const film = P.slug; await copy(notesPrompt(), `Copied ${all} note${all === 1 ? "" : "s"}. Paste ${all === 1 ? "it" : "them"} to ${SP.ai}.`); markSent(w.map((x) => x.id), film); };
  body.append(foot);
}
const listenPrompt = () => `${skill()} Work through my notes on "${P.title}" (${P.dir}/) as I add them in Spliced. Notes are in auto mode: fix the open ones now (\`${SP.cmd("film")} status ${P.slug}\`), then run \`${SP.cmd("film")} watch ${P.slug} --by "<what you are and where, like Claude Code in Terminal>"\` in the background and pick up the next notes each time it returns.`;
async function setNotesMode(m) {
  if (!P || (P.notes_mode || "auto") === m) return;
  try { Object.assign(P, await call(prodUrl(P.slug), { method: "PATCH", body: JSON.stringify({ notes_mode: m }) })); paintNotes(); toast(m === "auto" ? "Auto: an AI working on this film picks up notes as you add them" : "Manual: notes wait for you to copy them"); }
  catch (e) { toast(`Couldn't switch: ${e.message}`); }
}
/* Controls: how you watch (speed, loop, steps), the reference, what you hear, and the keys */
function foldControls(body) {
  const kk = (id) => KB.keycaps(id);
  const k1 = (id) => KB.get(id).map(KB.label)[0] || "";
  const keyList = [["fvPlay", "Play or pause"], ["fvSceneNext", "Previous, next scene", "fvScenePrev"], ["fvFrameFwd", "One frame back, forward", "fvFrameBack"], ["fvFaster", "Faster, slower", "fvSlower"], ["fvLoop", "Loop this scene"], ["fvRef", "Show the reference"], ["fvInStep", "The reference in step, or at its own pace"], ["fvBefore", "Before"], ["fvNote", "Note at this moment"], ["fvTime", "Copy the exact time"], ["fvSound", "Sound on or off"], ["fvFull", "Full screen"]]
    .map(([id, l, id2]) => `${id2 ? `${k1(id2)} ` : ""}${k1(id)}: ${l}`).join("\n");
  body.append(h(`<div class="fv-ctl">
    <section class="fv-ctl-sec"><h4>Watch</h4>
    <div class="fv-ctl-row"><span class="fv-ctl-l">Speed</span><div class="seg fv-speed">${SPEEDS.map((v) => `<button data-s="${v}" class="${speed === v ? "on" : ""}" title="${{ 0.25: "Quarter speed", 0.5: "Half speed", 1: "Normal speed", 2: "Double speed" }[v]}">${v}</button>`).join("")}</div></div>
    <div class="fv-ctl-row has-sw"><span class="fv-ctl-l">${loopSpan ? "Loop this stretch" : "Loop this scene"}</span><button class="fv-switch ${loop ? "on" : ""}" data-a="loop" role="switch" aria-checked="${loop}" title="Loop the scene under the playhead (${KB.get("fvLoop").map(KB.label).join(" or ")})"><i></i></button>${kk("fvLoop")}</div>
    <div class="fv-ctl-row"><span class="fv-ctl-l">Step</span><div class="fv-steps"><button data-st="-1s" title="Back 1 second">-1 s</button><button data-st="-1f" title="Back one frame (${KB.get("fvFrameBack").map(KB.label).join(" or ")})">-1 f</button><button data-st="1f" title="Forward one frame (${KB.get("fvFrameFwd").map(KB.label).join(" or ")})">+1 f</button><button data-st="1s" title="Forward 1 second">+1 s</button></div></div>
    <div class="fv-ctl-time"><span class="tc" id="fv-ctl-t"></span><span class="spacer"></span><button class="fv-ctl-copy" data-a="copyt" title="Copy the exact time, scene and version for any AI (${KB.get("fvTime").map(KB.label).join(" or ")})">${icon("copy")}Copy</button>${kk("fvTime")}</div></section>
    ${borrows() ? `<section class="fv-ctl-sec"><h4>Reference</h4>
    <div class="fv-ctl-row has-sw"><span class="fv-ctl-l">Show beside the film</span><button class="fv-switch ${refShown() ? "on" : ""}" data-a="ref" role="switch" aria-checked="${refShown()}" title="Show the reference beside the film (${KB.get("fvRef").map(KB.label).join(" or ")})"><i></i></button>${kk("fvRef")}</div>
    <div class="fv-ctl-row"><span class="fv-ctl-l">Play it</span><div class="seg fv-pace"><button data-p="step" class="${inStep ? "on" : ""}" title="In step: fitted to your scene's length (${KB.get("fvInStep").map(KB.label).join(" or ")})">In step</button><button data-p="own" class="${inStep ? "" : "on"}" title="At its own pace: its real rhythm (${KB.get("fvInStep").map(KB.label).join(" or ")})">Own pace</button></div>${kk("fvInStep")}</div>
    <p class="fv-hint fv-pace-now" id="fv-ctl-pace" title="In step fits it to your scene's length. Its own pace shows its real rhythm."></p>
    <p class="fv-hint">In step fits it to your scene's length. Its own pace shows its real rhythm.</p></section>` : ""}
    <section class="fv-ctl-sec"><h4>Listen</h4>
    <div class="fv-ctl-row ln ${soundOn ? "" : "muted"}"><button class="icon-btn ghost sm sq" data-a="mute" title="${soundOn ? "Sound on" : "Sound off"} (${KB.get("fvSound").map(KB.label).join(" or ")})">${icon(soundOn ? "volume-2" : "volume-x")}</button><span class="fv-ctl-l">The film</span><input class="fv-rng" type="range" min="0" max="1" step="0.01" value="${vol}" style="--v:${vol * 100}%" data-a="vol" title="How loud the film plays here"></div>
    ${stemKinds().map((k) => { const x = heard(k), n = STEM_NAMES[k]; return `<div class="fv-ctl-row ln stem ${x.m ? "muted" : ""}"><button class="icon-btn ghost sm sq" data-hm="${k}" title="${x.m ? "Turn on" : "Mute"} the ${n.toLowerCase()} while you review. Alt-click: ${soloOf() === k ? "hear everything again" : `hear only the ${n.toLowerCase()}`}">${icon(x.m ? "volume-x" : "volume-2")}</button><span class="fv-ctl-l">${n}</span><input class="fv-rng" type="range" min="0" max="1" step="0.01" value="${x.v}" style="--v:${x.v * 100}%" data-hv="${k}" title="${n} volume while you review" ${x.m ? "disabled" : ""}></div>`; }).join("")}
    ${borrows() ? `<div class="fv-ctl-row ln ${refMuted ? "muted" : ""}"><button class="icon-btn ghost sm sq" data-a="rmute" title="${refMuted ? "The reference is muted" : "The reference plays its sound"}">${icon(refMuted ? "volume-x" : "volume-2")}</button><span class="fv-ctl-l">Reference</span><input class="fv-rng" type="range" min="0" max="1" step="0.01" value="${refVol}" style="--v:${refVol * 100}%" data-a="rvol" title="How loud the reference plays here"></div>` : ""}
    ${stemsOn() ? `<p class="fv-hint">${soloOf() ? `Only the ${STEM_NAMES[soloOf()].toLowerCase()}. ` : ""}Playing the film's separate tracks, without the mix's ducking. <button class="linkish" data-a="mix" title="Hear the render as it was mixed">Back to the film's mix</button></p>`
      : stemKinds().length ? `<p class="fv-hint">Alt-click a speaker to hear only that track.</p>`
      : SOUND ? `<p class="fv-hint">This film has no separate tracks: its sound is one mix, so music, voice and effects can't be heard apart.</p>` : ""}
    <p class="fv-hint">Only what you hear. The film's mix stays as it is.</p></section>
    <section class="fv-ctl-sec"><p class="fv-hint fv-keyline" title="${esc(keyList)}">Keys: ${esc([k1("fvPlay"), "arrows", k1("fvLoop"), k1("fvRef"), k1("fvNote")].filter(Boolean).join(", "))}. <button class="linkish" data-a="keys" title="See and change every key in Settings">Change them in Settings</button></p></section></div>`));
  body.querySelectorAll("[data-s]").forEach((b) => (b.onclick = () => setSpeed(+b.dataset.s)));
  $('[data-a="loop"]', body).onclick = () => setLoop(!loop);
  body.querySelectorAll("[data-st]").forEach((b) => (b.onclick = () => { const v = b.dataset.st; v.endsWith("f") ? stepFrames(parseInt(v)) : stepSeconds(parseInt(v)); }));
  $('[data-a="copyt"]', body).onclick = () => copy(stamp(), "Copied the exact time. Paste it to any AI.");
  $('[data-a="ref"]', body)?.addEventListener("click", () => setRefShown(!refShown()));
  body.querySelectorAll("[data-p]").forEach((b) => (b.onclick = () => setInStep(b.dataset.p === "step")));
  $('[data-a="mute"]', body).onclick = () => setSound(!soundOn);
  body.querySelectorAll(".fv-rng").forEach((r) => r.addEventListener("input", () => r.style.setProperty("--v", `${r.value * 100}%`)));
  $('[data-a="vol"]', body).oninput = (e) => { vol = +e.target.value; store.set("cr.fvVol", vol); if (!soundOn && vol > 0) setSound(true); applySound(); };   // (the stems follow it too)
  $('[data-a="rmute"]', body)?.addEventListener("click", () => { refMuted = !refMuted; store.set("cr.fvRefMuted", refMuted); if (!refMuted && !soundOn) setSound(true); applyRefSound(); paintControls(); });
  $('[data-a="rvol"]', body)?.addEventListener("input", (e) => { refVol = +e.target.value; store.set("cr.fvRefVol", refVol); if (refMuted) { refMuted = false; store.set("cr.fvRefMuted", false); } applyRefSound(); });
  body.querySelectorAll("[data-hm]").forEach((b) => (b.onclick = (e) => { const k = b.dataset.hm; if (e.altKey) hearOnly(k); else setHear(() => { heard(k).m = !heard(k).m; }); }));
  body.querySelectorAll("[data-hv]").forEach((r) => { r.oninput = () => { const was = stemsOn(); heard(r.dataset.hv).v = +r.value; applySound(); if (was !== stemsOn()) stemPlay(); }; r.onchange = () => paintControls(); });
  $('[data-a="mix"]', body)?.addEventListener("click", hearAll);
  $('[data-a="keys"]', body).onclick = () => { location.hash = "#/settings?sec=keys"; };
  lastCt = "";
}
const paintControls = () => {
  const body = $(".fv-fold-body"); if (fold !== "controls" || !body) return;
  const y = body.scrollTop; paintFold(); body.scrollTop = y;
};
let lastCt = "";
function paintControlsTime(t) {
  const el = document.getElementById("fv-ctl-t"); if (!el) return;
  const b = P.beats[beatAt(t)], txt = `${tsf(t)}   frame ${Math.round(t * fps())}${b ? `   Scene ${b.n}` : ""}`;
  if (txt !== lastCt) { el.textContent = txt; lastCt = txt; }
  const pe = document.getElementById("fv-ctl-pace"), pl = pe && paceLine();
  if (pe && pe.textContent !== pl) { pe.textContent = pl; pe.hidden = !pl; }
}
function paintNotes() {
  paintPinRow(); paintRail();
  if (fold === "notes") paintFold();
  if (side === "notes") paintSideBody();
  notesChanged();
}

/* ---------- a note: click the picture (a spot), or N (the playhead). Saved to the film at once ---------- */
let placeComposer = null;
function closeComposer() { if (composer) { removeEventListener("resize", placeComposer); composer.remove(); composer = null; document.querySelectorAll(".fv-spots .draft, .fv-spots .fv-what").forEach((el) => el.remove()); window.CR?.settle?.(); } }
function compose({ t = P ? moment() : 0, x = null, y = null, end = null, pin = null, prefill = "" } = {}) {
  if (!P) return;
  if (vid && !vid.paused) vid.pause();
  closeComposer();
  const b = P.beats[beatAt(t)];
  // a film playing live says what is under the click. Only a scene of this film is kept as one (an end card's heading is its "title" in film.json)
  const asked = pin || x == null || !vid?.what ? null : vid.what(x, y).then((list) => list.map((w) => { const s = P.beats.find((o) => o.id === w.scene);
    return { ...w, scene: s?.id || "", name: w.name === "heading" && s?.roles?.[0] === "endcard" ? "title" : w.name }; }));
  // a plug-in may take the note into its own composer (SP.slot "film.compose")
  if (!pin) for (const fn of SP.slots("film.compose")) { try { if (fn({ film: current(), t, scene: sceneOut(b), x, y, end, what: asked }) === true) return; } catch (e) { console.error(e); } }
  const film = $(".fv-film"); if (!film) return;
  if (x != null && !pin) $(".fv-spots").append(h(`<span class="fv-spot draft" style="left:${x * 100}%;top:${y * 100}%">${pins().length + 1}</span>`));
  composer = h(`<div class="fv-compose" role="dialog" aria-label="A note">
    <div class="fv-compose-h">${icon("message-square-plus")}<b>${pin ? "Edit the note" : "Note"} ${end != null ? `from ${fmtT(t)} to ${fmtT(end)}` : `at ${fmtT(t)}`}</b>${b ? `<span title="${esc(`${SP.Ai} gets scene ${b.n} at ${tsf(t)}, frame ${Math.round(t * fps())}${R && !R.live ? `, in ${short(R)}` : ""}`)}">Scene ${b.n}</span>` : ""}</div>
    <div class="fv-compose-on" hidden></div>
    <textarea rows="3" placeholder="What should change here?">${esc(pin?.note || prefill)}</textarea>
    <span class="fv-compose-hint dim">Enter to save, Esc to cancel</span>
    <div class="fv-compose-f">${end != null && !pin ? `<button class="icon-btn sm ghost" data-a="loopst" title="Play this stretch over and over">${icon("repeat")}Loop this stretch</button>` : ""}<span class="spacer"></span><button class="icon-btn sm ghost" data-a="x" title="Cancel (Esc)">Cancel</button><button class="icon-btn sm primary" data-a="ok" title="Save the note on the film (Enter)">Save</button></div></div>`);
  // over the whole window (a narrow picture's neighbours would cover it): by the spot, never past the window's edge
  (document.fullscreenElement || document.body).append(composer);
  placeComposer = () => {
    const fr = film.getBoundingClientRect(), cw = composer.offsetWidth, ch = composer.offsetHeight;
    const px = fr.left + (x != null ? x * fr.width : fr.width / 2), py = y != null ? y * fr.height : fr.height * 0.6;
    const left = cw + 16 <= fr.width ? clamp(px - cw / 2, fr.left + 8, fr.right - cw - 8) : fr.left + (fr.width - cw) / 2;
    const top = fr.top + (py + ch + 24 < fr.height ? py + 18 : Math.max(8, py - ch - 18));
    composer.style.left = `${clamp(left, 8, innerWidth - cw - 8)}px`;
    composer.style.top = `${clamp(top, 8, innerHeight - ch - 8)}px`;
  };
  placeComposer(); addEventListener("resize", placeComposer);
  const ta = $("textarea", composer); ta.focus(); ta.setSelectionRange(ta.value.length, ta.value.length);
  // what the note is on, said before it is saved and outlined on the picture; the x leaves only the spot
  let what = [];
  const mine = composer, showOn = (list) => {
    if (composer !== mine) return;
    what = list;
    const row = $(".fv-compose-on", mine), said = onThing(what, null);
    row.hidden = !what.length;
    row.innerHTML = what.length ? `<span title="${esc(`What the film says is under your click: ${said}. ${SP.Ai} gets it with the spot`)}">On ${esc(said)}</span><button class="icon-btn ghost sm sq" data-a="noton" title="Not this: keep only the spot">${icon("x")}</button>` : "";
    document.querySelectorAll(".fv-spots .fv-what").forEach((el) => el.remove());
    if (what[0]?.box) { const [l, tp, w, hh] = what[0].box.map((v) => v * 100); $(".fv-spots").prepend(h(`<span class="fv-what" style="left:${l}%;top:${tp}%;width:${w}%;height:${hh}%"></span>`)); }
    $('[data-a="noton"]', row)?.addEventListener("click", () => { showOn([]); ta.focus(); });
    placeComposer();
  };
  if (pin?.what?.length) showOn(pin.what);
  asked?.then(showOn);
  const save = async () => {
    const note = ta.value.trim(), on = what.map(({ scene, name, words }) => ({ scene, name, words }));
    if (!note) { closeComposer(); return; }
    try {
      P.pins = pin
        ? await call(`${prodUrl(P.slug)}/pins/${encodeURIComponent(pin.id)}`, { method: "PATCH", body: JSON.stringify({ note, ...(pin.what?.length && !on.length ? { what: null } : {}) }) })
        : await call(`${prodUrl(P.slug)}/pins`, { method: "POST", body: JSON.stringify({ t: +t.toFixed(3), note, render: R ? (R.live ? "live preview" : R.name) : undefined, by: "person", ...(x != null ? { x: +x.toFixed(3), y: +y.toFixed(3) } : {}), ...(on.length ? { what: on } : {}), ...(end != null ? { end: +end.toFixed(3) } : {}) }) });
      closeComposer(); paintNotes();
      toast(pin ? "Note saved" : `Note saved on the film at ${fmtT(t)}`, 1600, null, "done");
    } catch (e) { toast(`Couldn't save the note: ${e.message}`); }
  };
  ta.onkeydown = (e) => {
    e.stopPropagation();
    if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); save(); }
    else if (e.key === "Escape") { e.preventDefault(); closeComposer(); }
  };
  $('[data-a="ok"]', composer).onclick = save;
  $('[data-a="x"]', composer).onclick = closeComposer;
  $('[data-a="loopst"]', composer)?.addEventListener("click", () => { closeComposer(); loopSpan = [t, end]; setLoop(true); seekFilm(t); vid?.play().catch(() => {}); toast(`Looping ${fmtT(t)} to ${fmtT(end)}`, 1400); });
}

/* ---------- menus: the film's ⋯ and a scene's ---------- */
/* What is out of date or off about the film, in words: the render on screen against the plan's timing and the code,
   and what the engine itself warns of (a scene with no window, frames not matched, film.json newer). */
function staleWhy(r) {
  if (!r || r.live) return "";
  return r.stale ? "the plan's timing changed after it was rendered" : r.code_newer ? "the film's code changed after it was rendered" : "";
}
/* A prompt for one scene: a plug-in with a chat may take it (SP.slot "film.scene-ask"), else it is copied */
function askScene(b) {
  const text = scenePrompt(b);
  for (const fn of SP.slots("film.scene-ask")) { try { if (fn({ film: current(), scene: sceneOut(b), prompt: text }) === true) return; } catch (e) { console.error(e); } }
  copy(text, `Copied. Paste it to ${SP.ai}.`);
}
function moveToFolder(anchor) {
  if (!window.Folders) return;
  menu(anchor, Folders.items(P.folder || "", icon, true), async (w) => {
    const to = await Folders.pick(w);
    if ((w === "+" && !to) || (to || "") === (P.folder || "")) return;
    try { await call(`${prodUrl(P.slug)}/folder`, { method: "POST", body: JSON.stringify({ folder: to }) }); P.folder = to || ""; toast(to ? `Moved to ${Folders.name(to)}` : "Moved out of its folder", 2000, null, "done"); }
    catch (e) { toast(`Couldn't move it: ${e.message}`); }
  });
}
function filmMenu(anchor) {
  const extra = SP.slots("film.menu").flatMap((fn) => { try { return fn(current()) || []; } catch (e) { console.error(e); return []; } });
  const about = [P.engine === "hyperframes" ? "HyperFrames" : "Remotion", P.dir, `${P.beats.length} scenes`, P.style ? (P.style === "none" ? "no profile" : `profile ${window.Profiles?.get(P.style)?.name || P.style}`) : "", ...plugged("build.about")].filter(Boolean).join(" · ");
  const files = [
    ...(SP.allows("folder") ? [{ value: "folder", html: `${icon("folder-open")}<span class="lbl">Open the film's folder</span>` }] : []),
    ...(R && !R.live && SP.allows("finder") ? [{ value: "finder", html: `${icon("folder-open")}<span class="lbl">Show ${esc(short(R))} in Finder</span>` }] : []),
  ];
  const items = [
    ...warnings().map((w) => ({ head: true, cls: "warn", html: `${icon("triangle-alert")}<span>${esc(w)}</span>` })),
    { head: true, cls: "about", html: esc(about) },
    { value: "rename", sep: true, html: `${icon("pencil")}<span class="lbl">Rename…</span>` },
    { value: "copynotes", sep: true, html: `${icon("copy")}<span class="lbl">Copy notes for another AI</span>` },
    { value: "copytime", html: `${icon("copy")}<span class="lbl">Copy the exact time</span>`, hint: KB.get("fvTime").map(KB.label)[0] },
    ...extra.map((x, i) => (x.sep ? null : { value: `x${i}`, sep: !!extra[i - 1]?.sep, html: `${x.icon ? icon(x.icon) : ""}<span class="lbl">${esc(x.label)}</span>` })).filter(Boolean),
    ...(window.Folders ? [{ value: "move", html: `${icon("folder")}<span class="lbl">Move to folder…</span>${window.Folders.any?.() ? `<span class="c">${esc(Folders.name(P.folder))}</span>` : ""}` }] : []),
    ...files.map((x, i) => (i ? x : { ...x, sep: true })),
    ...(SP.allows("delete") ? [{ value: "delete", sep: true, danger: true, html: `${icon("trash-2")}<span class="lbl">Delete film…</span>` }] : []),
  ];
  menu(anchor, items, (v) => {
    if (v === "copynotes") { const o = [...openNotes(), ...extras()]; if (!o.length) { toast("No open notes to copy"); return; } copy(notesPrompt(), `Copied ${o.length} open note${o.length === 1 ? "" : "s"}. Paste ${o.length === 1 ? "it" : "them"} to ${SP.ai}.`); markSent(waiting().map((x) => x.id)); }
    else if (v === "copytime") copy(stamp(), "Copied the exact time. Paste it to any AI.");
    else if (v === "folder") reveal(P.dir, "open");
    else if (v === "move") moveToFolder(anchor);
    else if (v === "finder") reveal(R.file);
    else if (v === "delete") { vid?.pause(); api.deleteFilm(P.slug, P.title); }
    else if (v === "rename") api.renameFilm(P.slug, P.title);
    else if (v.startsWith("x")) { try { extra[+v.slice(1)].run?.(current()); } catch (e) { console.error(e); toast(e.message || String(e)); } }
  });
}
function sceneMenu(anchor, b) {
  const extra = SP.slots("film.scene-menu").flatMap((fn) => { try { return fn(current(), sceneOut(b)) || []; } catch (e) { console.error(e); return []; } });
  const has = (b.refs || []).length;
  const items = [
    { value: "note", html: `${icon("message-square-plus")}<span class="lbl">Note on this scene</span>`, hint: KB.get("fvNote").map(KB.label)[0] },
    { value: "loop", html: `${icon("repeat")}<span class="lbl">${loop && P.beats[sel] === b ? "Stop looping" : "Loop this scene"}</span>`, hint: KB.get("fvLoop").map(KB.label)[0] },
    { value: "borrow", html: `${icon("git-compare")}<span class="lbl">${has ? "Swap what it borrows…" : "Borrow a scene…"}</span>` },
    ...(has ? [{ value: "unref", html: `${icon("x")}<span class="lbl">Stop borrowing</span>` }] : []),
    { value: "versions", html: `${icon("history")}<span class="lbl">See its versions</span>` },
    { value: "prompt", html: `${icon("copy")}<span class="lbl">Copy a prompt for this scene</span>` },
    { value: "lock", sep: true, html: `${icon(locked(b) ? "lock-open" : "lock")}<span class="lbl">${locked(b) ? "Unlock this scene" : `Lock this scene <span class="dim">${esc(SP.Ai)} asks before changing it</span>`}</span>` },
    { value: "time", html: `${icon("copy")}<span class="lbl">Copy the exact time</span>`, hint: KB.get("fvTime").map(KB.label)[0] },
    ...extra.map((x, i) => ({ value: `x${i}`, sep: i === 0, html: `${x.icon ? icon(x.icon) : ""}<span class="lbl">${esc(x.label)}</span>` })),
  ];
  menu(anchor, items, (v) => {
    const i = P.beats.indexOf(b);
    if (v === "note") { select(i, { seek: true }); setTimeout(() => compose({ t: win(b)[0] + 0.01 }), 30); }
    else if (v === "loop") { select(i, { seek: true }); setLoop(!(loop && sel === i)); if (loop) vid?.play().catch(() => {}); }
    else if (v === "borrow") picker(b);
    else if (v === "unref") setRefs(b, []);
    else if (v === "versions") { select(i, { seek: true }); versTab = "scene"; setFold("versions"); }
    else if (v === "prompt") askScene(b);
    else if (v === "lock") setLock(b, !locked(b));
    else if (v === "time") copy(stamp(Math.max(filmT(), win(b)[0])), "Copied the exact time. Paste it to any AI.");
    else if (v.startsWith("x")) { try { extra[+v.slice(1)].run?.(current(), sceneOut(b)); } catch (e) { console.error(e); toast(e.message || String(e)); } }
  });
}
/* Lock: stored as the status "approved" (the AI reads all five statuses); the AI asks before changing a locked scene */
async function setLock(b, on) {
  try {
    const was = b.status;
    await call(`${prodUrl(P.slug)}/beats/${encodeURIComponent(b.id)}`, { method: "PATCH", body: JSON.stringify({ status: on ? "approved" : (was === "approved" ? "review" : was), by: "person" }) });
    b.status = on ? "approved" : was === "approved" ? "review" : was;
    paintScenes(); if (fold === "words") paintFold();
    toast(on ? `Scene ${b.n} is locked: ${SP.ai} asks before changing it` : `Scene ${b.n} is unlocked`, 2200, null, "done");
  } catch (e) { toast(`Couldn't change the lock: ${e.message}`); }
}
/* What a scene borrows: set from the picker or a pane tab's x (PATCH beats refs: film.py writes the film's own record) */
async function setRefs(b, refs) {
  try {
    await call(`${prodUrl(P.slug)}/beats/${encodeURIComponent(b.id)}`, { method: "PATCH", body: JSON.stringify({ refs }) });
    const before = borrows();
    b.refs = refs.slice(); refKey = null;
    if (before !== borrows()) paintStage();
    paneFor(b, refs[0], true); paintScenes();
    const names = refs.map((k) => BY_KEY[k]).filter(Boolean).map((s) => `${FILMS[s.film]?.title || s.film}, scene ${+((s.id || "").replace(/\D/g, "")) || s.id}`);
    toast(refs.length ? `Scene ${b.n} now borrows ${names.join(" and ")}. Ask ${SP.ai} to rebuild it from ${refs.length > 1 ? "them" : "it"}.` : `Scene ${b.n} borrows nothing now`, 3600, null, "done");
  } catch (e) { toast(`Couldn't change what scene ${b.n} borrows: ${e.message}`); }
}

/* ---------- the Library picker: Swap, Borrow a scene ---------- */
function picker(b) {
  document.querySelector(".fv-picker")?.remove();
  if (vid && !vid.paused) vid.pause();
  let staged = (b.refs || []).slice();
  let q = "", tab = "all";
  const all = Object.values(BY_KEY).filter((s) => s.film && FILMS[s.film] && !String(s.key).startsWith("@"));
  const [a, e] = win(b), mine = e - a;
  const sheet = h(`<div class="imp-scrim fv-picker"><div class="imp-sheet fv-pick" role="dialog" aria-label="Pick what scene ${b.n} borrows">
    <div class="imp-head"><h2>Pick what scene ${b.n} borrows</h2><span class="dim">${esc(b.title)} · ${mine.toFixed(1)} s</span><span class="spacer"></span><button class="icon-btn ghost sm sq" data-a="x" title="Close (Esc)">${icon("x")}</button></div>
    <div class="fv-pick-tools"><div class="seg"><button data-t="all" class="on" title="Every scene in the Library">All scenes</button><button data-t="coll" title="Scenes you saved to a collection">Collections</button><button data-t="film" title="Scenes of the film this scene borrows from now">Same film</button></div><input type="search" placeholder="Search the library" title="Search by film, scene or what is on screen"></div>
    <div class="fv-pick-grid"></div>
    <div class="fv-pick-foot"><span>Scene ${b.n} borrows:</span><span class="fv-pick-chips"></span><span class="spacer"></span><button class="icon-btn sm ghost" data-a="cancel" title="Leave it as it was">Cancel</button><button class="icon-btn sm primary" data-a="use" title="Use these for scene ${b.n}">Use these</button></div></div></div>`);
  document.body.append(sheet); requestAnimationFrame(() => sheet.classList.add("in"));
  const grid = $(".fv-pick-grid", sheet), chips = $(".fv-pick-chips", sheet);
  const label = (k) => { const s = BY_KEY[k]; return !s ? k : s.upload ? s.title || "An upload" : `${FILMS[s.film]?.title || s.film}, scene ${+((s.id || "").replace(/\D/g, "")) || s.id}`; };
  const still = (s) => (s.upload ? (s.upload.kind === "video" ? SP.frameUrl(s.upload.file, 0.5, 360) : fileUrl(s.upload.file)) : SP.frameUrl(FILMS[s.film].file, (s.start + s.end) / 2, 360));
  const paintChips = () => { chips.innerHTML = staged.length ? staged.map((k) => `<span class="fv-chip2">${esc(label(k))}<button data-k="${esc(k)}" title="Stop borrowing this">${icon("x")}</button></span>`).join("") : `<span class="dim">nothing</span>`; chips.querySelectorAll("button").forEach((x) => (x.onclick = () => { staged = staged.filter((k) => k !== x.dataset.k); paintChips(); paintGrid(); })); };
  const paintGrid = () => {
    const ql = q.toLowerCase(), cur = new Set((b.refs || []).map((k) => BY_KEY[k]?.film));
    const colls = new Set(Object.values(collections() || {}).flatMap((c) => c.items.map((x) => x.key)));
    const list = all.filter((s) => (tab !== "film" || cur.has(s.film)) && (tab !== "coll" || colls.has(s.key)) && (!ql || `${s.key} ${s.title} ${FILMS[s.film]?.title} ${s.on_screen || ""}`.toLowerCase().includes(ql))).slice(0, 120);
    grid.innerHTML = "";
    if (!list.length) grid.append(h(`<p class="fv-empty">No scene matches.</p>`));
    for (const s of list) {
      const len = (s.end - s.start) || 0, on = staged.includes(s.key);
      const c = h(`<div class="fv-pc ${on ? "on" : ""}" title="${esc(`${label(s.key)}: ${s.title}`)}"><img loading="lazy" alt="" src="${still(s)}"><div class="fv-pc-ov"><b>${esc(label(s.key))}</b><span>${s.upload && !len ? `A picture · yours is ${mine.toFixed(1)} s` : `${len.toFixed(1)} s · yours is ${mine.toFixed(1)} s`}</span></div>
        <div class="fv-pc-acts">${staged.length && !on ? `<button data-a="use" title="Replace what scene ${b.n} borrows with this">Use instead</button><button data-a="add" title="Borrow this too: ${esc(SP.ai)} mixes them">Add</button>` : on ? `<button data-a="rm" title="Stop borrowing this">Remove</button>` : `<button data-a="use" title="Scene ${b.n} borrows this">Use</button>`}</div></div>`);
      $('[data-a="use"]', c)?.addEventListener("click", () => { staged = [s.key]; paintChips(); paintGrid(); });
      $('[data-a="add"]', c)?.addEventListener("click", () => { if (staged.length < 6) staged.push(s.key); paintChips(); paintGrid(); });
      $('[data-a="rm"]', c)?.addEventListener("click", () => { staged = staged.filter((k) => k !== s.key); paintChips(); paintGrid(); });
      grid.append(c);
    }
  };
  paintChips(); paintGrid();
  // the keys are the sheet's while it is open, wherever the focus has gone (a click on a scene's picture leaves it nowhere)
  const keys = (ev) => { if (!sheet.isConnected) return document.removeEventListener("keydown", keys, true); ev.stopPropagation(); if (ev.key === "Escape") { ev.preventDefault(); close(); } };
  const close = () => { sheet.remove(); document.removeEventListener("keydown", keys, true); };
  sheet.querySelectorAll(".fv-pick-tools [data-t]").forEach((x) => (x.onclick = () => { tab = x.dataset.t; sheet.querySelectorAll(".fv-pick-tools [data-t]").forEach((y) => y.classList.toggle("on", y === x)); paintGrid(); }));
  const inp = $("input", sheet); inp.oninput = () => { q = inp.value; paintGrid(); }; inp.focus();
  document.addEventListener("keydown", keys, true);
  sheet.addEventListener("mousedown", (ev) => { if (ev.target === sheet) close(); });
  $('[data-a="x"]', sheet).onclick = close; $('[data-a="cancel"]', sheet).onclick = close;
  $('[data-a="use"]', sheet).onclick = () => { close(); if (JSON.stringify(staged) !== JSON.stringify(b.refs || [])) setRefs(b, staged); };
}

/* ---------- Export: the sheet asks the size, then the render on screen is saved if it is that size, else the film is rendered ---------- */
let exporting = null;
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
function paintExport() {
  const b = document.querySelector('#tabs-view [data-a="export"]'); if (!b || !filmIsUp()) return;
  const busy = exporting && exporting.slug === P.slug;
  b.disabled = !!exporting;
  const k = KB.get("export").map(KB.label);
  b.innerHTML = busy && exporting.gif ? `${icon("loader")}Making the GIF…` : busy ? `${icon("loader")}Rendering${exporting.step?.of > 1 ? ` ${exporting.step.n} of ${exporting.step.of}` : exporting.progress != null ? ` ${Math.round(exporting.progress * 100)}%` : "…"}` : "Export";
  b.title = `${R && !R.live ? "Export: save the film as a file" : "Export: render the whole film and save it as a file"} (${k.join(" or ")})`;
  b.classList.toggle("primary", !busy && !waiting().length && !!R);
}
function download(file, next = false) {   // next: not the first of several, so what went wrong with an earlier one stays said
  const name = file.split("/").pop(), a = document.createElement("a");
  a.href = SP.downloadUrl(file); a.download = name; a.hidden = true;
  SP.saving(name, file);   // (the app says where it went, or why it couldn't: SP.saved)
  document.body.append(a); a.click(); a.remove();
  toast(SP.native ? `Saving ${name}…` : `Downloading ${name}`, 2600, null, next ? "step" : null);
}
let xSheet = null;
const webLink = (x) => (x?.url && /^https?:\/\//i.test(x.url) ? `<a href="${esc(x.url)}" target="_blank" rel="noopener" title="Open ${esc(x.url)}">${esc(x.link || "Learn more")}</a>` : "");
async function exportSheet() {
  if (!P || P.making || exporting || xSheet) return;
  const slug = P.slug, film = current(), onScreen = R && !R.live ? R.file : "";
  const sheet = xSheet = h(`<div class="imp-scrim ml xp"><div class="imp-sheet lb-sheet xp-sheet" role="dialog" aria-label="Export">
    <div class="imp-head"><h2>Export</h2><button class="icon-btn ghost sm sq" data-a="x" title="Close (Esc)">${icon("x")}</button></div>
    <p class="xp-say"></p><div class="xp-rows"></div><div class="xp-note" hidden></div>
    <div class="imp-foot"><span class="xp-dur"></span><span class="spacer"></span><button class="lb-btn primary" data-a="go" disabled title="Export the film">Export</button></div></div></div>`);
  document.body.append(sheet);
  requestAnimationFrame(() => sheet.classList.add("in"));
  const go = $('[data-a="go"]', sheet);
  const close = () => { if (xSheet !== sheet) return; xSheet = null; removeEventListener("hashchange", close); document.removeEventListener("keydown", key, true); sheet.classList.remove("in"); setTimeout(() => sheet.remove(), 180); };
  const key = (e) => {   // the film's keys wait behind the sheet
    e.stopPropagation();
    if (e.key === "Escape") { e.preventDefault(); close(); }
    else if (e.key === "Enter" && !e.target.closest("button, a")) { e.preventDefault(); go.click(); }
    else if ((e.metaKey || e.ctrlKey) && e.key === "e") e.preventDefault();
  };
  addEventListener("hashchange", close); document.addEventListener("keydown", key, true);
  sheet.addEventListener("mousedown", (e) => { if (e.target === sheet) close(); });
  $('[data-a="x"]', sheet).onclick = close;
  const ask = () => call(`${prodUrl(slug)}/export?file=${encodeURIComponent(onScreen)}`);
  let info;
  try { info = await ask(); }
  catch (e) { close(); toast(`Couldn't export the film: ${e.message}`, 6000, null, "error"); return; }
  if (xSheet !== sheet) return;
  // what plug-ins add (SP.slot "film.export"): locks on sizes, rows of cards, a line of text. Export waits for them
  const plug = (await Promise.all(SP.slots("film.export").map(async (fn) => { try { return await fn(film); } catch (e) { console.error(e); return null; } }))).filter(Boolean);
  if (xSheet !== sheet) return;
  const locks = Object.assign({}, ...plug.map((x) => x.lock || {}));
  const rows = plug.flatMap((x) => x.rows || []).filter((r) => r?.id && r.options?.length);
  const notes = plug.map((x) => (typeof x.note === "string" ? { text: x.note } : x.note)).filter((x) => x?.text);
  // Format: a video, or a GIF made from one (gif.py), which has sizes of its own and says about how large it will be
  let format = "mp4", weighs = null;   // weighs: about how many bytes in each size (gif.about), asked the first time GIF is picked
  const all = { mp4: info.sizes, gif: info.gif.sizes }, isGif = () => format === "gif";
  for (const f in all) all[f] = all[f].map((s) => ({ ...s, lock: locks[s.id] }));
  const mine = all.mp4.findIndex((s) => s.own), usual = all.gif.findIndex((s) => s.id === info.gif.usual);
  const first = (list, upTo) => { const free = list.filter((s) => !s.lock); return (free.filter((s) => list.indexOf(s) <= upTo).pop() || free[0])?.id; };
  const size = { mp4: first(all.mp4, mine), gif: first(all.gif, usual) }, sized = () => all[format].find((s) => s.id === size[format]);
  const chosen = Object.fromEntries(rows.map((r) => [r.id, (r.options.find((o) => o.selected && !o.lock) || r.options.find((o) => !o.lock))?.id]));
  let why = null;   // the locked card last clicked: {row, lock}
  const reuse = () => { const s = sized(), r = info.render; return !isGif() && picked.has(own) && !rows.length && r && s && r.width === s.width && r.height === s.height ? r.file : null; };
  // the video a GIF of the film's own shape is made from with nothing rendered: the one on screen, or the newest when it is the film as it is
  const from = () => { const s = sized(), v = info.gif.video; return isGif() && picked.has(own) && !rows.length && v && s && Math.min(v.width, v.height) >= Math.min(s.width, s.height) ? v.file : null; };
  // Shapes: the same film laid out in others, each a file of its own. Ticking one asks whether its words fit there (reshape.look); a line
  // that doesn't fit is said, with what to ask the AI, and the shape can be exported all the same
  const S = info.shapes, own = S.own, picked = new Set([own]), checking = new Map();   // checking: {shape: the look on its way}
  let looked = info.looked || {};
  const px = (s) => {
    if (isGif()) { const g = sized() || s, k = Math.min(1, Math.min(g.width, g.height) / Math.min(s.width, s.height)); return `${Math.round(s.width * k)}x${Math.round(s.height * k)}`; }
    const z = s.sizes.find((x) => x.id === size.mp4) || (size.mp4 ? s.sizes[s.sizes.length - 1] : s); return `${z.width}x${z.height}`;
  };   // (a shape with no 4K is made as large as it goes)
  const picture = (s) => {
    const l = looked[s.id], box = `style="aspect-ratio:${s.width}/${s.height};--r:${s.width / s.height}"`;
    if (l?.still) return `<img alt="" ${box} src="${prodUrl(slug)}/shapes/${s.id}.jpg?v=${l.still}">`;
    const r = s.own && (R && !R.live && !R.beat ? R : P.renders.find((x) => !x.beat));
    return r ? `<img alt="" ${box} src="${SP.frameUrl(r.file, (info.duration || 0) * 0.4, 480, r.mtime)}">` : `<i ${box}></i>`;
  };
  const shapeCard = (s) => {
    const on = picked.has(s.id), l = looked[s.id], warn = s.can && l?.state === "warn";
    const sub = !s.can ? "Not yet" : checking.has(s.id) ? "Checking its words…" : warn ? lines(l.count) : px(s);
    const tip = !s.can ? S.why : `${on ? "Leave out" : "Export"} ${s.label.toLowerCase()}, ${px(s)}${s.own ? ", the film's own shape" : ""}`;
    return `<button class="xp-card xp-shape ${on ? "on" : ""} ${s.can ? "" : "off"}" role="checkbox" aria-checked="${on}" ${s.can ? "" : `aria-disabled="true"`} data-shape="${s.id}" title="${esc(tip)}">
      <i class="xp-tick">${on ? icon("check") : ""}</i><span class="xp-pic">${picture(s)}</span><b>${esc(s.label)}</b><span class="${warn ? "warn" : ""}">${esc(sub)}</span></button>`;
  };
  const shapeLine = (id, text, ask, label) => `<div class="xp-fit" role="status">${icon("triangle-alert")}<span>${esc(text)}</span>${ask ? `<button class="linkish" data-ask="${id}" title="Copy a request to paste to ${esc(SP.ai)}">${esc(label)}</button>` : ""}</div>`;
  const shapesRow = () => `<div class="xp-k">Shapes</div><div class="xp-cards xp-shapes" role="group" aria-label="Shapes">${S.shapes.map(shapeCard).join("")}</div>`
    + (S.can ? S.shapes.filter((s) => picked.has(s.id) && looked[s.id]?.said).map((s) => shapeLine(s.id, `${s.label}: ${looked[s.id].said}`, looked[s.id].ask, `Ask ${SP.ai} to fix it`)).join("")
      : shapeLine("", S.why, S.ask, `Ask ${SP.ai} to make it fit every shape`));
  async function tick(s) {
    if (!s.can) return;
    if (picked.delete(s.id)) { paint(); return; }
    picked.add(s.id);
    if (s.own || looked[s.id] || checking.has(s.id)) { paint(); return; }
    const looking = look(s); checking.set(s.id, looking); paint();
    looked[s.id] = await looking; checking.delete(s.id);
    if (xSheet === sheet) paint();
  }
  async function look(s) {
    try { const r = await call(`${prodUrl(slug)}/shapes`, { method: "POST", body: JSON.stringify({ shape: s.id }) }); looked = { ...looked, ...r.looked }; return r.look; }
    catch (e) { return { state: "unknown", said: `couldn't check whether its words fit: ${e.message}` }; }
  }
  const about = (s) => weighs?.bytes?.[s.id];
  async function weigh() {
    if (weighs) return;
    weighs = {};
    try { weighs = await call(`${prodUrl(slug)}/gif?file=${encodeURIComponent(info.gif.video?.file || onScreen)}`); }
    catch { weighs = { failed: true }; }   // (the sizes say their pixels instead)
    if (xSheet === sheet) paint();
  }
  const large = () => {
    const s = sized(), n = isGif() && s && about(s);
    if (!n || n < info.gif.large) return "";
    const less = all.gif.some((x) => !x.lock && x.width < s.width && about(x) < info.gif.large);   // (a smaller one that is too large as well is no way out)
    return shapeLine("", `This GIF ${weighs.tried ? "will" : "could"} be about ${mb(n)}. Many places won't take one that large: ${less ? "pick a smaller size, or MP4" : "pick MP4 instead"}.`);
  };
  const FORMATS = [{ id: "mp4", label: "MP4", says: "Video, with its sound", title: "Export a video" }, { id: "gif", label: "GIF", says: "Loops by itself, no sound", title: "Export a GIF: it plays by itself in a page, a chat or an email, over and over" }];
  const sizeSays = (s, i) => isGif() ? (about(s) ? `About ${mb(about(s))}${picked.size > 1 ? " each" : ""}` : weighs?.failed ? `${s.width}x${s.height}` : "Checking its size…") : (s.own ? "This film's own" : i < mine ? "Smaller file" : i === all.mp4.length - 1 ? "Largest file" : "Larger file");
  const card = (row, o, on, body) => `<button class="xp-card ${on ? "on" : ""} ${o.lock ? "locked" : ""}" data-row="${esc(row)}" data-id="${esc(o.id)}" aria-pressed="${on}" title="${esc(o.lock ? o.lock.reason || "Locked" : o.title || `Export ${o.label}`)}">${o.lock ? `<i class="xp-mark">${icon("lock")}</i>` : on ? `<i class="xp-mark xp-dot"></i>` : ""}${body}</button>`;
  const said = (row) => (why?.row === row ? `<div class="xp-why" role="status">${icon("lock")}<span>${esc(why.lock.reason || "Locked")}</span>${webLink(why.lock)}</div>` : "");
  const paint = () => {
    const at = document.activeElement?.closest?.(".xp-card"), n = picked.size, others = n > (picked.has(own) ? 1 : 0);
    $(".xp-say", sheet).textContent = others ? `Each shape is laid out from this film${isGif() ? ", rendered in turn and made into a GIF" : " and rendered in turn"}. You can keep working.`
      : from() ? `The GIF is made from ${from() === onScreen ? "the render on screen" : "the newest render"}. You can keep working.`
      : isGif() ? "The film is rendered first, then made into a GIF. It takes a few minutes, and you can keep working."
      : reuse() ? "Save the render on screen as a video file." : "The film is rendered first. It takes a few minutes, and you can keep working.";
    $(".xp-rows", sheet).innerHTML = shapesRow()
      + `<div class="xp-k">Format</div><div class="xp-cards">${FORMATS.map((f) => card("@format", f, f.id === format, `<b>${f.label}</b><span>${f.says}</span>`)).join("")}</div>`
      + `<div class="xp-k">Resolution</div><div class="xp-cards">${all[format].map((s, i) => card("", { ...s, title: `Export at ${s.label}: ${s.width}x${s.height}${n > 1 || !picked.has(own) ? ` in ${own}` : ""}` }, s.id === size[format], `<b>${esc(s.label)}</b><span>${sizeSays(s, i)}</span>`)).join("")}</div>${said("")}${large()}`
      + rows.map((r) => `<div class="xp-k">${esc(r.label || "")}</div><div class="xp-cards wide">${r.options.map((o) => card(r.id, o, o.id === chosen[r.id], `${o.image ? `<img src="${esc(o.image)}" alt="">` : ""}<span class="xp-t"><b>${esc(o.label)}</b>${o.note ? `<span>${esc(o.note)}</span>` : ""}</span>`)).join("")}</div>${said(r.id)}`).join("");
    sheet.querySelectorAll(".xp-shape").forEach((b) => (b.onclick = () => tick(S.shapes.find((s) => s.id === b.dataset.shape))));
    sheet.querySelectorAll("[data-ask]").forEach((b) => (b.onclick = () => copy(b.dataset.ask ? looked[b.dataset.ask].ask : S.ask, `Copied. Paste it to ${SP.ai}.`)));
    if (at?.dataset.shape) sheet.querySelector(`.xp-shape[data-shape="${at.dataset.shape}"]`)?.focus();
    else if (at) sheet.querySelector(`.xp-card[data-row="${CSS.escape(at.dataset.row)}"][data-id="${CSS.escape(at.dataset.id)}"]`)?.focus();
    $(".xp-dur", sheet).innerHTML = info.duration ? `${icon("play")}<span>${n} file${n === 1 ? "" : "s"}, <b>${fmtT(info.duration)}</b>${n > 1 ? " each" : ""}</span>` : "";
    go.textContent = n > 1 ? `Export ${n} files` : "Export";
    sheet.querySelectorAll(".xp-card:not(.xp-shape)").forEach((b) => (b.onclick = () => {
      const row = b.dataset.row, o = (row === "@format" ? FORMATS : row ? rows.find((r) => r.id === row).options : all[format]).find((x) => String(x.id) === b.dataset.id);
      if (o.lock) why = { row, lock: o.lock };
      else { why = null; if (row === "@format") { format = o.id; if (isGif()) weigh(); } else if (row) chosen[row] = o.id; else size[format] = o.id; }
      paint();
      sheet.querySelector(`.xp-card[data-row="${CSS.escape(row)}"][data-id="${CSS.escape(String(o.id))}"]`)?.focus();
    }));
    go.disabled = !size[format] || !n || rows.some((r) => !chosen[r.id]);
    edges();
  };
  // (a soft edge where there are more rows, above or below)
  const scroller = $(".xp-rows", sheet), edges = () => { const e = scroller, end = e.scrollHeight - e.clientHeight; e.classList.toggle("up", e.scrollTop > 2); e.classList.toggle("down", e.scrollTop < end - 2); };
  scroller.addEventListener("scroll", edges, { passive: true });
  new ResizeObserver(edges).observe(scroller);
  const line = $(".xp-note", sheet);
  line.hidden = !notes.length;
  line.innerHTML = notes.map((x) => `<span>${esc(x.text)} ${webLink(x)}</span>`).join("");
  paint();
  go.focus();
  go.onclick = async () => {
    if (go.disabled) return;
    if (from()) {   // asked again: when the film has changed while the sheet was open, it is rendered first
      go.disabled = true;
      info.gif.video = await ask().then((x) => x.gif.video, () => null);
      if (xSheet !== sheet) return;
    }
    const file = reuse(), left = S.shapes.map((s) => s.id).filter((x) => picked.has(x) && !(file && x === own));
    const others = left.some((x) => x !== own), of = !others && from();   // (with other shapes too, the engine finds the video of the film's own)
    const choice = { resolution: size[format], ...(isGif() ? { format } : {}), ...(of ? { of } : {}), ...(rows.length ? { options: { ...chosen } } : {}), ...(others ? { shapes: left } : {}) };
    close();
    SP.canSave();   // (in the app: macOS asks about Downloads now, while the person is here)
    if (file) download(file);
    // (a shape still being checked: what is found is said when the film has been exported)
    if (left.length) exportFilm(choice, left.filter((x) => checking.has(x)).map((x) => checking.get(x).then((got) => got.said && `${x}: ${got.said}`)));
  };
}
async function exportFilm(choice, late = []) {
  if (!P || exporting) return;
  const slug = P.slug;
  exporting = { slug, title: P.title, progress: null, gif: !!choice?.of }; paintExport();   // (gif: made from a render there is, so nothing is rendered)
  try {
    let j = (await call(`${prodUrl(slug)}/render`, { method: "POST", body: JSON.stringify(choice || {}) })).job;
    toast(exporting.gif ? `Making a GIF of ${exporting.title}. You can keep working` : `Rendering ${exporting.title} to export it. It takes a few minutes; you can keep working`, 3600);
    while (j && j.state === "running") { await sleep(1500); j = (await call(`${prodUrl(slug)}/render`)).job; exporting.progress = j?.progress ?? null; exporting.step = j?.step; paintExport(); }
    const files = (choice?.shapes ? j?.files : j?.state === "done" && j.file && [j.file]) || [];
    if (!files.length) throw new Error(j?.said || "the render stopped without finishing");
    for (const [i, f] of files.entries()) { if (i) await sleep(600); download(f, i > 0); }   // (one after another: a browser drops the second of two at once)
    const some = choice?.shapes && j.state !== "done", title = exporting.title;
    const done = some ? `Exported ${files.length} of ${choice.shapes.length}: ${j.said || "the render stopped"}` : `${SP.native ? "Saved" : "Downloading"} ${files.length} file${files.length > 1 ? "s" : ""}`;
    const wrong = $("#toast.show.err")?.textContent || "", all = [done.replace(/\.$/, ""), wrong].filter(Boolean).join(". ");   // (a plug-in that couldn't finish a file has said so)
    if (some) toast(all, 8000, null, "error"); else if (files.length > 1) toast(done, 2600, null, "step");
    exporting = null;
    paintExport();
    if (filmIsUp() && P.slug === slug) reload();
    const missed = (await Promise.all(late)).filter(Boolean);
    if (missed.length) toast(`${all}. ${missed.map((x) => `${title}, ${x}`).join(" ")}`, 12000, null, "error");
  } catch (e) { exporting = null; paintExport(); toast(`Couldn't export the film: ${e.message}`, 6000, null, "error"); }
}
async function reveal(path, how = "reveal") {
  try { await call("/api/reveal", { method: "POST", body: JSON.stringify({ path, how }) }); toast(how === "open" ? `Opening ${path.split("/").pop()}` : `Showing ${path.split("/").pop()} in Finder`); }
  catch (e) { toast(`Couldn't open it: ${e.message}`); }
}

/* ---------- full screen: the film, its reference and the transport ---------- */
function toggleFull() {
  const c = $(".fv-center"); if (!c) return;
  if (document.fullscreenElement) document.exitFullscreen().catch(() => {});
  else (c.requestFullscreen ? c.requestFullscreen() : Promise.reject()).catch(() => toast("Full screen isn't available in this browser"));
}
// the scene playing, named in full screen (the tracks aren't there to say it)
function paintNow() { const el = $(".fv-now"), b = P?.beats[nowIdx]; if (el) el.textContent = b ? `Scene ${b.n} · ${shown(b.title)}` : ""; }
// only what is inside the full-screen element shows: the toast goes in with it, and comes back out
document.addEventListener("fullscreenchange", () => {
  const t = $("#toast"); if (t) (document.fullscreenElement || document.body).append(t);
  if (filmIsUp()) { paintTransport(); paintNow(); }
});

/* ---------- live: new notes, closed notes, a new render, the film's code changing ---------- */
let watching = 0;   // the one loop that asks for the film: a newer one, or leaving the film, ends the one before it
function watch() {
  clearTimeout(pollT);
  const mine = ++watching;
  seenRenders = Object.fromEntries(P.renders.map((r) => [r.file, r.mtime]));
  const slug = P.slug;
  // the next look is booked once this one is over, so there is never more than one waiting or on its way
  const again = () => { if (mine === watching) pollT = setTimeout(async () => { try { await look(); } finally { again(); } }, P?.making ? 1200 : 4000); };
  const look = async () => {
    if (document.hidden || !filmIsUp() || P.slug !== slug) return;
    // (an answer that never comes is given up on, so the next look is still booked)
    const late = new AbortController(), t = setTimeout(() => late.abort(), 15000);
    let np; try { np = await call(prodUrl(slug), { signal: late.signal }); } catch { return; } finally { clearTimeout(t); }
    if (mine !== watching || !P || P.slug !== slug) return;
    livePins(np);
    if (P.making) { keepMaking(np); paintPill(); return; }
    paintPill();   // (a line nobody has touched for a while goes)
    let repaint = false;
    for (const b of P.beats) { const nb = np.beats.find((x) => x.id === b.id); if (nb && (nb.status !== b.status || nb.changed !== b.changed || JSON.stringify(nb.refs) !== JSON.stringify(b.refs) || nb.copy !== b.copy)) { Object.assign(b, { status: nb.status, changed: nb.changed, refs: nb.refs, copy: nb.copy, in_film: nb.in_film, review: nb.review }); repaint = true; } }
    if (repaint) { paintScenes(); paintWords(); keepTyping(); }
    if (np.title !== P.title) { retitle(slug, np.title); api.titled(slug, np.title); }   // renamed by the AI or in another window
    if (np.notes_mode !== P.notes_mode || JSON.stringify(np.watcher) !== JSON.stringify(P.watcher)) { P.notes_mode = np.notes_mode; P.watcher = np.watcher; if (side === "notes") paintSideBody(); }
    if (isCut()) {   // a take chosen, a trim, a scene added, a render under way: the new cut plays at once
      const cutState = (f) => JSON.stringify([f.play, f.queue, f.beats.map((b) => [b.id, b.title, b.takes, b.take])]);
      if (cutState(np) !== cutState(P)) {
        Object.assign(P, { beats: np.beats, play: np.play, queue: np.queue, duration: np.duration, code_t: np.code_t, warnings: np.warnings });
        sel = Math.min(sel, Math.max(0, P.beats.length - 1));
        if (vid?.cut) vid.reload(P.play, P.duration); else if (R?.live || (!vid && canLive())) { R = liveRender(); mountFilm(); }
        paintTracks(); paintTransport();
      }
    } else if (byHand() && np.hand && (np.code_t !== P.code_t || JSON.stringify(np.hand) !== JSON.stringify(P.hand))) { await handQueue; if (P?.slug === slug && np.code_t >= P.code_t) showHand(np);
    } else if (np.code_t && np.code_t !== P.code_t) { P.code_t = np.code_t; if (vid?.live) vid.reload(); }
    if (JSON.stringify(np.shapes) !== JSON.stringify(P.shapes)) { P.shapes = np.shapes; if (fold === "versions") paintFold(); }   // (one more exported, or all out of date)
    const fresh = np.renders.filter((r) => !(r.file in seenRenders) || r.mtime > seenRenders[r.file] + 0.5);
    if (fresh.length && fresh.every((r) => Date.now() / 1000 - r.mtime > 3)) {
      for (const r of fresh) seenRenders[r.file] = r.mtime;
      const onNewest = R && !R.live && R === P.renders[0];
      P.renders = np.renders;
      if (onNewest) { const r = P.renders[0]; toast(`New version ready: ${short(r)}${r.note ? `: ${r.note}` : ""}`, 3600, [{ label: "Play it", run: () => playRender(r) }]); }
      else toast(`New version ready: ${short(np.renders[0])}`, 3600, [{ label: "Play it", run: () => playRender(P.renders[0]) }]);
      if (fold === "versions") paintFold();
      paintTransport();
    }
  };
  again();
}
// a film being made, drawn again where it changed and nowhere else (a plug-in's chat beside it is left alone): its
// scenes as they are written, the status on the stage until there is something to look at, then the film itself
function keepMaking(np) {
  const state = (m, f) => JSON.stringify([m, f.code_t, f.beats.map((b) => [b.id, b.title, b.start, b.end, b.copy, b.in_film])]);
  const now = np.making?.stage === "ready" ? null : np.making || null;
  if (state(P.making, P) === state(now, np) && now) return;
  const resized = np.format !== P.format;
  Object.assign(P, { beats: np.beats, duration: np.duration, format: np.format, renders: np.renders, code_t: np.code_t, title: np.title, warnings: np.warnings, making: now, shapes: np.shapes });
  seenRenders = Object.fromEntries(P.renders.map((r) => [r.file, r.mtime]));
  sel = Math.min(sel, Math.max(0, P.beats.length - 1));
  $(".fscreen")?.style.setProperty("--ar", aspect());
  if (vid?.live && !resized) { if (!now) $("#fv-screen .mk")?.remove(); else if ($("#fv-screen .mk")) window.Making.update(now); vid.reload(); if (!now) loadSound(); }
  else if (!now) { R = canLive() ? liveRender() : P.renders[0] || null; mountFilm(); loadSound(); }
  else if (vid && !resized) {}   // (a render the person chose to play stays)
  else if (drawable()) { R = liveRender(); mountFilm(); lookAtMade(); }
  else if ($("#fv-screen .mk")) window.Making.update(now);
  else mountFilm();
  paintTracks(); paintTransport(); paintStage(); paintTop(); layoutStage(); if (fold === "words" || fold === "versions") paintFold();
  announce();
}
function livePins(np) {
  const key = (l) => JSON.stringify((l || []).map((x) => [x.id, x.status, x.note, x.t, x.sent_at, (x.replies || []).length]));
  if (key(np.pins) === key(P.pins)) return;
  const before = new Set(pins().map((x) => x.id)), wasOpen = new Set(openNotes().map((x) => x.id));
  const added = (np.pins || []).filter((x) => !before.has(x.id)), closed = (np.pins || []).filter((x) => x.status === "done" && wasOpen.has(x.id));
  P.pins = np.pins || [];
  paintNotes();
  if (closed.length && !added.length) toast(closed.length === 1 ? `Done${closed[0].done_in ? ` in ${closed[0].done_in.replace(new RegExp(`^${P.slug}-`), "").replace(/\.(mp4|mov|webm|m4v)$/i, "")}` : ""}: ${closed[0].done}` : `${closed.length} notes done`, 4200, null, "done");
  if (added.length) toast(added.length === 1 ? `New note at ${fmtT(added[0].t)}${added[0].by !== "person" ? ` from ${byName(added[0])}` : ""}: ${added[0].note}` : `${added.length} new notes`, 3600);
}
// the film on screen has a new title (renameFilm in app.js)
function retitle(slug, title) {
  if (P?.slug !== slug) return;
  P.title = title;
  const h1 = $(".fv-vhead h1"); if (h1) h1.textContent = title;
  announce();
}
async function reload() { if (window.CR?.noting?.()) { CR.rerender(); return; } /* (once the note is closed) */ await inPlace(() => render($("#main"), P.slug)); }

function scriptMarkdown() {
  const rows = P.beats.map((b) => `| ${b.n} | ${b.start == null ? "" : tsf(win(b)[0])} | ${b.act || ""} | ${b.title} | ${scriptCopy(b).replace(/\n/g, " ")} | ${scriptVo(b).replace(/\n/g, " ")} |`);
  return [`# ${P.title}: the script`, "", "| # | Time | Section | Picture | On screen | Voice-over |", "| --- | --- | --- | --- | --- | --- |", ...rows].join("\n");
}

/* ---------- ⌘K: what isn't on screen ---------- */
function commands() {
  if (!window.CR?.command) return;
  CR.uncommand("fv.");
  const on = filmIsUp;
  const cmd = (id, title, run, extra = {}) => CR.command({ id: `fv.${id}`, title, group: "Film", when: on, run, ...extra });
  cmd("copynotes", "Copy notes for another AI", () => { copy(notesPrompt(), `Copied. Paste it to ${SP.ai}.`); markSent(waiting().map((x) => x.id)); }, { when: () => on() && openNotes().length + extras().length > 0 });
  cmd("listen", "Copy a prompt that has an AI pick up notes as they come", () => copy(listenPrompt(), `Prompt copied: paste it into a chat with ${SP.ai}`));
  cmd("note", "Note at this moment", () => compose(), { keys: "N" });
  cmd("loop", "Loop this scene", () => setLoop(!loop), { keys: "L" });
  cmd("ref", "Show or hide the reference", () => setRefShown(!refShown()), { keys: "H", when: () => on() && borrows() });
  cmd("before", "Before: the last version of this scene", () => showBefore(), { keys: "B" });
  for (const v of SPEEDS) cmd(`speed-${v}`, v === 1 ? "Normal speed" : `Play at ${v}× speed`, () => setSpeed(v));
  cmd("instep", "The reference: in step, or at its own pace", () => setInStep(!inStep), { keys: "S", when: () => on() && borrows() });
  cmd("export", "Export: save the film as a file", () => exportSheet(), { keys: "⌘E", when: () => on() && !exporting });
  cmd("script", "Copy the script as a table", () => copy(scriptMarkdown(), "Script copied as a table"));
  cmd("zoomin", "Zoom the tracks in", () => setZoom(zoom * 1.6), { keys: "=" });
  cmd("zoomout", "Zoom the tracks out", () => setZoom(zoom / 1.6), { keys: "-" });
  cmd("zoomfit", "Show the whole film on the tracks", () => setZoom(1), { keys: "0" });
  cmd("zoomscene", "Zoom the tracks to this scene", () => P.beats[sel] && zoomToScene(P.beats[sel]));
  for (const k of Object.keys(STEM_NAMES)) cmd(`hear-${k}`, `Hear only the ${STEM_NAMES[k].toLowerCase()}`, () => { if (soloOf() !== k) hearOnly(k); }, { when: () => on() && stemKinds().length > 1 && stemKinds().includes(k) });
  cmd("hear-all", "Hear the film's mix again", () => hearAll(), { when: () => on() && stemsOn() });
  cmd("undo", "Undo the last change made by hand", () => handBack(false), { keys: "⌘Z", when: () => on() && byHand() && !!P.hand.undo });
  cmd("redo", "Redo the change made by hand", () => handBack(true), { keys: "⇧⌘Z", when: () => on() && byHand() && !!P.hand.redo });
  cmd("reload", "Reload the plan and renders", () => reload());
  cmd("rename", "Rename the film…", () => api.renameFilm(P.slug, P.title));
  cmd("folder", "Open the film's folder", () => reveal(P.dir, "open"), { when: () => on() && SP.allows("folder") });
  for (const f of FOLDS()) if (!f.sep) cmd(`fold-${f.id}`, `Show ${f.label}`, () => setFold(f.id));
  for (const t of TABS()) cmd(`tab-${t.id}`, `Show ${t.label} on the right`, () => setSide(t.id));
}

/* ---------- keys (rebindable: keys.js, Settings) ---------- */
const hands = (e) => byHand() && (KB.is(e, "fvUndo") || KB.is(e, "fvRedo"));
function onKey(e) {
  if (!filmIsUp() || composer || (e.metaKey && !KB.is(e, "export") && !KB.is(e, "fvSide") && !hands(e)) || (e.ctrlKey && !hands(e)) || e.altKey) return false;
  if (document.querySelector(".fv-picker, .imp-scrim")) return false;
  const K = KB, b = K.of(e), exact = (id) => K.get(id).includes(b);
  // exact bindings first: KB.is counts Shift+Arrow as the plain arrow, and here they are different actions
  if (hands(e)) handBack(K.is(e, "fvRedo"));
  else if (K.is(e, "export")) { exportSheet(); }
  else if (K.is(e, "fvSide")) setSideOpen(!sideOpen);
  else if (exact("fvFrameBack")) stepFrames(-1);
  else if (exact("fvFrameFwd")) stepFrames(1);
  else if (exact("fvScenePrev")) stepScene(-1);
  else if (exact("fvSceneNext")) stepScene(1);
  else if (K.is(e, "tlIn")) setZoom(zoom * 1.6);
  else if (K.is(e, "tlOut")) setZoom(zoom / 1.6);
  else if (K.is(e, "tlFit")) setZoom(1);
  else if (K.is(e, "fvPlay")) togglePlay();
  else if (K.is(e, "fvFaster")) stepSpeed(1);
  else if (K.is(e, "fvSlower")) stepSpeed(-1);
  else if (K.is(e, "fvLoop")) { setLoop(!loop); toast(loop ? `Looping scene ${P.beats[sel]?.n}` : "Playing the film through", 1200); }
  else if (K.is(e, "fvRef")) { if (borrows()) setRefShown(!refShown()); else toast("No scene of this film borrows from the Library yet", 1600); }
  else if (K.is(e, "fvInStep")) { if (borrows()) setInStep(!inStep); else toast("No scene of this film borrows from the Library yet", 1600); }
  else if (K.is(e, "fvBefore")) showBefore();
  else if (K.is(e, "fvSwap") && paneMode === "before") swapBefore();
  else if (K.is(e, "fvNote")) compose();
  else if (K.is(e, "fvTime")) copy(stamp(), "Copied the exact time. Paste it to any AI.");
  else if (K.is(e, "fvSound")) setSound(!soundOn);
  else if (K.is(e, "fvFull")) toggleFull();
  else return false;
  e.preventDefault();
  return true;
}

function stop() {
  gen++;   // a film still loading must not draw over the view you went to
  stopPreview(); stemStop(); watching++; clearTimeout(pollT); cancelAnimationFrame(raf); raf = 0; closeComposer();
  document.querySelector(".fv-picker")?.remove(); document.querySelector(".fv-pop")?.remove();
  if (vid) vid.pause(); if (vid?.live) { vid.destroy(); vid = null; }
  if (rvid) rvid.pause(); if (bvid) bvid.pause();
  if (sideStop) { try { sideStop(); } catch (e) { console.error(e); } sideStop = null; }
  if (foldStop) { try { foldStop(); } catch (e) { console.error(e); } foldStop = null; }
  document.body.classList.remove("fv-on");
  stageObs?.disconnect(); stageObs = null;
  const te = document.getElementById("tabs-view"); if (te) te.innerHTML = "";
  if (P && document.querySelector(".fscreen")) { document.querySelector(".fscreen").remove(); document.dispatchEvent(new CustomEvent("sp:film", { detail: null })); }
}
// a plug-in that adds a tab or a foldout after the screen is drawn: put it there
let tabsKnown = new Set();
document.addEventListener("sp:film-places", () => {
  if (!filmIsUp()) return;
  const fresh = SP.filmTabs(current()).find((t) => t.first && !tabsKnown.has(t.id));   // a tab that asked to come first opens as it arrives
  tabsKnown = new Set(SP.filmTabs(current()).map((t) => t.id));
  if (fresh) side = wish = fresh.id;
  paintRail(); paintSide(); commands();
});

return { render, stop, inPlace, onKey, retitle, dropSounds, loadSound: () => P && loadSound(), exportKey: () => { if (!filmIsUp()) return false; exportSheet(); return true; } };
};
