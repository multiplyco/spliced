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
| `DEFAULT_ENGINE` | What a new project's films are made with when `spliced init` or `spliced setup` is given no `--engine`: `"hyperframes"` or `"remotion"` (Spliced's own default). It is written into the new project's `spliced.json`, so it changes only projects made while the plug-in is installed; a project that names its engine keeps it. With two plug-ins that name one, the first by name decides |
| `environ(env)` | A change to the environment every command runs in, such as a folder of the plug-in's own first on `PATH` |
| `CHANGELOG` | The plug-in's own list of what changed, shown in What's new beside Spliced's: `{"name": "Acme", "file": "docs/changelog.md", "leaves_out": ["a-new-icon-for-the-mac-app"]}`. Below |
| `ANALYTICS` | Usage analytics in the plug-in's words: `{"notice": "Help make Acme Films better by sharing anonymous usage: ...", "properties": {"edition": "acme"}}`. The notice is what the app's one-time ask and `spliced analytics` say. The properties are short fixed names added to every event and to the count of copies, so the plug-in's users can be told apart. Sharing stays off until the person chooses: a plug-in can never turn it on |
| `missing_media(path)` | What the plug-in knows of a picture, clip or sound the project names that isn't on this machine, such as a reference film's video kept somewhere else (`path` is the project path, `reference/Film.mp4`). `None` when it knows nothing of it; else `{"said": "who added it and what to do", "can_bring": True, "size": 24000000, "from": "Acme's library"}`. Asked only when the app can't play a file. Below |
| `bring_media(path, progress)` | Bring that file into the project at `path`, calling `progress(done, total)` in bytes as it comes. Raise with a sentence when it can't. Run by Spliced in a thread of its own, one per file, only after `missing_media` said `can_bring` |
| `install_hint(program)` | How to get a program the machine lacks (`"node"`, `"yt-dlp"`, `"ffmpeg"`): a command, or a sentence that starts with a capital. For `node` it is offered where Homebrew isn't there to do it; for `yt-dlp` and `ffmpeg` it comes first, so a plug-in that keeps its own copy first on `PATH` names its own way, in Setup and when an import stops for want of one |

## What's new

`CHANGELOG` adds the plug-in's list of changes to What's new, at the foot of the sidebar. The file is Markdown in the format of Spliced's own (`spliced/web/changelog.md`): a `## ` title, the date on the next line, one line in italics, then paragraphs and at most a picture, newest first, with a `<!-- release 0.2.0 2026-12-01 -->` line above the entries each release contains. `file` is beside the module (or an absolute path), and its pictures are beside the file, in its folder or below. The page never reads the file itself: it gets the text from `/api/changelogs` and each picture from `/api/changelogs/<plugin>/pictures/<n>`, behind the server's guard.

With a list from a plug-in, What's new shows both as one, newest first. Each entry says where it comes from (Spliced, or the plug-in's `name`), each release is a heading (`Spliced 1.6.0`, `Acme 0.2.0`), and a filter at the top shows all, Spliced's or the plug-in's. The mark beside What's new counts what is new in both. With no plug-in, What's new is Spliced's list alone, as it always was.

`leaves_out` names entries of Spliced's that aren't true with the plug-in installed, such as one about an app the plug-in replaces. Each is an entry's title or its id: the title in lower case, its words joined by `-` (`A new icon for the Mac app` is `a-new-icon-for-the-mac-app`). Those entries aren't shown and aren't counted as news.

## A file that isn't here

When a video won't play (a reference film's page, a scene, Build), the app asks the server whether the file is there (`GET /api/media?file=<path>`). With no plug-in, a missing file is said in a sentence: the video isn't on this Mac, and where it belongs. A plug-in with `missing_media` adds what it knows (who added the film, where its video is kept) and, with `can_bring`, the app asks for it at once (`POST /api/media`): Spliced runs `bring_media` in the background and the player shows how far it has come, then plays it. A failure is said with the plug-in's sentence, and the player offers to try again. Nothing is brought unless someone opens that file.

## In the app

A plug-in's script reaches the app through a few places it leaves open (`web/core.js`):

| Call | What it does |
| --- | --- |
| `SP.slot("build.toolbar", fn)` | `fn({film, notes, notesPrompt})` returns a button for Build's toolbar. The `sp:build-notes` event says when the number of open notes changes |
| `SP.slot("build.about", fn)` | A few words about the film for its menu in Build |
| `SP.slot("build.prompt", fn)` | A sentence every prompt Build copies for the film carries |
| `SP.slot("build.new", fn)` | `fn()` returns `{label, title, icon, onclick}`: a button in the heading of Build's list of films, another way to start a film beside starting one from a board. One whose `fn` fails is left out |
| `SP.view({id, label, icon, title, render, stop, explain})` | A view of the plug-in's own (below) |
| `SP.slot("who", fn)` | `fn({kind, id, where})` returns an element saying who added a thing and who changed it last, or nothing. `kind` is `film` (a reference film; `id` its slug), `profile` (its slug) or `styles` (the library's STYLES.md; `id` is empty). `where` is `card` (a film's card in Films, a profile's card in Profiles) or `page` (the heading of its page, and of Styles). With no plug-in that fills it, nothing is shown |
| `SP.slot("feedback.send", {label, note, send})` | Where Share feedback sends a report, in place of a new GitHub issue. `label` is the button's word, `note` the line beside it, and `send(report)` resolves to `{ok, message}`. The report is what the sheet showed: `{text, title, where, details, errors, logs, screenshot, body}`, with `screenshot` a JPEG data URL or `null` |
| `SP.sidebarItem({...})` | A button in the sidebar's bottom section, after What's new and above the settings: for a status or a panel, not a view |
| `SP.topItem({id, icon, label, title, onclick})` | A button at the right end of the top row (the tab strip), there in every view. With no `label` it is an icon alone, and its `title` is its name |
| `KB.add(group, id, label, keys)` | A keyboard shortcut, listed with the app's own and changeable in Settings |
| `SP.context()` | Where the person is, for anything that acts on "this" (below) |
| `SP.context.set(part, value)` | Add a part to it while a plug-in's own view is on screen. A `value` may be a function, read each time `SP.context()` is |
| `sp:context` event | `SP.context()` changed: the person moved, or a view said something new. Its `detail` is the new one |
| `sp:escape` event | <kbd>Esc</kbd> was pressed and nothing of the app's own was open to close (a menu, a scene, a sheet). A plug-in's panel closes on it |

Every control a plug-in draws needs a `title`, like the app's own.

### A view of its own

`SP.view` gives a plug-in a view like Boards or Profiles: a link at the end of the sidebar's Make group, an address of its own, a **Go to** command, and a place in <kbd>⌘K</kbd>. Call it when the script loads.

```js
SP.view({
  id: "kinds",                       // its address: #/kinds, and #/kinds/<more>
  label: "Kinds", icon: "layout-grid", title: "The kinds of film this project makes",
  explain: ["The kinds of film you make", ["A line for someone who has never edited a film.", "And what to try first."]],
  render: (main, parts) => { /* draw into main: a .view-head first; parts is the rest of the address, decoded */ },
  stop: () => { /* another view took its place: stop what plays or polls */ },
});
```

Its `id` is lower case letters and dashes, and never one of the app's own views: one that is, or one already taken, is refused (`SP.view` returns `null` and says why in the console). `render` draws the view each time its address is opened, the way the app's own views draw: a `.view-head` with an `h1` first, so its `explain` (a title and two or three lines, as in `web/explain.js`) is placed under the heading the first time someone opens it. A view that fails to draw says so in a sentence in its place. While it is on screen, `SP.context().view` is its `id`, and `SP.context.set` adds what it shows.

### Where the person is

`SP.context()` returns what the views already show, as a plain object: nothing is fetched for it. A plug-in that
hands work to an AI sends it along, so "this" means what the person is looking at. Always there: `view` (the
address's view: `scenes`, `scene`, `film`, `boards`, `build`, `assets`, `profiles` and the rest), `hash`, `project`,
`default_profile` (the profile a new film is made in, or `""` when the project has none) and `default_motion`. Each
view adds its parts while it is on screen:

| Part | When | What it holds |
| --- | --- | --- |
| `scene` | A scene is open beside the view | `key` (`demo-one/s02`), `film`, `film_title`, `n`, `title`, `start`, `end`, `at` (where its video is), `still` (the scene's strip, a project path) |
| `reference` | A reference film's page | `film`, `title`, `brand`, `duration`, `scenes`, `at` |
| `library` | The Library with a filter or a search | `query` (as the address writes it), `shown` |
| `board` | A board's page | `name`, `beats`, `seconds`, `profile` (`""` for the default), `motion` |
| `film` | A film in Build | `slug`, `title`, `engine`, `dir`, `profile`, `motion`, `board`, `beat` (`n`, `id`, `title`, `start`, `end`, `refs`), `playhead`, `render`, `notes` (how many are open) |
| `asset` | An asset open or playing in Assets | `file`, `name`, `kind`, `film`, `at` |
| `profile` | A profile's page | `slug`, `name`, `default` |

## When a plug-in breaks

A plug-in that can't be loaded is left out and named in one sentence: once on the command line's error output, and as a row in Setup. A route or hook that fails answers with an error and the server stays up. `SPLICED_NO_PLUGINS=1` starts Spliced with none.
