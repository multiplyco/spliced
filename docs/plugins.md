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

Import your own modules by their package's name (`from acme_spliced import plan`). Spliced's modules go by plain names (`import paths`), and a plain name that is one of Spliced's means Spliced's once your plug-in has loaded, whatever is first on `sys.path`. A later Spliced may add a name you use.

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
| `LINKS_OUT` | `False`: nothing in a project may lead out of it, neither a linked folder or file nor a folder of `spliced.json`'s `"layout"` that is somewhere else. A project whose own folders lead out isn't opened, nor is one that is reached through a link itself, and no new one is made there; the person is told which link it is and where it leads. A link further in is refused where it is used, for reading and writing, and the rest of the project works; `spliced doctor` and the app, as it opens, name each one and where it leads. It keeps a project in one place and is no wall. Programs Spliced starts are held only by the paths it hands them. Without it, Spliced follows links, as it always has. |
| `may_open(info)` | Whether a folder may be opened as a project here, or made one. Asked before anything in it is read or changed: by every command, the app's own switcher, New workspace and an AI app's entry for the project. `info` is `folder` (as it was named), `root` (where it really is), `new`, `library` (the folder new projects go in), `library_root` (where that really is), `in_library` (`root` is inside `library_root`), `link` (`{"at", "to"}`: the first link on the way to it, or to the library; or `None`), `worktree` (is it a git worktree) and `main` (the same project in its main checkout, or `None`). `None` (or `True`) opens it. A sentence is why not; `{"title", "said", "instead", "label"}` also offers another project to open. Anything else refuses, and so do an exception and `sys.exit`. A Mac app built with `SplicedKeepsProjects` set to true in its `Info.plist` leaves out **Open Folder…** and asks this for every way in. Such a copy needs a clear yes: with no plug-in that answers, or no answer in a few seconds, nothing opens. Its projects are always in `~/Spliced`: `SPLICED_WORKSPACES` isn't used, and `spliced doctor` says so. Without the hook any folder opens. |
| `environ(env)` | A change to the environment every command runs in, such as a folder of the plug-in's own first on `PATH` |
| `PRODUCT` | The product the plug-in makes of Spliced: `{"name": "Acme Films", "version": "2.1.0"}`. **Settings**, **Help** and the top of **What's new** lead with it, and say Spliced's version after. Both are needed, 40 letters at most. With two plug-ins that give one, the first by name decides |
| `CHANGELOG` | The plug-in's own list of what changed, shown in What's new beside Spliced's: `{"name": "Acme", "file": "docs/changelog.md", "leaves_out": ["a-new-icon-for-the-mac-app"]}`. Below |
| `ANALYTICS` | Usage analytics in the plug-in's words: `{"notice": "Help make Acme Films better by sharing anonymous usage: ...", "properties": {"edition": "acme"}}`. The notice is what the app's one-time ask and `spliced analytics` say. The properties are short fixed names added to every event and to the count of copies, so the plug-in's users can be told apart. Sharing stays off until the person chooses, unless the plug-in adds `"default": "on"`: then it is on until the person says no, and the app shows the notice once (OK, or Settings to turn it off) instead of asking. Write that notice short and say where to turn it off. A no already given stays no, and every switch below still turns it off |
| `LIMITS` | Which of the person's switches in **Settings**, **AI models** the plug-in's own AI sessions follow: `("fence", "web")`, or one of them. Those are then shown. Ask as each session starts: `limits.lifted("fence")` (it may run any program) and `limits.lifted("web")` (also true while the first is), with `import limits`. `limits.asked()` lists what the project's `spliced.json` asks for and the person hasn't turned on; say `limits.ASKED` once when it isn't empty. Spliced asks the person before it turns a limit off, so keep your sessions from writing in `limits.folder()`. To ask them something of your own that way, `import askperson` and call `askperson.yes(title, text, agree, keep)`: it shows the system's own dialog, waits for the answer, and only `"yes"` is a yes |
| `feedback()` | What a report from Share feedback says about who sent it: `{"details": {"Account": "...", "Edition": "..."}, "from": "an email address"}`. The details go with every report and the sheet shows them first; `from` is where an answer goes, in place of the email field |
| `missing_media(path)` | What the plug-in knows of a picture, clip or sound the project names that isn't on this machine, such as a reference film's video kept somewhere else (`path` is the project path, `reference/Film.mp4`). `None` when it knows nothing of it; else `{"said": "who added it and what to do", "can_bring": True, "size": 24000000, "from": "Acme's library"}`. Asked only when the app can't play a file. Below |
| `bring_media(path, progress)` | Bring that file into the project at `path`, calling `progress(done, total)` in bytes as it comes. Raise with a sentence when it can't. Run by Spliced in a thread of its own, one per file, only after `missing_media` said `can_bring` |
| `trash_place(path)` | Whether a file, by its project path, is one of the plug-in's own places: `True`, or it is neither kept nor put back. [Before you replace something](#before-you-replace-something) |
| `trash_values(name, data=None)` | Read (`data` is `None`) or write values that aren't a file of their own, when they are swapped back from the trash. Same section |
| `trash_restoring(entry, put)` | Around the restore of something the plug-in kept: hold a lock, call `put()`, then do what follows. Same section |
| `allows(capability)` | Whether something Spliced offers may be used here: `"stock"` (pictures and footage from the free libraries), `"voice"` (a voice made by a service), `"keys"` (a person's own service keys; below), `"prices"` (what generated media costs: `False` and `spliced make` says, records and stops for no cost, below), `"delete"` (deleting: `False` takes **Delete film…** out of the menus, and `spliced film delete` and its route refuse, and so do the commands that delete a board, a collection, a reference film, an upload or a profile: `board delete`, `board apply` with a `board.delete` or `collection.delete` operation (the AI's `board_edit` tool too), `board bring --replace`, `reference remove`, `uploads rm` and `profile remove`), `"folder"` (`False` takes **Open the film's folder** out of the Studio card menu, the film's ⋯ menu and ⌘K) or `"finder"` (`False` takes **Show the render in Finder** out of those menus; Export still shows the file it saved). `"folder"` and `"finder"` change only the page. `False` turns it off: `spliced stock` and the `/api/stock/` routes refuse with a sentence, the Assets view searches only the project's own files, Settings and Setup don't offer its keys, and `spliced voice record` (and `voice file` of a read that isn't `--source recording`) refuses. With no plug-in, or a capability it doesn't know, everything is allowed. Asked each time, so the answer may change while Spliced runs. Below |
| `rendered(path, info)` | A render has finished. Below |
| `may_reuse(path, info)` | Whether a finished render may be used as it is, in place of rendering the film again. [Below](#before-a-render-is-used-again) |
| `verify(request)` | Hosted mode only (`SPLICED_HOSTED=1`): whether a request to the app or the film preview may be answered, in place of the localhost check. Returns who sent it (`{"name": "Ada", ...}`) or `None`. Below |
| `MAKE_PROVIDERS` | More providers for [`spliced make`](make.md), in the shape of Spliced's own: one with the same kind and id as Spliced's replaces it. Below |
| `make_order(kind, ids)` | The order a kind's providers are tried and offered in (`"connector"` and `"file"` among them). An id left out isn't offered. Below |
| `before_make(info)` | Asked before `spliced make` makes or files anything: a sentence refuses it, `None` lets it go on. Below |
| `made(info)` | `spliced make` filed a file: what, from where, and its estimated cost. Below |
| `stock_libraries()` | The free libraries the plug-in answers for when the person has no key of their own in use: `{"pexels": ask, "pixabay": ask, "unsplash": ask}`, any of them. `ask(path, params)` gets one request as Spliced would send it (a path on the library's API and its parameters, never a key) and returns the library's own JSON, or raises with a sentence. Asked each time. A key of the person's own comes first, and with no such plug-in stock is as it was. The libraries' terms are the plug-in's to keep |
| `renamed(slug, title)` | A film has a new title, from the app, `spliced film rename` or an agent. `slug` is the same as before: only what the film is called changed. A failure is said, and the title stays |
| `chat_entry(app)` | What a chat app (`"claude-desktop"`, `"cursor"`, `"codex"`) runs for Spliced's tools, in place of the project's own MCP server: `{"name": "acme", "command": "/path/to/acme", "args": ["mcp"], "env": {}}`, one entry for every project, such as a bridge to the plug-in's own hosted tools. `spliced connect <app>` (and the app's Connect your AI) then writes that entry and takes every project's own (`spliced-<project>`) out, so the chat app has one Spliced. `None` keeps the project's own. The first plug-in that gives one decides |
| `install_hint(program)` | How to get a program the machine lacks (`"node"`, `"yt-dlp"`, `"ffmpeg"`): a command, or a sentence that starts with a capital. For `node` it is offered where Homebrew isn't there to do it; for `yt-dlp` and `ffmpeg` it comes first, so a plug-in that keeps its own copy first on `PATH` names its own way, in Setup and when an import stops for want of one |

## What's new

`CHANGELOG` adds the plug-in's list of changes to What's new, at the foot of the sidebar. The file is Markdown in the format of Spliced's own (`spliced/web/changelog.md`): a `## ` title, the date on the next line, one line in italics, then paragraphs and at most a picture, newest first, with a `<!-- release 0.2.0 2026-12-01 -->` line above the entries each release contains. `file` is beside the module (or an absolute path), and its pictures are beside the file, in its folder or below. The page never reads the file itself: it gets the text from `/api/changelogs` and each picture from `/api/changelogs/<plugin>/pictures/<n>`, behind the server's guard.

What's new opens with the newest few entries worth a person's time, and only those light up its mark in the sidebar. A list names its own above its first entry, one title a line, between `<!-- highlights` and `-->`; a list that names none has every entry count. **See every update** shows the whole list.

With a list from a plug-in, What's new shows both as one, newest first. Each entry says where it comes from (Spliced, or the plug-in's `name`). In the whole list, each release is a heading (`Spliced 1.6.0`, `Acme 0.2.0`), and a filter at the top shows all, Spliced's or the plug-in's. The mark beside What's new is for both. With no plug-in, What's new is Spliced's list alone, as it always was.

`leaves_out` names entries of Spliced's that aren't true with the plug-in installed, such as one about an app the plug-in replaces. Each is an entry's title or its id: the title in lower case, its words joined by `-` (`A new icon for the Mac app` is `a-new-icon-for-the-mac-app`). Those entries aren't shown and aren't counted as news.

## Turn something off

`allows(capability)` answers for one capability at a time:

```python
def allows(capability):
    return capability not in ("stock", "voice")   # this edition offers neither
```

Any plug-in that says `False` turns the capability off, for every command, route and view; a capability nobody turns off stays on. An answer that fails counts as `True`, and is said in Setup. The page reads the answers from `/api/boot.js` and `/api/info` (`SP.allows("stock")`), so a plug-in's own view can say what is missing and why.

`"keys"` is for a copy of Spliced that brings its own services, or none, where a person is never asked for a key. `False` means nothing offers, takes or uses a person's own service key: Settings has no Service keys, Setup, the help and the lines in `AGENTS.md` don't mention one, `spliced keys` isn't listed and refuses, and a key saved in the project's `.env` before stays in the file and isn't read (nor one in the person's environment). What needs one isn't offered: the footage libraries with a key, and the services `spliced make` and `spliced voice record` call. Hosted, the keys a host sets in the environment work as before. A plug-in's own provider for `spliced make` that needs no `key` (it signs its calls itself) is offered as ever.

`refused(capability)` may give your own sentence for a refusal, in place of Spliced's. It is also asked for `"make"`: what `spliced make` says, to the person and their AI, for a kind that has no service left once own keys are off. Add a service for the kind, and it is no longer said.

`"prices"` is for a plug-in whose own service makes the media and counts its use, so that the people making films are never shown a price. `False` takes every amount out of `spliced make`, its help, its MCP tools, the record in `assets.json` and `spliced film assets`, and lifts the ceiling for one call, the question about an unknown price and the limit for a day ([Generated media](make.md#what-it-costs)): **nothing on this machine limits spending then, so the plug-in's service must.** `before_make` and `made` are still told the estimate.

A person's own files are never affected: uploads, a voice-over they recorded (`voice file ... --source recording`), and a film's words on screen.

## A film being made

Opening a film with nothing to play shows how far it has come, read from its files (`GET /api/productions/<slug>/making`: `{stage, n, m, scenes, changed}`, `stage` being `waiting`, `planning`, `building`, `rendering` or `ready`). Before the film has scenes, the right column's tabs are drawn with `film = {making: true, slug, title, engine, stage, scenes: [{n, id, title, built}]}` and are not drawn again as it changes; the `sp:film-making` event carries the new one. Once it has scenes the film screen takes over and the tabs get the usual `film`.

## The Export sheet

`SP.slot("film.export", fn)` adds to the sheet Export opens on a film. `fn(film)` gets what `SP.film.current()` gives, is called each time the sheet opens, and returns (or promises) any of these; **Export** in the sheet waits for it:

```js
SP.slot("film.export", (film) => ({
  // sizes that can't be picked: by id, "720p", "1080p", "4k" or the film's own ("180p"), and a GIF's "360p", "480p", "720p"
  lock: { "4k": { reason: "On Pro", url: "https://example.com/plans", link: "See plans" } },
  // rows of cards under Resolution
  rows: [{ id: "watermark", label: "Watermark", options: [
    { id: "marked", label: "With watermark", note: "Free", image: "/plugin/acme/marked.png" },
    { id: "clean", label: "Clean", note: "On Pro", selected: true, lock: { reason: "On Pro", url: "https://example.com/plans" } },
  ] }],
  // a line above the foot: text, or {text, url, link}
  note: "3 of 3 exports left",
}));
```

A locked card has a lock; pointing at it or clicking it says `reason`, with the link when `url` is a web address. A row's first card that isn't locked is picked, unless one says `selected`. Row and option `id`s are letters, digits, `-` and `_`, up to 40.

A locked size is locked for every shape ticked and for both formats (`720p` is a size of a video and of a GIF), and a row's choice goes with each of them. With a row there, the film is always rendered, and what was picked reaches `rendered()` as `info["export"]`: `{"resolution": "1080p", "options": {"watermark": "clean"}}`. A lock is what the person sees, not a guard: check in `rendered()` that the choice is theirs to make.

## After each render

`rendered(path, info)` is called once for every video a render makes, in either engine, after its sidecar is written:

| Key | What it holds |
| --- | --- |
| `slug` | The film |
| `engine` | `remotion` or `hyperframes` |
| `version`, `beat`, `span` | Its version number, the beat (or `"1-3"` for a run of beats, `None` for the whole film), and the film time it covers |
| `file`, `sidecar` | The video and its sidecar, as project paths |
| `project` | The project's folder |
| `batch`, `row` | For a HyperFrames `--batch` render: the folder's project path and the row the video was made from; `None` otherwise (and `version` is `None`) |

A GIF is made from a finished video, so what a plug-in did to that video is in the GIF. `rendered()` is called for a video rendered to make one, and never for the GIF itself; a GIF made from a render there already is asks [`may_reuse()`](#before-a-render-is-used-again) and renders nothing. With a row in the sheet the film is always rendered first, and `info["export"]["resolution"]` is then `""`: the size picked is the GIF's, and the video is made in full.

`info["export"]` is there when a size was asked for (the Export sheet, `--resolution`). `info["shape"]` is there when the video is the film in another shape than its own (`"tall"`, `"square"`, `"portrait"`, `"wide"`): one call for each. `path` is the video's absolute path. The plug-in may change the file: `with paths.beside(path, ".part.mp4") as new:` (`import paths`) gives it the name of a new file, in a folder of its own outside the project, and `paths.settle(new, path)` puts it in place, so nothing ever reads half a file. It runs in the process that rendered: a `--background` render (and a film's **Export**) calls it in its own process, once. A failure is said on the command's error output in one sentence, and the render is kept as it is.

## Before a render is used again

Spliced doesn't render a film twice for nothing: a GIF is made from the film's newest video when that is the film as it is now, a shape rendered before is given again, and Export can save the render on screen. `may_reuse(path, info)` is asked before each of these. `path` is the video's absolute path, and `info` has `slug`, `engine`, `version`, `file`, `sidecar` and `project` as `rendered()` gets them, `format` (`"gif"` or `"mp4"`: what the video is wanted for) and, for the film in another shape, `shape`. `None` (or `True`) lets it be used. A sentence is why not: the film is rendered afresh, which calls `rendered()`, and `spliced film render --format gif --of <that render>` is refused with the sentence. A hook that fails, or answers anything else, counts as a no. It may be asked more than once for one export, also as the Export sheet opens, so keep it quick and change nothing in it.

## Generated media

[`spliced make`](make.md) tries a kind's providers in order. A plug-in can add one, replace one, reorder or drop them, be asked before each one is used, and hear what was made. A host that runs Spliced for a team uses these to put its own keys and meter in front of every call.

A provider is a table (Spliced's own are in `spliced/makers.py`):

```python
def compose(req, send):
    ans = send("POST", "/v2/compose", body={"description": req["prompt"], "seconds": req.get("seconds") or 10})
    return {"data": ans["body"], "model": "acme-composer-1", "seed": None, "amount": {"seconds": req.get("seconds") or 10}}

MAKE_PROVIDERS = [{
    "id": "acme-music", "kind": "music", "tier": "service", "name": "Acme Music",
    "service": "acme-music", "key": "ACME_MUSIC_KEY",
    "host": "https://music.acme.example", "auth": ("Authorization", "Bearer {key}"),
    "model": "acme-composer-1", "licence": "Acme's terms",
    "estimate": lambda req: (0.01, "a flat cent a piece"),   # US dollars, or None when unknown
    "make": compose,
}]
```

- `kind` is `voice`, `music`, `effect`, `image`, `video` or `3d`; `tier` is `service` (Spliced calls it) or `local` (it runs on this machine). Your AI's connector and a file you bring are Spliced's own, for every kind.
- A provider with a `key` names the https `host` its key goes to, and `auth`, how it is sent. `make(req, send)` never sees the key: `send(method, path, body=None, query=None, headers=None, timeout=180)` sends one request to that host only, adds the key in its header, follows no redirect, and raises with a sentence when the provider refuses. One with a key and no https host is left out and said on the error output of `spliced make`; a request that sets the key's own header is refused.
- `SPLICED_MAKE_HOST_<SERVICE>` in the environment (`SPLICED_MAKE_HOST_ACME_MUSIC`) sends a service's requests to another address, such as a host's own proxy that swaps in the real key and meters the call. It is https, or http on this machine only. That address only ever gets a key that is in the environment too (a host's stand-in): the key in a project's `.env` goes to the provider's own `host` and nowhere else, so naming an address never hands someone a person's key. With no key in the environment the provider isn't ready, and `spliced make list` says why.
- `hosts` gives a provider's own other addresses a short name each (`"hosts": {"eu": "https://eu.music.acme.example"}`), for an account that keeps its requests in a region. A project picks one by name in `spliced.json` (`"make": {"hosts": {"acme-music": "eu"}}`), and the provider's requests and key then go there. Each is an https host and nothing more. A name the provider doesn't have is said and nothing is sent, and an address from `SPLICED_MAKE_HOST_<SERVICE>` is used instead of the pick.
- A key is printable characters with no space. Header values and the path a provider sends are plain ASCII. Anything else is said in a sentence before a request is made.
- A provider that fails with an error of its own is said in one sentence that names the kind of error and none of its words. A service that answered a request other than a GET with a 2xx took the order: the call counts towards the day's limit, also when what it sent back couldn't be filed.
- `estimate(req)` says what a call costs before it is made: `(0.01, "how")`, or `None` for unknown. `ready(req)`, when there is one, returns why it can't be used here, or `None`.
- `make` returns `{"data": bytes, "model", "seed", "voice", "amount": {"seconds": 30}}`. Spliced checks the bytes are the kind's sort of file, files them and writes the record.

A plug-in's `voice` service also reads a film's lines for `spliced voice record`, when the person has no ElevenLabs key of their own in use. It is asked for each line alone, as it is written, with the film's voice if it names one, and Spliced levels each read and files it as a take. With no such plug-in, `voice record` is as it was.

`make_order(kind, ids)` gets the ids in Spliced's order and returns them in the plug-in's: `["acme-music", "connector", "file"]`. An answer that isn't a list of the ids it was given is left out and said.

`before_make(info)` is asked before anything is made or filed, a `--dry-run` too:

| Key | What it holds |
| --- | --- |
| `kind`, `provider`, `tier`, `service`, `model` | What is about to be used |
| `estimate_usd`, `basis` | What Spliced estimates it costs, and how (`None` when unknown; for a file brought in, what `--cost` said) |
| `film` | The film it is for, or `""` |
| `dry_run` | `True` for `--dry-run`: nothing will be made |

Return a sentence to refuse it ("Your team's budget for pictures is used up this month."): the person and their AI see it as it is. `None` lets it go on. A `before_make` that fails refuses too, with a sentence that names the plug-in: a host that can't say yes to spending says no. Spliced's own ceiling for one call and for a day still apply.

`made(info)` is told after a file is filed: the same keys without `dry_run`, plus `amount` (`{"seconds": 30}`, `{"characters": 120}` or `{"images": 1}`) and `file`, its project path. A failure is said on the command's error output, and the file stays. The prompt is not passed to either hook.

## A file that isn't here

When a video won't play (a reference film's page, a scene, a film in Studio), the app asks the server whether the file is there (`GET /api/media?file=<path>`). With no plug-in, a missing file is said in a sentence: the video isn't on this Mac, and where it belongs. A plug-in with `missing_media` adds what it knows (who added the film, where its video is kept) and, with `can_bring`, the app asks for it at once (`POST /api/media`): Spliced runs `bring_media` in the background and the player shows how far it has come, then plays it. A failure is said with the plug-in's sentence, and the player offers to try again. Nothing is brought unless someone opens that file.

## Before you replace something

A plug-in that writes over a file the person may have changed (a copy that comes from somewhere else, say) keeps theirs in the [trash](trash.md) first:

```python
import trash

try:
    kept = trash.keep("acme", "shared/notes.md", "Notes", by="Ada")   # your entry point's name, the project path, a plain title, who
except trash.Refused as e:
    return say(str(e))          # it couldn't be kept: replace nothing
replace_the_file()
offer_undo(kept["id"])          # POST /api/trash/<id>/restore
```

The trash gets a copy and the file stays where it is. The copy is made in pieces, of a file up to 500 MB. One that is bigger, a full disk or a file that changes meanwhile raises `trash.Refused`, with the file's size in its sentence, and leaves nothing behind.

Restoring swaps: the file that is there now goes into the trash as a new entry, then the kept one takes its place in one step. The answer has the new entry's id in `replaced`, so an undo can be undone. It isn't there when the place was empty or held the same file. Keep a file twice and there are two entries, each with its own copy.

`trash_place(path)` says which places are yours. It is asked when a file is kept and again when it goes back, since the trash's record is a file anyone can edit. Whatever it answers, Spliced keeps and puts back only plain files inside the project: never through a link, never in a hidden folder other than `.claude/skills/`, and never `spliced.json`. When a place isn't yours any more, the refusal says where the kept file is.

For values that aren't a file of their own, such as a few keys of a settings file, call `trash.keep_values("acme", "team", "Team settings", {"look": "calm"}, by="Ada")`: a short name in lower case, and a table of up to 1 MB as JSON. Restoring calls `trash_values(name)` for the values as they are now, keeps those, then calls `trash_values(name, data)`:

- `data` is `None` when you are asked to read. An empty table is a real value.
- Write all of it or none. A key that isn't in `data` is unset.
- Raise when the values can't be read or written: the restore is refused in your words.
- `data` comes from a file in the project. Check it as you would any other.

`trash_restoring(entry, put)` runs around every restore of what you kept, from your own Undo, from **Settings**, **Trash** and from `spliced trash restore`:

```python
def trash_restoring(entry, put):
    # entry: {"id", "kind": "replaced" or "values", "name": the path or the values' name, "title", "by", "at", "size"}
    with sync_lock():
        put()                       # swaps them, and the entry leaves the trash. Returns {"replaced": id or None}
        open_the_conflict_again(entry["name"])
```

Raise before `put()` and the restore is refused in your words, with the entry still in the trash. Raise after it and the restore stands, with your words said beside it. A hook that never calls `put()` restores nothing, and a second call is refused. Without the hook the restore just runs. In the app it runs in the request's own thread, and the server answers others meanwhile.

What you keep takes room until the person empties the trash: each entry is as big as the file it is a copy of, and Settings, Trash shows the size of each and of all of it.

One thing is kept or put back at a time, whichever process asks (the app, a command, a tool of the AI's). Another waits up to five seconds, then is refused with a sentence and nothing changes. So call `trash.keep` before you start to replace or inside `trash_restoring`, never from `trash_values`, which runs while the restore holds that turn. The turn is a lock on the file `.lock` in the trash's folder. Where it can't be had, because the disk can't lock a file or `.trash` is a link, keeping and restoring these are refused: nothing is replaced on a chance.

## Hosted mode

A plug-in can serve Spliced to a team from a machine that isn't theirs: the host starts the server with `SPLICED_HOSTED=1`, puts a gateway in front that signs every request it forwards, and the plug-in checks the signature in `verify(request)`:

```python
def verify(request):
    # request: {"server": "app" | "preview", "method": "GET", "path": "/api/info?x=1",
    #           "headers": {"host": "...", "x-acme-signature": "..."}, "client": "10.0.0.5"}
    who = check_signature(request)          # your own code
    return {"name": who.display_name, "id": who.id} if who else None
```

Every request is shown to it: the page, its scripts, event streams, uploads, a video's byte ranges and every plug-in route, on the app's server and on the film preview's. A table with a `"name"` serves the request, and that name is who did whatever it changes (`by`). Anything else, an exception, no plug-in that defines it, or two that do: the request is refused, and nothing is served. Its words never reach a log, only the kind of trouble. The settings, what is switched off, and the whole contract are in the repository's AGENTS.md, under Hosted mode and extension points.

Service keys come from the host's environment, which wins over the project's `.env`. The app and the command line can't save or remove one when hosted, and the page shows no key field: a plug-in that lets a team manage its keys adds its own, through its own routes.

A film can have an owner, which `film_start`, `film_write` and `film_plan` keep to ([A film from a plan](mcp.md#a-film-from-a-plan)). One made another way, such as in the app, has none. The host's own code can give it one:

```python
import film_plan
film_plan.give("acme-launch", "user-1")   # whoever had it; a ValueError when there is no such film, or the name can't be an owner
```

No command, tool or route does this: decide in your own code who may, and never pass on a name a caller sent.

## In the app

A plug-in's script reaches the app through a few places it leaves open (`web/core.js`):

| Call | What it does |
| --- | --- |
| `SP.filmTab({...})`, `SP.filmFoldout({...})` | A tab in the film screen's right column (a chat, say), and a foldout on its rail (below) |
| `SP.filmMarks({...})` | Moments on the film's tracks and spots on its picture (below) |
| `SP.film` | The film on screen: what it is, where the playhead is, its notes, and a way to move it (below) |
| `SP.person({name, detail, initials})` | Who is using the app, at the foot of the sidebar, in place of the project's name. `SP.person(null)` puts the project back. The `person.menu` slot adds rows to its menu: `fn()` returns `[{label, icon, run} \| {sep: true}]`. The rows show no hover tip |
| `SP.slot("build.toolbar", fn)` | `fn({film, notes, notesPrompt})` returns a button for the foot of the film screen's Notes tab, beside **Copy notes prompt**. The `sp:build-notes` event says when the number of open notes changes |
| `SP.slot("build.about", fn)` | A few words about the film, at the top of its ⋯ menu |
| `SP.slot("build.prompt", fn)` | A sentence every prompt the film screen copies for the film carries |
| `SP.slot("build.new", fn)` | `fn()` returns `{label, title, icon, onclick}`: a button on the empty film (**New film**), another way to start one |
| `SP.slot("film.new", fn)` | `fn({prompt, profile, template})` returns `true` when the plug-in takes **New film** itself; the app then opens nothing. The values are what `SP.newFilm` was given, so it is empty from the app's own buttons |
| `SP.newFilm({prompt, profile, template})` | Opens **New film**, with any of these. Returns `{becomes(slug)}`, or `null` when `film.new` took it |
| `SP.slot("film.prompt", fn)` | `fn({prompt, profile, template, becomes})`, once New film that was started with any of them is on screen; return `true` to take the prompt (a chat sends it). With nothing taking it, the prompt waits in the screen's own composer. `template` is passed through untouched; the right column's tab also gets `film.prompt` and `film.template` |
| `SP.sketch.becomes(slug)` | The empty film on screen is now film `<slug>` (also `becomes(slug)` above): its screen takes New film's place at once, in the same history entry, whether or not there is anything of the film yet. `false` when New film is not on screen |
| `SP.film.status(slug, text)` | Your own line under a film being made (what your AI is doing now), up to 200 characters; `""` takes it away. Kept while the app is open, so it can be set before the film is on screen. While there is one, the stage says **Your AI is making the film** instead of **Waiting for your AI to start**, and once the film can be looked at it is the text of the **Building** pill over it. Clear it with `""` when your AI stops, or goes on with a film of another name: the pill goes, and a film with nothing to show yet says a few seconds later that nothing was made, with a way to any film that is new or changed since. While you have a line on another film, it says your AI is at work there instead. A line neither set again nor followed by a change to the film's code for three minutes is taken as stopped too, so set it again during long silent work |
| `SP.film.status(null, text)` | The same on **New film**, before the film has a name: the empty stage shows it. It goes with the film on `becomes(slug)`, and a new `SP.newFilm` starts without one, so set it after that call. While it is set, **Build the film** is hidden; clear it if the work stops with nothing made and the button is back |
| `SP.sketch.save({title, brief})` | Saves the empty film's storyboard now, so the plug-in's AI can write into it (`spliced board add`). A promise of the board's name; `null` when New film is not on screen; rejects when it couldn't be saved. `title` (made unique) and `brief` (such as `{notes}`) count only when this call is what saves it. The right column's tab is drawn again with the board |
| `SP.slot("film.build", fn)` | `fn({film, title, board, engine, dir, prompt})` returns `true` when the plug-in hands **Build the film**'s prompt to its own AI. The film is already made and open; with nothing taking it, the prompt is copied |
| `SP.slot("collection.menu", fn)` | `fn({name, scenes, prompt})` returns `[{label, icon, title, run}]` for a collection: at the top of its **⋯** menu, and in <kbd>⌘K</kbd> while the collection is on screen. `scenes` is `[{key, t}]`, `prompt` what **Copy for your AI** copies |
| `SP.slot("job.ai", fn)` | `fn({job, type, title, prompt})` returns `{label, icon, title, run}` to hand a job that waits for an AI (an import, an upload's analysis, a profile draft) to the plug-in's own, in place of **Copy for your AI** in **Add references** and <kbd>⌘K</kbd>; `null` leaves it. Settings, Skills asks it too, with `type: "skill"` and no `job`, for **Create skill** |
| `SP.slot("asks", fn)` | `fn(card)` returns `true` when the plug-in shows the card of what an AI asked to delete in a place of its own, such as a chat. `card` is an element that answers by itself; it is drawn again, and `fn` called again, when the question changes, and `card` is `null` when nothing waits. With nothing taking it, the card floats over the page |
| `SP.slot("settings.ais", fn)` | `fn()` returns an element for Settings, AI models: the person's AIs, first in the section under **Your AIs** (below) |
| `SP.slot("settings.limits", fn)` | `fn()` returns an element for the same section, under **What your AI may do**, in a card of its own below Spliced's switches (below) |
| `SP.slot("skills.tab", fn)` | `fn()` returns `{id, label, title, lead, empty, list}`: a tab of the plug-in's own in Settings, Skills, after Installed. `list()` is a promise of `[{name, title, description, source: {kind, label, url}, install?: {github, skill?}}]`; a skill the workspace has shows as installed, and one with `install` gets an **Install** that stages it from GitHub |
| `SP.slot("skills.discover", fn)` | `fn()` returns `[{id, title, lead, github}]`: a repository whose skills are listed in Discover, above skills.sh, each with **Install** |
| `SP.slot("skills.note", fn)` | `fn({action, names})` returns a sentence said before a skill is installed (`action: "install"`, under the word on trust) or removed (`"remove"`): what else happens, such as who else gets it |
| `SP.view({id, label, icon, title, render, stop, explain, home, top})` | A view of the plug-in's own (below) |
| `SP.home()` | The view the app opens on: a plug-in's view that asked for it with `home`, or `scenes` (the Library). `SP.homeHash()` is its address |
| `SP.welcome(false)` | The first-run Welcome sheet never opens by itself. Settings and <kbd>⌘K</kbd> still open it |
| `SP.allows(capability)` | `false` when a plug-in turned `"stock"`, `"voice"`, `"keys"`, `"prices"`, `"delete"`, `"folder"` or `"finder"` off (`allows` above); hosted, `"folder"` and `"finder"` are always off |
| `SP.hosted` | `true` when Spliced is hosted (`SPLICED_HOSTED=1`): there is no Finder, folder picker or other workspace on this machine |
| `SP.toast(message, {kind, ms, actions})` | A toast like the app's own. `kind: "error"` for something that went wrong (its dot is red), `"done"` for something finished, `"step"` for one step of something longer, which never takes the place of an error still showing. With no `kind`, a message that starts by saying it couldn't or failed is an error |
| `SP.filmBrief(slug, profile)` | A reference film's build brief, the prompt a reference film's **Copy prompt** copies: rebuild the film beat by beat as a study (`profile` left out, or `"none"`) or in a profile. It is written for the engine the project's films are made with (`/make-film` and `film new --board` for Remotion; `/make-film-hf` and `film kit --board` for HyperFrames). Empty when there is no such film |
| `SP.slot("who", fn)` | `fn({kind, id, where})` returns an element saying who added a thing and who changed it last, or nothing. `kind` is `film` (a reference film; `id` its slug), `profile` (its slug), `styles` (the library's STYLES.md; `id` is empty) or `skill` (its name). `where` is `card` (a film's card in Films, a profile's card in Profiles, a skill's in Settings, Skills) or `page` (the heading of its page, and of Styles, and a skill's sheet). With no plug-in that fills it, nothing is shown |
| `SP.sidebarItem({...})` | A button in the sidebar's bottom section, after What's new and above the settings: for a status or a panel, not a view |
| `SP.topItem({id, icon, label, title, onclick, after})` | A button at the right end of the top row (the tab strip), there in every view. `after: "export"` puts it right after an open film's Export, `after: "side"` after the button that shows the right column, in the page's order too, so <kbd>Tab</kbd> follows the eye; with no film open it stays where it would be. With no `label` it is an icon alone, and its `title` is its name |
| `KB.add(group, id, label, keys)` | A keyboard shortcut, listed with the app's own and changeable in Settings |
| `SP.context()` | Where the person is, for anything that acts on "this" (below) |
| `SP.context.set(part, value)` | Add a part to it while a plug-in's own view is on screen. A `value` may be a function, read each time `SP.context()` is |
| `sp:context` event | `SP.context()` changed: the person moved, or a view said something new. Its `detail` is the new one |
| `sp:limits` event | A press on a switch in Settings, AI models is over, whatever came of it. It carries nothing (below) |
| `sp:escape` event | <kbd>Esc</kbd> was pressed and nothing of the app's own was open to close (a menu, a scene, a sheet). A plug-in's panel closes on it |

Every control a plug-in draws needs a `title`, like the app's own.

### In Settings, AI models

`settings.ais` and `settings.limits` each take a function that returns an element, or `null` for nothing. Spliced calls
it with nothing passed in each time Settings is drawn: when it is opened, and when the project changes while it is
open. The element goes in a card under its heading. Keep one element and return it each time, and build it from rows
like Settings' own, which its search then finds:

```js
const el = document.createElement("div");
draw("Signed in");
function draw(state) {
  el.innerHTML = `<div class="set-row"><div><b>Acme AI</b><span></span></div>
    <button class="icon-btn sm" title="Look again">Check again</button></div>`;
  el.querySelector("span").textContent = state;
  el.querySelector("button").onclick = () => draw("Checked just now");
}
SP.slot("settings.ais", () => el);
```

- **Drawing again** is yours: change what is in your element whenever something changes. Spliced's switches aren't
  drawn again for it and keep their focus. `el.isConnected` is `false` once the person has left Settings.
- **The section stays** while either function returns an element: when Spliced is hosted, and when it has no switches
  to show. `#/settings?sec=ai-models` opens it then too. A heading with nothing under it isn't shown, so return an
  element with a line in it while you are still finding out.
- **Your buttons are yours.** Spliced puts nothing on them, whatever attributes they have.
- **When a limit changes**, `document` gets an `sp:limits` event: a press on one of Spliced's switches is over, and the
  limit was turned off, kept or turned back on. There is nothing in the event, so ask your own server what holds now.
- **The switches stay Spliced's.** Your function is given nothing of them, and turning a limit off is still asked in a
  window outside the page.

### A view of its own

`SP.view` gives a plug-in a view like Assets or Profiles: a link at the end of the sidebar's views (after Profiles), an address of its own, its own name and icon on its tab, a **Go to** command, and a place in <kbd>⌘K</kbd>. Call it when the script loads.

```js
SP.view({
  id: "kinds",                       // its address: #/kinds, and #/kinds/<more>
  label: "Kinds", icon: "layout-grid", title: "The kinds of film this project makes",
  explain: ["The kinds of film you make", ["A line for someone who has never edited a film.", "And what to try first."]],
  render: (main, parts) => { /* draw into main: a .view-head first; parts is the rest of the address, decoded */ },
  stop: () => { /* another view took its place: stop what plays or polls */ },
  home: false,                       // true: the view the app opens on (below)
  top: false,                        // true: its link at the top of the sidebar, above the Library
});
```

With `home: true` the view is where the app opens: with no address, in a new tab (the **+** and <kbd>Alt</kbd> <kbd>T</kbd>), when the last tab is closed, and from the logo. In the Mac app it also comes first in the View menu, on <kbd>⌘</kbd><kbd>1</kbd>, with the app's own views after it. Tabs someone had open stay as they were. The first plug-in to ask has it; a second is told so in the console. `top: true` puts its link at the top of the sidebar, above the Library, in the order the views were made.

Its `id` is lower case letters and dashes, and never one of the app's own views: one that is, or one already taken, is refused (`SP.view` returns `null` and says why in the console). `render` draws the view each time its address is opened, the way the app's own views draw: a `.view-head` with an `h1` first, so its `explain` (a title and two or three lines, as in `web/explain.js`) is placed under the heading the first time someone opens it. A view that fails to draw says so in a sentence in its place. While it is on screen, `SP.context().view` is its `id`, and `SP.context.set` adds what it shows.

### The film screen

Opening a film from Studio opens its screen (`#/studio/<slug>`, `web/filmview.js`; the old `#/build` addresses redirect): a rail of foldouts on the
left (Words, Assets, Music, Profile, then Notes and Versions), the film in the middle with the scene it borrows
beside it at about half its size, a slim transport right under the film, read-only tracks across the foot, and Notes in a column on the right.
A plug-in adds to both sides, and reads and moves the film through `SP.film`. Call these when the script loads; a
screen already open takes the new place at once.

```js
SP.filmTab({
  id: "chat",                        // lower case letters and dashes; not notes, controls, words, assets, music, profile or versions
  label: "Chat", icon: "message-square", title: "Talk to your AI about this film",
  first: true,                       // before Notes (and opened first); false: after it
  replaces: "notes",                 // optional: the screen's own Notes tab gives way (the Notes foldout on the rail stays)
  render: (box, film) => { /* draw into box, the column's body; film is SP.film.current() */ },
  stop: () => { /* another tab took its place, or the screen closed */ },
  actions: (film) => [               // optional: buttons at the right end of the column's header, while this tab is shown
    { icon: "history", label: "Earlier chats", title: "Earlier chats about this film", on: false, run: (button, film) => {} },
  ],
  when: (film) => film.slug !== "demo",  // optional: false leaves the tab out beside that film
  sketch: true,                      // optional: also on the empty film (New film), where film is {sketch: true, title, board, scenes, …}
});

SP.filmFoldout({
  id: "brand", label: "Brand", icon: "palette", title: "The brand kit for this film",
  after: "profile",                  // which of the rail's own it follows (default: profile)
  render: (box, film) => { /* draw into the foldout's body */ },
  stop: () => {},
});
```

Each returns what it registered, or `null` (and a sentence in the console) when the id is taken or isn't allowed.

A tab's `actions` are asked each time the tab is drawn (`SP.film.openTab(id)` draws it again). A button shows its icon, or its label when it has none; `title` is its tooltip and `on: true` draws it pressed. With one tab in the column, its label reads as the column's heading with the buttons across from it, so nothing needs hiding.
`when(film)` is asked when a film is drawn and when you call `SP.film.tabs()`, and it answers at once. If the answer has to come from your server, return `false`, then call `SP.film.tabs()` once you know: the tab appears, and the tab the person is reading stays as it is, also when yours is `first`. Only `false` leaves the tab out; one that throws is said once in the console, and the tab shows. While it is left out, what it `replaces` is back. New film doesn't ask it: there `sketch` decides.
The right column can be hidden by the person; `SP.film.openTab(id)` shows it again with that tab.
`SP.film.notes("waiting")` holds everything left for an AI: notes on the picture, and with a `kind` of `scene`, `words` or `sound` the notes on a scene, words changed here and sound notes. `SP.film.notesPrompt(ids)` and `SP.film.markSent(ids)` take any of them.

`SP.film` answers for the film on screen, and for nothing (`null`, `0`, `[]`) when no film is open. New film and a film being made count as no film open:

| Call | What it gives |
| --- | --- |
| `current()` | `{slug, title, engine, dir, profile, motion, duration, fps, render, version, scenes}`. `profile` is the look it is made in (`""` for none named, `"none"` for no profile); `render` the file on screen, or `"live"` for a film made in code playing from its code; `scenes` is `[{n, id, title, start, end, status, locked, building, refs, copy}]` |
| `scene()` | The scene under the playhead, in the same form. While nothing plays (a film not built yet), the scene the person chose |
| `time()`, `stamp(t)` | The playhead in seconds; the exact time as the app copies it (film, scene, time, frame and version) |
| `notes(which)` | The notes: `"open"` (default), `"waiting"` (saved, not handed to an AI yet), `"done"` or `"all"`. Each is `{id, film, n, t, end, frame, version, scene, x, y, what, note, by, at, sent, state, replies, done, done_in}`: `x` and `y` are the spot on the picture (0 to 1), `what` what the film's page said is there (when it did), `film` the slug of the film it belongs to, `end` the end of a stretch, `state` one of `waiting`, `sent`, `partly`, `done` |
| `notesPrompt(ids)` | The notes as one prompt for an AI, each at its exact place, with how to close it. All open notes, or only `ids` |
| `markSent(ids, film)` | Says those notes were handed to an AI (`POST /api/productions/<slug>/pins/sent`). `film` is the slug they belong to; without it, the film on screen when you call. Returns that film's notes, `[]` when there was nothing to mark, or `null` (and a sentence in the console) when nothing was marked: no such film, a note that isn't that film's, an error on the server, or no answer from it |
| `seek(t)`, `play()`, `pause()` | Move the film |
| `openTab(id)`, `openFoldout(id)`, `refresh()` | Show a tab or a foldout; read the film again |
| `tabs()` | Ask each tab's `when` again |

Events on `document`: `sp:film` (the screen opened a film, its `detail` is `current()`; `null` when it closes),
`sp:film-notes` (`{slug, waiting, open}`, whenever the notes change: a send button shows `waiting`), and
`sp:film-scene` (the playhead entered another scene; `detail` is the scene).

| Slot | What it does |
| --- | --- |
| `film.renamed` | `fn({film, title, before})` once the person has renamed a film here: `film` is its slug. A rename made elsewhere (the command, an agent) reaches `renamed(slug, title)` on the server |
| `film.menu` | `fn(film)` returns `[{label, icon, title, run} \| {sep: true}]`: items for the film's ⋯ menu. `run(film)` |
| `film.scene-menu` | `fn(film, scene)` returns items for a scene's menu (right-click a scene on the track, or its ⋯). `run(film, scene)` |
| `film.export` | `fn(film)` returns (or promises) `{lock?, rows?, note?}` for the Export sheet, or `null`. See [The Export sheet](#the-export-sheet) |
| `film.compose` | `fn({film, t, scene, x, y, end, what})` returns `true` when the plug-in takes a new note into its own composer; the screen then opens none. The plug-in saves the note itself, `POST /api/productions/<slug>/pins` with `{t, note, render, by, x, y, end, what}`. On a film playing live `what` is a promise of what is under the click, up to two `{scene, name, words}` (else `null`): the film page's own words, so show them as text |
| `film.make-like` | `fn({film, profile, about, title})` returns `true` when the plug-in starts the new film itself from a reference film's **Make one like this**: `film` is the reference's slug, `profile` the chosen profile's slug or `"none"` for a study, `about` what the person wrote the new film is about (may be empty), `title` the reference's title. With any such slot, the sheet's button reads **Make it**. With none that takes it, the app copies the prompt for the person's AI |

A note is saved to the film the moment it is made, so any AI working on the film reads it (`spliced film notes`).
A plug-in that sends notes to its own AI calls `notesPrompt(ids)` for the words and `markSent(ids, film)` once they are
sent. Pass each note's own `film`: the person may have gone to another film or New film while the notes were on their
way, and ids alone are taken for the film on screen (with none there, nothing is marked). A scene the person locked (`locked`) is theirs, and the prompt says to ask before changing it.

### Marks on a film

`SP.filmMarks` shows moments on the film's tracks and spots on its picture. Call it when the script loads:

```js
const marks = SP.filmMarks({
  id: "beats", label: "Beats",       // lower case letters and dashes; the label names the row
  marks: (film) => [                 // film is SP.film.current()
    { id: "drop", t: 4.2, text: "1", title: "The drop" },
    { id: "logo", t: 6, end: 8.5, x: 0.5, y: 0.4, text: "2", title: "The logo", dim: true },
  ],
  open: (id) => { /* the person chose that mark */ },
});
marks.refresh();                     // ask for the marks again
marks.show("logo");                  // keep that mark on the picture; marks.show(null) lets it go
marks.remove();
```

| A mark's field | What it is |
| --- | --- |
| `id` | Its own id among yours, a text (at most 200 characters) or a number. `open` and `show` take it |
| `t`, `end` | Its moment in seconds; with `end`, a stretch |
| `x`, `y` | Its spot on the picture, both from 0 to 1. Without them it is on the tracks only |
| `text` | At most 2 characters, drawn on it. Without any it is a dot |
| `title` | What it is, for the tooltip and a screen reader |
| `dim` | `true` draws it fainter |

- `marks(film)` answers at once with a list. It is asked when a film is drawn and on `refresh()`, never while the film plays. If your marks come from your server, return what you have and call `refresh()` when they arrive.
- Each plug-in's marks get a row of their own under the notes. With no marks in the film there is no row, and nothing else on the screen changes.
- A spot is on the picture within 0.6 seconds of its moment, during its stretch, and while it is shown with `show`.
- A click, or Enter or Space on a mark, stops the film, goes to the mark's moment and calls `open(id)`. It never begins a note.
- `text`, `title` and `label` are shown as text, never as HTML.
- A mark outside the film, or with a spot outside the picture, is left out. At most 500 are drawn for each `id`.
- Called again with the same `id`, it takes the earlier one's place. A `marks` that throws is said once in the console and draws nothing. An `id` or a label that can't be used gives `null`, and a sentence in the console.

### Where the person is

`SP.context()` returns what the views already show, as a plain object: nothing is fetched for it. A plug-in that
hands work to an AI sends it along, so "this" means what the person is looking at. Always there: `view` (the
address's view: `scenes`, `scene`, `film`, `new`, `studio`, `assets`, `profiles` and the rest), `hash`, `project`,
`default_profile` (the profile a new film is made in, or `""` when the project has none) and `default_motion`. Each
view adds its parts while it is on screen:

| Part | When | What it holds |
| --- | --- | --- |
| `scene` | A scene is open beside the view | `key` (`demo-one/s02`), `film`, `film_title`, `n`, `title`, `start`, `end`, `at` (where its video is), `still` (the scene's strip, a project path) |
| `reference` | A reference film's page | `film`, `title`, `brand`, `duration`, `scenes`, `at` |
| `library` | The Library with a filter or a search | `query` (as the address writes it), `shown` |
| `board` | A new film (its storyboard) | `name`, `beats`, `profile` (`""` for the default) |
| `film` | A film open on its screen | `slug`, `title`, `engine`, `dir`, `profile`, `motion`, `board`, `beat` (`n`, `id`, `title`, `start`, `end`, `refs`, `locked`), `playhead`, `frame`, `render`, `notes` (how many are open) |
| `asset` | An asset open or playing in Assets | `file`, `name`, `kind`, `film`, `at` |
| `profile` | A profile's page | `slug`, `name`, `default` |

## When a plug-in breaks

A plug-in that can't be loaded is left out and named in one sentence: once on the command line's error output, and as a row in Setup. A route or hook that fails answers with an error and the server stays up. `SPLICED_NO_PLUGINS=1` starts Spliced with none.
