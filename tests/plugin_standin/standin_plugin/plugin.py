"""A stand-in Spliced plug-in for the tests: one of everything plugins.py offers."""
import json, os, sys

COMMANDS = {
    "hello": {"script": "hello.py", "about": "The stand-in's command"},
    "hello-anywhere": {"script": "hello.py", "about": "The stand-in's command, with no project", "project": False},
    "film": {"script": "hello.py", "about": "A name Spliced uses: left out"},
}


def _get(request, match, body):
    return 200, {"standin": True, "what": match.group(1) or ""}


def _post(request, match, body):
    return 200, {"echo": body}


def _stream(request, match, body):
    request.send_response(200)
    request.send_header("Content-Type", "text/event-stream")
    request.end_headers()
    request.wfile.write(b"data: {\"n\": 1}\n\n")
    return None


def _boom(request, match, body):
    raise RuntimeError("the stand-in's route broke")


ROUTES = [("GET", r"/api/standin(?:/(\w+))?", _get), ("POST", r"/api/standin", _post), ("GET", r"/api/standin-stream", _stream),
          ("GET", r"/api/standin-boom", _boom), ("GET", r"/app/standin", _get)]
WEB = ["web/standin.js", "web/standin.css", "plugin.py"]


def _echo(a):
    if not a.get("words"):
        raise ValueError("`words` is needed: what to say")
    return ["hello", str(a["words"])]


MCP_TOOLS = [{"name": "standin_echo", "description": "The stand-in's tool: runs its command with the words given, and says what it printed.",
              "schema": {"type": "object", "properties": {"words": {"type": "string"}}, "required": [], "additionalProperties": False},
              "command": _echo, "after": "Said by the stand-in."},
             {"name": "film_status", "description": "A name Spliced uses: left out", "command": _echo}]
AGENTS_MD = "- The stand-in plug-in is here: `{cli} hello` says hello."
CHANGELOG = {"name": "Stand-in", "file": "docs/changelog.md", "leaves_out": ["A new icon for the Mac app", "no-such-entry"]}


def _start(slug, value, folder):
    import paths
    d = os.path.join(paths.ROOT, "videos", slug)
    os.makedirs(d, exist_ok=True)
    with open(os.path.join(d, "BRIEF.md"), "w") as f:
        f.write(f"---\nstandin: {value}\nmessage: <fill in>\n---\n\n## Intent\n\n<fill in>\n")
    with open(os.path.join(d, "index.html"), "w") as f:   # the stage, with no frames yet
        f.write('<div id="root" data-composition-id="main" data-duration="0"></div>\n')
    print(f"Started videos/{slug}/ from the stand-in ({value}).")


FILM_NEW = {"standin": {"metavar": "<kind>", "help": "a film from the stand-in", "start": _start}}


def film_lines(film):
    kind = (film.get("brief") or {}).get("standin")
    return [f"Stand-in: {kind}"] if kind else []


def checks():
    return [{"id": "ready", "level": "make", "label": "The stand-in", "state": "ok", "detail": "Here", "unlocks": "Nothing real", "optional": True}]


def environ(env):
    env["STANDIN_ENVIRON"] = "set"


PRODUCT = {"name": "Stand-in <Films>", "version": "2.1.0"}   # what Help and What's new lead with (its < and > are text)
LIMITS = ("fence", "web")   # its own sessions follow both of the person's switches (Settings, AI models)
DEFAULT_ENGINE = "hyperframes"   # a new project's films are made with HyperFrames where this plug-in is installed


def feedback():
    return {"details": {"Edition": "stand-in"}, "from": "someone@example.com"}


def chat_entry(app):
    """With STANDIN_CHAT set, the stand-in's own entry in a chat app, for every project (test_plugins.py)."""
    if os.environ.get("STANDIN_CHAT") and app == "claude-desktop":
        return {"name": "standin", "command": "/opt/standin/bin/standin", "args": ["mcp"], "env": {"STANDIN": "1"}}
    return None


def install_hint(program):
    return {"node": "the stand-in's way to get node", "yt-dlp": "Open the stand-in and let it get ready"}.get(program)


def missing_media(path):
    """A film's video the stand-in keeps elsewhere: reference/away.mp4 it brings, reference/never.mp4 it only knows,
    reference/fails.mp4 it tries and fails to bring. Anything else isn't its."""
    if path == "reference/never.mp4":
        return {"said": "Ada added it, but never sent the video.", "can_bring": False}
    if path in ("reference/away.mp4", "reference/fails.mp4"):
        return {"said": "The stand-in keeps it.", "can_bring": True, "size": 3000, "from": "the stand-in"}
    return None


def trash_place(path):
    return path.startswith("shared/")


def bring_media(path, progress):
    import paths, time
    if path == "reference/fails.mp4":
        raise RuntimeError("The stand-in's store is offline")
    dest = paths.resolve(path)
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    with open(dest + ".part", "wb") as f:
        for n in range(3):
            f.write(b"\0" * 1000)
            progress((n + 1) * 1000, 3000)
            time.sleep(0.05)
    os.replace(dest + ".part", dest)


def _denied():
    """What the stand-in turns off: STANDIN_DENY="stock,voice", or the same in the project's .cache/standin-deny (so a
    test can change its answer while the server runs)."""
    said = os.environ.get("STANDIN_DENY", "")
    try:
        import paths
        with open(os.path.join(paths.ROOT, ".cache", "standin-deny")) as f:
            said += "," + f.read()
    except (OSError, ImportError, AttributeError):
        pass
    return {x.strip() for x in said.split(",") if x.strip()}


# Where links may not lead out of a project (bounds.py), as a test asks
LINKS_OUT = {"no": False, "odd": "no"}.get(os.environ.get("STANDIN_LINKS_OUT"), True)


def _may_open(info):
    """Only a project in the library's own folder, by no link, and no git worktree. Each question is written down where a test says."""
    if os.environ.get("STANDIN_OPEN_LOG"):
        with open(os.environ["STANDIN_OPEN_LOG"], "a") as f:
            f.write(json.dumps(info) + "\n")
    how = os.environ["STANDIN_MAY_OPEN"]
    if how == "breaks":
        raise RuntimeError("the stand-in can't tell")
    if how == "leaves":
        sys.exit(0)
    if how == "stopped":
        raise KeyboardInterrupt
    if how == "unsayable":
        raise type("Odd", (Exception,), {"__str__": lambda self: 1 / 0})()
    if how in ("true", "false", "number"):
        return {"true": True, "false": False, "number": 1}[how]
    if how == "colours":
        return {"title": "\x1b[31mNo\x07", "said": "Not \u202ehere\x1b]0;x\x07 today.\nTry another.", "instead": None, "label": "\x9bGo"}
    if info["link"]:
        return f"The stand-in opens nothing through {info['link']['at']}, which leads to {info['link']['to']}."
    if info["worktree"]:
        return {"title": "A working copy", "said": "The stand-in opens the main project.", "instead": info["main"], "label": "Open the main project"}
    return None if info["in_library"] else "The stand-in opens only what is in its folder."


if os.environ.get("STANDIN_MAY_OPEN"):
    may_open = _may_open


def allows(capability):
    return capability not in _denied()


def refused(capability):
    """The stand-in's own words for what isn't here, when STANDIN_MAKE_SAYS holds some."""
    return os.environ.get("STANDIN_MAKE_SAYS") if capability == "make" else None


def rendered(path, info):
    """Each finished render, written down in the project's .cache/standin-rendered.jsonl; with STANDIN_MARK the file is
    rewritten in place (a plug-in may change it: here, a few bytes more at its end)."""
    if info.get("slug") == "breaks-the-hook":
        raise RuntimeError("the stand-in can't finish this one")
    import paths
    os.makedirs(os.path.join(paths.ROOT, ".cache"), exist_ok=True)
    with open(os.path.join(paths.ROOT, ".cache", "standin-rendered.jsonl"), "a") as f:
        f.write(json.dumps({"path": path, "info": info, "pid": os.getpid()}) + "\n")
    if os.environ.get("STANDIN_SAYS"):
        print(os.environ["STANDIN_SAYS"])
    if os.environ.get("STANDIN_MARK"):
        with open(path, "rb") as f:
            data = f.read()
        with open(path + ".part", "wb") as f:
            f.write(data + b"standin")
        os.replace(path + ".part", path)


def _may_reuse(path, info):
    """A no in the words of the file STANDIN_REUSE names, while it is there."""
    if os.path.isfile(os.environ["STANDIN_REUSE"]):
        with open(os.environ["STANDIN_REUSE"]) as f:
            return f.read()


if os.environ.get("STANDIN_REUSE"):
    may_reuse = _may_reuse


def renamed(slug, title):
    """Each new title a film is given, written down in the project's .cache/standin-renamed.jsonl."""
    import paths
    os.makedirs(os.path.join(paths.ROOT, ".cache"), exist_ok=True)
    with open(os.path.join(paths.ROOT, ".cache", "standin-renamed.jsonl"), "a") as f:
        f.write(json.dumps([slug, title]) + "\n")
