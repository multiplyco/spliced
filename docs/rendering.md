---
title: Render and review
description: The loop of a film in production. Start from a board, render, leave notes, and render again.
section: make
order: 2
---

A film in production has a storyboard: one beat per board item, each with its window in film time, the scenes it borrows, a status and your notes. Every render is cut up beat by beat and laid next to that plan in [Build](build.md).

## Start a film

Press **Start film** on a board, or:

```bash
spliced film new launch --board "Launch"
spliced film list
spliced film status launch        # beat by beat: window, status, references, open notes
spliced film context launch       # a short brief for a new AI session: plan, open notes by beat, cues, file map
```

`film context` is what your AI reads first when it picks a film up in a new conversation, instead of the film's
code: about 3,000 tokens with the plan, the open notes under their beats with their ids, each beat's cues, the
latest render and whether the code changed since, every file in the film's folder with what it holds and exports,
the assets and sound in a line or two, and the commands to render a beat and close notes.

## Render

```bash
spliced film render launch                      # the whole film
spliced film render launch --beat hook          # one beat
spliced film render launch --beat 1..2          # a run of beats
spliced film render launch --scale 0.5          # smaller and quicker
```

A render takes minutes, so it can be started and then asked about:

```bash
spliced film render launch --background
spliced film render-status launch
```

Each render gets a version number, so you can compare one with another in Build.

## Notes, and closing them

You pin a note to a frame in Build with <kbd>N</kbd>. Your AI works through them:

```bash
spliced film notes launch                                # the pinned notes, open first
spliced film note launch 0:18.66 "Hold the word longer"  # file feedback from the chat on its frame
spliced film note-reply launch <id> "Copy changed, voice pending"
spliced film done launch <id> --done "Held two frames longer"
spliced film render launch --fixes <id>,<id> --note "..."   # render, and close the notes it fixes
```

A closed note records what changed and the render that has the fix.

## See a render against its plan

```bash
spliced film sheet launch              # storyboard, reference frames and render frames, as one picture
spliced film sheet launch --beat hook  # one beat, larger
spliced film assets launch             # every still and clip, and where it is used
```

The sheet is how an agent that cannot watch video checks its own work.

## Git worktrees

A film rendered in a git worktree lands in your main project folder, where Spliced shows it. Opened on your main project or any other workspace, Build lists the film under **In other workspaces**, with the workspace's name and branch, until the branch is merged. Its open button takes you to that workspace, to review it and leave notes there.

While a film has no render of the whole film yet, its card in Build shows the newest render of one beat and says which.

To keep renders with the branch instead, so they travel with it when you commit them:

```json
{ "worktree_renders": "worktree" }
```

## Other render engines

Build also reads HyperFrames films, kept in `videos/<slug>/`. Their storyboard is `STORYBOARD.md` and their renders go to `videos/<slug>/renders/`.

A HyperFrames film can also start as `film.json`: a short plan of its scenes, each with its words, how long it lasts and how it comes in and goes out. Your AI writes the plan instead of the film's code, and Spliced writes the code from it. The kinds of scene: a title, a heading and paragraph, a number that counts up, a list, a quote, a picture, words beside a picture, a screenshot in a laptop, phone or browser window, a logo, two columns side by side, a bar chart, an end card, or a scene written by hand.

The film is made in a profile (`"profile": "acme"`, or the project's default): its colours, typefaces and logo, and its motion, so a film moves the way the profile says. `"profile": "none"` uses the kit's own look.

One film can be many. A variable such as `{{merchant}}` can sit in any text, or stand for a whole picture, colour or number; each render fills it in, and HyperFrames renders one video per row of a list (`hyperframes render --batch rows.json`).

```
spliced film scenes                        # the kinds of scene and the moves a plan can use
spliced film compile <slug>                # write the film from videos/<slug>/film.json
spliced film specimen [--profile <name>]   # a film of every scene and move, to see the kit in a profile
spliced film edit <slug> set fast value=17 # change the plan in small steps; the film is rewritten
spliced film check <slug>                  # HyperFrames' check, cut to what to fix, each with its scene
spliced film guide [<topic>]               # one short section of help: scene <type>, edits, motion, variables, check, craft
```

`film edit` changes one thing at a time: `set` fields of a scene, `retime` it, `move` it, `remove` it, `add` one, or change the `film` as a whole (its title, format, profile, colours, motion). Your AI sends several edits in one go, and either all of them are made or none is. `film check` runs HyperFrames' own check (text that overflows, colours too close to read, lines on screen too briefly) and lists what to fix, errors first.

The plan is then the film's storyboard in Build. Spliced never writes over a scene file someone wrote by hand.
