# /// script
# requires-python = ">=3.12"
# dependencies = []
# ///
"""Spliced: one command for everything the tools do.

  spliced <command> [arguments]                 with no command: this list
  spliced --project <folder> <command> ...      work on another project than the one you are in
  spliced setup [<folder>]                      everything in one go: a project, your AI's skills, what renders films, the app
  spliced init [<folder>]                       start a new project
  spliced --version                             which Spliced this is

A project is a folder with a spliced.json in it: your library of reference films, your boards, your films in
production. Run commands from inside it. Each command has its own help: spliced <command> --help

Not installed? From a checkout, `uv run spliced/cli.py <command>` is the same thing.
"""
import json, os, re, shlex, shutil, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import locate, starts, writefile  # noqa: E402

# command -> (the tool's file, what it is for). The order is the order of the help.
COMMANDS = {
    "open": ("toolbox.py", "Start the app in the browser (the server stays up until Ctrl+C); --background to get the terminal back, --stop, --port, --no-open"),
    "doctor": ("doctor.py", "What this machine and project can do now, and the step that unlocks the next thing; --json"),
    "update": ("updates.py", "Is a newer Spliced out, and the command that gets it; --json"),
    "board": ("board.py", "Boards: find scenes, read and edit a board's script, point the open app at one"),
    "film": ("film.py", "Films in production: status, context (a new session's brief), notes, render, the storyboard beside the render"),
    "plan": ("film_plan.py", "A film directed by an AI from ready-made scenes: start, write, read, look; a JSON object in, one out"),
    "delete": ("asks.py", "Delete films, storyboards, uploads and the rest, to the trash: an AI's delete waits for the person's yes in the app"),
    "trash": ("trash.py", "What was deleted, and putting it back: list, restore <id or name>; empty is the person's own"),
    "folders": ("folders.py", "The project's folders (one per kind of video, or per client): list, add, remove"),
    "reference": ("add_reference.py", "Add a reference film from a link or a file, and run the machine pass; remove one, with all its scenes"),
    "imports": ("importer.py", "The import queue: add, list, cancel; `next` and `done` for an agent picking a job up"),
    "import": ("folder.py", "Bring in a folder of pictures, clips and films you already have; --go to do it"),
    "library": ("build_library.py", "Rebuild the library from the breakdowns; --check, --links, --index-only, --moves"),
    "analyze": ("analyze_reference.py", "The machine pass on one film; `strip` for a dense look at a moment"),
    "uploads": ("uploads.py", "Uploaded images, GIFs and clips: list, add, edit, pending, set an analysis"),
    "make": ("make.py", "Generated media, one way: voice, music, a sound effect, a picture, video or 3D, from any provider, filed in the film with what made it"),
    "keys": ("apikeys.py", "Service keys in .env (ElevenLabs, AI Gateway, footage libraries): which are set; set one by pasting it"),
    "stock": ("stock.py", "Free footage and photos: search, and get one into a film with its licence"),
    "sound": ("sound.py", "A film's sound taken apart: music, voice and effects on the beat grid"),
    "soundkit": ("soundkit.py", "Make a film's sound: stems, score, UI sounds, loudness"),
    "voice": ("voice.py", "Voice-over line by line"),
    "kit": ("kit.py", "What renders this project's films (Remotion or HyperFrames) and whether it works here; `engine` picks one; the Remotion kit: install, update, starter"),
    "profile": ("profiles.py", "Profiles: the looks your films are made in (a house look, looks to explore); the default; rules learned"),
    "motion": ("check_motion.py", "Check that a film's motion comes from its motion profile"),
    "moves": ("build_system_moves.py", "Rebuild the library's film of the kit's own moves"),
    "model": ("model.py", "3D models for films (a .glb from Blender): what one holds (parts, clips, size) and what to fix before it renders"),
    "connect": ("connect.py", "Add this project's tools to an AI app: claude-desktop, cursor, codex; --remove, --dry-run"),
    "mcp": ("mcp_server.py", "Spliced's tools for an AI agent, over MCP (your agent starts this, not you)"),
}
BUILT_IN = {
    "setup": "Set everything up in one go, or bring a project up to date after an update: project, skills, what renders films, the app",
    "init": "Start a new project in a folder (default: here): spliced.json and an empty library",
    "projects": "The projects opened on this machine, and which are running now; --json",
    "analytics": "Whether anonymous usage (views and commands used) is shared with Spliced's makers; `on` or `off`. Off until you choose",
    "agents": "`agents install`: Spliced's skills, a section in AGENTS.md and its MCP server (Claude Code, Codex, Cursor, Gemini CLI); `--lean` for lean film sessions; `agents context`",
}
ALIASES = {"serve": "open", "profiles": "profile", "toolbox": "open", "boards": "board", "films": "film", "importer": "imports", "folder": "folders",
           "build": "library", "build_library": "library", "add_reference": "reference", "analyze_reference": "analyze", "check_motion": "motion", "models": "model"}


def usage(project):
    added = {n: c["about"] for n, c in plugin_commands().items()}   # what installed plug-ins add (plugins.py)
    w = max(map(len, list(COMMANDS) + list(BUILT_IN) + list(added)))
    where = "none here (go to your project's folder, pass --project, or run: spliced init <folder>)"
    if project:
        try:
            with open(os.path.join(project, locate.MARKER)) as f:
                name = json.load(f).get("name") or ""
        except (OSError, ValueError, AttributeError):
            name = ""
        where = project + (f"  ({name})" if name else "")
    return (__doc__.strip() + f"\n\nProject: {where}\n\nCommands:\n"
            + "\n".join(f"  {n:<{w}}  {what}" for n, (_, what) in COMMANDS.items() if n != "keys" or _own_keys())
            + "\n" + "\n".join(f"  {n:<{w}}  {what}" for n, what in BUILT_IN.items())
            + ("\n\nFrom plug-ins:\n" + "\n".join(f"  {n:<{w}}  {what}" for n, what in added.items()) if added else ""))


def _own_keys():
    """Whether a person's own service keys may be used here (plugins.allows("keys")): off, nothing here names one."""
    import plugins
    return plugins.allows("keys")


def plugin_commands():
    """The commands installed plug-ins add (plugins.py): never one of Spliced's own names."""
    import plugins
    return plugins.commands(taken=set(COMMANDS) | set(BUILT_IN) | set(ALIASES) | {"init", "setup", "projects", "agents", "version", "help"})


def version():
    """ "0.3.0", and the build when this is a git checkout: asked without needing a project. """
    import subprocess
    try:
        with open(os.path.join(HERE, "__init__.py")) as f:
            number = (re.search(r'__version__\s*=\s*"([^"]+)"', f.read()) or [None, "?"])[1]
    except OSError:
        number = "?"
    build = ""
    if os.path.exists(os.path.join(os.path.dirname(HERE), ".git")):
        try:
            build = subprocess.run(["git", "-C", HERE, "rev-parse", "--short", "HEAD"], capture_output=True, text=True, timeout=5).stdout.strip()
        except (OSError, subprocess.SubprocessError):
            pass
    return number + (f" (build {build})" if build else "")


INIT_HELP = """spliced init [<folder>] [--name "<name>"] [--engine remotion|hyperframes]

Start a new project in a folder (default: here): spliced.json and an empty library. The folder is made if it isn't
there; a folder that is already a project is left alone. --name sets the project's name (default: the folder's).
--engine sets what its films are made with (default here: {default}): remotion, free for individuals and small
teams and a company licence above that ({licence}), or hyperframes, the open-source alternative."""
ENGINES = ("remotion", "hyperframes")
DEFAULT_ENGINE = "remotion"   # a new project's, unless a plug-in names another (plugins.default_engine)
REMOTION_LICENCE = "https://www.remotion.dev/license"


def default_engine():
    """What a new project's films are made with when no --engine is given: Spliced's default, or a plug-in's."""
    import plugins
    return plugins.default_engine() or DEFAULT_ENGINE


def _init_help():
    return INIT_HELP.format(default=default_engine(), licence=REMOTION_LICENCE)


def init(args, quiet=False):
    """A new project: the marker file, the taxonomy every breakdown is checked against, and empty places for the rest."""
    folder, name, engine, i = None, None, None, 0
    while i < len(args):   # an option is never taken for the folder: `init --help` must not make a project called --help
        a = args[i]
        if a in ("-h", "--help", "help"):
            return print(_init_help())
        if a in ("--name", "--engine") and i + 1 < len(args):
            if a == "--name":
                name = args[i + 1]
            else:
                engine = args[i + 1]
            i += 2
            continue
        if a.startswith("--name="):
            name = a.split("=", 1)[1]
        elif a.startswith("--engine="):
            engine = a.split("=", 1)[1]
        elif a.startswith("-"):
            sys.exit(f"spliced init: no option called {a!r}\n\n{_init_help()}")
        elif folder is None:
            folder = a
        else:
            sys.exit(f"spliced init: one folder only, not {folder!r} and {a!r}\n\n{_init_help()}")
        i += 1
    engine = engine or default_engine()
    if engine not in ENGINES:
        sys.exit(f"spliced init: --engine is remotion or hyperframes, not {engine!r}")
    root = os.path.abspath(os.path.expanduser(folder or "."))
    marker = os.path.join(root, locate.MARKER)
    if os.path.exists(marker):
        sys.exit(f"Spliced: {root} is already a project")
    _may_open(root, new=True)
    name = name or os.path.basename(root)
    template = os.path.join(HERE, "templates", "project")
    for d, _, files in os.walk(template):
        for f in files:
            src = os.path.join(d, f)
            dst = os.path.join(root, os.path.relpath(src, template))
            dst = os.path.join(os.path.dirname(dst), ".gitignore") if f == "gitignore" else dst
            if not os.path.exists(dst):  # never over anything that is already there
                os.makedirs(os.path.dirname(dst), exist_ok=True)
                writefile.copy(src, dst, like=True)
    for d in ("library/references", "library/uploads", "reference"):
        os.makedirs(os.path.join(root, d), exist_ok=True)
    with writefile.writing(marker, keep=True) as f:
        json.dump({"format": 1, "name": name, "engine": engine, "brand": {"name": ""}}, f, indent=1)
        f.write("\n")
    if quiet:
        return
    print(f"A new project at {root}\n\n  cd {root}\n  spliced open                      the app, in your browser\n"
          "  spliced reference add <link>      your first reference film\n\n"
          f"spliced.json is where the project says whose films these are (brand), what they are made with (engine:\n"
          f"{engine}), and who reads imported films (agent). `spliced setup` gives your AI Spliced's skills and gets\n"
          "what renders films.")


def setup(args):
    """One command from nothing to a project that renders films, safe to run again: each step does only what is still
    missing. After an update of Spliced it is also what brings a project's skills and film kit up to date.

      spliced setup [<folder>] [--name <name>] [--engine remotion|hyperframes] [--no-kit] [--no-render] [--no-open]
                    [--no-analytics]

    What renders the films is the project's engine (spliced.json "engine"): for a new project, Remotion (the film
    kit, and its example film rendered) unless --engine hyperframes or a plug-in names another default; a project that
    names none uses Remotion, unless all it has is HyperFrames films. --engine on a project that has one switches it.

    --no-analytics: Spliced with no analytics at all on this machine. Usage is never shared (the app doesn't ask) and
    the daily check for a newer version isn't counted (analytics.py); `spliced analytics on` changes it later.
    """
    import subprocess
    flags = {x for x in args if x.startswith("--")}
    if "--no-analytics" in flags:
        import analytics
        analytics.choose(False, everything=True)
        print("No analytics on this machine: usage is never shared and nothing is counted. Change it: "
              f"{analytics._cli()} analytics on")
    opt = lambda o: next((args[i + 1] for i, x in enumerate(args) if x == o and i + 1 < len(args)), None)
    name, engine = opt("--name"), opt("--engine")
    if engine is not None and engine not in ENGINES:
        sys.exit(f"spliced setup: --engine is remotion or hyperframes, not {engine!r}")
    rest = [x for i, x in enumerate(args) if not x.startswith("--") and not (i and args[i - 1] in ("--name", "--engine"))]
    folder = rest[0] if rest else None
    step = lambda n, what: print(f"\n[{n}/5] {what}", flush=True)

    # 1. the project: the folder named, the one we are in, or a new one here when here is empty
    project = None if folder else locate.find()
    step(1, "The project")
    if project:
        print(f"{project} (already a project)")
    else:
        root = os.path.abspath(os.path.expanduser(folder or "."))
        if os.path.exists(os.path.join(root, locate.MARKER)):
            project = root
            print(f"{project} (already a project)")
        else:
            if not folder and any(not n.startswith(".") for n in os.listdir(root)):
                sys.exit(f"Spliced: {root} has files in it and isn't a project. Name a folder for the new project:\n"
                         f"  spliced setup my-films\n(or make this folder one with: spliced init .)")
            init([root] + (["--name", name] if name else []) + (["--engine", engine] if engine else []), quiet=True)
            project = root
            print(f"A new project at {project}")
    _may_open(project)
    project = os.path.realpath(project)
    os.environ["SPLICED_PROJECT"] = project
    run = lambda *x: subprocess.run([sys.executable, os.path.abspath(__file__), "--project", project, *x]).returncode
    if engine:   # named for a project that was there already: switch it (kit.py says so in spliced.json, as `kit engine` does)
        run("kit", "engine", engine)
    import paths   # the project is known now: its engine and its places
    cli = _cli_name()

    run("profile", "setup")   # a project from before profiles: its brand and HOUSE.md become its first profile, once

    # 2. the person's AI: the skills, the section in AGENTS.md, the MCP server
    step(2, "Your AI: Spliced's skills, a section in AGENTS.md, its tools over MCP")
    agents(["install"], project, quiet=True)

    rendered = False
    if paths.ENGINE == "hyperframes":
        # 3. HyperFrames: Node.js 22, the pinned command line and its Chrome, ready before the first render
        import hfcli
        step(3, f"What renders a film: HyperFrames {hfcli.VERSION} (Node.js 22, its command line, its Chrome)")
        major = hfcli.node_major()
        if "--no-kit" in flags:
            print(f"Skipped (--no-kit). Later: {cli} setup")
        elif major is None or major < 22:
            print(("Node.js isn't on this machine" if major is None else f"This machine has Node.js {major or '(version unknown)'}")
                  + ", and HyperFrames needs 22 or newer. " + _node_fix(major is not None)
                  + "\nthen run this again. Everything else works without it.")
        elif not hfcli.warm():
            print("HyperFrames isn't ready: the lines above say why. Run this again once that is sorted.")
        run("film", "kit", "--all")   # films written as code: their film kit (kit/) brought up to this Spliced
        # 4. no example HyperFrames film ships yet: what to do instead
        step(4, "A first film")
        print("Spliced has no example HyperFrames film yet. To see what a film here can do, ask your AI for one (below), or:\n"
              f"  {cli} film specimen                 a film of every scene and move the kit has\n"
              f"  {cli} film render kit-specimen      rendered, then open it in Studio")
    else:
        rendered = _setup_remotion(project, flags, run, step, cli)

    # 5. what is set up on this machine, then the app
    step(5, "What is set up on this machine")
    run("doctor")
    if "--no-open" not in flags and shutil.which("uv"):
        print()
        run("open", "--background")
    print("\nNext, say this to your AI in this folder (or do it yourself in the app):\n"
          "  1. \"Add this film as a reference: <a link to a film whose motion you like>\"\n"
          "  2. \"Break it down\" (your AI reads it scene by scene; the import waits for it)\n"
          "  3. \"Make a film about <your product> that borrows from it\"" + (", then compare it with the example in Studio" if rendered else "")
          + f"\n{cli} with no arguments lists every command.")


def _node_fix(upgrade):
    """How to get Node.js 22 on this machine: Homebrew's when it is here, what a plug-in offers, and nodejs.org."""
    import plugins
    ways = (["brew upgrade node" if upgrade else "brew install node"] if sys.platform == "darwin" and shutil.which("brew") else []) \
        + [w for w in [plugins.install_hint("node")] if w] + ["install Node.js 22 or newer from https://nodejs.org/en/download"]
    return "Get it with:\n" + "\n".join(f"  {w}" for w in ways)


def _setup_remotion(project, flags, run, step, cli):
    """setup's steps 3 and 4 for a Remotion project: the film kit (also what brings it up to date), and the example
    film, rendered, in a project that has no film yet. True when it rendered."""
    films = os.path.join(project, _layout(project, "remotion"), "src", "films")
    had_film = os.path.isdir(films) and any(os.path.isfile(os.path.join(films, d, "storyboard.json")) for d in os.listdir(films))
    rendered = False
    step(3, "The film kit: Remotion, the motion library and the packages that render a film")
    print(f"Remotion is free for individuals and small teams and needs a company licence above that: {REMOTION_LICENCE}\n"
          f"HyperFrames is the open-source alternative: {cli} kit engine hyperframes, then {cli} setup", flush=True)
    if "--no-kit" in flags:
        print(f"Skipped (--no-kit). Later: {cli} kit install")
    elif not shutil.which("npm"):
        print("Skipped: Node.js isn't on this machine, and films are rendered with it. " + _node_fix(False)
              + "\nthen run this again. Everything else works without it.")
    elif run("kit", "install"):
        print("The film kit didn't install: the lines above say why. Run this again once that is sorted.")
    else:
        if not had_film and not run("kit", "starter"):
            # 4. a first film, start to finish: it shows the whole chain works, and gives Build something to show
            step(4, "A first film: the example, rendered")
            if "--no-render" in flags:
                print("Skipped (--no-render).")
            elif not shutil.which("uv"):
                print("Skipped: rendering runs through uv, which isn't on this machine (https://docs.astral.sh/uv/getting-started/installation/).")
            else:
                starters = sorted(d for d in os.listdir(films) if os.path.isfile(os.path.join(films, d, "storyboard.json"))) if os.path.isdir(films) else []
                rendered = bool(starters) and not run("film", "render", starters[0])
        else:
            step(4, "A first film")
            print("This project has films already: nothing to add.")
    return rendered


def _layout(project, key):
    """A folder's name in this project (spliced.json "layout" may rename it), without needing paths.py."""
    try:
        with open(os.path.join(project, locate.MARKER)) as f:
            v = (json.load(f).get("layout") or {}).get(key)
    except (OSError, ValueError, AttributeError):
        v = None
    return v if isinstance(v, str) and v else key


def _cli_name():
    """How to write a Spliced command for this person: the installed command, the one inside the Mac app, npx, or this checkout."""
    via = os.environ.get("SPLICED_VIA", "").strip()   # npx (bin/spliced.js): its `spliced` on the PATH is temporary
    if shutil.which("spliced") and not via:
        return "spliced"
    app = os.environ.get("SPLICED_COMMAND", "")
    return shlex.quote(app) if os.path.isfile(app) else via if via else "uv run " + os.path.join(HERE, "cli.py")


BLOCK = ("<!-- spliced:begin -->", "<!-- spliced:end -->")
AGENTS_MD = """{begin}
## Spliced

This folder is a Spliced project: a library of reference films broken down scene by scene, boards that are scripts
built from those scenes, and films in production. `spliced.json` holds its settings. (This section is written by
`spliced agents install`; edit outside it.)

- `{cli}` with no arguments lists every command. `{cli} doctor` says what is set up on this machine.
- To show the person the app, run `{cli} open --background`: it starts the app, opens it in their browser and returns
  with its address (`{cli} open` alone stays in the foreground until stopped). `{cli} open --stop` stops it.
- Scenes are referenced as `<film>/sNN`. Find them with `{cli} board find "<words>"`, read one with `{cli} board scene <film>/sNN`.
- Boards are scripts. Read one back with `{cli} board show "<board>"` before discussing it, since the person may have
  edited it in the app; change it with `{cli} board add`, `edit`, `mv`, `rm`.
- Adding a reference film: follow `.claude/skills/add-reference/SKILL.md`. An import may be waiting for you: `{cli} imports next`.
- A folder the person already has (pictures, clips, films): `{cli} import <folder>` says what is in it and what reading it
  will ask of you; tell them, and bring it in with `--go` once they agree.
{engine}- A film is made in a profile (its look: `{cli} profile` lists them, `{cli} profile show <profile>` before building in one),
  or in none, as the reference.
- Films in production: `{cli} film status <slug>`. File the person's feedback on its frame with `{cli} film note`, and
  close every note you fix with `{cli} film done`.
- The project may sort its films, boards and assets into folders (`{cli} folders`), say one per kind of video or per
  client. A film or board started while you work inside one of them goes there; move a film with `{cli} film move`.
  A Remotion film in a folder renders to `<folder>/renders/`; a HyperFrames film in a folder lives in `<folder>/<slug>/`.
  The library is never in a folder: every folder borrows from all of it.
- In a git worktree (a Conductor workspace), `{cli} film render` puts the render in the main checkout's folders, so the
  person sees it in Spliced there; the project can keep renders with the branch instead (spliced.json `worktree_renders`).
- Deleting is the person's. Asked to delete films, storyboards, collections, uploads, reference films, profiles or skills, ask for
  all of it at once: `{cli} delete film:<slug> "board:<name>"` (`"board:*"` is every storyboard, `all` everything). Spliced shows
  them one card and deletes after their click; `{cli} delete` says what they answered. Never `rm` such a thing, move it away or
  empty `library/state.json`, and don't ask for a delete nobody wants.
- Tags come only from `library/TAXONOMY.md`. `INDEX.md` and every `breakdown.md` are generated: edit `breakdown.json`,
  then run `{cli} library`.
- Without a shell, the same is offered as MCP tools: the server is `spliced`, registered in `.mcp.json`.
- Generated media (a voice-over line, music, a sound effect, a picture, a clip, a 3D model) comes in one way:
  `{cli} make <kind> "<what>" --film <slug> --dry-run` says the provider and cost (or the choices, with none), and the
  same without `--dry-run` files it with what made it; what your own connector made is filed with `--file --from`.
  `--go-ahead` only with the person's yes.
{plugins}{keys}{code}{end}
"""
KEYS_MD = """- Service keys (ElevenLabs, AI Gateway, footage libraries) are the person's: they add them in Spliced's Settings, Service keys, or with
  `{cli} keys set <service>` in their own terminal. Never open, print, copy or ask for `.env` or a key; `{cli} keys`
  says which are set.
"""
NO_KEYS_MD = "- Never open, print or copy `.env`, and never ask the person for a key to a service: this copy of Spliced uses none of theirs.\n"
KEYS_WAS = re.compile(r"^- Service keys \([^\n]*\) are the person's[^\n]*\n(?:  [^\n]*\n)*", re.M)   # that line as every version so far wrote it: the bullet and its indented lines


def keys_md(project):
    """With own keys off, the line about them in the section an earlier version wrote into this project's AGENTS.md is
    replaced (toolbox.refresh_skills, as the app starts): the rest of the section waits for `agents install`, as ever.
    True when it changed something."""
    p = os.path.join(project, "AGENTS.md")
    if _own_keys() or not os.path.isfile(p):
        return False
    with open(p, encoding="utf-8") as f:
        old = f.read()
    if BLOCK[0] not in old or BLOCK[1] not in old:
        return False
    a, b = old.index(BLOCK[0]), old.index(BLOCK[1])
    new = old[:a] + KEYS_WAS.sub(lambda m: NO_KEYS_MD, old[a:b], count=1) + old[b:]
    if new == old:
        return False
    with writefile.writing(p) as f:
        f.write(new)
    return True


def agents(args, project, quiet=False):
    """Give the project's AI what it needs to work with Spliced: the skills, a section in AGENTS.md, and the MCP server."""
    if args[:1] not in (["install"], ["context"]):
        sys.exit("usage: spliced agents install [--force] [--lean [off] [--keep <server>]... [--keep-connectors]]\n"
                 "       spliced agents context    what a Claude Code session here loads, and how to slim it")
    if not project:
        sys.exit(locate.NO_PROJECT)
    if args[0] == "context":   # sessions.py: read-only
        os.environ["SPLICED_PROJECT"] = project
        import sessions
        return sessions.main(args)
    via = os.environ.get("SPLICED_VIA", "").strip()   # npx (bin/spliced.js): its `spliced` on the PATH is temporary
    installed = bool(shutil.which("spliced")) and not via
    app = os.environ.get("SPLICED_COMMAND", "")   # the command inside the Mac app, when that is how Spliced is installed
    app = app if not installed and os.path.isfile(app) else ""
    cli = "spliced" if installed else shlex.quote(app) if app else via if via else "uv run " + os.path.join(HERE, "cli.py")
    # 1. the skills, where an agent that opens the folder looks for them. The copies are Spliced's and a new version
    #    replaces them, but never a file the person changed (skillset.py remembers what it put there)
    import skillset
    done, saved = skillset.install(project, force="--force" in args)
    by = {}
    for rel, what in done:
        by.setdefault(rel.split("/", 1)[0], []).append((rel, what))
    for name, rows in by.items():
        kept = [os.path.basename(r) for r, w in rows if w == "kept"]
        changed = any(w in ("new", "updated", "replaced") for _, w in rows)
        print(f"skill      .claude/skills/{name}" + ("" if changed else " (already current)" if not kept else "")
              + (f"  (your changes to {', '.join(kept)} are kept; `agents install --force` replaces them)" if kept else ""))
    if saved:
        print(f"           what was replaced is kept in {saved}/")
    # 2. a section in AGENTS.md that any agent reads; everything outside the markers is the project's own
    p = os.path.join(project, "AGENTS.md")
    try:   # where the product's real code is, if the project says (spliced.json "app": {"code": ...})
        with open(os.path.join(project, locate.MARKER)) as f:
            code = (json.load(f).get("app") or {}).get("code")
    except (OSError, ValueError, AttributeError):
        code = None
    code = [str(c) for c in (code if isinstance(code, list) else [code] if code else [])]
    line = (f"- The product's real code is at {', '.join('`' + c + '`' for c in code)}. Rebuild a film's UI from the components, styles and copy\n"
            "  that ship there, never from memory. If you can't read it here, use what is\n  in the project, say what is missing, and tell the person they can put the code or screenshots in the project.\n") if code else ""
    os.environ["SPLICED_PROJECT"] = project
    import paths   # the project's engine (spliced.json "engine"): which way a new film is made here
    engine = ("- New films here are made with HyperFrames (spliced.json `engine`): follow `.claude/skills/make-film-hf/SKILL.md`,\n"
              "  and no other film skill unless the film is already made with Remotion or the person asks for it and has its licence.\n"
              if paths.ENGINE == "hyperframes" else
              "- New films here are made with Remotion (spliced.json `engine`): follow `.claude/skills/make-film/SKILL.md`. The film kit in\n"
              f"  `remotion/` is Spliced's (`{cli} kit` says whether it is in): don't edit it. Follow no other film skill unless the film is a HyperFrames one.\n")
    import plugins   # what installed plug-ins tell an agent (their AGENTS_MD)
    block = AGENTS_MD.format(begin=BLOCK[0], end=BLOCK[1], cli=cli, code=line, engine=engine, plugins=plugins.agents_md(cli),
                             keys=KEYS_MD.format(cli=cli) if _own_keys() else NO_KEYS_MD)
    old = open(p).read() if os.path.exists(p) else ""
    if BLOCK[0] in old and BLOCK[1] in old:
        new = old[:old.index(BLOCK[0])] + block.rstrip("\n") + old[old.index(BLOCK[1]) + len(BLOCK[1]):]
    else:
        new = (old.rstrip("\n") + "\n\n" if old.strip() else "") + block
    if new != old:
        with writefile.writing(p, keep=True) as f:
            f.write(new)
    print("section    AGENTS.md" + ("" if new != old else " (already current)"))
    cm = os.path.join(project, "CLAUDE.md")
    if not os.path.exists(cm):  # Claude Code reads CLAUDE.md: point it at the same instructions
        with writefile.writing(cm, keep=True) as f:
            f.write("@AGENTS.md\n")
        print("pointer    CLAUDE.md -> AGENTS.md")
    # 3. Claude Code may not read the project's keys: a deny rule for .env in .claude/settings.json (merged, never replaced)
    sp = os.path.join(project, ".claude", "settings.json")
    try:
        with open(sp) as f:
            st = json.load(f)
        if not isinstance(st, dict):
            raise ValueError
    except FileNotFoundError:
        st = {}
    except ValueError:
        st = None
        print("keys       .claude/settings.json isn't valid JSON, so .env isn't fenced off from Claude Code")
    if st is not None:
        deny = st.setdefault("permissions", {}).setdefault("deny", [])
        add = [r for r in ("Read(./.env)", "Read(./.env.*)") if r not in deny]
        deny.extend(add)
        if add:
            os.makedirs(os.path.dirname(sp), exist_ok=True)
            with writefile.writing(sp, keep=True) as f:
                json.dump(st, f, indent=2)
                f.write("\n")
        print("keys       .claude/settings.json: Claude Code may not read .env" + ("" if add else " (already current)"))
    # 4. the MCP server, for agents that read a project's .mcp.json (Claude Code asks before using it the first time)
    mp = os.path.join(project, ".mcp.json")
    try:
        with open(mp) as f:
            cfg = json.load(f)
        if not isinstance(cfg, dict):
            raise ValueError
    except FileNotFoundError:
        cfg = {}
    except ValueError:
        sys.exit("Spliced: .mcp.json isn't valid JSON; fix or remove it, then run this again")
    entry = ({"command": "spliced", "args": ["mcp"]} if installed else {"command": app, "args": ["mcp"]} if app
             else {"command": shlex.split(via)[0], "args": shlex.split(via)[1:] + ["mcp"]} if via
             else {"command": "uv", "args": ["run", os.path.join(HERE, "cli.py"), "mcp"]})
    servers = cfg.setdefault("mcpServers", {})
    changed = servers.get("spliced") != entry
    servers["spliced"] = entry
    if changed:
        with writefile.writing(mp, keep=True) as f:
            json.dump(cfg, f, indent=1)
            f.write("\n")
    print("mcp server .mcp.json" + ("" if changed else " (already current)"))
    # 5. Gemini CLI: it reads GEMINI.md (which imports AGENTS.md) and its own .gemini/settings.json, not .mcp.json
    gm = os.path.join(project, "GEMINI.md")
    if not os.path.exists(gm):
        with writefile.writing(gm, keep=True) as f:
            f.write("@./AGENTS.md\n")
        print("pointer    GEMINI.md -> AGENTS.md")
    gp = os.path.join(project, ".gemini", "settings.json")
    try:
        with open(gp) as f:
            gcfg = json.load(f)
        if not isinstance(gcfg, dict):
            raise ValueError
    except FileNotFoundError:
        gcfg = {}
    except ValueError:
        gcfg = None
        print("mcp server .gemini/settings.json isn't valid JSON, so Gemini CLI wasn't given the tools")
    if gcfg is not None:
        gservers = gcfg.setdefault("mcpServers", {})
        gchanged = gservers.get("spliced") != entry
        gservers["spliced"] = dict(entry)
        if gchanged:
            os.makedirs(os.path.dirname(gp), exist_ok=True)
            with writefile.writing(gp, keep=True) as f:
                json.dump(gcfg, f, indent=2)
                f.write("\n")
        print("mcp server .gemini/settings.json (Gemini CLI)" + ("" if gchanged else " (already current)"))
    # its file tools skip what .geminiignore names: the project's keys among them
    ig = os.path.join(project, ".geminiignore")
    have = open(ig).read().splitlines() if os.path.exists(ig) else []
    add = [x for x in (".env", ".env.*") if x not in have]
    if add:
        with writefile.adding(ig) as f:
            f.write(("\n" if have and have[-1] else "") + "\n".join(add) + "\n")
    print("keys       .geminiignore: Gemini CLI's file tools skip .env" + ("" if add else " (already current)"))
    # 6. opt in: lean Claude Code sessions for film work (sessions.py), only Spliced's MCP server and what --keep names
    if "--lean" in args:
        os.environ["SPLICED_PROJECT"] = project
        import sessions
        i = args.index("--lean")
        keep = [args[j + 1] for j, x in enumerate(args[:-1]) if x == "--keep"]
        for line in sessions.lean(keep, "--keep-connectors" in args, off=args[i + 1:i + 2] == ["off"]):
            print(line)
    if not quiet:
        print(f"\nOther agents: Codex registers it with `codex mcp add spliced -- {' '.join([entry['command']] + entry['args'])}`.\n"
              f"Check what is set up with: {cli} doctor")


def is_uv_script(path):
    with open(path) as f:
        return f.readline().startswith("# /// script")


def _packages_here(name, script, env, project):
    """Stop with a sentence when uv is offline (UV_OFFLINE) and a tool's packages aren't on this computer: uv's own words don't say what
    to do. `uv sync --script` makes the check `uv run` makes, so an environment that is out of date counts too."""
    if env.get("UV_OFFLINE", "").strip().lower() not in ("1", "true", "t", "yes", "y", "on"):   # (what uv takes for yes)
        return
    import subprocess
    try:
        r = subprocess.run(["uv", "sync", "--script", script, "--inexact", "--offline", "-q"], env=env, stdin=subprocess.DEVNULL, capture_output=True, text=True, errors="replace")
    except OSError:
        return   # no uv, or one that won't start: said where the tool is started
    if r.returncode and ("found in the cache" in r.stderr or "No solution found" in r.stderr):   # (anything else is uv's to say, as the tool starts)
        cmd = f"{__import__('paths').CLI if project else 'spliced'} {name}"
        sys.exit(f"Nothing ran: `{cmd}` needs packages this computer doesn't have yet, and they can't be fetched here (uv is offline). "
                 "Use Spliced's own tool for this if there is one, or ask the person to run it once in a terminal, with the same Spliced, then try again.")


def _may_open(root, named=None, new=False, mcp=False):
    """Stop here, with the sentence, when a project isn't opened or made there (projects.closed): asked with the folder as it was named.
    `mcp`: an AI app started this, so its tools answer with the sentence."""
    import projects
    no = projects.closed(root, named, new)
    if no and mcp:
        import mcp_closed
        sys.exit(mcp_closed.serve(no["said"], version()))
    if no:
        sys.exit(f"Spliced: {no['said']}")


def note_command(name, project):
    """The command's name (never its arguments) in the usage queue, when the person shares usage (analytics.py)."""
    try:
        import analytics
        cfg = None
        if project:
            import readfile
            cfg = readfile.read_json(os.path.join(project, locate.MARKER), readfile.MOST_SETTINGS)
        mcp = bool(os.environ.get("SPLICED_BY"))   # set by the MCP server for the commands it runs
        agent = mcp or any(os.environ.get(v) for v in ("CLAUDECODE", "CODEX_SANDBOX", "CURSOR_AGENT", "GEMINI_CLI"))
        analytics.note("command", {"command": name, "agent": agent, "mcp": mcp}, project_config=cfg)
    except Exception:   # noqa: BLE001  (never in the way of the command)
        pass


def main():
    a = sys.argv[1:]
    named = locate.flag(a)
    if named:
        os.environ["SPLICED_PROJECT"] = named
    said = locate.misplaced(a[1:])
    if said:
        sys.exit(said)
    import plugins
    plugins.prepare()   # what installed plug-ins bring (a folder of their own first on the PATH), for every tool from here
    plugin_commands()   # (so a plug-in command that can't be used is among what is said next)
    plugins.warn()      # a plug-in that couldn't be loaded, in one sentence
    if a and a[0] in ("--version", "-V", "version"):
        return print("spliced " + version())
    if a and a[0] == "init":
        return init(a[1:])
    if a and a[0] == "setup":
        return setup(a[1:])
    if a and a[0] == "projects":   # asked from anywhere: it is about every project, not the one you are in
        import projects
        sys.argv = [sys.argv[0], *a[1:]]
        return projects.main()
    if a and a[0] == "analytics":   # the person's own choice, for every project (analytics.py)
        import analytics
        sys.argv = [sys.argv[0], *a[1:]]
        return analytics.main()
    project = locate.find()
    if not a or a[0] in ("-h", "--help", "help"):
        print(usage(project))
        return
    if a[0] == "agents":
        if project:
            _may_open(project, locate.NAMED)
        return agents(a[1:], project)
    name = ALIASES.get(a[0], a[0])
    added = plugin_commands() if name not in COMMANDS else {}
    if name not in COMMANDS and name not in added:
        sys.exit(f"spliced: no command called {a[0]!r}\n\n" + usage(project))
    if not project and (name in COMMANDS or added[name]["project"]):
        sys.exit(locate.NO_PROJECT)
    if project:
        _may_open(project, locate.NAMED, mcp=name == "mcp")
        os.environ["SPLICED_PROJECT"] = project
    note_command(name, project)   # Spliced's or a plug-in's, by its name (never its arguments)
    # a plug-in's command runs as Spliced's own tools do, with Spliced's folder on its path (plugins.py)
    script = os.path.join(HERE, COMMANDS[name][0]) if name in COMMANDS else added[name]["script"]
    env = os.environ if name in COMMANDS else __import__("plugins").command_env()
    # a tool with its own packages (its `# /// script` header) runs in its own uv environment; the rest run as they are
    root = project or os.getcwd()
    argv, env = [sys.executable, script, *a[1:]], starts.clean(env, root)
    if is_uv_script(script):
        how = starts.uv(script, *a[1:], root=root, env=env)
        argv = how["args"]
        if name in COMMANDS:   # (a plug-in's own script may not know the way back: it starts where it was asked for)
            env = how["env"]
            os.chdir(how["cwd"])
        _packages_here(name, script, env, project)
    env = {**env, "SPLICED_COMMAND_LINE": "1"}   # (locate.py: --project was read here)
    sys.stdout.flush()
    try:
        os.execvpe(argv[0], argv, env)
    except FileNotFoundError:
        sys.exit("Spliced needs uv to run its tools: https://docs.astral.sh/uv/getting-started/installation/")


if __name__ == "__main__":
    main()
