---
title: The film kit
description: A Remotion setup for making films from your boards. A motion library, every move as a specimen, and recipes for craft and sound.
section: make
order: 1
---

Spliced's film kit lives in your project's `remotion/` folder. A film asks for a role (an entrance, a move, the camera) and a motion profile decides how it moves.

`spliced setup` installs the kit and adds the example film. On its own:

```bash
spliced kit install      # into remotion/, with its packages (Remotion, React) from npm
spliced kit starter      # the example films, to read, render and borrow from (or: kit starter <film> for one)
spliced kit update       # after updating Spliced: its files replaced with the new ones
spliced kit packages     # a clone without the packages: install them
spliced kit              # what is installed, and whether it is current
```

There are two examples. `splice-explainer` is Spliced's own introduction, built in Remotion on the kit. `acme-pay-for-merchants` is a HyperFrames film made from a plan (`film.json`, see [Render and review](rendering.md)): a 30 second sales film for a made-up payments company, made once and rendered for each merchant in `rows.json`, each video with that merchant's name, number and colour. It needs no Remotion:

```bash
spliced kit starter acme-pay-for-merchants
spliced film render acme-pay-for-merchants --batch videos/acme-pay-for-merchants/rows.json
```

> **Remotion is not part of Spliced.** `spliced kit install` fetches it from npm. Remotion is free for individuals and small teams and needs a paid licence of your own above that. Spliced says so each time it installs it.

## What is in it

- **A motion library.** Entrances, moves and camera, each asked for by role.
- **Specimens.** Every move as a scene you can browse in the Systems view and borrow like any other.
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
