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
| `film_delete` | Ask to delete a film. `confirm` false only says what would go; `confirm` true [asks you on a card in Spliced](trash.md#your-ai-asks-first) |
| `film_status` | A film beat by beat: each beat's window, status, references and open notes, and its renders |
| `film_compile` | Build a HyperFrames film from its `film.json`; with no film, the scene types and moves it can use |
| `film_edit` | Change a `film.json` film in small steps (set, retime, move, add, remove), all or none, then rebuild it. A locked scene is refused until you say yes |
| `film_start` | Start a film from [ready-made scenes the agent writes](#a-film-from-a-plan), or as a copy of another |
| `film_write` | Change that film's plan, all the edits or none, and only if nobody changed it since the agent read it |
| `film_plan` | Read a film's plan back, with its version. With no film: the scene types, their fields and the limits |
| `film_look` | Look at that film before a render: what is wrong, and a frame of each scene |
| `film_finish` | Render the whole of that film, and say how far it is, then the file's name, length and size |
| `film_check` | HyperFrames' check of a film, cut to what to fix, each with its scene; with `shapes`, also whether a film written as code fits every shape |
| `film_guide` | One short section on making a HyperFrames film: a kind of scene, the edits, motion, variables, a check finding, the craft |
| `film_context` | A short brief of a film for a new session: plan, open notes by beat, cues, file map, assets, sound, next commands |
| `film_notes` | The notes you pinned to moments of a film, open ones first |
| `film_note` | File, answer or close a note |
| `film_mark` | Set a beat's status as the agent works, and keep what differs between a beat and its reference (`gaps`, and the `render` it was seen in). It never locks or unlocks a scene (`approved`): only you do, in the app |
| `film_refs` | The library scenes a beat borrows: read them, or set, add or remove one (at most six) |
| `film_sheet` | A film's newest render, or the one named in `render`, against its plan, as one picture. For one beat: its reference in motion, and yours under it, or the test frames of a Blender scene |
| `film_render` | Render a film, or one beat of it, in the background: a Remotion film with Remotion, a HyperFrames film with HyperFrames (its quality, its variables, other shapes, a GIF, or one video per row), a cut by rendering its Blender scenes that changed and putting it together |
| `film_voice` | A film's voice-over, read with the agent's own ElevenLabs connector |
| `make_list` | What each kind of generated media can be made with here, in order, and why one isn't ready |
| `make` | Make a voice-over, music, a sound effect, a picture, a video clip or a 3D model with the first service that is ready, filed in the film with what made it. `dry_run` says the estimate; a call above the project's ceiling waits for the person's yes (`go_ahead`) |
| `make_file` | File media the agent made with its own connector (`from`), or a file the person brings, with what made it |
| `film_kit` | The film kit: is it installed and current; with `film`, start a HyperFrames film in code (from a board with `board`), or bring its kit up to date |
| `film_model` | A 3D model's parts, animations and size, and what to fix in Blender |

### A film from a plan

`film_start`, `film_write`, `film_plan`, `film_look` and `film_finish` let an agent direct a film without writing any code. Each takes one JSON object and answers with data (`structuredContent`, and the same as text): `ok`, a sentence in `say`, and a `code` when it was refused.

- **Scenes are ready-made**: title, text, stat, list, quote, media, split, device, logo, compare, chart and endcard. A field that isn't on the list is refused, not ignored, and `problems` names the scene, the field and why.
- **Pictures and clips are named, not sent**: `uploads/<id>`, from the project's library. Spliced copies them into the film. Web addresses and markup are refused; a site's name as words on the screen (`acme.example`) is fine. So are all letters and emoji, but not characters nobody can see, such as zero-width ones. The ones that join an emoji made of several, or the letters of a Persian or Hindi word, are fine where they do that.
- **A film can start from another one.** `film_start` with `from` and a film's name makes a copy: its plan, and the pictures, clips and sound the plan names. A `title` may be given with it. A scene's own `note` is part of the plan, so it comes along; locks, review notes and renders stay with the first film, which isn't changed. When owners are set, the copy belongs to whoever asked for it, whoever's the first one is.
- **A version guards every change.** The agent names the version it read. If you, or another session, changed the film meanwhile, the answer is `moved_on` with the version now, and nothing is written.
- **A scene you locked stays as it is.** The answer is `locked`: you unlock it in the app.
- A film with a scene written as code is left alone (`outside_rules`). `film_edit` works on it as before.

`film_plan` says whose the film is in `owner`: `you`, `none` (nobody was named when it was made) or `other`. A `not_yours` answer says `none` or `other` the same way, never a name.

**Looking at it.** `film_look` with a film and its version starts a look and answers at once with an id. Called with only that id, it says `running`, `done` or `failed`. A finished look has:

- `problems`: up to 40, errors first, each with a `code`, the scene, often the field, and numbers (`ratio` and `needed` for contrast, `over_px` for words that run over)
- `frames`: one of each scene, or of up to 12 spread over a longer film. `scenes` names the ones to show. Over MCP they are pictures, in the order `picture` gives; from a shell each has its `jpeg` as base64

The same version again gives the same look. The page is built fresh from the plan and its media, in a folder outside the project. It needs HyperFrames and ffmpeg, as a render does.

**Finishing it.** `film_finish` with a film and its version starts the render of the whole film and answers at once with an id in `render`. Called with only that id, it says one of:

- `running`, with `progress` from 0 to 1
- `done`, with the `file`'s name, its `seconds`, `bytes`, `width` and `height`. The video is in the film's `renders/`, and Studio shows it like any other render
- `failed`, with a `code`

The same version again gives the same render, running or done, so an agent that lost an answer finds it by asking again. One render runs at a time in a project (`busy`), for two hours at most. The page is built fresh, as for a look, and the quality is the one `film_render` uses when none is named.

The codes a call can be refused with: `bad_call`, `problems`, `outside_rules`, `no_film`, `not_yours`, `moved_on`, `locked`, `too_many_films`, `unreadable`, `not_set_up`, `no_room`, `page_behind`, `failed`, and for a look `no_look`, `missing_media`, `not_ready` and `busy` (two run at a time), for a render `no_render`, `missing_media`, `not_ready`, `too_many_versions` and `busy`. After any of them the film is as it was, except `page_behind`: the plan was changed, but its page couldn't be made, and the next change makes it. A look that didn't finish says `look_failed`, `look_timed_out`, `look_lost` or `moved_on`; a render, `render_failed`, `render_timed_out`, `render_lost` (it was stopped), `render_gone` (its file was removed since), `moved_on` or `no_room`.

The same from a shell is `spliced plan start`, `write`, `read`, `look` and `finish`, with the JSON on standard input.

A program that runs Spliced can set these in its environment:

| Setting | What |
| --- | --- |
| `SPLICED_FILM_OWNER` | Whose films a call may change: a name of up to 128 letters, digits and `_ . : @ -`. A film started with one keeps it, and these tools change it only for the same name. Unset, they change every film in the project; when Spliced is hosted (`SPLICED_HOSTED=1`), it has to be set |
| `SPLICED_FILM_MAX_SCENES` | The most scenes in a plan (60) |
| `SPLICED_FILM_MAX_SECONDS` | The longest film, in seconds (600) |
| `SPLICED_FILM_MAX_FILMS` | How many films the project may have before `film_start` is refused (no limit) |
| `SPLICED_FILM_MAX_FILE_MB` | The biggest picture, clip or sound copied into a film, in MB (no limit). Where Spliced is hosted, the biggest GIF of a film too |
| `SPLICED_FILM_MAX_VERSIONS` | How many finished videos a film may have before `film_finish` refuses to make another (no limit). It never removes one |
| `SPLICED_PAGE_ADDRESSES` | What a film's page may load when it is looked at or finished: `https` addresses with a space between, a folder's ending in `/`. Empty for none. Unset: the pinned GSAP and Google Fonts. Once it is set, HyperFrames' own process is held to the same hosts, so HyperFrames has to be installed (`HYPERFRAMES_CLI`, or on the PATH) with its browser |
| `SPLICED_PAGE_FILES` | A folder of copies used in place of addresses. Its `files.json` is `{"addresses": {"<address>": "<file>"}, "files": {"<file>": "<sha256>"}}`; the fonts a stylesheet names are beside it and listed too |

The page carries the list as a content security policy, and every address in it is checked against the list before it is used. That is a limit on the page, not on the machine: a program that runs Spliced for people it doesn't know should limit the network around it as well.

The owner and these limits hold for `film_start`, `film_write`, `film_plan`, `film_look` and `film_finish` only. Reading a film, looking at it and asking how a render goes are open to every owner; starting a render isn't. The other tools and commands that change a film (`film_edit`, `film_compile`, `film_render`, `spliced film` and the app) don't ask whose it is. A program that sets an owner offers its callers these five, and keeps the others, and the project's files, to those who may change every film. To give an owner to a film that has none, see [Hosted mode](plugins.md#hosted-mode).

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
