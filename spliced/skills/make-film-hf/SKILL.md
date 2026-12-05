---
name: make-film-hf
description: Make a film with HyperFrames in a Spliced project: launch films, explainers, product videos, social cuts, anything code can draw (2D, 3D, UI rebuilt in code). Written as code on Spliced's HyperFrames film kit (motion from the profile, 3D, the profile's look), or as a short plan (film.json) for a quick draft or one film made many times. Use when the person asks for a video in a project whose films are made with HyperFrames, asks for a HyperFrames film, or names a film in videos/. Covers the profile, the storyboard, beats in code, 3D, checks, notes and renders. Not for Remotion films (/make-film) or adding reference films (/add-reference).
---

# Make a film with HyperFrames

A HyperFrames film is a web page rendered frame by frame. There are two ways to make one in Spliced:

- **In code (the way to make a film):** you write each beat as a composition, built on Spliced's film kit in the
  film's `kit/`: the profile's motion (`Spliced.motion`), its look (`Spliced.look`) and 3D (`Spliced.three`). Anything
  code can draw: rebuilt product UI, kinetic type, charts, SVG, canvas, a whole 3D world. Spliced keeps the kit and the
  page's `<head>` current; you own everything else.
- **As a plan (`film.json`):** a list of kit scenes Spliced turns into the film. Quick for a draft, and the way to make
  one film many times with variables (`film guide variables`). Its scenes are fixed kinds; for anything else, write
  code. A plan can hold hand-written scenes too (`"type": "html"`), on the same kit.

Make a film in code unless the person asks for a quick draft or a batch, or the film already has a `film.json`.

(If `spliced` isn't on the PATH, use the command the project's `AGENTS.md` names, for example `npx -y <package>`. Over
MCP the same commands are tools: film_kit, film_compile, film_edit, film_check, film_guide, film_render, film_status,
film_notes.)

**Read only what you need, when you need it.** `spliced film guide <topic>` gives one short section: `code` (the page, a
beat and the kit), `3d`, `motion`, `craft <section>`, `sound <section>`, `check <code>`, and for plans `scenes`,
`scene <type>`, `edits`, `variables`. Don't open the kit's own files (`kit/*.js`) to learn its API: the guide has it.

## The profile

Every film is made in a profile: the project's look (its brand, or a look to try). Read it once with `spliced profile
show <profile>`: palette, typefaces, logo, motion and its rules. Follow the rules. In code its colours, typefaces and
logo are `Spliced.look` and its motion is `Spliced.motion`: never type a colour, a typeface, an ease or a duration.
"none" is the kit's own look; a film keeps the profile it was started in (STORYBOARD.md `profile:`, film.json
`"profile"`). A collection named in the prompt ("in the look of my Soft product shots collection"): read it with
`spliced board collection "<name>"` and borrow from its scenes.

When the person states a lasting preference ("never bounce the logo"), not a fix for one frame, ask whether to keep it
in the profile, then `spliced profile learn <profile> "<the rule>" --from "<film> note <id>"`.

## A film in code

```bash
spliced film kit <slug> --profile <profile> [--format 1080x1920]   # 1. the folder, kit/, a first beat, STORYBOARD.md
#                                                                     2. the storyboard: one frame per beat (below)
#                                                                     3. beat by beat: write it, check it, render it, look
spliced film check <slug>                                           # HyperFrames' check, a few lines: fix what it lists
spliced film render <slug> --beat <id>                              # just that beat; the whole film without --beat
spliced film sheet <slug> --beat <id>                               # the plan beside the render, as one picture
spliced film mark <slug> <beat> wip|review                          # the person sets changes and approved in Build
spliced film refs <slug> <beat> --add <film/sNN>                    # the library scenes a beat borrows, shown in Build
```

**1. Brief.** Know the news in one sentence, who it's for, where it runs (format) and how long. A board's build prompt
has the beats (`spliced board show "<name>" --md`); otherwise ask in one message for what's missing. Facts come from
sources (the product, its docs, the person), never guesses. A board names the reference scenes each beat borrows: read
their breakdowns (`library/references/<film>/breakdown.md`: how it moves, recreate) and borrow their grammar. Record
each beat's borrowed scenes with `film refs <slug> <beat> --set <film/sNN>,...` so Build shows them beside the render.

**2. Storyboard.** `STORYBOARD.md` is the plan Build shows: front matter (title, format, profile, message), then one
`## Frame N: Title (compositions/<beat>.html)` per beat with `- status:`, `- scene:` (what's on screen and how it
moves) and `- voiceover:` lines, and prose under it for the detail. Write it for the whole film before code, and get
a yes from the person when they're there to give one.

**3. Beats.** Each beat is `compositions/<id>.html` and a host in `index.html` (`film guide code` has the shape; the
first beat, `compositions/open.html`, is a working example). Keep hosts in order, each starting where the last ends,
and the root's `data-duration` the film's length. Take the next beat, mark it wip, write it, `film check`, render
just that beat, read its sheet: does it do what the storyboard says, in the profile? Then mark it review.
- **Motion comes from the profile.** `M.words`, `M.enter`, `M.tween(..., role)`, `M.count`, `M.camera`,
  `M.change`; in frame code `M.at(role, t, start)`. No hand-written eases or durations.
- **Every frame renders on its own.** Everything moves on the beat's paused timeline, or is drawn from its time.
- **3D** is `Spliced.three` (`film guide 3d`): models from Blender (`spliced model <file>` says their parts and clips),
  SVGs made solid, finishes, camera shots. One stage can be a whole world, and a film can be 3D throughout.
- **Pictures, clips, models, music** are files in the film's folder (`assets/...`). No URLs: put the file there first
  (stock: `spliced stock`; the person's own: ask them to drop it in, or `spliced uploads`).

## A film from a reference

A reference's build brief starts it with `spliced film kit <slug> --board "<board>"`: one STORYBOARD.md frame per
scene, naming its composition and the scene it borrows, and Build plays each beat beside that scene. Keep the ids and
lengths. In a profile, keep the structure, cuts and pacing in the profile's look. A study (`--profile none`) matches
the reference: its colours and type from the breakdown and frames, as CSS variables on each beat's root. Compare with
`spliced film sheet <slug> --beat <id>` and fix what differs before marking review.

## A film as a plan

```bash
spliced film guide scenes                  # what a plan can hold (film guide scene <type> for one, with an example)
#                                            write videos/<slug>/film.json
spliced film compile <slug>                # Spliced writes the film; it prints the look and motion it used
spliced film edit <slug> set fast value=17 label="faster checkout"   # every change is an edit; film guide edits
```

```json
{"title": "Acme Pay for {{merchant}}", "format": "1920x1080", "profile": "acme",
 "variables": [{"id": "merchant", "type": "text", "default": "Globex"}],
 "scenes": [
   {"id": "open", "type": "title", "dur": 3, "in": "none", "kicker": "For {{merchant}}", "title": "Checkout, done"},
   {"id": "app", "type": "device", "dur": 3.5, "src": "assets/dashboard.png", "frame": "browser", "heading": "One screen, every payment"},
   {"id": "end", "type": "endcard", "dur": 3, "title": "Try it at {{merchant}}", "cta": "Start free", "url": "acme.example"}]}
```

Scenes play one after another (`dur` in seconds): title, text, stat, list, quote, media, split, device, logo, compare,
chart, illustration (an SVG drawn on), model (3D), endcard, html (a composition you write, on the kit). `in`, `out` and
`change` pick the moves; the profile sets their speed and curve. Never write or read the compiled `index.html`: change
the plan with `film edit`, and an edit that would leave it wrong is refused with the reason.

## Make it look designed

A film of plain type on colour looks like a template. Every film should have:
- **Pictures for what words can't show.** The product: its real UI rebuilt in code from its own source (`film guide
  craft`), or a real screenshot. An object: 3D or an SVG you draw. At least one in every film over 15 s.
- **Words with a voice.** Accent and boxed words, display type where a line should hit hard (`film guide type`).
- **A stage.** A background that isn't flat: a glow, grain, light and shadow.
- **Variety.** No two beats in a row with the same layout; change the stage where the story turns.

## Writing a good film

- **The brief's words are the copy.** A line the brief gives (a claim, a number, a name, the end line) goes on screen
  as written; don't reword it. Write your own lines only where the brief gives none.
- **One idea per beat, words the audience would say.** A headline is a few words; a body is one sentence.
- **Time to read.** A line needs about 0.5 s plus 0.3 s a word on screen; a number that counts needs 2.5 s or more;
  the last beat 3 s. The check flags lines on screen too briefly.
- **Open on something.** Frame 0 is the thumbnail on social players: have the first beat's title there at once, and
  the hook's whole line readable within 2 s.
- **Use the whole frame.** Words stay in the safe area (`Spliced.frame()`); on 9:16 set them big at the top of it and let
  the picture fill the frame below. A beat that is a block of words over an empty half looks unfinished.
- **Nothing crosses words.** No ring, bar, shape or object cuts through a line at any moment of its move: read the
  beat's sheet at its start, middle and end.
- **Every word reads on a phone.** Nothing smaller than `Spliced.frame().minText` (4% of the short side), labels,
  prices and the text inside a diagram included: a line that would need to be smaller is cut, or gets its own beat.
- **No frame is empty.** A thumbnail, a scrub or a pause can land on any frame. Each beat's main element is there from
  its first moments, and a beat never fades out to nothing before the next one arrives.
- **Claims hold up.** A number needs its subject on screen ("42% faster checkout"). Never make one up: ask, or leave it
  out.
- **Shape:** a 30 s teaser is about 7 to 9 beats (hook, the problem, the product, two or three proofs, the ask); a 45 s
  explainer 10 to 13; a 20 s vertical cut 5 or 6, with shorter words and bigger type.

## Checks, sound and renders

- **Check after each beat and before a render**: `spliced film check <slug>`. Fix errors and warnings about the film
  (lines unread, text too small, contrast, an empty first frame). `film guide check <code>` says what a finding means.
- **Sound**: music and effects are files in the film's folder, played by `<audio>` clips in the page (a plan's
  `"audio"`). A film with no sound is flagged by the check; ask the person, or use a bed from the project
  (`film guide sound`).
- **Render a draft in the background** and keep working: `spliced film render <slug> --background`, then `film
  render-status <slug>`. Look at it with `film sheet <slug>` before telling the person it's ready.

## Notes from the person

They pin notes to a moment in the Build view; `spliced film notes <slug>` lists them with ids, open first. Each note is
about the beat playing at that moment: fix it (in its composition, or with `film edit` for a plan), check, render, and
close the notes the render fixes (`film render <slug> --fixes <id>,<id> --note "what changed"`). A note you can't do
yet: `film note-reply <slug> <id> "what's left"`. Feedback in the chat: file it on its moment first (`film note <slug>
0:12.5 "..." --by chat`), so it is in the film's history.

**A locked scene is the person's.** A scene they approved is locked (LOCKED in `film status`): ask before changing
it, even when a note is on it. `film edit` refuses it until their yes (`--unlock`).
