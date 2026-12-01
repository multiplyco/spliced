---
name: make-film-hf
description: Make a film from a short plan (film.json) with Spliced's HyperFrames kit: launch teasers, explainers, social cuts and product videos. Use when the person asks for a video in a Spliced project that has no Remotion film kit, asks for a HyperFrames film, names a film with a film.json, or asks for a kind of film the project has a template for (`spliced template`, e.g. "a new feature video for X"). Covers the plan, the profile, edits, checks, notes and renders. Not for Remotion films (/make-film) or adding reference films (/add-reference).
---

# Make a film from a plan

You write a **plan**, `videos/<slug>/film.json`: the film's scenes, each with its words, its length and how it comes
in. Spliced writes the film's code from it and keeps it in step. You never write or read the film's HTML: you change
the plan, in small edits, and Spliced answers in a line or two. That keeps a session short and cheap; keep it that way.

(If `spliced` isn't on the PATH, use the command the project's `AGENTS.md` names, for example `npx -y <package>`. Over
MCP the same commands are tools: film_compile, film_edit, film_check, film_guide, film_render, film_status, film_notes.)

## The loop

```bash
spliced profile show <profile>             # 1. the look: palette, typefaces, logo, motion, rules. Read it once
spliced film guide scenes                  # 2. what a plan can hold (or: film guide scene <type> for one, with an example)
#                                            3. write videos/<slug>/film.json (below)
spliced film compile <slug>                # 4. Spliced writes the film; it prints the look and motion it used
spliced film check <slug>                  # 5. HyperFrames' check, a few lines: fix what it lists, with film edit
spliced film render <slug> --background    # 6. a draft render; then: film render-status <slug>
spliced film sheet <slug>                  # 7. look at it: the plan beside the render, beat by beat, one picture
```

Then the person's notes come in (`spliced film notes <slug>`), you answer them with edits, check, render again, and
close the notes the render fixes (`film render <slug> --fixes <ids> --note "what changed"`).

**Read only what you need, when you need it.** `spliced film guide` gives one short section at a time: `scene <type>`,
`edits`, `motion`, `variables`, `check <code>`, `craft <section>`, `sound <section>`. Don't open the kit's docs or the
film's code to find the same thing. Don't read `index.html`, `compositions/` files Spliced wrote, or a raw check report.

## A film of a kind the project has a template for

A project that makes the same kind of film again and again ("a feature video") keeps a template: the approved films
every new one is made like, the pilot first. `spliced template` lists them. When the person asks for one:

1. `spliced template show "<kind>"`: its films, the files that hold their grammar, what every brief shares, how the
   music was cut, the profile and its rules.
2. `spliced film new <slug> --template "<kind>"`: the folder, a BRIEF.md in the pilot's shape, and the shared files
   (design spec, logo, fonts, UI kit, house sounds). Fill in every `<fill in>` of the brief.
3. Read the pilot's BRIEF.md, STORYBOARD.md and design spec (frame.md), and a composition or two. That is the grammar:
   the arc, the number and length of frames, the devices (titles, chapter labels, type beats, end card), the pacing,
   type and stage. The other films show what may change from film to film.
4. Make the new film in that grammar with its own content: a STORYBOARD.md (frames, the music map to the bar), then
   index.html and compositions/ built the way the pilot's are. These films are hand-written HyperFrames, not a
   film.json: the plan, edits and scene types below don't apply to them. Product screens and words come from the
   product's code (spliced.json "app"), word for word; never the pilot's words, people or screens.
5. Music cut the way the pilot's was: from the project's source tracks, with the script and plan its bed was cut with.
6. Then check, render a draft and look at it (`film sheet`) beside the pilot before saying it is ready.

## The profile

Every film is made in a profile: the project's look (its brand, or a look to try). The plan names it with
`"profile": "<slug>"`; with none it is the project's default (`spliced profile` marks it); `"none"` is the kit's own
look. The profile gives the film its colours, typefaces, logo and motion, and its rules (`profile show` lists them):
follow them. Change something for one film only in the plan (`"theme"`, `"motion"`), never by hand in the code.

When the person states a lasting preference ("never bounce the logo"), not a fix for one frame, ask whether to keep it
in the profile, then `spliced profile learn <profile> "<the rule>" --from "<film> note <id>"`.

## The plan

```json
{
  "title": "Acme Pay for {{merchant}}",
  "format": "1920x1080",
  "profile": "acme",
  "variables": [{"id": "merchant", "type": "text", "default": "Globex"},
                {"id": "saving", "type": "number", "default": 42}],
  "scenes": [
    {"id": "open", "type": "title", "dur": 3, "in": "none", "kicker": "For {{merchant}}", "title": "Checkout, done"},
    {"id": "fast", "type": "stat", "dur": 3, "value": "{{saving}}", "suffix": "%", "label": "faster checkout at {{merchant}}"},
    {"id": "app", "type": "device", "dur": 3.5, "src": "assets/dashboard.png", "frame": "browser", "heading": "One screen, every payment"},
    {"id": "how", "type": "list", "dur": 3.5, "heading": "Three taps to paid", "items": ["Scan", "Confirm", "Done"]},
    {"id": "end", "type": "endcard", "dur": 3, "title": "Try it at {{merchant}}", "cta": "Start free", "url": "acme.example"}
  ]
}
```

- **Format**: 1920x1080 (16:9), 1080x1920 (9:16 social), 1080x1080 or 1080x1350 (feeds).
- **Scenes** play one after another; a scene's `dur` is its length in seconds. Ids are lowercase with dashes.
- **Kinds of scene**: title, text, stat (a number that counts up), list, quote, media (picture or clip), split (words
  beside a picture), device (a screenshot in a laptop, phone or browser), logo, compare (two columns), chart (bars),
  endcard. `film guide scene <type>` gives its fields, limits and an example to copy.
- **Moves**: `in` picks where things come from (fade, rise, drop, slide-left, slide-right, scale, pop, blur, wipe,
  words, none); `out` how a scene leaves (usually none: the next scene's change does it); `change` how the cut into a
  scene looks (cut, fade, blur, slide, push-in). The profile sets the speed and curve of all of them.
- **Colours per scene**: `bg` (a colour, or a picture in the folder), `fg`, `accent`. Use them sparingly: the
  profile's palette is the look.
- **Pictures, clips, music** are files in the film's folder (`assets/...`). No URLs: put the file there first (stock:
  `spliced stock`; the person's own: ask them to drop it in, or `spliced uploads`).
- **Sound**: `"audio": [{"id": "music", "src": "assets/bed.mp3", "volume": 0.4}]`. A film with no sound is flagged by
  the check; ask the person, or use a bed from the project.
- **A scene no kit scene can draw**: `{"id": "x", "type": "html", "dur": 4, "src": "compositions/x.html"}`, a
  HyperFrames sub-composition you write (`film guide scene html` says how). Last resort: it costs far more tokens, and
  variables don't reach it.

## Make it look designed

A film of plain type on colour looks like a template. Every film should have:
- **Pictures for what words can't show.** The product: a real screenshot in a `device` scene, or a screen drawn from
  data (`ui`: an invoice, a notification, a dashboard). An object, a place or an idea: an SVG you draw into
  `assets/` and show in an `illustration` scene (`film guide illustration`). At least one in every film over 15 s.
- **Words with a voice.** `*accent*` and `[boxed]` words, and a `style` (display, stacked) where the line should hit
  hard (`film guide type`).
- **A stage.** The default backdrop is a soft glow with grain; change it in the theme if the brief asks.
- **Variety.** No two scenes in a row with the same layout: alternate full-frame type, words beside a picture
  (`side`), a device, a list or a number; change a scene's `bg` or `backdrop` where the story turns (night to day,
  problem to answer). Show the story in pictures, and let the words caption them.

## Writing a good film

- **One idea per scene, words the audience would say.** A headline is a few words; a body is one sentence. Read each
  line beside the one before and after it.
- **Time to read.** A line needs about 0.5 s plus 0.3 s a word on screen; a number that counts needs 2.5 s or more; the
  last scene 3 s. The check flags lines on screen too briefly.
- **Open on something.** Frame 0 is the thumbnail on social players: give the first scene `"in": "none"` so its title
  is there at once.
- **Show the product.** A real screenshot in a `device` scene says more than a list about it. Ask for screenshots
  before inventing a claim.
- **Claims hold up.** A number needs its subject on screen ("42% faster checkout", not "42%"). Never make one up:
  ask, or leave it out.
- **Shape**: a 30 s teaser is about 7 to 9 scenes (hook, the problem, the product, two or three proofs, the ask); a
  45 s explainer 10 to 13; a 20 s vertical cut 5 or 6, with shorter words and bigger type. `film guide craft` has
  the kit's craft rules, section by section.

## Edits

Change the plan with `film edit`, never by rewriting film.json or the film's code. Send every change of a round in
one call; either all are made or none is, and the film is rewritten from the plan.

```bash
spliced film edit <slug> set fast value=17 label="faster checkout"     # a scene's fields (an empty value removes one)
spliced film edit <slug> retime fast 2.5                                # its length
spliced film edit <slug> move fast after open                           # its place (before, after, to <n>)
spliced film edit <slug> remove how
spliced film edit <slug> '[{"op": "add", "scene": {"id": "quote", "type": "quote", "dur": 3.5, "quote": "...", "by": "..."}, "after": "app"},
                           {"op": "film", "set": {"motion": {"base": "apple", "pace": 1.1}}}]'
```

`film guide edits` lists them. An edit that would leave the plan wrong is refused with the reason, and nothing changes.

## Checks and renders

- **Check after a round of edits, before a render**: `spliced film check <slug>` (about a minute). Fix errors; fix
  warnings about the film (lines unread, text too small, contrast, empty first frame). Notes about how a compiled film
  is built are counted, not shown: leave them. `film guide check <code>` says what a finding means and the edit that
  fixes it. Every fix is an edit to the plan (shorter words, a longer scene, another colour or move); never open
  `index.html` or a check report to work one out.
- **Render a draft in the background** and keep working: `spliced film render <slug> --background`, then
  `film render-status <slug>`. Look at the result with `film sheet <slug>` before telling the person it is ready.
- **Mark the beats as you go**: `spliced film mark <slug> <scene> wip|review`; the person sets changes and approved
  in Spliced's Build view.

A film can also have fill-in fields that each render fills differently (`film guide variables`); use them
only when the person asks for that.

## Notes from the person

They pin notes to a moment of the film in the Build view; `spliced film notes <slug>` lists them with ids, open first.
Each note is about the scene playing at that moment: answer it with `film edit`, check, render, and close the ones the
render fixes (`film render <slug> --fixes <id>,<id> --note "what changed"`). A note you can't do yet: `film
note-reply <slug> <id> "what's left"`. Feedback in the chat: file it on its moment first (`film note <slug> 0:12.5
"..." --by chat`), so it is in the film's history.
