---
title: Commands
description: Everything the spliced command does. With no arguments, spliced lists them itself.
section: reference
order: 1
---

```bash
spliced <command> [arguments]
spliced --project <folder> <command>     # work on another project than the one you are in
spliced <command> --help                 # each command has its own help
spliced --version
```

Run commands from inside a project, or pass `--project <folder>` before the command's name. Anywhere else, Spliced says so and does nothing.

A [plug-in](plugins.md) you have installed beside Spliced can add commands of its own: `spliced` lists them last, under From plug-ins.

## Start and set up

| Command | What it does |
| --- | --- |
| `spliced setup [<folder>]` | Everything in one go: a project, your AI's skills, what renders its films (the film kit and its example film, rendered, or with `--engine hyperframes` HyperFrames' command line and Chrome), the app. Safe to run again, and what brings a project up to date after an update. `--no-analytics`: no analytics at all on this machine |
| `spliced init [<folder>]` | Start a new project and nothing else: `spliced.json` and an empty library. `--engine remotion` (the default) or `hyperframes` |
| `spliced open` | Start the app in the browser. The server stays up until Ctrl+C. `--background` starts it and gives the terminal back, `--stop` stops it. `--port`, `--no-open` |
| `spliced doctor` | What this machine and project can do now, and the step that unlocks the next thing. `--json` |
| `spliced update` | Whether a newer Spliced is out, and the command that gets it. `--json` |
| `spliced projects` | The projects you have opened on this machine, and which are running now |
| `spliced projects check <folder>`, `spliced projects place <name>` | Whether a folder may be opened as a project here, and where a new project of that name would go. The Mac app asks these |
| `spliced analytics` | Whether anonymous usage is shared with Spliced's makers, and what it holds. `on` (only in your own terminal) or `off`; `off --all` also leaves this machine out of the count of copies in use. Off until you choose. See [Settings](search-and-settings.md) |
| `spliced agents install` | Spliced's skills, a section in `AGENTS.md` and its MCP server. A skill file you changed is kept; `--force` replaces it. `--lean` for [lighter Claude Code sessions](connect-your-ai.md) (`--keep <server>`, `--keep-connectors`, `--lean off`) |
| `spliced agents context` | What a Claude Code session in this project loads, and how to slim it. Changes nothing |
| `spliced connect` | Add this project's tools to an AI app: `claude-desktop`, `cursor`, `codex`. `--remove`, `--dry-run` |
| `spliced mcp` | Spliced's tools for an AI agent, over MCP. Your agent starts this, not you |
| `spliced keys` | Service keys in `.env`: which are set, and `set <service>` to paste one |

## The library

| Command | What it does |
| --- | --- |
| `spliced reference` | Add a reference film from a link or a file, and run the machine pass. `status`, `rename`, `cookies` |
| `spliced reference remove <film>` | Take a film out of the library, with all its scenes. Says what goes and where it is still used, then asks. `--dry-run`. `--yes` skips the question, only at your own keyboard |
| `spliced reference restore <film>` | Put a removed film back, from the trash |
| `spliced import <folder>` | Bring in a folder of pictures, clips and films you already have. `--go` to do it |
| `spliced imports` | The import queue: `add`, `list`, `cancel`, and `next` and `done` for an agent picking a job up |
| `spliced uploads` | Uploaded images, GIFs and clips: `list`, `add`, `edit`, `pending`, `set`, `rm` (to the trash) |
| `spliced analyze` | The machine pass on one film, and `strip` for a dense look at a moment |
| `spliced library` | Rebuild the library from the breakdowns. `--check`, `--links`, `--moves` |

## Boards and films

| Command | What it does |
| --- | --- |
| `spliced board` | Find scenes, read and edit a board's script, bring one from another workspace, read and fill collections, point the open app at one |
| `spliced film` | Films in production: status, `context` (a short brief for a new AI session), notes, `refs` (the library scenes a beat borrows), `mark` (a beat's status; `approved` locks it), `rename` (another title; the folder keeps its name), `delete` (a film to the project's trash; `--dry-run` says what would go), `render` (Remotion or HyperFrames films; for HyperFrames also `--quality`, `--variables`, `--batch`), the storyboard beside the render, `kit` (a HyperFrames film written as code: start one with the film kit, from a board with `--board`, or bring its kit up to date), `compile`, `edit` and `check` (a HyperFrames film from its `film.json`), `cut`, `take`, `take-use` and `takes` (a [film made as a cut](rendering.md#a-film-made-as-a-cut): scenes that each play a take, a clip or a folder of frames, with Blender scenes rendered by `render`) |
| `spliced plan` | A film from [a plan of ready-made scenes](mcp.md#a-film-from-a-plan): `start`, `write`, `read`, `look` and `finish`, a JSON object in and one out |
| `spliced folders` | The project's folders: list, `add`, `remove` |
| `spliced delete <kind>:<name>...` | Move things to the [trash](trash.md) as one question: `film:launch`, `"board:*"` (every storyboard), `all`. Asks at your keyboard; an AI's or a script's delete waits for your yes [on a card in the app](trash.md#your-ai-asks-first). `--dry-run`. Alone: what waits, and what you said last |
| `spliced trash` | [What was deleted](trash.md), how big it is and when. `restore <id or name>` puts one back, `empty` deletes it all for good, once you say yes |
| `spliced profile` | [Profiles](profiles.md): the looks your films are made in, the default, the rules learned. `show`, `new`, `set`, `motion` (and `motion import`, a motion tuned as Remotion code brought across as data), `draft`, `digest`, `code`, `learn`, `default`, `bring`, `move-home` |

## Making films

| Command | What it does |
| --- | --- |
| `spliced kit` | For each engine, what works on this machine. `engine` says which one the project's films are made with, and switches it. The Remotion film kit in `remotion/`: `install`, `update`, `starter`, `packages` (and `packages --update`, yours to run and not your AI's) |
| `spliced motion` | Check that a film's motion comes from its motion profile |
| `spliced moves` | Rebuild the library's film of the kit's own moves |
| `spliced model [<file>]` | [3D models](3d.md) for films (a `.glb` from Blender): what one holds (its parts, animations and size) and what to fix before it renders. With no file, every model in the project |
| `spliced make` | [Generated media](make.md), one way: a voice-over, music, a sound effect, a picture, a video clip or a 3D model from whichever provider the project can use (a service with a key, your AI's connector, a tool on this machine, a file you bring), filed in the film with what made it. `list`, `--dry-run` for the estimate, `--file` to file one |
| `spliced voice` | Voice-over line by line |
| `spliced sound` | A film's sound taken apart: music, voice and effects on the beat grid |
| `spliced soundkit` | Make a film's sound: stems, score, UI sounds, loudness |
| `spliced stock` | Free footage and photos: search, and get one into a film with its licence |

## The ones you will use most

```bash
spliced setup ~/films/mine
spliced doctor
spliced open
spliced reference add "<link>"
spliced import ~/Movies/references --go
spliced imports next
spliced board find "typewriter"
spliced board show "Launch"
spliced film status launch
spliced film render launch
spliced film render launch --format gif
spliced library --check
```
