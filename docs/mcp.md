---
title: The MCP server
description: Spliced's tools for an agent that has no shell. The same things the commands do, offered over MCP.
section: ai
order: 3
---

An agent with a shell uses the `spliced` command. The MCP server offers the same to agents without one. Your agent starts it, not you:

```bash
spliced mcp
```

`spliced agents install` registers it in the project's `.mcp.json`, and in `.gemini/settings.json` for Gemini CLI. `spliced connect` adds it to a chat app. See [Connect your AI](connect-your-ai.md).

This page is about the server that comes with Spliced and runs on your own computer. To add Spliced Pro's connector to Claude by its web address, see [Use Spliced from Claude](claude-connector.md).

Each tool tells the app whether it only reads, changes something, deletes something or goes online. An app that asks you before a call, as ChatGPT and Codex do, can then run the tools that only read (searching the library, reading a board or a film's notes) without asking, and ask only before a change.

## The tools

### The project and the library

| Tool | What it does |
| --- | --- |
| `project_info` | Where an agent starts: what this project is, what is set up, its boards, its films, and any import waiting |
| `agents_context` | What a Claude Code session in this project loads, and how to slim it. Names and counts only |
| `library_search` | Search the library's scenes by words and tags |
| `library_scene` | One scene's breakdown, and how it moves as a picture: 12 to 16 frames in order with their times, and when it stands still |
| `library_build` | Rebuild the library after a breakdown changed, or only validate it |
| `folders` | The project's folders |
| `profile` | The project's [profiles](profiles.md): list them, read one before building in it, start one, draft one from files or a website, bring a motion tuned as Remotion code across as data, keep a rule the person stated, pin a scene that shows the look |

### Boards

| Tool | What it does |
| --- | --- |
| `board_read` | A board as a script: its brief, motion profile and beats. With no board, the list of boards |
| `collection_read` | A collection: the scenes you gathered as inspiration, each with what it shows and how it moves. With no collection, the list of them |
| `board_edit` | Change boards, reviews, collections and saved moments with named operations, applied in order, all or nothing |
| `show_in_app` | Point your open Spliced tab at a board or a scene |

### Films in production

| Tool | What it does |
| --- | --- |
| `film_new` | Start a film from a board, or a film made as a cut |
| `film_cut` | A film made as a cut: see it, or add, trim, move or drop a scene |
| `film_take` | A scene's takes in a cut (or a sound track's): list them, add one with what made it, choose the one that plays |
| `film_rename` | Give a film another title (its folder keeps its name) |
| `film_shape` | Copy a HyperFrames film into another shape: wide, tall, square or portrait |
| `film_delete` | Ask to delete a film. `confirm` false only says what would go; `confirm` true [asks you on a card in Spliced](trash.md#your-ai-asks-first) |
| `film_status` | A film beat by beat: each beat's window, status, references and open notes, and its renders |
| `film_compile` | Build a HyperFrames film from its `film.json`; with no film, the scene types and moves it can use |
| `film_edit` | Change a `film.json` film in small steps (set, retime, move, add, remove), all or none, then rebuild it. A locked scene is refused until you say yes |
| `film_check` | HyperFrames' check of a film, cut to what to fix, each with its scene |
| `film_guide` | One short section on making a HyperFrames film: a kind of scene, the edits, motion, variables, a check finding, the craft |
| `film_context` | A short brief of a film for a new session: plan, open notes by beat, cues, file map, assets, sound, next commands |
| `film_notes` | The notes you pinned to moments of a film, open ones first |
| `film_note` | File, answer or close a note |
| `film_mark` | Set a beat's status as the agent works, and keep what differs between a beat and its reference (`gaps`, and the `render` it was seen in). It never locks or unlocks a scene (`approved`): only you do, in the app |
| `film_refs` | The library scenes a beat borrows: read them, or set, add or remove one (at most six) |
| `film_sheet` | A film's newest render against its plan, as one picture. For one beat: its reference in motion, and yours under it |
| `film_render` | Render a film, or one beat of it, in the background: a Remotion film with Remotion, a HyperFrames film with HyperFrames (its quality, its variables, or one video per row), a cut by rendering its Blender scenes that changed and putting it together |
| `film_voice` | A film's voice-over, read with the agent's own ElevenLabs connector |
| `make_list` | What each kind of generated media can be made with here, in order, and why one isn't ready |
| `make` | Make a voice-over, music, a sound effect, a picture, a video clip or a 3D model with the first service that is ready, filed in the film with what made it. `dry_run` says the estimate; a call above the project's ceiling waits for the person's yes (`go_ahead`) |
| `make_file` | File media the agent made with its own connector (`from`), or a file the person brings, with what made it |
| `film_kit` | The film kit: is it installed and current; with `film`, start a HyperFrames film in code (from a board with `board`), or bring its kit up to date |
| `film_model` | A 3D model's parts, animations and size, and what to fix in Blender |

### Bringing things in

| Tool | What it does |
| --- | --- |
| `reference_add` | Queue reference films from links or file paths |
| `reference_remove` | Take a reference film out of the library, with its scenes. With `confirm` false it only says what would go and where it is still used; `confirm` true [asks you on a card in Spliced](trash.md#your-ai-asks-first) |
| `reference_restore` | Put a removed reference film back |
| `delete` | Ask to delete films, storyboards, collections, reference films, uploads, profiles or skills, all in one question. Nothing goes until you click yes [on the card in Spliced](trash.md#your-ai-asks-first). With nothing named: what waits, and what you said last |
| `trash` | What was deleted and can be put back, with its size, when and by whom |
| `trash_restore` | Put one deleted thing back where it was. No tool empties the trash |
| `import_folder` | Look inside a folder you already have, and bring it in |
| `imports` | The import queue: list, pick up the next job, report it done |
| `uploads` | Uploaded images, GIFs and clips: the ones not read yet, and storing a reading |

## What it will not do

No MCP tool sets or reads a service key. Keys are yours: you add them in Settings, or with `spliced keys set <service>` in your own terminal.
