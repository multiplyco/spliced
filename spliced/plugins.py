"""Plug-ins: what an installed package adds to Spliced, without Spliced knowing its name.

A plug-in is a Python module named by an entry point in the group "spliced.plugins" of a package installed beside
Spliced (in its pyproject.toml: [project.entry-points."spliced.plugins"] acme = "acme_spliced.plugin"). The module
is imported when a command, the server or the MCP server needs it, and may define any of these (all optional):

  COMMANDS = {"name": {"script": "acme.py", "about": "one line for spliced's list", "project": True}}
      `spliced <name> ...` runs the script (a path beside the module) as Spliced runs its own tools: with Python, or
      `uv run` when it has a `# /// script` header, the project in SPLICED_PROJECT, and Spliced's own folder on
      PYTHONPATH, so `import paths` is the module Spliced's tools use. "project": False runs it with no project.
      A built-in command's name is never taken.
  ROUTES = [("GET", r"/api/acme(/\\w+)?", handler)]
      GET and POST routes under /api/, matched after Spliced's own. handler(request, match, body) gets the request handler
      (Handler._guard() has passed), the regex match and the JSON body (None for a GET), and returns (status, object)
      to answer as JSON, or None when it answered itself (a stream of server-sent events).
  WEB = ["web/acme.js", "web/acme.css"]
      Files the page loads, beside the module: JavaScript and CSS only, served at /app/plugins/<plugin>/<file> with
      the app's own headers and guard, and loaded before app.js (CSS in the head). /api/info lists them. They reach the
      app through web/core.js: SP.slot (places in Studio, "build.new" among them), SP.view (a view of its own, with a
      link in the sidebar), SP.sidebarItem, SP.topItem, SP.context, and KB.add in keys.js (docs/plugins.md, In the app).
  MCP_TOOLS = [{"name", "description", "schema", "command": fn(arguments) -> [command, args...], "timeout", "after"}]
      Tools for an agent. Each runs the `spliced` command its function returns, as Spliced's own tools do; a
      ValueError from the function is said back to the agent. "after" is a sentence added to what the command said.
  AGENTS_MD = "- a line for agents about {cli} acme"
      Lines added to the section `spliced agents install` writes in AGENTS.md ({cli} is how to write a command).
  FILM_NEW = {"acme": {"metavar": "<what>", "help": "...", "start": fn(slug, value, folder)}}
      Another way to start a film: `spliced film new <slug> --acme <what>` calls start, which prints what it made.
  film_lines(film) -> [str]
      Lines about a film added to `spliced film status` and `film context` (film is what film.production returns).
  checks() -> [{"id", "level", "label", "state", "detail", "unlocks", "fix", "optional"}]
      Rows for the doctor (and Setup), in its levels: browse, collect, analyse, make, generate.
  environ(env)
      Change the environment every command runs in (env is os.environ): a folder of the plug-in's own first on PATH.
  LINKS_OUT = False
      Nothing in a project may lead out of it: a linked folder or file, or a folder of spliced.json's "layout" that is somewhere else.
      Such a project isn't opened, nor one that is itself reached through a link, and the person is told which link it is; a link
      that turns up inside one is refused where it is used, read or write (bounds.py). Without it links are followed.
  may_open(info) -> None, a sentence, or {"title", "said", "instead", "label"}
      Whether a folder may be opened as a project here, or made one, asked before anything in it is read or changed: by every command,
      the app's own switcher, the Mac app (SplicedKeepsProjects in its Info.plist) and an AI app's entry. info is {folder (as it was
      named), root (where it really is), new, library (the folder new projects go in, as named), library_root (where that
      really is), in_library (root is in library_root: False for a project behind a linked folder there), link ({at, to}: the first link
      on the way to it or to the library, or None), worktree (is it a git worktree), main (the same project in its main checkout, or
      None)}. None (or True) opens it. Anything else is why not, in the person's words; "instead" is another project to offer, under
      "label". An exception refuses, and so does leaving (sys.exit). Asked by each process that works on the project, so keep it quick:
      the Mac app waits a few seconds. A copy that keeps the projects (projects.keeps) opens nothing when no plug-in answers.
  DEFAULT_ENGINE = "hyperframes"
      What a new project's films are made with when `spliced init` or `setup` is given no --engine: "hyperframes" or
      "remotion" (Spliced's own default). Only a new project: one that names its engine in spliced.json keeps it.
      With two plug-ins that name one, the first by name decides.
  PRODUCT = {"name": "Acme Films", "version": "2.1.0"}
      The product the plug-in makes of Spliced, for one with a name and a version of its own: Settings, Help and the top
      of What's new lead with them, and say Spliced's version after. Both are needed, each one short line shown as text;
      without them the app says Spliced's version alone. With two plug-ins that give one, the first by name decides.
  CHANGELOG = {"name": "Acme", "file": "docs/changelog.md", "leaves_out": ["a-new-icon-for-the-mac-app"]}
      The plug-in's own list of what changed, in What's new beside Spliced's: a Markdown file in the format of
      Spliced's web/changelog.md (release marks too), beside the module or an absolute path, its pictures beside it.
      Each of its entries is labelled with "name". "leaves_out" names Spliced's entries that aren't true with the
      plug-in, by id (entry_id: the title in lower case, words joined by "-") or by title. The page reads it only
      through /api/changelogs, never by a path.
  ANALYTICS = {"notice": "Help make Acme Films better by sharing anonymous usage: ...", "properties": {"edition": "acme"}}
      Usage analytics (analytics.py) in the plug-in's words: "notice" is what the app's one-time ask and `spliced
      analytics` say. "properties" are fixed names added to every event and to the count of copies, so the plug-in's
      users can be told apart (short names only: analytics.clean keeps the rest out). Sharing stays off until the
      person chooses: a plug-in can never turn it on.
  LIMITS = ("fence", "web")
      Which of the person's AI limits (limits.py) the plug-in's own sessions follow: Settings, AI models shows those
      switches. The plug-in asks limits.lifted("web") as it starts each session; only the person changes one.
  feedback() -> {"details": {label: value}, "from": "an email address"}
      What a report from Share feedback (feedback.py) says about who sent it: lines such as the account or the edition,
      and the address an answer goes to. The sheet shows them before anything is sent.
  chat_entry(app) -> {"name", "command", "args", "env"} or None
      What a chat app ("claude-desktop", "cursor", "codex": connect.py) runs for Spliced's tools, in place of this
      project's own MCP server: one entry under the plug-in's name, the same for every project. `spliced connect <app>`
      then writes that entry and takes every project's own (spliced-<project>) out. None: the project's own, as with no
      plug-in. The first plug-in that gives one decides.
  install_hint(program) -> str or None
      How to get a program this machine lacks: a command, or a sentence that starts with a capital. For "node" it is
      asked when Homebrew isn't here to do it; for "yt-dlp" and "ffmpeg" before Homebrew (paths.get_program), so a
      plug-in that keeps its own copy first on the PATH names its own way.
  missing_media(path) -> dict or None
      A picture, clip or sound the project names (a reference film's video, by its project path) that isn't on this
      machine: None when the plug-in knows nothing of it, else {"said": "a sentence or two: who added it, and what to
      do", "can_bring": bool, "size": bytes or None, "from": "where it would come from, in a few words"}. Asked when
      the app can't play a file, never on a list of them.
  bring_media(path, progress)
      Bring that file into the project, at that path: progress(done, total) in bytes as it comes (total may be None).
      Raises with a sentence when it can't. Run by the server in a thread of its own, one per file (bring.py), only
      after missing_media said can_bring. With no plug-in that answers, the app says the file isn't on this machine.
  trash_place(path) -> bool
      Whether a file (its project path, which need not be there) is one of the plug-in's own places. Needed for trash.keep(plugin,
      path, title, by), which a plug-in calls before it replaces a file: the trash keeps a copy, and restoring it swaps the two
      (keep.py). Asked when a file is kept and again when it goes back, only of the plug-in that kept it; anything but True refuses.
  trash_values(name, data=None) -> dict
      The same for values that aren't a file of their own (trash.keep_values(plugin, name, title, data, by)). With no data (None;
      an empty table is data): the values as they are now. With data: make them exactly that, all or none of it; a key that isn't
      in it is unset. An exception refuses, in its words. `data` comes from a file in the project: check it as such.
  trash_restoring(entry, put)
      Around the restore of something the plug-in kept, wherever the person asked for it: hold a lock, call put(), then do what
      follows. entry is {id, kind ("replaced" or "values"), name (the path, or the values' name), title, by, at, size}. put()
      swaps the two and takes the entry out of the trash, and returns {"replaced": the new entry's id, or None}. An exception
      before put() refuses the restore in its words; after it, the restore stands and the words are said with it. With no
      trash_restoring the restore just runs.
  allows(capability) -> bool
      Whether something Spliced offers may be used here: "stock" (pictures and footage from the free libraries:
      `spliced stock`, /api/stock/*, the Assets view's free-library search, their service keys), "voice" (a voice
      made by a service: `spliced voice record`, `voice file` of a read that isn't a recording, the ElevenLabs key),
      "keys" (a person's own service keys: nothing offers, takes or uses one, and one saved in .env before stays there
      unread; a hosted engine's host still sets its own in the environment) or "prices" (what generated media costs: False and `spliced make` and its MCP tools
      say and record no cost, and the ceiling for one call and for a day no longer stop one. Only for a plug-in whose own
      service counts and limits use), or "blender" (an AI's render of a film's Blender scenes, asked beside the person's switch;
      the person's own Export never asks).
      False from any plug-in turns it off; with none, or a capability it doesn't know, everything is allowed. Asked
      each time, so an answer may change while Spliced runs. The page reads it from /api/info (SP.allows).
  MAKE_PROVIDERS = [{"id", "kind", "tier", "name", "service", "key", "host", "auth", "model", "licence", "licence_url",
                    "estimate": fn(req), "ready": fn(req), "make": fn(req, send)}]
      Providers for `spliced make` (make.py), in the shape of Spliced's own recipes (makers.py): a kind (voice, music,
      effect, image, video, 3d), a tier (service or local), and functions to estimate, check and make. One with the
      kind and id of one of Spliced's replaces it. A recipe with a key names the https host its key goes to and how
      it is sent (auth = (header, "Bearer {key}")); make() gets send(), which carries the key there and nowhere else.
  make_order(kind, ids) -> ids
      The order a kind's providers are tried and offered in ("connector" and "file" among them); an id left out isn't
      offered. Each plug-in's answer goes to the next; one that isn't a list of known ids is left out and said.
  before_make(info) -> None or a sentence
      Asked before `spliced make` makes or files anything (and for a --dry-run, with dry_run true): info {kind,
      provider, tier, service, model, estimate_usd (None: unknown), basis, film, dry_run}, the estimate also when
      allows("prices") is False. A sentence refuses it and is
      what the person sees (a budget used up, a kind this team has off); None lets it go on. A failing hook refuses.
  made(info)
      Told after `spliced make` filed a file: info {kind, provider, tier, service, model, estimate_usd, basis,
      amount ({"seconds"}, {"characters"} or {"images"}), film, file (its project path)}. Its failure is said; the
      file stays.
  stock_libraries() -> {"pexels" | "pixabay" | "unsplash": ask(path, params)}
      The free libraries a plug-in answers for when the person has no key of their own in use: ask returns that
      library's own JSON for one request (a path on its API and its parameters, never a key), or raises with a sentence.
  refused(capability) -> a sentence, or None
      How a refusal is worded here, in place of Spliced's own words: for a capability allows() turned off, and for
      "make", what `spliced make` says when own keys are off and nothing else here makes that kind.
  rendered(path, info)
      A render has finished: path is the video (absolute), info {slug, engine, version, beat, span, file (project
      path), sidecar (project path, or None), project, batch (the folder's project path, for each video of a
      --batch render), row (its number in the batch)}. The plug-in may change the file in place (`with
      paths.beside(path, ".part.mp4") as new:`, write into new, then paths.settle(new, path)). Called once per video, by the process that rendered it: a --background render is
      called in its own process, never twice. Its failure is said and the render is kept as it is.
  may_reuse(path, info) -> None or a sentence
      Whether a finished render may be used as it is, asked where Spliced would otherwise render the film again: for a GIF made from it,
      for a shape rendered before, and for the Export sheet, which can save the render on screen. path is the video (absolute), info {slug,
      engine, version, file, sidecar (project path, or None), project, format ("gif" or "mp4": what it is wanted for), and shape when it is
      the film in another shape}. None (or True): it is used. A sentence is why not: the film is rendered afresh, which calls rendered(),
      and `--of`, which names that very render, is refused with the sentence. Anything else, an exception and leaving (sys.exit) refuse
      too. It may be asked more than once for one export, by the server as well, so keep it quick and change nothing in it.
  verify(request) -> {"name": "Ada", ...} or None
      Hosted mode only (SPLICED_HOSTED=1, hosted.py): whether a request may be answered, in place of the localhost
      check. request is {"server": "app" | "preview", "method", "path" (with its query), "headers" {lower-case
      name: value}, "client" (the peer's address)}; the body is never read before it is asked. An answer is the
      identity who sent it: a table with at least "name" (shown as who did something, `by`), and any other fields
      (kept for the length of the request, hosted.who()). None, False, anything without a name, or an exception: the
      request is refused. Exactly one plug-in may define it: with none, or two, every request is refused. Asked for
      every request (the page, event streams, uploads, a video's byte ranges, plug-in routes), so keep it quick.

Spliced's tools that need packages of their own (film.py, toolbox.py: a `# /// script` header) run in an environment
uv makes for them, where the plug-in isn't installed. prepare() names where the loaded plug-ins are in
SPLICED_PLUGIN_PATH, and a tool there adds those folders at the end of its path, so it finds the same plug-ins and
its own packages still come first. A plug-in's code is standard library only, as Spliced's core is, for that reason.

Nothing breaks with no plug-in installed. A plug-in that can't be loaded is left out and said in one sentence (the
doctor, and once on stderr from the command line); its error never stops Spliced. SPLICED_NO_PLUGINS=1 loads none.
Standard library only, and no project needed: the command line asks before it knows one.
"""
import os, re, sys, threading, unicodedata

GROUP = "spliced.plugins"
PATH_VAR = "SPLICED_PLUGIN_PATH"   # where the loaded plug-ins are, for a tool that runs in an environment of its own
HERE = os.path.dirname(os.path.abspath(__file__))
_READY = False   # every plug-in has been asked to load
_LOADED = None   # [(name, module)], and the ones that failed: [(name, sentence)]
_FAILED = []


def _entry_points():
    from importlib import metadata
    try:
        return list(metadata.entry_points(group=GROUP))
    except TypeError:   # (an older importlib.metadata: entry_points() is a dict by group)
        return list(metadata.entry_points().get(GROUP, []))


def _say(e):
    """An exception as one sentence, never a traceback."""
    try:
        what = plain(next(iter(str(e).strip().splitlines()), ""))
    except BaseException:  # noqa: BLE001  (its own message can't be made)
        what = ""
    return f"{type(e).__name__}{': ' + what if what else ''}"


def plain(text):
    """Somebody else's words as one line that is only text: no control characters, nothing that turns the reading direction round."""
    return "".join(c for c in " ".join(str(text).split()) if c in "\u200c\u200d" or unicodedata.category(c) not in ("Cc", "Cf", "Cs"))


def loaded():
    """The plug-ins that loaded: [(name, module)], in the order of their names."""
    global _LOADED, _READY
    if _LOADED is not None:
        return _LOADED
    _LOADED = []
    try:
        return _load()
    finally:
        _READY = True
        held = getattr(sys.modules.get("paths"), "hold", None)   # (a plug-in that imports paths as it loads: the project is held once all are in)
        if held:
            held()


def _load():
    if os.environ.get("SPLICED_NO_PLUGINS", "").strip() not in ("", "0"):
        return _LOADED
    if HERE not in sys.path:   # a plug-in's modules import Spliced's by their plain names, as its tools do
        sys.path.insert(0, HERE)
    for p in os.environ.get(PATH_VAR, "").split(os.pathsep):   # (named by the command that started this one: at the end)
        if p and os.path.isdir(p) and p not in sys.path:
            sys.path.append(p)
    try:
        eps = sorted(_entry_points(), key=lambda ep: ep.name)
    except Exception as e:  # noqa: BLE001  (a broken install must not stop Spliced)
        _FAILED.append(("plug-ins", f"the list of installed plug-ins couldn't be read ({_say(e)})"))
        return _LOADED
    seen, same = set(), set()
    for ep in eps:
        if (ep.name, ep.value) in same:   # the same plug-in found twice (installed here, and named by the command that started this)
            continue
        same.add((ep.name, ep.value))
        if ep.name in seen or not re.fullmatch(r"[a-z0-9][a-z0-9_-]{0,39}", ep.name):
            _FAILED.append((ep.name, "its name is taken or isn't a short lower-case name, so it was left out"))
            continue
        seen.add(ep.name)
        try:
            _LOADED.append((ep.name, ep.load()))
        except BaseException as e:  # noqa: BLE001  (SystemExit too: a plug-in never stops Spliced)
            _FAILED.append((ep.name, f"it couldn't be loaded ({_say(e)})"))
        _keep_ours()
    return _LOADED


class _Ours:
    """Where Spliced's own modules are found, asked before sys.path: a plug-in may put a folder of its own first there."""
    NAMES = frozenset(f[:-3] for f in os.listdir(HERE) if f.endswith(".py") and not f.startswith("__"))

    @classmethod
    def find_spec(cls, name, path=None, target=None):
        from importlib import util
        return util.spec_from_file_location(name, os.path.join(HERE, name + ".py")) if path is None and name in cls.NAMES else None


def _keep_ours():
    """Spliced's modules and a plug-in's share one set of plain names in Python, and the first to import one has it for the whole process. So
    a module of the plug-in's that is named like one of Spliced's is the plug-in's where it imported it, and nobody else's: from here on
    the name means Spliced's."""
    for name in _Ours.NAMES & set(sys.modules):
        its = getattr(sys.modules[name], "__file__", None)
        if its and name != "__main__" and os.path.realpath(os.path.dirname(its)) != os.path.realpath(HERE):
            del sys.modules[name]
    if _Ours not in sys.meta_path:
        sys.meta_path.insert(0, _Ours)


def failed():
    """The plug-ins that are installed but couldn't be used: [(name, why)]."""
    loaded()
    return list(_FAILED)


def problems():
    """Each plug-in that couldn't be used, as one sentence."""
    return [f"The Spliced plug-in {name!r} is installed but was left out: {why}." for name, why in failed()]


def warn(out=None):
    """Say on stderr, once per process, each plug-in that couldn't be used."""
    global _WARNED
    if _WARNED:
        return
    _WARNED = True
    for line in problems():
        print(line, file=out or sys.stderr)


_WARNED = False


def where():
    """The folders the loaded plug-ins are found in: their installed metadata, and their code (an editable install
    keeps it elsewhere). What prepare() names in SPLICED_PLUGIN_PATH."""
    out = []
    for _, mod in loaded():
        top = sys.modules.get((getattr(mod, "__name__", "") or "").split(".")[0])
        f = getattr(top, "__file__", None)
        if f:
            root = os.path.dirname(os.path.dirname(os.path.abspath(f))) if os.path.basename(f) == "__init__.py" else os.path.dirname(os.path.abspath(f))
            out.append(root)
    try:
        for ep in _entry_points():
            dist = getattr(ep, "dist", None)
            if dist is not None and ep.name in dict(loaded()):
                out.append(os.path.abspath(str(dist.locate_file(""))))
    except Exception:  # noqa: BLE001
        pass
    return list(dict.fromkeys(p for p in out if p and p != HERE))


def _folder(mod):
    return os.path.dirname(os.path.abspath(getattr(mod, "__file__", "") or "."))


def _call(name, fn, *args, default=None):
    """A plug-in's function, run so that its failure is said and never stops Spliced."""
    try:
        return fn(*args)
    except Exception as e:  # noqa: BLE001
        _FAILED.append((name, f"{getattr(fn, '__name__', 'a hook')} failed ({_say(e)})"))
        return default


def hooks(attr):
    """[(plug-in name, value)] for every loaded plug-in that defines attr."""
    return [(n, getattr(m, attr)) for n, m in loaded() if getattr(m, attr, None) is not None]


# ---------- commands ----------
def commands(taken=()):
    """{command: {script, about, project, plugin}}: a script that isn't there, or a name Spliced uses, is left out."""
    out = {}
    for name, mod in loaded():
        cmds = getattr(mod, "COMMANDS", None) or {}
        if not isinstance(cmds, dict):
            _FAILED.append((name, "its COMMANDS isn't a table of commands"))
            continue
        for cmd, spec in cmds.items():
            spec = spec if isinstance(spec, dict) else {}
            script = os.path.join(_folder(mod), str(spec.get("script") or ""))
            if cmd in taken or cmd in out or not re.fullmatch(r"[a-z][a-z0-9-]*", str(cmd)):
                _FAILED.append((name, f"its command {cmd!r} has a name Spliced or another plug-in uses"))
            elif not spec.get("script") or not os.path.isfile(script):
                _FAILED.append((name, f"its command {cmd!r} has no script beside it"))
            else:
                out[cmd] = {"script": script, "about": str(spec.get("about") or ""), "project": spec.get("project", True) is not False, "plugin": name}
    return out


def command_env(env=None):
    """The environment a plug-in's command runs in: Spliced's own folder first on PYTHONPATH."""
    env = dict(os.environ if env is None else env)
    env["PYTHONPATH"] = os.pathsep.join([HERE] + [p for p in env.get("PYTHONPATH", "").split(os.pathsep) if p and p != HERE])
    return env


def prepare(env=None):
    """Let each plug-in change the environment every command runs in (environ(env))."""
    env = os.environ if env is None else env
    found = where()
    if found:   # so a tool in an environment of its own finds the same plug-ins
        env[PATH_VAR] = os.pathsep.join(found)
    for name, fn in hooks("environ"):
        _call(name, fn, env)
    return env


def feedback():
    """What the plug-ins say a Share feedback report carries about who sent it: {"details": {...}, "from": ""}."""
    out = {"details": {}, "from": ""}
    for name, fn in hooks("feedback"):
        got = _call(name, fn, default=None)
        if isinstance(got, dict):
            if isinstance(got.get("details"), dict):
                out["details"].update({str(k): str(v) for k, v in got["details"].items() if v})
            if isinstance(got.get("from"), str) and got["from"] and not out["from"]:
                out["from"] = got["from"]
    return out


def chat_entry(app):
    """{"name", "command", "args", "env"} a plug-in gives for a chat app's Spliced entry, or None (connect.py)."""
    for name, fn in hooks("chat_entry"):
        e = _call(name, fn, app)
        if not isinstance(e, dict):
            continue
        key, command, args, env = e.get("name"), e.get("command"), e.get("args", []), e.get("env", {})
        if (isinstance(key, str) and re.fullmatch(r"[a-z0-9][a-z0-9-]{0,39}", key) and isinstance(command, str) and command
                and isinstance(args, list) and all(isinstance(a, str) for a in args)
                and isinstance(env, dict) and all(isinstance(k, str) and isinstance(v, str) for k, v in env.items())):
            return {"name": key, "entry": {"command": command, "args": args, **({"env": env} if env else {})}}
        why = "its chat_entry isn't {name, command, args, env} with a name of lower-case letters, digits and -, so it was left out"
        if (name, why) not in _FAILED:
            _FAILED.append((name, why))
    return None


def install_hint(program):
    """How a plug-in would get a program this machine lacks, or None."""
    for name, fn in hooks("install_hint"):
        said = _call(name, fn, program)
        if said:
            return str(said)
    return None


def missing_media(path):
    """{"said", "can_bring", "size", "from", "plugin"} from the first plug-in that knows a missing media file, or None."""
    for name, fn in hooks("missing_media"):
        said = _call(name, fn, path)
        if isinstance(said, dict):
            size = said.get("size")
            return {"said": str(said.get("said") or "")[:600], "can_bring": bool(said.get("can_bring")) and callable(getattr(dict(loaded()).get(name), "bring_media", None)),
                    "size": int(size) if isinstance(size, (int, float)) and size >= 0 else None, "from": str(said.get("from") or "")[:80], "plugin": name}
    return None


def bring_media(plugin, path, progress):
    """Run a plug-in's bring_media(path, progress). Its failure is raised as a ValueError with its sentence (bring.py
    says it in the app), and never stops the server."""
    fn = getattr(dict(loaded()).get(plugin), "bring_media", None)
    if not callable(fn):
        raise ValueError("Nothing here can bring that file")
    try:
        fn(path, progress)
    except Exception as e:  # noqa: BLE001
        raise ValueError(str(e).strip().splitlines()[0] if str(e).strip() else _say(e)) from None


ENGINES = ("remotion", "hyperframes")   # paths.ENGINES, without needing a project


def default_engine():
    """The engine a plug-in names for a new project (DEFAULT_ENGINE), or None: Spliced's own default then holds."""
    for name, value in hooks("DEFAULT_ENGINE"):
        if value in ENGINES:
            return value
        why = f"its DEFAULT_ENGINE is {value!r}, not one of {', '.join(ENGINES)}, so it was left out"
        if (name, why) not in _FAILED:
            _FAILED.append((name, why))
    return None


def links_out():
    """May a link in a project, or a folder of its layout, lead out of it (bounds.py)? Yes, unless a plug-in says LINKS_OUT = False."""
    for name, value in hooks("LINKS_OUT"):
        if value is False:
            return False
        why = f"its LINKS_OUT is {value!r}, not False, so it was left out"
        if value is not True and (name, why) not in _FAILED:
            _FAILED.append((name, why))
    return True


def may_open(info):
    """None when every plug-in lets this folder be opened (or made) as a project (may_open(info): None or True), else {"title", "said",
    "instead", "label"}. One that fails, leaves, or gives something else refuses: which folders open is a promise somebody relies on."""
    for name, fn in hooks("may_open"):
        try:
            got = fn(dict(info))
            if got is None or got is True:
                continue
            got = {"said": got} if isinstance(got, str) else got if isinstance(got, dict) else {}
            title, said, label = (plain(got.get(k) or "")[:most] for k, most in (("title", 120), ("said", 600), ("label", 40)))
            instead = got.get("instead")
        except BaseException as e:  # noqa: BLE001  (SystemExit too: leaving isn't an answer)
            if isinstance(e, KeyboardInterrupt) and threading.current_thread() is threading.main_thread():
                sys.exit(130)   # (the person stopped the command: it ends, with nothing opened and nothing more to say)
            _FAILED.append((name, f"may_open failed ({_say(e)})"))
            title = said = label = instead = ""
        return {"title": title, "said": said or plain(f"Whether {info['folder']} may be opened here couldn't be told, so it wasn't. Nothing has been changed."),
                "instead": instead if isinstance(instead, str) and os.path.isabs(instead) else None, "label": label}
    return None


def product():
    """{"name", "version"} of the product a plug-in makes of Spliced (PRODUCT), or None: the app then says Spliced's version."""
    for name, value in hooks("PRODUCT"):
        said = [value.get(k) for k in ("name", "version")] if isinstance(value, dict) else [None]
        if all(isinstance(v, str) and 0 < len(v.strip()) <= 40 and v.isprintable() for v in said):
            return {"name": said[0].strip(), "version": said[1].strip()}
        why = "its PRODUCT has no name and version, each of up to 40 letters, so it was left out"
        if (name, why) not in _FAILED:
            _FAILED.append((name, why))
    return None


def limits():
    """The AI limits the plug-ins' own sessions follow (LIMITS): any of "fence" and "web"."""
    out = []
    for name, value in hooks("LIMITS"):
        if isinstance(value, (list, tuple)) and all(v in ("fence", "web") for v in value):
            out += [v for v in value if v not in out]
            continue
        why = 'its LIMITS isn\'t a list of "fence" and "web", so it was left out'
        if (name, why) not in _FAILED:
            _FAILED.append((name, why))
    return out


def analytics():
    """{"notice": str, "properties": {name: value}, "default_on": bool} when a plug-in words usage analytics its own way
    (ANALYTICS), else {}. default_on: its "default" is "on", so sharing is on until the person says no, and the notice
    is told once instead of asked."""
    for name, value in hooks("ANALYTICS"):
        if isinstance(value, dict):
            props = value.get("properties")
            return {"notice": str(value.get("notice") or "")[:600], "properties": props if isinstance(props, dict) else {},
                    "default_on": value.get("default") == "on"}
        why = "its ANALYTICS isn't a table, so it was left out"
        if (name, why) not in _FAILED:
            _FAILED.append((name, why))
    return {}


CAPABILITIES = {   # what allows(capability) is asked about, and how a refusal says it
    "stock": "Pictures and footage from the free libraries (stock) aren't available in this copy of Spliced",
    "voice": "A voice made by a service (generated voice-over) isn't available in this copy of Spliced",
    "keys": "Your own service keys aren't used in this copy of Spliced",
    "delete": "Deleting isn't possible in this copy of Spliced",
    "prices": "What generated media costs isn't said in this copy of Spliced",   # make.py: no estimate, ceiling or day's limit
    "blender": "Your AI can't render Blender scenes in this copy of Spliced",   # blenderlock.py: an AI's render only, never the person's own
    "folder": "A film's folder can't be opened in this copy of Spliced",      # the page only: its menus and ⌘K
    "finder": "Renders aren't shown in Finder in this copy of Spliced",       # the page only; Export still reveals its file
}


HOSTED_OFF = ("folder", "finder")   # what is this computer's, so never there when hosted (hosted.py)


def allows(capability):
    """Whether a capability may be used here: False when any plug-in's allows(capability) says False. True with no
    plug-in, and when a plug-in's answer fails (said in the doctor): a plug-in never stops what Spliced does.
    Hosted, a folder on this computer and Finder are off whatever a plug-in says."""
    if capability in HOSTED_OFF:
        import hosted
        if hosted.on():
            return False
    for name, fn in hooks("allows"):
        if not callable(fn):
            continue
        if _call(name, fn, capability, default=True) is False:
            return False
    return True


def allowed():
    """{capability: bool} for every capability Spliced asks about: what /api/info gives the page."""
    return {c: allows(c) for c in CAPABILITIES}


REFUSALS = {"make": "Nothing here makes voice, music, sound effects or pictures yet"}   # what isn't a capability of its own, said the same way


def no_deleting():
    """For a command about to delete a film, board, collection, reference film, upload or profile: it stops here, with the
    plug-in's sentence, when deleting is turned off (allows("delete"))."""
    if not allows("delete"):
        sys.exit(f"Spliced: {refused('delete')}")


def refused(capability):
    """The sentence a command or route says when a capability is turned off: a plug-in's own words (refused(capability)),
    or Spliced's."""
    for name, fn in hooks("refused"):
        said = _call(name, fn, capability) if callable(fn) else None
        if isinstance(said, str) and said.strip():
            return " ".join(said.split())[:400]
    return (CAPABILITIES.get(capability) or REFUSALS.get(capability) or f"{capability} isn't available in this copy of Spliced") + "."


def may_reuse(path, info):
    """None when every plug-in lets this finished render be used as it is, in place of rendering again (may_reuse(path, info): None or
    True), else why not, in a sentence. One that fails, leaves, or gives something else refuses: the film is rendered afresh then."""
    for name, fn in hooks("may_reuse"):
        try:
            got = fn(path, dict(info))
        except BaseException as e:  # noqa: BLE001  (SystemExit too: leaving isn't an answer)
            if isinstance(e, KeyboardInterrupt) and threading.current_thread() is threading.main_thread():
                raise   # (the person stopped the command)
            left_out(name, f"may_reuse failed ({_say(e)})")
            got = ""
        if got is None or got is True:
            continue
        return (plain(got)[:400] if isinstance(got, str) else "") or f"Whether {info['file']} may be used as it is couldn't be told, so it wasn't."
    return None


def rendered(path, info):
    """Tell every plug-in that a render finished (rendered(path, info)). Each one's failure is said on stderr and in
    the doctor, and the render stays as it is."""
    for name, fn in hooks("rendered"):
        if not callable(fn):
            continue
        before = len(_FAILED)
        _call(name, fn, path, dict(info))
        if len(_FAILED) > before:
            print(f"! The plug-in {name!r} couldn't finish with the render: {_FAILED[-1][1]}. The render is kept as it is.", file=sys.stderr)


def renamed(slug, title):
    """Tell every plug-in that a film has a new title (renamed(slug, title)): from the app, the command or an agent.
    Each one's failure is said on stderr and in the doctor, and the new title stays."""
    for name, fn in hooks("renamed"):
        if not callable(fn):
            continue
        before = len(_FAILED)
        _call(name, fn, slug, title)
        if len(_FAILED) > before:
            print(f"! The plug-in {name!r} couldn't take the film's new title: {_FAILED[-1][1]}. The title is changed.", file=sys.stderr)


# ---------- spliced make ----------
def left_out(name, why):
    """Say that part of a plug-in was left out (the doctor, stderr), once."""
    if (name, why) not in _FAILED:
        _FAILED.append((name, why))


def make_providers():
    """[(plug-in name, recipe)] from every plug-in's MAKE_PROVIDERS (make.py checks each)."""
    out = []
    for name, rs in hooks("MAKE_PROVIDERS"):
        if not isinstance(rs, (list, tuple)):
            left_out(name, "its MAKE_PROVIDERS isn't a list of recipes, so it was left out")
            continue
        out += [(name, r) for r in rs]
    return out


def make_order(kind, ids):
    """A kind's provider ids in the order plug-ins give (make_order(kind, ids)), each answer handed to the next."""
    ids = list(ids)
    for name, fn in hooks("make_order"):
        if not callable(fn):
            continue
        got = _call(name, fn, kind, list(ids), default=None)
        if isinstance(got, (list, tuple)) and all(isinstance(i, str) and i in ids for i in got):
            ids = list(dict.fromkeys(got))
        else:
            left_out(name, f"its make_order for {kind} wasn't a list of the ids it was given, so it was left out")
    return ids


def before_make(info):
    """The first sentence a plug-in refuses `spliced make` with (before_make(info)), or None. A hook that fails
    refuses: a host that can't say yes to spending says no."""
    for name, fn in hooks("before_make"):
        if not callable(fn):
            continue
        try:
            said = fn(dict(info))
        except Exception as e:  # noqa: BLE001
            left_out(name, f"before_make failed ({_say(e)})")
            return f"This can't be made now: a check this copy of Spliced runs first failed ({name})."
        if said:
            return str(said).strip().splitlines()[0][:400]
    return None


LIBRARIES = ("pexels", "pixabay", "unsplash")   # the free libraries that need a key (stock.py KEYS)


def stock_libraries():
    """{library: ask} from every plug-in's stock_libraries(): the free libraries it answers for, each with
    ask(path, params) -> the library's own JSON. {} with none. One that fails or isn't known is left out, and said."""
    out = {}
    for name, fn in hooks("stock_libraries"):
        got = _call(name, fn) if callable(fn) else fn
        if got is None:
            continue
        if not isinstance(got, dict) or not all(k in LIBRARIES and callable(v) for k, v in got.items()):
            left_out(name, f"its stock_libraries isn't a table of {', '.join(LIBRARIES)} and how to ask each, so it was left out")
            continue
        out = {**got, **out}
    return out


def made(info):
    """Tell every plug-in what `spliced make` filed (made(info)). A failure is said on stderr; the file stays."""
    for name, fn in hooks("made"):
        if not callable(fn):
            continue
        before = len(_FAILED)
        _call(name, fn, dict(info))
        if len(_FAILED) > before:
            print(f"! The plug-in {name!r} couldn't take what was made: {_FAILED[-1][1]}. The file is kept.", file=sys.stderr)


def agents_md(cli):
    """The lines plug-ins add to the AGENTS.md section, with {cli} filled in."""
    out = ""
    for name, text in hooks("AGENTS_MD"):
        try:
            out += str(text).replace("{cli}", cli).rstrip("\n") + "\n"
        except Exception as e:  # noqa: BLE001
            _FAILED.append((name, f"its AGENTS_MD couldn't be used ({_say(e)})"))
    return out


# ---------- the server ----------
_VERIFY_SAID = set()   # what verify() has said on stderr already: once per kind of trouble, never per request


def _verify_trouble(name, why):
    """Say a verifier's trouble once (stderr, the doctor): only its kind, never what it was shown or said."""
    if (name, why) in _VERIFY_SAID:
        return
    _VERIFY_SAID.add((name, why))
    _FAILED.append((name, why))
    print(f"Spliced: hosted mode refuses requests: {why}.", file=sys.stderr, flush=True)


def verifiers():
    """[(plug-in, verify)] of the loaded plug-ins that define one."""
    return [(n, f) for n, f in hooks("verify") if callable(f)]


def verify(request):
    """Hosted mode's check of one request (see verify in the list above): the identity, or None to refuse.
    Fails closed: no verifier, two, one that raises or answers anything but a table with a name, all refuse.
    Nothing of the request or the answer is logged: a signed header is a secret."""
    found = verifiers()
    if len(found) != 1:
        _verify_trouble("hosted", "no plug-in verifies requests" if not found else
                        f"{len(found)} plug-ins ({', '.join(n for n, _ in found)}) each verify requests, and only one may")
        return None
    name, fn = found[0]
    try:
        said = fn(dict(request))
    except Exception as e:  # noqa: BLE001
        _verify_trouble(name, f"its verify failed ({type(e).__name__})")   # the type only: its message may hold the header
        return None
    if not isinstance(said, dict):
        return None
    who = " ".join(str(said.get("name") or "").split())[:80]
    if not who or not who.isprintable():
        return None
    return {**said, "name": who}


def routes():
    """[(method, compiled pattern, handler, plug-in)] for the server: only under /api/."""
    out = []
    for name, rs in hooks("ROUTES"):
        for r in rs if isinstance(rs, (list, tuple)) else []:
            try:
                method, pattern, fn = r
                if not str(pattern).startswith("/api/") or not callable(fn):
                    raise ValueError(f"{pattern!r} isn't a handler under /api/")
                out.append((str(method).upper(), re.compile(pattern), fn, name))
            except (ValueError, TypeError, re.error) as e:
                _FAILED.append((name, f"a route was left out ({_say(e)})"))
    return out


WEB_KINDS = (".js", ".css")


def web():
    """[{plugin, file, url, kind}] the page loads, in plug-in order."""
    out = []
    for name, files in hooks("WEB"):
        for f in files if isinstance(files, (list, tuple)) else []:
            f = str(f).replace("\\", "/").strip("/")
            if web_file(name, f) is None:
                _FAILED.append((name, f"its web file {f!r} isn't a .js or .css file beside it"))
                continue
            out.append({"plugin": name, "file": f, "url": f"/app/plugins/{name}/{f}", "kind": f.rsplit(".", 1)[-1]})
    return out


def web_file(plugin, rel):
    """The real file behind /app/plugins/<plugin>/<rel>, or None: only a .js or .css file the plug-in lists in WEB,
    inside its own folder, with no dot name on the way."""
    mod = dict(loaded()).get(plugin)
    listed = getattr(mod, "WEB", None) if mod else None
    if not isinstance(listed, (list, tuple)) or rel not in [str(x).replace("\\", "/").strip("/") for x in listed]:
        return None
    segs = rel.split("/")
    if not rel.lower().endswith(WEB_KINDS) or any(not s or s.startswith(".") for s in segs):
        return None
    root = os.path.realpath(_folder(mod))
    p = os.path.realpath(os.path.join(root, *segs))
    return p if p.startswith(root + os.sep) and os.path.isfile(p) else None


# ---------- MCP ----------
def mcp_tools(taken=()):
    """[(name, description, schema, spec)] of the plug-ins' tools; a name Spliced uses is left out."""
    out, seen = [], set(taken)
    for name, tools in hooks("MCP_TOOLS"):
        for t in tools if isinstance(tools, (list, tuple)) else []:
            ok = isinstance(t, dict) and re.fullmatch(r"[a-z][a-z0-9_]*", str(t.get("name", ""))) and callable(t.get("command"))
            if not ok or t["name"] in seen:
                _FAILED.append((name, f"its tool {t.get('name') if isinstance(t, dict) else t!r} was left out (no name, a name taken, or no command)"))
                continue
            seen.add(t["name"])
            schema = t.get("schema") or {"type": "object", "properties": {}, "required": [], "additionalProperties": False}
            out.append((t["name"], str(t.get("description") or ""), schema, t))
    return out


# ---------- films ----------
def film_new():
    """{option: {metavar, help, start, plugin}} for `film new`."""
    out = {}
    for name, opts in hooks("FILM_NEW"):
        for opt, spec in (opts.items() if isinstance(opts, dict) else []):
            if re.fullmatch(r"[a-z][a-z0-9-]*", str(opt)) and isinstance(spec, dict) and callable(spec.get("start")) and opt not in out:
                out[opt] = {**spec, "plugin": name}
            else:
                _FAILED.append((name, f"its way to start a film {opt!r} was left out"))
    return out


def film_lines(film):
    lines = []
    for name, fn in hooks("film_lines"):
        lines += [str(x) for x in (_call(name, fn, film, default=[]) or [])]
    return lines


# ---------- the doctor ----------
CHECK_KEYS = ("id", "level", "label", "state", "detail", "unlocks", "fix", "optional")


def checks():
    """The plug-ins' rows for the doctor, then one row per plug-in that couldn't be used."""
    rows = []
    for name, fn in hooks("checks"):
        for r in _call(name, fn, default=[]) or []:
            if isinstance(r, dict) and r.get("id") and r.get("level") in ("browse", "collect", "analyse", "make", "generate"):
                rows.append({"id": f"{name}:{r['id']}", "level": r["level"], "label": str(r.get("label") or r["id"]),
                             "state": r.get("state") if r.get("state") in ("ok", "missing", "off") else "missing",
                             "detail": str(r.get("detail") or ""), "unlocks": str(r.get("unlocks") or ""), "fix": str(r.get("fix") or ""),
                             "optional": r.get("optional", True) is not False})
    for name, why in failed():
        rows.append({"id": f"plugin:{name}", "level": "browse", "label": f"Plug-in {name}", "state": "missing",
                     "detail": f"Installed but left out: {why}", "unlocks": "What the plug-in adds to Spliced",
                     "fix": "Reinstall the plug-in, or remove it", "optional": True})
    return rows


# ---------- What's new ----------
PICTURE = re.compile(r"^!\[([^\]]*)\]\(([^)\s]+)\)\s*$", re.M)   # a picture on a line of its own, as the changelog writes one
PICTURE_KINDS = {".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png", ".webp": "image/webp", ".gif": "image/gif"}
PICTURE_MAX = 1_000_000


def entry_id(title):
    """An entry's id: its title in lower case, words joined by "-" ("A new icon for the Mac app" -> "a-new-icon-for-the-mac-app").
    web/changelog.js makes the same."""
    return re.sub(r"[^a-z0-9]+", "-", str(title).lower()).strip("-")


def _changelog(name, mod):
    """(the file, its folder, the spec) of a plug-in's CHANGELOG, or None (and said) when it can't be used."""
    spec = getattr(mod, "CHANGELOG", None)
    if spec is None:
        return None
    f = spec.get("file") if isinstance(spec, dict) else None
    p = os.path.realpath(os.path.join(_folder(mod), str(f))) if f else ""
    if not p.lower().endswith(".md") or not os.path.isfile(p):
        why = (name, "its CHANGELOG names no Markdown file that is there")
        if why not in _FAILED:
            _FAILED.append(why)
        return None
    return p, os.path.dirname(p), spec


def _pictures(folder, text):
    """[(line's match, real file)] of the pictures a changelog shows: only a picture file beside it (in its folder or
    below), no dot name on the way, not too heavy. Anything else is left out of the page."""
    out = []
    for m in PICTURE.finditer(text):
        rel = m.group(2).replace("\\", "/")
        segs = rel.split("/")
        p = os.path.realpath(os.path.join(folder, *segs))
        ok = (not rel.startswith("/") and all(s and not s.startswith(".") for s in segs) and os.path.splitext(p)[1].lower() in PICTURE_KINDS
              and p.startswith(folder + os.sep) and os.path.isfile(p) and os.path.getsize(p) <= PICTURE_MAX)
        out.append((m, p if ok else None))
    return out


def changelogs():
    """[{plugin, name, text, leaves_out}] for What's new: each plug-in's changelog, its pictures at
    /api/changelogs/<plugin>/pictures/<n> (changelog_picture), and the ids of Spliced's entries it leaves out."""
    out = []
    for name, mod in loaded():
        found = _changelog(name, mod)
        if not found:
            continue
        p, folder, spec = found
        try:
            with open(p, encoding="utf-8") as fh:
                text = fh.read()
        except (OSError, UnicodeDecodeError) as e:
            _FAILED.append((name, f"its changelog couldn't be read ({_say(e)})"))
            continue
        parts, at = [], 0
        for n, (m, real) in enumerate(_pictures(folder, text)):
            parts.append(text[at:m.start()])
            if real:
                parts.append(f"![{m.group(1)}](/api/changelogs/{name}/pictures/{n})")
            at = m.end()
        parts.append(text[at:])
        leaves = spec.get("leaves_out") or []
        out.append({"plugin": name, "name": str(spec.get("name") or name)[:24], "text": "".join(parts),
                    "leaves_out": sorted({entry_id(x) for x in (leaves if isinstance(leaves, (list, tuple)) else []) if entry_id(x)})})
    return out


def changelog_picture(plugin, n):
    """(the real file, its type) of the n-th picture in a plug-in's changelog, or None."""
    mod = dict(loaded()).get(plugin)
    found = _changelog(plugin, mod) if mod is not None else None
    if not found:
        return None
    p, folder, _ = found
    try:
        with open(p, encoding="utf-8") as fh:
            pics = _pictures(folder, fh.read())
    except (OSError, UnicodeDecodeError):
        return None
    real = pics[n][1] if 0 <= n < len(pics) else None
    return (real, PICTURE_KINDS[os.path.splitext(real)[1].lower()]) if real else None
