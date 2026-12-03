---
title: The film kit
description: What renders your films, Remotion or HyperFrames, and the Remotion film kit. A motion library, every move as a specimen, and recipes for craft and sound.
section: make
order: 1
---

## Two engines

A project's films are made with one of two engines, named by `engine` in `spliced.json`:

| Engine | What it is | What it needs |
| --- | --- | --- |
| `remotion` | A new project's. The film kit on this page, in your project's `remotion/` folder | Node.js and the kit's packages. Remotion is free for individuals and small teams and needs a company licence above that: see [its licence](https://www.remotion.dev/license) |
| `hyperframes` | The open-source alternative (Apache 2.0). Your AI writes a short plan of the film's scenes and Spliced writes the film from it: see [Render and review](rendering.md) | Node.js 22, the HyperFrames command line and its Chrome. `spliced setup` gets the last two ready; `spliced doctor` gives the command for Node.js on your machine |

```bash
spliced kit                       # for each engine, what works on this machine, and the fix for what doesn't
spliced kit engine                # which engine this project uses
spliced kit engine hyperframes    # switch to HyperFrames; spliced kit engine remotion, then spliced kit install, switches back
```

`spliced setup my-films --engine hyperframes` starts a project with HyperFrames. A project whose `spliced.json` names no engine uses Remotion, unless all it has is HyperFrames films.

## The Remotion film kit

Spliced's film kit lives in your project's `remotion/` folder. A film asks for a role (an entrance, a move, the camera) and a motion profile decides how it moves.

`spliced setup` installs the kit and adds the example film. On its own:

```bash
spliced kit install      # into remotion/, with its packages (Remotion, React) from npm
spliced kit starter      # the example film (Spliced's own introduction), to read, render and borrow from
spliced kit update       # after updating Spliced: its files replaced with the new ones
spliced kit packages     # a clone without the packages: install them
spliced kit              # what is installed, and whether it is current
```

> **Remotion is not part of Spliced, and is optional.** `spliced kit install` fetches it from npm. Remotion is free for individuals and small teams and needs a paid licence of your own above that. Spliced says so each time it installs it.

## What is in it

- **A motion library.** Entrances, moves and camera, each asked for by role.
- **Specimens.** Every move as a scene you can browse in the Library (Moves, **From the film kit**) and borrow like any other.
- **Recipes.** `docs/CRAFT.md`, `MOTION-SYSTEMS.md` and `SOUND.md`.
- **UI sounds.** One shared set, so every film starts from the same sounds.

## The kit's files and yours

| Whose | Which files | What `kit update` does |
| --- | --- | --- |
| The kit's | `remotion/src/lib`, `src/specimen`, the docs, the UI sounds | Replaces them. A file you changed by hand is listed and left alone |
| Spliced's | `remotion/src/profiles.generated.ts`, your [profiles](profiles.md) as code | Writes it again, as every change to a profile does |
| Yours | Your films, `Root.tsx`, `remotion/src/profiles.ts`, `remotion/docs/HOUSE.md` | Never touches them |

## Motion profiles

A motion profile is how everything in one film moves: how fast things arrive, whether they bounce. One per film, so it feels made by one hand. Four ship with the kit:

| Profile | How it moves |
| --- | --- |
| `soft` | Calm and precise: arrive fast, land soft, slow camera, no bounce. The default |
| `material` | Material 3: emphasized curves, shared-axis view changes |
| `apple` | Apple-style: springs everywhere, a small bounce on UI |
| `splice` | Spliced's brand: crisp ease-out arrivals, no bounce |

Add your own in `remotion/src/profiles.ts`, name it in `spliced.json`, and pick the project's default:

```json
{ "profiles": { "acme": "Quick arrivals, a hard stop, no bounce" }, "default_profile": "acme" }
```

Every [profile](profiles.md) is a motion profile too, with no code to write. Spliced keeps your profiles in `remotion/src/profiles.generated.ts`: each one's motion (the motion it starts from and what it changes: pace, bounce, stagger, scene changes, how words arrive, float) and its palette, typefaces and logo. The kit works out the rest, so a film made in the profile `acme` uses `motion('acme')` for its moves and `profileTokens('acme')` for its colours, typefaces and logo, and follows the profile when you change it. The file is written whenever a profile changes, on `spliced kit update`, before a render, and with `spliced profile code`; don't edit it. To fine-tune one by hand, add a motion profile with the same name to `remotion/src/profiles.ts`: yours wins.

`spliced motion` checks that a film's motion comes from its profile.

## Packages install themselves

A project you clone, a new worktree or a teammate's machine has the `remotion/` folder but not its packages. Opening it in Spliced starts installing them in the background, at exactly the versions the project's lock file names, and Setup shows them as being installed until they are in. A render started before then installs them first.

## Making a film

Ask your AI to make a film and it follows the [make-film skill](skills.md). The next page, [Render and review](rendering.md), covers the loop from there.
