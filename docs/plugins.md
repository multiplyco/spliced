---
title: Plug-ins
description: For developers. How a Python package installed beside Spliced adds commands, routes, app files and agent tools to it.
section: reference
order: 5
---

A plug-in is a Python package installed in the same environment as Spliced. Spliced finds it by an entry point, loads it when it is needed, and works the same with none installed. Nothing about a plug-in is written into Spliced itself.

## Register it

In the plug-in's `pyproject.toml`, name the module Spliced should load, under the group `spliced.plugins`:

```toml
[project.entry-points."spliced.plugins"]
acme = "acme_spliced.plugin"
```

The entry point's name (`acme`) is the plug-in's name: short, lower case. Install the package beside Spliced (for example `uv pip install ./acme-spliced`, or `uv run --with ./acme-spliced spliced doctor` to try it).

## What the module may add

Every name below is optional. Spliced's own modules are importable by their plain names (`import paths`), as Spliced's tools import each other, so a plug-in finds the project the same way they do.

| Name | What it adds |
| --- | --- |
| `COMMANDS` | Commands: `{"acme": {"script": "acme_cmd.py", "about": "one line for the list"}}`. The script, beside the module, runs as Spliced's own tools do, with the project in `SPLICED_PROJECT`. `"project": False` runs it with no project. A name Spliced uses is never taken |
| `ROUTES` | Server routes under `/api/`: `[("GET", r"/api/acme", handler)]`, GET or POST. They are matched after Spliced's own, and only after the server's guard has let the request in. `handler(request, match, body)` returns `(status, object)` to answer with JSON, or `None` when it answered itself (a stream of events) |
| `WEB` | Files the app loads: `["web/acme.js", "web/acme.css"]`, JavaScript and CSS only, from the plug-in's own folder. They are served at `/app/plugins/acme/...` with the app's own headers, CSS in the page's head and scripts before the app starts. `/api/info` lists them |
| `MCP_TOOLS` | Tools for an agent: `{"name", "description", "schema", "command"}`, where `command(arguments)` returns the Spliced command to run, as a list. A tool only ever runs a command; a `ValueError` is said back to the agent |
| `AGENTS_MD` | Lines added to the section `spliced agents install` writes in `AGENTS.md`. `{cli}` stands for how a command is written for this person |
| `FILM_NEW` | Another way to start a film: `{"acme": {"metavar": "<what>", "help": "...", "start": start}}` adds `--acme` to `spliced film new`, and `start(slug, value, folder)` makes the film |
| `film_lines(film)` | Lines about a film for `spliced film status` and `spliced film context` |
| `checks()` | Rows for `spliced doctor` and Setup: `{"id", "level", "label", "state", "detail", "unlocks", "fix", "optional"}` |
| `environ(env)` | A change to the environment every command runs in, such as a folder of the plug-in's own first on `PATH` |
| `install_hint(program)` | How to get a program the machine lacks (`"node"`, `"yt-dlp"`, `"ffmpeg"`): a command, or a sentence that starts with a capital. For `node` it is offered where Homebrew isn't there to do it; for `yt-dlp` and `ffmpeg` it comes first, so a plug-in that keeps its own copy first on `PATH` names its own way, in Setup and when an import stops for want of one |

## In the app

A plug-in's script reaches the app through a few places it leaves open (`web/core.js`):

| Call | What it does |
| --- | --- |
| `SP.slot("build.toolbar", fn)` | `fn({film, notes, notesPrompt})` returns a button for Build's toolbar. The `sp:build-notes` event says when the number of open notes changes |
| `SP.slot("build.about", fn)` | A few words about the film for its menu in Build |
| `SP.slot("build.prompt", fn)` | A sentence every prompt Build copies for the film carries |
| `SP.sidebarItem({...})` | A button at the foot of the sidebar's views |
| `KB.add(group, id, label, keys)` | A keyboard shortcut, listed with the app's own and changeable in Settings |

Every control a plug-in draws needs a `title`, like the app's own.

## When a plug-in breaks

A plug-in that can't be loaded is left out and named in one sentence: once on the command line's error output, and as a row in Setup. A route or hook that fails answers with an error and the server stays up. `SPLICED_NO_PLUGINS=1` starts Spliced with none.
