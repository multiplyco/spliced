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
spliced kit install      # into remotion/, with its packages (Remotion, React, three.js) from npm
spliced kit starter      # the example film (Spliced's own introduction), to read, render and borrow from
spliced kit update       # after updating Spliced: its files replaced with the new ones
spliced kit packages     # a clone without the packages: install them
spliced kit packages --update   # bring them, and the kit, to what this Spliced ships
spliced kit              # what is installed, and whether it is current
```

### Keep the packages up to date

A new Spliced can bring a newer Remotion, which renders with a newer Chrome, and newer files of the film kit. Your project keeps the packages it has until you say so: the app asks once, with **Update packages** and **Not now**, and the button stays in **Setup**, under **This project's packages**. In your own terminal it is `spliced kit packages --update`. It is yours to press: your AI can't.

The new packages are made ready beside your project first. They go in only when they are all there and your films still build with them, so an update that fails changes nothing and says why, with **Try again**. It needs about 2 GB free and a connection, and waits for a render to finish. A new render of an older film can look slightly different. The `package.json` and lock file it replaced are kept in `.cache/packages-before/`.

If your team shares the project with git, one of you updates and commits `remotion/package.json` and its lock file. The others are told that their packages are the old ones, with the same button.

Spliced leaves these alone, and Setup says which it is:

- versions you chose yourself (Spliced only moves the ones it wrote, and never to a lower one), and a `package.json` with `overrides` or `resolutions`
- a project with its own package registry or sign-in in `remotion/.npmrc`, or in a `.npmrc` at the top of the project
- a project that uses yarn, pnpm or bun
- a package that needs an install script, or that comes from anywhere but npm's public registry (git, a folder, another address)

**What opening a project installs.** Missing packages are still installed when you open the project. Spliced doesn't use the project's own `.npmrc` for that, however it was started, and runs no package's install script. Where a package has one, the film kit's own aside, `spliced kit packages` names it with the command to run yourself. A project with a registry of its own, or a package from anywhere but npm's, isn't installed: Setup says so, with `cd remotion && npm install` to run yourself.

> **Remotion is not part of Spliced, and is optional.** `spliced kit install` fetches it from npm. Remotion is free for individuals and small teams and needs a paid licence of your own above that. Spliced says so each time it installs it.

## What is in it

- **A motion library.** Entrances, moves and camera, each asked for by role.
- **Specimens.** Every move as a scene you can browse in the Library (Moves, **From the film kit**) and borrow like any other.
- **3D.** three.js on the film's clock: models from Blender, logos made solid, finishes and camera moves. See [3D in your films](3d.md).
- **Recipes.** `docs/CRAFT.md`, `MOTION-SYSTEMS.md`, `THREE.md` and `SOUND.md`.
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

The four are data (`src/lib/motion/kit-profiles.json`), and so is a motion of your own: give a [profile](profiles.md) its own `motion.json`, every role's curve or spring written out (the shape is in [Motion as data](profiles.md#motion-as-data)), and it becomes a motion profile like these four. Both engines read the same file, so a Remotion film and a [HyperFrames](#two-engines) film made in it move on the same curves and springs. Pick the project's default in `spliced.json`:

```json
{ "profiles": { "acme": "Quick arrivals, a hard stop, no bounce" }, "default_profile": "acme" }
```

A motion you tuned as code in `remotion/src/profiles.ts`, as projects did before, comes across once with `spliced profile motion import acme`: it reads the file without running it, writes `profiles/acme/motion.json`, and says what it couldn't carry over (a function, a spread). From then on the data is the one source, and the entry in `profiles.ts` is no longer used.

Every [profile](profiles.md) is a motion profile too, with no code to write. Spliced keeps your profiles in `remotion/src/profiles.generated.ts`: each one's motion (the motion it starts from and what it changes: pace, bounce, stagger, scene changes, how words arrive, float), its own motion data if it has some, and its palette, typefaces and logo. The kit works out the rest, so a film made in the profile `acme` uses `motion('acme')` for its moves and `profileTokens('acme')` for its colours, typefaces and logo, and follows the profile when you change it. The file is written whenever a profile changes, on `spliced kit update`, before a render, and with `spliced profile code`; don't edit it. To fine-tune a profile by hand that has no motion data of its own, add a motion profile with the same name to `remotion/src/profiles.ts`: yours wins, in Remotion films only.

`spliced motion` checks that a film's motion comes from its profile.

## Packages install themselves

A project you clone, a new worktree or a teammate's machine has the `remotion/` folder but not its packages. Opening it in Spliced starts installing them in the background, at exactly the versions the project's lock file names, and Setup shows them as being installed until they are in. A render started before then installs them first.

## Making a film

Ask your AI to make a film and it follows the [make-film skill](skills.md). The next page, [Render and review](rendering.md), covers the loop from there.
