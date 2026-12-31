<p align="center">
  <a href="https://spliced.video">
    <picture>
      <source media="(prefers-color-scheme: dark)" srcset="spliced/web/brand/splice-lockup-horizontal-white.svg">
      <img src="spliced/web/brand/splice-lockup-horizontal-black.svg" alt="Spliced" width="340">
    </picture>
  </a>
</p>

<h3 align="center">A workshop for motion design.</h3>

<p align="center">
  Study the films you love scene by scene, name their moves, and build your own films from them,<br>
  with your own AI doing the work beside you.
</p>

<p align="center">
  <a href="https://www.npmjs.com/package/spliced-app"><img src="https://img.shields.io/npm/v/spliced-app?style=flat-square&logo=npm&label=npm&labelColor=111111&color=DFFF1A" alt="The latest version on npm"></a>
  <a href="https://www.npmjs.com/package/spliced-app"><img src="https://img.shields.io/npm/dm/spliced-app?style=flat-square&label=downloads&labelColor=111111&color=DFFF1A" alt="Downloads a month from npm"></a>
  <a href="https://github.com/multiplyco/spliced/actions/workflows/nightly.yml?query=event%3Aschedule"><img src="https://img.shields.io/github/actions/workflow/status/multiplyco/spliced/nightly.yml?branch=main&event=schedule&style=flat-square&logo=github&label=nightly&labelColor=111111" alt="The nightly checks on main"></a>
  <a href="https://github.com/multiplyco/spliced/stargazers"><img src="https://img.shields.io/github/stars/multiplyco/spliced?style=flat-square&logo=github&labelColor=111111&color=DFFF1A" alt="Stars on GitHub"></a>
  <a href="https://github.com/multiplyco/spliced/commits/main"><img src="https://img.shields.io/github/last-commit/multiplyco/spliced/main?style=flat-square&label=last%20commit&labelColor=111111&color=444444" alt="The last commit on main"></a>
  <br>
  <img src="https://img.shields.io/badge/macOS%20%7C%20Linux-444444?style=flat-square&label=runs%20on&labelColor=111111" alt="Runs on macOS and Linux">
  <a href="https://nodejs.org/en/download"><img src="https://img.shields.io/node/v/spliced-app?style=flat-square&logo=nodedotjs&logoColor=white&label=node&labelColor=111111&color=444444" alt="The Node.js it needs"></a>
  <a href="docs/mcp.md"><img src="https://img.shields.io/badge/MCP-server%20included-444444?style=flat-square&labelColor=111111" alt="An MCP server for your AI is included"></a>
  <a href="LICENSE"><img src="https://img.shields.io/github/license/multiplyco/spliced?style=flat-square&label=licence&labelColor=111111&color=444444" alt="Apache 2.0"></a>
</p>

<p align="center">
  <a href="https://spliced.video"><b>Website</b></a> &nbsp;·&nbsp;
  <a href="https://spliced.video/docs"><b>Docs</b></a> &nbsp;·&nbsp;
  <a href="#start"><b>Start</b></a> &nbsp;·&nbsp;
  <a href="spliced/web/intro.mp4"><b>Watch the introduction</b></a> &nbsp;·&nbsp;
  <a href="docs/mac-app.md"><b>Mac app</b></a> &nbsp;·&nbsp;
  <a href="https://github.com/multiplyco/spliced/releases"><b>Releases</b></a> &nbsp;·&nbsp;
  <a href="CONTRIBUTING.md"><b>Contributing</b></a>
</p>

<br>

Spliced is a local app, a set of pipelines and a few skills. The reading and the building are your agent's (Claude
Code today; others through the same plain commands): it reads the films, writes the breakdowns, builds the film and
answers your notes. Generated voice, music and pictures are optional. They come from a service your project has a
key for, a voice model on your machine, or your agent's own connectors ([Generated media](docs/make.md)). Your
project is a folder on your machine.

**Status: pre-release.** It works, it is tested, and it is still being shaped. Expect names to move.

![The Library: every scene of every film you have added, with its moves named](docs/readme/library.jpg)

<table>
  <tr>
    <td width="50%"><img src="docs/readme/scene.jpg" alt="A scene open beside the Library, with its player, timeline and breakdown"></td>
    <td width="50%"><img src="docs/readme/search.jpg" alt="Search: the scenes and the films in Studio that match one word"></td>
  </tr>
  <tr>
    <td><b>A scene, read closely.</b> Play it frame by frame, see where it sits in its film, and read how it moves and how to make it.</td>
    <td><b>Find it in seconds.</b> One search across scenes, films, storyboards and named moves.</td>
  </tr>
  <tr>
    <td width="50%"><img src="docs/readme/new-film.jpg" alt="New film: its scenes laid out on the tracks, each with its words and the scene it borrows"></td>
    <td width="50%"><img src="docs/readme/build.jpg" alt="Studio: your film beside the scene each beat borrows from"></td>
  </tr>
  <tr>
    <td><b>Lay it out.</b> Start a new film and add its scenes one by one, borrowing from the films you like, or have your AI do it.</td>
    <td><b>Build it.</b> Studio plays your film next to the reference each beat came from. Click the picture to leave a note and your AI picks it up. Export it when it is done.</td>
  </tr>
</table>

The pictures are of made-up films for made-up companies. Nothing in them is anyone's real work.

## Start

Open your AI (Claude Code, Codex, Cursor or Gemini CLI) in a new, empty folder and paste this:

> Set up Spliced in this folder: run `npx -y spliced-app setup`. If `npx` isn't found, install Node.js first. If it
> says uv is missing, install uv the way it tells you and run it again. Then fix what `npx -y spliced-app doctor`
> marks ✗, telling me what each fix installs before you run it, and leave the lines marked · alone. Finish by telling
> me what to do next.

About a minute later you have a project, your AI has Spliced's skills and tools, the film kit is in and its example
film rendered, and the app is open in your browser. `setup` is safe to run again: it only does what is still missing,
and after an update of Spliced it brings the project's skills and film kit up to date.

By hand it is the same one command: `npx -y spliced-app setup my-films`.

**What it needs.** macOS or Linux (Windows is not supported yet). [Node.js](https://nodejs.org/en/download) 18 or
newer, for the command above and for rendering (22 or newer for HyperFrames films; `spliced doctor` gives the command
for your machine). [uv](https://docs.astral.sh/uv/getting-started/installation/), which
runs Spliced's tools and fetches Python for them. To add films from a link you also want `ffmpeg` and `yt-dlp`:
`spliced doctor` gives the command for your machine (with no Homebrew, `uv tool install static-ffmpeg` needs no
password). Nothing else is required: no account, no service key.

Other ways in:

- **Installed once**: `npm install -g spliced-app` gives you a `spliced` command, then `spliced setup my-films`.
- **Without npm**: `uv tool install git+https://github.com/multiplyco/spliced` gives the same `spliced` command.
- **The Mac app**: download `Spliced-<version>.dmg` from the latest release (see [mac/README.md](mac/README.md)). It
  opens each project in its own window and carries the engine inside it, so no terminal is needed. It isn't
  notarised, so macOS asks you to allow it once, in System Settings, Privacy & Security.
- **From a checkout**, to work on Spliced itself:

```bash
git clone https://github.com/multiplyco/spliced && cd spliced
uv tool install --editable .        # gives you the `spliced` command; edits to the checkout are live

spliced setup ~/films/mine          # a project, your AI's skills, the film kit, the example film, the app
cd ~/films/mine
spliced doctor                      # what is set up on this machine, and the step that unlocks the next thing (in the app: Setup)
spliced reference add "<link>"      # your first reference film: downloaded and analysed
spliced import ~/Movies/references  # or a folder you already have: says what is in it; --go brings it in
```

Without installing, `uv run spliced/cli.py <command>` from the checkout is the same thing. `spliced init <folder>`
makes only the project, for when you want the other steps one at a time.

## A project

A project is a folder with a `spliced.json`. Run commands from inside it, or pass `--project <folder>`.

| In the project | What |
| --- | --- |
| `spliced.json` | Its name, whose films these are (`brand`), motion profiles it adds, who reads imports (`agent`), and where your app's real code is (`app`) |
| `library/` | Reference films broken down scene by scene, your uploads, your storyboards and reviews (`state.json`) |
| `profiles/` | The looks your films are made in, one folder each (Profiles) |
| `reference/` | The downloaded films |
| `remotion/`, `videos/` | Films in production, if you make them here |
| `.cache/`, `.env` | Rebuilt on demand; your API keys. Neither is ever served or committed |

## Your AI

`spliced agents install` gives the project's AI what it needs: Spliced's skills (in `.claude/skills/`), a section
in the project's `AGENTS.md` that says how to work here, and Spliced's MCP server in `.mcp.json`. In the app it is
Setup, Connect your AI. A skill file you change is yours: later installs and updates leave it alone
(`--force` replaces it and keeps your version in `.cache/skills-kept/`).

`spliced setup` does this as one of its steps. An agent with a shell uses the `spliced` command. The MCP server offers the same to agents without one: search
the library, read a scene with its frames, read and edit storyboards, a film's plan and notes, the import queue.
Claude Code picks it up from `.mcp.json`; Gemini CLI from `.gemini/settings.json` (and reads `AGENTS.md` through
`GEMINI.md`), both written by `spliced agents install`; for Codex, `codex mcp add spliced -- spliced mcp`.

Chat apps don't open a folder, so they keep their own list of tools. `spliced connect` adds this project to them,
as `spliced-<project>`: `spliced connect claude-desktop` (the Claude desktop app; quit and reopen it), `cursor` or
`codex`, `--remove` to take it out, `--dry-run` to see what would change. With no app named it says which are
connected. It keeps everything else in the app's settings, and the file as it was before the first change.
A render takes minutes, so it is started and then asked about: `spliced film render <slug> --background`, then
`spliced film render-status <slug>` (the `film_render` tool does the same).

When you add a film, Spliced downloads it and runs the machine pass (cuts, tempo, palette, contact sheets). The
breakdown is your agent's work, and by default nothing starts on its own: the import waits, and you tell your
agent to pick it up (`spliced imports next`). If you would rather have it happen in the background, say so in
`spliced.json`:

```json
{ "agent": { "runner": "claude" } }
```

The app calls your AI "Claude" when the project has Claude read its imports, and "your AI" otherwise; `"agent": {"name": "..."}`
sets your own name for it.

The background session is fenced in: it may read, edit files in the project and run Spliced's own commands.
Code in the project can still do more, so open only projects you trust. The switches for its limits are
in Settings, AI models, and Spliced asks you in a window of its own before it turns one off. A film's page is
content from the internet, read by an agent, so choose that knowingly.

## Making films

A project's films are made with one of two engines, named by `"engine"` in `spliced.json`. **Remotion** is a new
project's, with Spliced's film kit (below). Remotion is free for individuals and small teams and needs a company
licence above that: see [its licence](https://www.remotion.dev/license). **HyperFrames** is the open-source alternative
(Apache 2.0): your AI writes a short plan of the film's scenes, Spliced writes the film from it, and HyperFrames
renders it with Node.js 22 and a Chrome of its own. `spliced setup --engine hyperframes` starts a project with it,
`spliced kit engine hyperframes` switches one, and a project that names no engine uses Remotion unless all it has is
HyperFrames films. `spliced kit` says, for each engine, what works on this machine.

Spliced's film kit is a Remotion setup for making product films from your storyboards: a motion library where a film asks
for roles (enter, move, camera) and a **motion profile** decides the curves, every move as a specimen (in the
Library: Moves, From the film kit), recipes for craft and sound, and a set of UI sounds.

```bash
spliced kit install              # into remotion/, with its packages (Remotion, React) from npm
spliced kit packages             # a clone without them: install them (opening the project in Spliced does it too)
spliced kit packages --update    # bring them to what this Spliced ships (or Update packages, in the app)
spliced kit starter              # the example film (Spliced's own introduction), to read, render and borrow from
spliced kit update               # after updating Spliced: its files replaced with the new ones
```

The kit's files (`remotion/src/lib`, `src/specimen`, `docs/CRAFT.md`, `MOTION-SYSTEMS.md`, `SOUND.md`, the UI sounds)
are Spliced's, and `update` replaces them; a file you changed by hand is listed and left alone. Your films, your
`Root.tsx` and your own motion profiles (`remotion/src/profiles.ts`) are yours and never touched. Your profiles reach the
kit as code in `remotion/src/profiles.generated.ts`, written by Spliced, so a film says `motion('acme')` and
`profileTokens('acme')` and writes no profile by hand. Ask your AI to make
a film and it follows the `make-film` skill (`spliced agents install` puts it in the project). Remotion is free for
individuals and small teams and needs a company licence above that.

### Profiles

A profile is a look your films are made in: your company's own (its brand, type, sound direction) or a look you want
to try. Each one is a folder in the project, `profiles/<name>/`: its palette, its typefaces (chosen from the ones on
your Mac or from Google Fonts), its motion (a starting motion and what it changes: pace, bounce, stagger, and as
many scene changes and ways for words to arrive as fit), its own words in `PROFILE.md`, the scenes that show the look, and the rules your AI learns
while making films ("never bounce the logo"). Your AI reads it before the kit's defaults. A motion you have tuned can
be saved, and any profile can start from it (`spliced profile save-motion`, `profile motions`).

Drop a brand book, a logo, screenshots or a film on Profiles and your AI drafts a profile from them: the files go into
the profile's `sources/`, and the reading is an import like a film's breakdown (`spliced profile draft "<name>"
<files>`; your AI picks it up with `spliced imports next`, or a background session does when `spliced.json` asks for one).
Give it a website instead (type the address, or drag a link onto Profiles; `spliced profile draft "<name>" acme.com`)
and Spliced reads that one page first: the colours and typefaces its CSS really uses (with the nearest free font for a
licensed one), how it moves, its words, its logo, the product and lifestyle pictures it shows, and screenshots when
Chrome, Chromium, Edge or Brave is installed (headless, in a browser profile of its own). It opens only that page, its
stylesheets and its pictures, and only when you ask.

Before your AI reads them, Spliced digests a profile's sources into its `digest/` (`spliced profile digest`): a PDF's
text and pages on one sheet, every picture taken out and measured (cut-out, photo or backdrop, where the subject sits,
a device's screen, its colours), SVG logos cleaned, and the colours, typefaces and products a JSON or HTML export holds.
It downloads nothing, unless you add `--fetch`: then it fetches the picture addresses those files list, once each, from the public web only (never this machine or your local network), for three minutes at most.

Briefs start in the default profile. Every brief you copy (a storyboard's build prompt, a scene, a whole reference film) can
choose another, or **No profile**: then the film recreates its references as they are, in their own look. In the app:
Profiles, in the sidebar. A project from before profiles keeps its brand and `remotion/docs/HOUSE.md`; `spliced setup`
makes them its first profile.

## Commands

`spliced` with no arguments lists them. The ones you will use most:

| Command | What |
| --- | --- |
| `spliced setup [<folder>]` | Everything in one go, or a project brought up to date after an update |
| `spliced doctor` | What is set up, level by level: browse, collect, analyse, make films, generate |
| `spliced open` | The app. `--background` starts it and gives the terminal back; `--stop` stops it |
| `spliced update` | Whether a newer Spliced is out, and the command that gets it |
| `spliced projects` | The projects you have opened on this machine, and which are running (in the app: Settings, Workspace) |
| `spliced reference add <link or file>` | Add a reference film |
| `spliced import <folder>`, `--go` | Look at a folder of pictures, clips and films you already have; bring it in, each thing once |
| `spliced imports list`, `next`, `done <id>` | The import queue, and an agent picking a job up |
| `spliced board find "<words>"`, `show "<board>"` | Search the library; read a storyboard as a script |
| `spliced profile`, `show <profile>`, `new`, `draft`, `learn` | The looks your films are made in, the default marked; what your AI reads before building in one; a profile drafted from a brand book or film |
| `spliced film status <slug>`, `render`, `note` | A film in production, beat by beat |
| `spliced library --check` | Is every breakdown valid? |
| `spliced keys`, `keys set <service>` | Which service keys the project has (ElevenLabs, footage libraries); paste one into `.env` without it showing |

## Services are extras

Nothing outside your machine is needed to study films, lay out new ones and make a film: the motion library, the UI
sounds and free footage (NASA, Openverse) come with Spliced. Services give your AI more to work with, and each is
optional:

- **Voice-over**: an ElevenLabs key lets Spliced record a film's lines itself. Without one, your AI can use any
  voice service it is connected to, or you can record the lines yourself; `spliced voice file` takes the audio in
  either way. A film with no voice carries its words on screen.
- **Music**: a take is an audio file from anywhere: a music generator your AI is connected to, a track you have the
  rights to, or none. `remotion/docs/SOUND.md` says how each is filed; the arranging to the cuts is the same for all.
- **Generated stills and clips**: any image or video generator your AI is connected to, used where real footage
  can't give the shot.
- **More footage**: free keys for Pexels, Pixabay or Unsplash, added under Settings, Service keys.

## Updates

Once a day, a running Spliced asks spliced.video for the newest version number (the version npm has). The request
carries nothing about you or your project: spliced.video counts it, with this version, how it was installed, your
system and whether this machine has asked before, so Spliced's makers know how many copies are in use. No id. With
`DO_NOT_TRACK=1`, `SPLICED_NO_ANALYTICS=1` or `spliced analytics off --all`, it asks the npm registry instead and
nothing is counted. When a newer one is out, the app shows Update in the tab strip with the command that gets it,
and `spliced doctor` says so. `spliced update` asks now. To turn it off: `"updates": false` in `spliced.json`, or
`SPLICED_NO_UPDATE_CHECK=1`. Run through `npx`, Spliced is the newest each time it starts. After an update,
`spliced setup` brings a project's copies of Spliced's files (the skills, the film kit) up to date. The Mac app
checks for itself and installs the update.

`spliced setup` on a Remotion project installs the film kit's packages (Remotion, React) from npm. On a HyperFrames
project it fetches the HyperFrames command line from npm and the Chrome it renders with from Google's Chrome
downloads, as the first render would otherwise. It goes online for them only then.

The typeface picker's Google Fonts tab shows each family in its own face, so while it is open the page loads those
previews from Google Fonts (the request names the font, nothing about you or your project); a profile that uses a
Google font loads it the same way to show it. Spliced ships the list of names, not the fonts. To turn it off:
`"google_fonts": false` in `spliced.json`.

## Usage analytics

Spliced can share anonymous usage with its makers: which views you open, which commands you and your AI run, and which
version runs on which system. Never your films, files, boards, words, links or keys, and nothing that names you or
your project. It is off until you choose: the app asks once, and Settings, Usage analytics, or
`spliced analytics on` / `off` changes it. It goes to PostHog's EU servers from the running app, under a random id
that is forgotten when you stop. `DO_NOT_TRACK=1`, `SPLICED_NO_ANALYTICS=1` or `"analytics": false` in `spliced.json`
keeps it off whatever was chosen. An edition built on Spliced may have it on until you turn it off, and says so
once. See [Settings](docs/search-and-settings.md).

No analytics at all: `npx -y spliced-app setup my-films --no-analytics` (or `spliced setup --no-analytics`). Usage is
never shared, the app doesn't ask, and the daily check for a newer version isn't counted. `spliced analytics off --all`
does the same later, and `DO_NOT_TRACK=1` turns both off wherever it is set.

## Working on Spliced

```bash
python3 -m unittest discover tests     # state, paths, server, library build, imports, the command line
uv run tests/smoke.py                  # the app in a real browser, on the fixture project and on an empty one
scripts/check.sh                       # both, and that it installs, the way GitHub runs them: before a merge
```

`AGENTS.md` has the rules for changing the tool, [CONTRIBUTING.md](CONTRIBUTING.md) how to get a change in, and
[SECURITY.md](SECURITY.md) how to tell us about a problem privately. Everyone who takes part agrees to the
[code of conduct](CODE_OF_CONDUCT.md). The tests run on `tests/fixture`, a tiny project made by
`tests/make_fixture.py`; they never touch a project of yours.

A package installed beside Spliced can add to it without changing it: commands, routes, files the app loads, tools
for an agent, and rows in Setup. See [Plug-ins](docs/plugins.md).

The pictures at the top of this file, and most of the app's in `docs/images/`, are taken on a demo project of films for
made-up brands, which is kept outside this repository. `uv run scripts/readme_shots.py` takes the two that need no films,
the welcome and the glossary, on a new, empty project. Run it again after a change to how those look.

### What GitHub checks, and when

`scripts/check.sh` is the evidence for a merge: whoever wrote the change runs it, and whoever reviews it runs it again, on
the branch with `main` merged in. It says what passed, on which commit, how many files were changed or untracked, and
whether that commit has the current `main` in it. GitHub runs the same script, in these places only:

| When | What |
| --- | --- |
| A push to a pull request | `tests`: the unit tests, and that Spliced installs. `mac`: the Mac app, when `mac/` or its check changed |
| The same, from a fork or a bot | Also the app in a real browser, CodeQL for the Python, the JavaScript and the workflows, and `mac` when any file that can act differently on a Mac changed |
| A push to `main` | Nothing |
| Every night, on `main` | The unit tests, the browser and, when one of its files changed, the Mac app: only when `main` moved since the last green night. CodeQL for the Python, the JavaScript and the workflows |
| Every Monday, on `main` | CodeQL for the Swift, when `mac/` changed since its last green scan |
| A label on a pull request | `run-browser`, `run-mac`, `run-codeql` or `run-swift` runs that part, `run-all` runs them all. `run-blender`, never part of `run-all`, tries the check of where a Blender scene saves files in Blender itself, on Linux (`tests/real_blender.py`). Take it off and put it on again to run it once more |

- **The browser in parts.** On request and at night the browser's checks run in four parts at once, each on a machine of its own
  (`scripts/check.sh browser:2` runs the second). One red part makes it red. `scripts/check.sh browser` is all of them, one after the other.
- **On request.** Only people with triage rights on this repository, or more, can put on a `run-*` label. Without one: Actions,
  the workflow, Run workflow, with a branch.
- **What waits for the night.** On our own pull requests GitHub doesn't open the browser, scan the code, or try the engine's
  own files on a Mac: `scripts/check.sh` covers the first, `scripts/check.sh mac` on a Mac the last. Put a label on a
  change where that isn't enough.
- **Forks.** Everything runs on `pull_request`, never `pull_request_target`: code from a fork gets no secret, and a token
  that can only read.
- **A red night.** One issue opens, "The scheduled checks of main are failing", which names what failed and links to the run, so
  everyone who watches this repository's issues hears of it. The nightly tests and both CodeQL scans share it. It is updated
  while they stay red (they run again until they pass), and closes itself when all of them are green. It says that a scan
  couldn't run, not what a scan found: that is under Security. The three write to it one at a time, and GitHub keeps only one
  job waiting: if a third arrives, the waiting one is cancelled, and what that workflow had to say is written on its next
  scheduled run instead. GitHub stops scheduled
  runs in a public repository after 60 days without activity; Actions, the workflow, Enable workflow starts them again.

## How Spliced is published

- **npm**: the package `spliced-app`, published by a person from a release's tag (`npm publish`). No workflow
  publishes anything or starts on its own with write access; the Mac app's release build runs only by hand.
- **Not on PyPI.** `pyproject.toml` carries the classifier `Private :: Do Not Upload`, which PyPI refuses, so a
  package of that name there is not Spliced. `uv tool install` takes it from this repository instead.
- The update check asks npm about `spliced-app` only while the package is published (`updates.PUBLISHED`, held to
  `package.json` by `tests/test_guard.py`).

- **Before a release**: the last night is green (the badge at the top), and the Swift that ships has been scanned. When
  `mac/` changed since the last green scan of `main`, run it once: Actions, "codeql swift", Run workflow, on `main`. To see
  whether it did, with that scan's commit from the same page: `git diff --stat <commit> main -- mac`.

This repository was started without the history of Spliced's private development.

### Keeping its Chrome current

Films render in a headless Chrome, and two pins choose which one:

- **HyperFrames**: `VERSION` in `spliced/hfcli.py` (the npm package `hyperframes`) and `CHROME` beside it, the Chrome
  headless shell that version fetches (its `CHROME_VERSION`). They move together.
- **Remotion**: `remotion` in the kit's `spliced/kit/project/package.json`, with every `@remotion/*` package there at
  the same number, and the fallback in `kit_packages` (`spliced/kit.py`). The headless shell is the one
  `@remotion/renderer` at that version downloads (its `TESTED_VERSION`).

Every Monday `.github/workflows/chrome.yml` runs `python3 scripts/chrome_check.py --issue`. It reads the pins from
those files and compares each one's Chrome with Chrome's stable release (Chrome for Testing), and each package with its
newest on npm. Each pin has its own rule:

- **HyperFrames** is behind when its Chrome is a major version older than stable, or older than a stable release that
  has been out for more than 14 days. Chrome ships security fixes in nearly every stable update, and its public release
  data doesn't say which ones do, so every newer stable release counts.
- **Remotion** is behind when a newer `remotion` brings a newer Chrome major, or when its Chrome is more than one major
  version behind stable. Remotion downloads an early build of each Chrome version, made before that version's first
  stable release, so it has none of the stable fixes of its own version: "current" for Remotion means as new as
  Remotion ships, not patched.

Then it opens one issue, with a line and a state for each pin, updates the open one, or closes it when both are current.
It reads only, from those three sources over https (a package's tarball from the npm registry only), and bumps nothing.
Run it by hand any time: `python3 scripts/chrome_check.py` (exit 1 when a pin is behind).

When it says a pin is behind, the owner or whoever releases the engine bumps it:

1. Branch from `main` and run `python3 scripts/chrome_check.py`. For each pin it prints the newest package and the
   Chrome it brings (`newest hyperframes: 0.10.52, Chrome 158.0.8127.107`). A pin moves only when a newer package
   brings a newer Chrome.
2. **HyperFrames**: set `VERSION` to that `hyperframes` and `CHROME` to the Chrome the check printed beside it. Then
   `grep -rn` the old version number and change it where it names the pin: `docs/rendering.md`,
   `scripts/token_bench.py` and `tests/token_bench_stream.jsonl` (the other tests read `hfcli.VERSION`). Run the check
   again: it says so if `CHROME` doesn't match what that `hyperframes` fetches.
3. **Remotion**: set `remotion` and every `@remotion/*` in `spliced/kit/project/package.json`, and the fallback in
   `kit_packages` (`spliced/kit.py`), to that `remotion`. Add the version it had to `WAS` in
   `spliced/npmkit.py` (what an older Spliced wrote, so an existing project is offered the new one), and run
   `python3 scripts/kit_lock.py`, which writes `spliced/kit/lock.json` again from npm: every install is held to it. A new
   project gets the new Remotion, and an existing one when its person presses **Update packages**.
4. Check it: `python3 -m unittest discover tests`, `uv run tests/smoke.py`, and `tests/test_hf.py` once more with
   `HYPERFRAMES_CLI` set to the new `hyperframes` (`npm i hyperframes@<version>` in a temporary folder), which lints
   real output. Run `tests/test_hfshapes.py` the same way: CI has no HyperFrames, and `film check --shapes` depends on how
   HyperFrames asks a page for its elements, which a new version may change. Then render the same films with the old pins and the new, and compare the frames. Use a second
   checkout of `main` for the old (`git worktree add <folder> main`), run each with
   `python3 <checkout>/spliced/cli.py`, and keep the projects in a temporary folder with `XDG_CONFIG_HOME` set to one
   too, so they don't join your own list of projects:
   - Remotion: `init <folder>`, then in it `kit install`, `kit starter` and `film render splice-explainer` (the
     example film, in `remotion/out/`).
   - HyperFrames: `init <folder> --engine hyperframes`, then in it `film specimen` and `film render kit-specimen`
     (every scene and move of the kit, in `videos/kit-specimen/renders/`), with `HYPERFRAMES_CLI` set to the
     `hyperframes` of each side.
   - Compare: `ffmpeg -i old.mp4 -i new.mp4 -lavfi ssim -f null -` gives an SSIM per frame and overall; look at the
     lowest frames side by side. Say in the pull request what changed, if anything.
5. Open the pull request with a changelog entry at the top of `spliced/web/changelog.md`, written for the person using
   Spliced: films render on a newer Chrome; the first HyperFrames render after updating downloads its Chrome once
   (about 100 MB on a Mac); an existing project keeps its own Remotion until it runs the command from step 3, written
   out with the new number.
6. Release, when the owner says so ("Before a release" above comes first): `python3 scripts/release.py prepare minor` when people using Spliced will notice
   the bump (a new download, a doctor notice), else `prepare patch`. Then its pull request, and
   `python3 scripts/release.py publish` on `main` after the merge. Publish to npm from the tag
   (`npm publish`, by a person), and build the Mac app for it by hand: Actions, "mac app for a release", Run workflow,
   with the tag (`vX.Y.Z`).
7. Anything that runs a pinned release of the engine (a hosted copy, a container image) moves its pin to the new
   release, the same day: it renders with the Chrome that release names. It also updates its own list of what it pins
   (the engine's version, and the HyperFrames and Remotion versions that come with it), so that list says what really
   runs. For the hosted service, that list is the "What is pinned" table in its own repository's README.
8. Run the check once more on `main` (Actions, "chrome that renders films", Run workflow). It updates the open issue,
   and closes it once every pin is current by its rule. While HyperFrames itself lags Chrome's stable release, the
   check keeps reporting its pin behind and the issue stays open, even right after a bump: nothing more can be done
   until HyperFrames releases a build with a newer Chrome, and then the steps above start again.

The check can't see a Chrome chosen outside these pins: HyperFrames renders with an older Chrome on macOS 12, a
`hyperframes` of another version on the PATH (or in `HYPERFRAMES_CLI`) renders with its own, and so does a project that
gives Remotion a browser of its own (`Config.setBrowserExecutable`).

## Your responsibility

Spliced is for studying how films are made, not for copying them. What you download, study and make with it is
yours to answer for:

- Only add films you have the right to download, and keep to the terms of the site they come from.
- Do not reuse anyone's footage, music, design or likeness without permission. A breakdown is for learning a move,
  not for lifting the work.
- Before you publish a film, check that you hold the rights to everything in it.
- Install only skills from people you trust. A skill can tell your AI to run code on your computer, and nobody checks
  the ones you bring in from GitHub, skills.sh or elsewhere (Settings, Skills shows what one is before it goes in).

Spliced is provided as is, without warranty of any kind, and you use it at your own risk (sections 7 and 8 of
`LICENSE`). Multiply Potential AB, which makes Spliced, does not condone copyright infringement or the use of
anyone's work or likeness without permission and, to the extent the law allows, accepts no liability for how the
tool is used.

## Licence

Apache 2.0. See `LICENSE` and `NOTICE`. Remotion, which renders a new project's films, is not part of Spliced:
`spliced kit install` fetches it from npm, and it is free for individuals and small teams and needs a company licence
of your own above that ([remotion.dev/license](https://www.remotion.dev/license)). HyperFrames, the open-source
alternative, is Apache 2.0.

## Star history

<p align="center">
  <a href="https://star-history.com/#multiplyco/spliced&Date">
    <picture>
      <source media="(prefers-color-scheme: dark)" srcset="https://api.star-history.com/svg?repos=multiplyco/spliced&type=Date&theme=dark">
      <img src="https://api.star-history.com/svg?repos=multiplyco/spliced&type=Date" alt="Stars on GitHub over time" width="640">
    </picture>
  </a>
</p>

<br>
<br>

<p align="center">
  <a href="https://github.com/multiplyco/spliced/stargazers"><img src="https://img.shields.io/github/stars/multiplyco/spliced?style=social&label=Star%20Spliced" alt="Star Spliced on GitHub" height="28"></a>
  <br>
  <sub>If Spliced is useful to you, a star helps others find it.</sub>
</p>

<p align="center">
  <sub><a href="https://spliced.video">spliced.video</a> &nbsp;·&nbsp; <a href="https://spliced.video/docs">Docs</a> &nbsp;·&nbsp; <a href="https://github.com/multiplyco/spliced/issues">Issues</a> &nbsp;·&nbsp; <a href="CODE_OF_CONDUCT.md">Code of conduct</a> &nbsp;·&nbsp; <a href="#readme">Back to the top</a></sub>
</p>
