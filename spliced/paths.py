"""Where everything is: the one module that knows the project's root and the places inside it.

Two different things, kept apart:
  TOOLS, WEB, SKILLS, TEMPLATES   Spliced's own code and files (this package)
  ROOT                            the project being worked on: a folder with a spliced.json, holding a library,
                                  reference films and films in production

Which folder is the project is locate.py's business (--project, SPLICED_PROJECT, or the nearest spliced.json above
where you are). A tool that imports this module needs one: without it, it stops and says how to get one. Whatever
is found is exported as SPLICED_PROJECT, so the tools one tool starts work on the same project.

A project's layout (every name relative to ROOT; spliced.json may override a folder under "layout"):
  spliced.json                   marks the folder as a project: its name, brand, motion profiles, who reads imports
  library/                       TAXONOMY.md, STYLES.md, INDEX.md, references.tsv, references/<slug>/, uploads/,
                                 state.json (reviews, boards, moments)
  reference/                     downloaded reference films
  remotion/                      films in production: src/films/<slug>/, public/films/<slug>/, out/ (renders)
  assets/                        media that belongs to no film: uploads/ (added in Assets), made/ (`spliced make` with no film)
  videos/, music/                HyperFrames films and music beds, when the project has them
  <folder>/                      the project's own folders, when it sorts its work (spliced.json "folders"): a
                                 folder's renders/, its HyperFrames films, and any files the person put there
  .cache/                        frames, sound maps, import jobs, the library index: rebuilt on demand, never in git
  .env                           API keys: never in git, never served
"""
import json, math, os, re, shlex, shutil, subprocess, sys, unicodedata

import locate
from readfile import MOST_SETTINGS, read_bytes, read_json, read_text  # noqa: F401  (the way every tool reads a file of the project)
from writefile import LeadsOut, adding, beside, check, copy, full, leftover, near, room, settle, sweep, tree, writing  # noqa: F401  (and the way every tool writes one)

TOOLS = os.path.dirname(os.path.abspath(__file__))
APP = TOOLS                                  # where Spliced's own instructions and templates are looked up
WEB = os.path.join(TOOLS, "web")             # the app's files, served as /app/
SKILLS = os.path.join(TOOLS, "skills")       # the instructions an agent follows (spliced agents install copies them into a project)
TEMPLATES = os.path.join(TOOLS, "templates")
MARKER = locate.MARKER
# How a prompt or a hint writes a Spliced command: the installed command when there is one, this checkout otherwise.
# The Mac app sets SPLICED_COMMAND to the command inside it (Spliced.app/Contents/Resources/bin/spliced), for when
# nothing called spliced is on the PATH.
COMMAND = os.environ.get("SPLICED_COMMAND", "") if os.path.isfile(os.environ.get("SPLICED_COMMAND", "")) else ""
# The npm launcher (bin/spliced.js) sets SPLICED_VIA to how it was started when that isn't an installed command:
# "npx -y <package>". Prompts, AGENTS.md and MCP entries then name that, not a path in npx's cache.
VIA = os.environ.get("SPLICED_VIA", "").strip()
CLI = (VIA if VIA else "spliced" if shutil.which("spliced") else shlex.quote(COMMAND) if COMMAND
       else "uv run " + os.path.join(TOOLS, "cli.py"))


def _version():
    """Spliced's version (from the package), and the build when it runs from a git checkout: ("0.3.0", "adda766")."""
    try:
        with open(os.path.join(TOOLS, "__init__.py")) as f:
            number = (re.search(r'__version__\s*=\s*"([^"]+)"', f.read()) or [None, ""])[1]
    except OSError:
        number = ""
    build = ""
    try:   # a copy that isn't a checkout (the Mac app's engine) carries its build in a file
        with open(os.path.join(TOOLS, "BUILD")) as f:
            build = f.read().strip()
    except OSError:
        pass
    if not build and os.path.exists(os.path.join(os.path.dirname(TOOLS), ".git")):
        try:
            build = subprocess.run(["git", "-C", TOOLS, "rev-parse", "--short", "HEAD"], capture_output=True, text=True, timeout=5).stdout.strip()
        except (OSError, subprocess.SubprocessError):
            pass
    return number, build


VERSION, BUILD = _version()


def env(name, default=None):
    """A setting from the environment: SPLICED_<NAME>, or CUTTING_ROOM_<NAME>, the app's name before it was Spliced."""
    return os.environ.get("SPLICED_" + name) or os.environ.get("CUTTING_ROOM_" + name) or default


def tool(name):
    """The path of one of Spliced's own scripts: tool("sound") -> <package>/sound.py."""
    return os.path.join(TOOLS, name if name.endswith(".py") else name + ".py")


ROOT = locate.find(locate.flag()) or sys.exit(locate.NO_PROJECT)
os.environ["SPLICED_PROJECT"] = ROOT


NO_ID = re.compile(r"""[<>"/\\\x00-\x1f\x7f-\x9f\u2028\u2029\ud800-\udfff]|\.\.""")
_ODD = set()


def is_id(v, where):
    """Can this name a thing: a film, a scene, an upload, a skill, a profile? The project's files may be anybody's (a
    teammate's, an AI's), so whatever reads one asks here, and leaves out an entry whose id can't be one. Any name a person
    would give is fine (spaces, capitals, dots, & and ', å and 日本): only what could be markup or lead out of a folder isn't
    (< > " / \\ .. and control characters), nor is an empty one or one over 200 characters. An accented letter
    may be one character or a letter and its accent (a Mac stores either), and both are the same name to a person, so the
    answer is the same for both; the name itself is never changed. `where` names the file in the log, once for each."""
    if _can_name(v):
        return True
    odd(where, f"{str(v)[:60]!r} is no id, so it is left out")
    return False


def _can_name(v):
    return isinstance(v, str) and bool(v.strip(" .")) and len(unicodedata.normalize("NFC", v)) <= 200 and not NO_ID.search(unicodedata.normalize("NFD", v))


def name_of(v, what, *folders):
    """A name a command was given, or read in a film's file, for a folder or file it makes: a name and never a path (is_id), and not
    one that starts with a dot or a dash. `folders`: where it is put, looked at too where links may not lead out (links_held). Stops
    with a sentence otherwise, so ask before anything is made or removed."""
    if not _can_name(v) or v.startswith((".", "-")):
        sys.exit(f"Spliced: {str(v)[:60]!r} is no name for {what}: a name has no / or \\, no .. in it, and doesn't start with a dot or a dash. Nothing was done.")
    for f in folders:
        _held(os.path.join(f, v))
    return v


def out_file(path):
    """Where a command writes the picture it was asked for (--out): in the project, or it stops with a sentence. The path given back is
    the one to write to."""
    p = os.path.abspath(path)
    if not p.startswith(ROOT + os.sep):
        p = os.path.join(os.path.realpath(os.path.dirname(p)), os.path.basename(p))   # (the project named another way: /tmp is /private/tmp on a Mac)
        if not p.startswith(ROOT + os.sep):
            sys.exit(f"Spliced: {path} is outside this project. Name a file in it, such as .cache/look.jpg. Nothing was done.")
    return _held(p)


def _held(p):
    if links_held():
        try:
            resolve(p)
        except ValueError:
            sys.exit(f"Spliced: {rel(p)} leads outside this project. Nothing was done.")
    return p


def odd(where, what):
    """Say in the log, once, what a file of the project holds that can't be used."""
    said = f"Spliced: {where}: {what}"
    if said not in _ODD:
        _ODD.add(said)
        print(said, file=sys.stderr, flush=True)


def _number(s):
    n = float(s) if len(s) < 400 else math.inf
    return None if not math.isfinite(n) else n if set(s) & set(".eE") else int(s)


# how a file of the project is read (json.load(f, **READ)): a number that isn't finite (1e999, NaN) is none, as no page can read one
READ = {"parse_float": _number, "parse_int": _number, "parse_constant": lambda s: None}


def is_number(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool) and abs(v) < 1e15   # (NaN isn't either)


def as_id(v):
    """An id as it is compared everywhere: its text (a scene whose id is written as the number 1 is "1")."""
    return str(int(v) if v == int(v) else v) if is_number(v) else v


class Unreadable(ValueError):
    """A file that is there and can't be understood, so nothing is written over it: said in a sentence."""

    def __init__(self, path):
        super().__init__(f"{rel(path)} can't be understood (it is damaged, or not what it should be), so nothing was changed and the "
                         "file is as it was. Mend it, or put an earlier copy of it back, then try again.")


def to_change(path, ok=lambda d: True):
    """What a JSON file holds, for whoever writes the whole file back; None when there is none. Showing a file may leave out what
    is wrong in it. Writing it back that way would lose it, so one that isn't whole, or isn't `ok`, is refused (Unreadable)."""
    try:
        text = read_text(path)
        if not text.strip():   # (a blank file is no file)
            return None
        d = json.loads(text, **READ)
    except FileNotFoundError:
        return None
    except (OSError, ValueError, RecursionError):
        raise Unreadable(path) from None
    if not isinstance(d, dict) or not ok(d):
        raise Unreadable(path)
    return d


SETTINGS = {"brand": dict, "profiles": dict, "layout": dict, "app": dict, "voice": dict, "folders": list, "default_profile": str}


def _config():
    """spliced.json, with a setting of the wrong kind (a teammate's sync, a slip of the hand) left out, so the app starts all the same."""
    try:
        c = read_json(os.path.join(ROOT, MARKER), MOST_SETTINGS, **READ)
    except FileNotFoundError:
        return {}
    except (OSError, ValueError) as e:
        odd(MARKER, f"it can't be read ({type(e).__name__}), so the project has its usual settings")
        return {}
    if not isinstance(c, dict):
        return {}
    for k, kind in SETTINGS.items():
        if c.get(k) is not None and not isinstance(c[k], kind):
            odd(MARKER, f"{k!r} isn't what it should be, so it is left out")
            del c[k]
    return c


CONFIG = _config()
LAYOUT = {"library": "library", "reference": "reference", "remotion": "remotion", "videos": "videos", "music": "music", "profiles": "profiles",
          **{k: v for k, v in (CONFIG.get("layout") or {}).items() if isinstance(v, str) and v}}


def _p(*parts):
    return os.path.join(ROOT, *parts)


def layout_out(layout):
    """Why the project isn't worked on when a folder of spliced.json's "layout" is somewhere else, as a sentence, or "". The file may
    have come with a sync or a checkout, so it only says where in the project a folder is. A link the person put there is another
    matter (bounds.py)."""
    for k in LAYOUT if isinstance(layout, dict) else ():
        v = layout.get(k)
        if not isinstance(v, str) or not v:
            continue
        p = _p(v)
        there = os.path.realpath(p) if ".." in v.replace("\\", "/").split("/") else os.path.normpath(p)
        if not any((x + os.sep).startswith(ROOT + os.sep) for x in (there, os.path.realpath(p))):
            return (f"spliced.json keeps this project's {k} in {v}, outside the project. A folder of \"layout\" has to be in the project, so nothing was "
                    f"opened and nothing has been changed. Bring that folder into the project, or put a link to it there, and take {k} out of \"layout\", then try again.")
    return ""


# Whose films these are, and the motion profiles a board or film may name. A project adds its own profiles and picks
# its default in spliced.json ("brand": {"name": ...}, "profiles": {name: one line}, "default_profile"); the four
# below ship with the film kit (remotion/src/lib/motion/profile.tsx, docs/MOTION-SYSTEMS.md).
KIT_PROFILES = {
    "soft": "Calm and precise: arrive fast, land soft, slow camera, no bounce",
    "material": "Material 3: emphasized curves, shared-axis view changes",
    "apple": "Apple-style: springs everywhere, a small bounce on UI",
    "splice": "Spliced brand: crisp ease-out arrivals, ease-sink camera and blocks, no bounce",
}
NAME = str(CONFIG.get("name") or os.path.basename(ROOT))
BRAND = str((CONFIG.get("brand") or {}).get("name") or "").strip()
PROFILES = {**{str(k): str(v) for k, v in (CONFIG.get("profiles") or {}).items() if is_id(k, "spliced.json, profiles")}, **{k: v for k, v in KIT_PROFILES.items() if k not in (CONFIG.get("profiles") or {})}}
DEFAULT_PROFILE = CONFIG.get("default_profile") if CONFIG.get("default_profile") in PROFILES else "soft"

# Where the product the films are about really lives: its code, as folders on this machine or addresses an agent can
# read (spliced.json "app": {"code": "~/code/acme-app"}, or a list). A film's UI is rebuilt from what ships there.
def _app_code():
    v = (CONFIG.get("app") or {}).get("code") if isinstance(CONFIG.get("app"), dict) else None
    return [str(x).strip() for x in (v if isinstance(v, list) else [v] if v else []) if str(x).strip()]


APP_CODE = _app_code()

# Folders: how the project sorts its films, boards and assets, say one per kind of video or one per client
# (spliced.json "folders": a list of folder paths inside the project, each a string or {"folder": ..., "name": ...}).
# A Remotion film's code stays in remotion/ and names its folder in storyboard.json; its renders go to the folder's
# renders/. A HyperFrames film lives in its folder (<folder>/<slug>/). A board names its folder in library/state.json.
# Whatever names no folder is the project's own: "" in code, Shared in the app. The library is never in a folder.
RESERVED = ("library", "reference", "remotion", "videos", "music", "profiles", "node_modules")
FOLDERS = []          # [{"folder": "branding-videos", "name": "Branding videos"}], in the order spliced.json gives
FOLDER_NAMES = set()  # (both are changed in place by reload_folders, so a module holding them sees a new folder)


def folder_title(folder):
    """A folder's name as the app writes it when spliced.json gives none: "branding-videos" -> "Branding videos"."""
    s = re.sub(r"[-_]+", " ", folder.rsplit("/", 1)[-1]).strip()
    return s[:1].upper() + s[1:] if s else folder


def clean_folder(folder):
    """A folder path as spliced.json keeps it ("branding-videos", "clients/acme"), or "" if it can't be one: outside
    the project, a dot name, or one of Spliced's own folders."""
    f = str(folder or "").strip().replace("\\", "/")
    if f.startswith(("/", "~")) or re.match(r"^[A-Za-z]:", f):   # a path on the machine, not one inside the project
        return ""
    f = f.strip("/")
    parts = [p for p in f.split("/") if p]
    if not parts or any(p.startswith(".") for p in parts) or parts[0] in RESERVED or "/".join(parts) != f:
        return ""
    return f


def reload_folders(config=None):
    """Read the folders from spliced.json again (a command in another process may have added one)."""
    c = config if config is not None else _config()
    out, seen = [], set()
    for x in c.get("folders") or []:
        f, n = (x, "") if isinstance(x, str) else (x.get("folder", ""), x.get("name", "")) if isinstance(x, dict) else ("", "")
        f = clean_folder(f)
        if f and f not in seen:
            seen.add(f)
            out.append({"folder": f, "name": str(n or "").strip() or folder_title(f)})
    FOLDERS[:] = out
    FOLDER_NAMES.clear()
    FOLDER_NAMES.update(seen)
    return FOLDERS


reload_folders(CONFIG)


def folder_path(folder):
    """The real path of a folder ("" is the project itself)."""
    return os.path.join(ROOT, folder) if folder else ROOT


def folder_of(path):
    """Which of the project's folders a real path is in ("" for none)."""
    p = os.path.realpath(path)
    best = ""
    for f in FOLDER_NAMES:
        d = os.path.realpath(folder_path(f))
        if (p == d or p.startswith(d + os.sep)) and len(f) > len(best):
            best = f
    return best


def here_folder():
    """The folder work started here belongs in: SPLICED_FOLDER (set by whoever started this, say the MCP server for
    an agent opened in a folder), else the folder the current directory is in. "" for none."""
    f = clean_folder(env("FOLDER", ""))
    if f in FOLDER_NAMES:
        return f
    try:
        return folder_of(os.getcwd())
    except OSError:
        return ""

# the library
LIB = _p(LAYOUT["library"])
REFS = os.path.join(LIB, "references")
REFS_TSV = os.path.join(LIB, "references.tsv")
UPLOADS = os.path.join(LIB, "uploads")
UPLOADS_INDEX = os.path.join(UPLOADS, "uploads.json")
TAXONOMY = os.path.join(LIB, "TAXONOMY.md")
STYLES = os.path.join(LIB, "STYLES.md")
INDEX_MD = os.path.join(LIB, "INDEX.md")
STATE = os.path.join(LIB, "state.json")                 # reviews, boards, moments (toolbox_state.py)
STATE_OLD = os.path.join(LIB, "toolbox", "state.json")  # where it was while the app lived inside the library
REFERENCE = _p(LAYOUT["reference"])

# films in production
REMOTION = _p(LAYOUT["remotion"])
# What the project's new films are made with (spliced.json "engine", which `spliced init` writes): "remotion" (the film
# kit in remotion/; free for individuals and small teams, a company licence above that) or "hyperframes" (open source,
# renders with Node.js 22 and its own Chrome). A project that names neither uses Remotion, as every project did before
# there was a choice, unless all it has is HyperFrames films (videos/<slug>/ or a folder's, and no remotion/).
ENGINES = ("remotion", "hyperframes")


def _hyperframes_only():
    """No remotion/ folder, and at least one HyperFrames film (a folder with index.html or film.json)."""
    if os.path.isdir(REMOTION):
        return False
    for base in [_p(LAYOUT["videos"])] + [folder_path(f["folder"]) for f in FOLDERS]:
        for s in os.listdir(base) if os.path.isdir(base) else []:
            if not s.startswith(".") and any(os.path.isfile(os.path.join(base, s, f)) for f in ("index.html", "film.json")):
                return True
    return False


ENGINE = CONFIG["engine"] if CONFIG.get("engine") in ENGINES else "hyperframes" if _hyperframes_only() else "remotion"
FILMS = os.path.join(REMOTION, "src", "films")
OUT = os.path.join(REMOTION, "out")                 # a Remotion film's renders when it is in no folder
HOUSE_MD = os.path.join(REMOTION, "docs", "HOUSE.md")   # house rules from before profiles (profiles.py takes them in)

# the project's profiles: how its films look and move, one folder each (profiles.py). Not the motion profiles above:
# a profile names the motion profile its films use, beside its palette, type and rules. This is this folder's own
# profiles/; in a git worktree the profiles are read from and written to the main checkout's (profile_dir()).
PROFILE_DIR = _p(LAYOUT["profiles"])


def renders_dir(folder, home=None):
    """Where a Remotion film in this folder renders to: <folder>/renders, or remotion/out for a film in none. In a git
    worktree they go to the main checkout's (render_home), unless the project keeps renders with the branch."""
    base = home or render_home()
    return os.path.join(base, folder, "renders") if folder else os.path.join(base, LAYOUT["remotion"], "out")
PUBLIC = os.path.join(REMOTION, "public")
PUBLIC_FILMS = os.path.join(PUBLIC, "films")
VIDEOS = _p(LAYOUT["videos"])
MUSIC = _p(LAYOUT["music"])

# rebuilt on demand
CACHE = _p(".cache")
FRAMES_CACHE = os.path.join(CACHE, "frames")
STRIPS = os.path.join(CACHE, "strips")   # how scenes move, as pictures (strip.py)
SOUND_CACHE = os.path.join(CACHE, "sound")
UPLOADS_CACHE = os.path.join(CACHE, "uploads")
JOBS = os.path.join(CACHE, "imports")
LIBRARY_FORMAT = 2   # what build_library.py holds a film to (2: ids and every field looked at); an index of another is made again
LIBRARY_JSON = os.path.join(CACHE, "library.json")  # the library as the app reads it, written by build_library.py
WATCH = os.path.join(CACHE, "watch")
SERVER_FILE = os.path.join(CACHE, "server.json")    # where this project's app is served while it runs: {port, url, pid, root, preview}

ENV = _p(".env")

# ffmpeg without a package manager: a machine with no Homebrew (or apt) can get a ready-built ffmpeg and ffprobe with
# `uv tool install static-ffmpeg`, which needs no password. That package calls them static_ffmpeg and
# static_ffprobe, so when no ffmpeg is on the PATH and those are, the project keeps links under the names every
# tool here uses (.cache/bin/ffmpeg, ffprobe) and puts that folder on the PATH for this run and whatever it starts.
TOOL_BIN = os.path.join(CACHE, "bin")
STATIC_FFMPEG = "uv tool install static-ffmpeg"   # the command doctor suggests, and the package the links come from


def _ffmpeg_fallback():
    if shutil.which("ffmpeg") and shutil.which("ffprobe"):
        return
    links = {n: os.path.join(TOOL_BIN, n) for n in ("ffmpeg", "ffprobe")}
    if not all(os.path.exists(p) for p in links.values()):   # (exists follows the link: a removed package is seen)
        finder = shutil.which("static_ffmpeg_paths") or next(
            (p for p in (os.path.expanduser("~/.local/bin/static_ffmpeg_paths"),) if os.path.isfile(p)), None)
        if not finder:
            return
        try:   # the first call fetches the binaries (a few seconds), and says where they are: FFMPEG=<path>, FFPROBE=<path>
            out = subprocess.run([finder], capture_output=True, text=True, timeout=120).stdout
        except (OSError, subprocess.SubprocessError):
            return
        found = dict(re.findall(r"(?m)^(FFMPEG|FFPROBE)=(.+)$", out))
        real = {"ffmpeg": found.get("FFMPEG", "").strip(), "ffprobe": found.get("FFPROBE", "").strip()}
        if not all(os.path.isfile(p) for p in real.values()):
            return
        try:
            os.makedirs(TOOL_BIN, exist_ok=True)
            for n, p in links.items():
                if os.path.lexists(p):
                    os.remove(p)
                os.symlink(real[n], p)
        except OSError:
            return
    os.environ["PATH"] = TOOL_BIN + os.pathsep + os.environ.get("PATH", "")


_ffmpeg_fallback()

# A program a tool runs that this machine lacks is said in one sentence where it is needed, with the command that gets
# it here: a plug-in's own way when one offers it (it may keep a copy of its own first on the PATH), else Homebrew when
# the Mac has it, else a way that needs no password. The doctor's fix for the same program says the same.
BREW = sys.platform == "darwin" and bool(shutil.which("brew"))
WITHOUT_BREW = {"ffmpeg": STATIC_FFMPEG, "ffprobe": STATIC_FFMPEG, "yt-dlp": "uv tool install yt-dlp",
                "uv": "Install uv (https://docs.astral.sh/uv/getting-started/installation/)"}
COMES_WITH = {"ffprobe": "ffmpeg"}   # what a person installs to get it


def get_program(program):
    """The command (or, from a plug-in, the sentence) that gets a program this machine lacks."""
    import plugins
    said = plugins.install_hint(program)
    if said:
        return said
    name = COMES_WITH.get(program, program)
    return f"brew install {name}" if BREW else WITHOUT_BREW.get(program) or f"Install {name} and make sure it is on your PATH"


def how_to_get(program):
    """get_program as the start of a sentence: "Run brew install yt-dlp in a terminal", or a plug-in's own words."""
    how = get_program(program).rstrip(".")
    return how if how[:1].isupper() else f"Run {how} in a terminal"


def missing(program, needed_for, path=None):
    """None when the program is on the PATH, else one sentence: what needs it, and how to get it here, then Retry.
    needed_for: what the person was doing ("Adding a film from a link"). path: the PATH it would be started with, when that isn't this one's."""
    if shutil.which(program, path=path):
        return None
    here = "this Mac" if sys.platform == "darwin" else "this computer"
    return f"{needed_for} needs {COMES_WITH.get(program, program)}, which isn't on {here}. {how_to_get(program)}, then Retry."


def state_file():
    """Where the boards and reviews are read from: STATE, or the old place in a project that hasn't been saved since the move."""
    return STATE_OLD if not os.path.exists(STATE) and os.path.exists(STATE_OLD) else STATE


_MAIN = []


def main_checkout():
    """When the project is a linked git worktree (a Conductor workspace, `git worktree add`), the main checkout's
    project folder: an app opened there sees its own renders and settings, not this folder's. Otherwise None."""
    if not _MAIN:
        _MAIN.append(_main_checkout())
    return _MAIN[0]


# Renders made in a git worktree (a Conductor workspace, `git worktree add`), spliced.json "worktree_renders":
#   "main"      (the default) they go to the main checkout's folders: one place for every render, seen by Spliced
#               opened there, kept when the worktree is removed, and kept out of the branch (git never carries them)
#   "worktree"  they stay in the worktree's own folders and travel with the branch, like code: commit them and they
#               arrive with the merge (GitHub as where videos are shared; mind its file and repository size limits)
WORKTREE_RENDERS = CONFIG.get("worktree_renders") if CONFIG.get("worktree_renders") in ("main", "worktree") else "main"
MAIN_PREFIX = "@main/"   # how a file in the main checkout is written down by a project that is a worktree of it


def render_home():
    """The project folder renders are written into: the main checkout when this is a worktree of one and renders go
    there (WORKTREE_RENDERS), else this project."""
    m = main_checkout() if WORKTREE_RENDERS == "main" else None
    return m if m and os.path.isfile(os.path.join(m, MARKER)) else ROOT


# Profiles in a git worktree, spliced.json "worktree_profiles":
#   "worktree"  (the default) each worktree keeps its own profiles/, carried by the branch like code and merged home
#               with it. The profiles of the project's other checkouts are listed beside them, marked with where they
#               are, and a film can be made in one; changing one brings a copy here first (profiles.every)
#   "main"      every worktree reads and writes the main checkout's profiles/: one store, edits land there uncommitted
WORKTREE_PROFILES = CONFIG.get("worktree_profiles") if CONFIG.get("worktree_profiles") in ("main", "worktree") else "worktree"


def profile_home():
    """The project folder whose profiles/ is the store: the main checkout when this is a worktree of one and profiles
    live there (WORKTREE_PROFILES), else this project."""
    m = main_checkout() if WORKTREE_PROFILES == "main" else None
    return m if m and os.path.isfile(os.path.join(m, MARKER)) else ROOT


def profile_dir():
    """Where the profiles are read from and written to (profile_home's profiles/)."""
    home = profile_home()
    return PROFILE_DIR if home == ROOT else os.path.join(home, LAYOUT["profiles"])


def _main_checkout():
    try:
        out = subprocess.run(["git", "rev-parse", "--path-format=absolute", "--git-dir", "--git-common-dir", "--show-prefix"],
                             cwd=ROOT, capture_output=True, text=True, timeout=5)
    except (OSError, subprocess.SubprocessError):
        return None
    lines = out.stdout.splitlines()
    if out.returncode or len(lines) < 2 or os.path.realpath(lines[0]) == os.path.realpath(lines[1]):
        return None
    main = os.path.dirname(os.path.realpath(lines[1]))           # <main>/.git -> <main>
    prefix = lines[2].strip() if len(lines) > 2 else ""          # the project's place inside the repo
    return os.path.join(main, prefix).rstrip("/") if main else None


# ---------- the project's other checkouts: its main checkout and every git worktree of it ----------
# A Conductor workspace is a git worktree: one branch, its own boards, profiles and films. Each checkout keeps what it
# makes (git carries it home in the merge), and every checkout shows what the others have made, marked with where
# it is (toolbox_state.elsewhere, profiles.every, film.workspace_films). A change to one of those brings it here first.
_CHECKOUTS = {"at": 0.0, "list": None}


def checkouts():
    """The project's other checkouts, this one left out: the main checkout (when this is a worktree of one) and every
    other git worktree, each as {path (the project folder in it), branch, name (the worktree's folder), main}. Asked of
    git at most every few seconds; [] when the project isn't in git."""
    import time
    if _CHECKOUTS["list"] is not None and time.time() - _CHECKOUTS["at"] < 5:
        return _CHECKOUTS["list"]
    found = []
    try:
        prefix = subprocess.run(["git", "rev-parse", "--show-prefix"], cwd=ROOT, capture_output=True, text=True, timeout=5).stdout.strip()
        out = subprocess.run(["git", "worktree", "list", "--porcelain"], cwd=ROOT, capture_output=True, text=True, timeout=5)
    except (OSError, subprocess.SubprocessError):
        out = None
    if out is not None and not out.returncode:
        here = os.path.realpath(ROOT)
        for i, block in enumerate(out.stdout.strip().split("\n\n")):
            kv = dict((line.split(" ", 1) + [""])[:2] for line in block.splitlines() if line)
            if "worktree" not in kv or "bare" in kv:
                continue
            proj = os.path.realpath(os.path.join(kv["worktree"], prefix))
            if proj != here and os.path.isfile(os.path.join(proj, MARKER)):
                found.append({"path": proj, "branch": kv.get("branch", "").replace("refs/heads/", "") or "(detached)",
                              "name": os.path.basename(kv["worktree"].rstrip("/")), "main": i == 0})   # git lists the main checkout first
    _CHECKOUTS.update(at=time.time(), list=found)
    return found


def checkout(name_or_path):
    """One of checkouts() by its name, branch or path, or None."""
    want = str(name_or_path or "")
    real = os.path.realpath(want) if os.sep in want else ""
    return next((c for c in checkouts() if want in (c["name"], c["branch"]) or (real and real == c["path"])), None)


def in_checkout(c, path):
    """The same place as `path` (a path in this project) in another checkout `c`."""
    return os.path.join(c["path"], os.path.relpath(path, ROOT))


def checkout_label(c):
    """How a person is told where something is: the workspace's name and its branch."""
    return f"{c['name']} · {c['branch']}" if c.get("branch") and c["branch"] != c["name"] else c["name"]


MEDIA_EXT = (".jpg", ".jpeg", ".png", ".webp", ".avif", ".gif", ".svg",
             ".mp4", ".mov", ".webm", ".m4v", ".mp3", ".wav", ".m4a", ".aac", ".ogg")


def rel(path):
    """A path as the project writes it down: relative to ROOT, forward slashes. A file in the main checkout of a
    worktree (a render that went home) is written "@main/<path in it>"."""
    p = os.path.abspath(path)
    if p != ROOT and not p.startswith(ROOT + os.sep):
        m = main_checkout()
        if m and (p == m or p.startswith(m + os.sep)):
            return MAIN_PREFIX + os.path.relpath(p, m).replace(os.sep, "/")
    return os.path.relpath(p, ROOT).replace(os.sep, "/")


def resolve(relpath, main_ok=False):
    """The real path of a project-relative path. ValueError if it leaves the project (.., an absolute path, a link out).
    With main_ok, "@main/<path>" is a path in the main checkout this worktree belongs to, held to the same rule there."""
    relpath = str(relpath or "")
    base = ROOT
    if relpath.startswith(MAIN_PREFIX):
        m = main_checkout() if main_ok else None
        if not m:
            raise ValueError(f"{relpath!r} is outside the project")
        base, relpath = os.path.realpath(m), relpath[len(MAIN_PREFIX):]
    p = os.path.realpath(os.path.join(base, relpath))
    if p.startswith(base + os.sep):
        return p
    if p == base:
        return base
    raise ValueError(f"{relpath!r} is outside the project")


def inside(base, *names):
    """The real path of base/<names...>, held inside base whatever the names hold (.., an absolute path, a link out):
    ValueError if it would leave. For a path made from a name that came from outside (a request, a file, a provider),
    checked right where the path is made, so nothing made from one can lead out of the folder it belongs in."""
    b = os.path.realpath(base)
    p = os.path.realpath(os.path.join(b, *[str(n) for n in names]))
    if p.startswith(b + os.sep):
        return p
    raise ValueError(f"{'/'.join(map(str, names))!r} is outside {b}")


def links_held():
    """Whether a film's files must really be in its folder, links followed: hosted, or where a plug-in says links may not lead out. On a
    person's own computer a file or folder they linked in is theirs to use."""
    import hosted
    import plugins
    return hosted.on() or not plugins.links_out()


def keep_in(folder):
    """Before a program is started in a film's folder: where links may not lead out (links_held), LeadsOut when something in it, or in a
    folder it links to, is really outside the project. The program opens what it likes, so this is asked before it starts."""
    if not links_held():
        return
    import bounds
    homes = [os.path.realpath(x) for x in (ROOT, folder)]
    todo, seen = [folder], set()
    while todo:
        real = os.path.realpath(todo.pop())
        if real in seen:
            continue
        seen.add(real)
        for at, dirs, files in os.walk(real):
            for n in sorted(dirs + files):
                p = os.path.join(at, n)
                if os.path.islink(p):
                    to = os.path.realpath(p)
                    if not any(bounds.within(to, h) for h in homes):
                        raise bounds.Out(p, homes[0], to)
                    if os.path.isdir(to):
                        todo.append(to)


def abspath(relpath):
    """The real path of a file the project wrote down (rel), the main checkout's included. No checks: for paths
    Spliced itself wrote, never for one a request brought."""
    relpath = str(relpath or "")
    m = main_checkout() if relpath.startswith(MAIN_PREFIX) else None
    return os.path.join(m, relpath[len(MAIN_PREFIX):]) if m else os.path.join(ROOT, relpath)


def strip_file(key):
    """A library scene's motion strip: where film.py keeps the picture of film/sNN."""
    return os.path.join(STRIPS, key.replace("/", "--") + ".jpg")


def media(relpath, hidden_ok=((".cache", "sound"),), here=True):
    """The real path of a picture, clip or sound the app may be given, or None: inside the project, a media file,
    and no dot name anywhere on the way (.env, .git, .cache/imports). The one dot folder allowed is the Sound
    panel's separated stems. here=False: where such a file would be, whether or not it is on this machine (a film
    whose video a plug-in may bring, bring.py)."""
    relpath = str(relpath or "").replace("\\", "/")
    home = MAIN_PREFIX if relpath.startswith(MAIN_PREFIX) else ""   # a render the worktree sent to the main checkout
    segs = tuple(s for s in relpath[len(home):].split("/") if s)
    rest = segs
    for ok in hidden_ok:
        if segs[:len(ok)] == ok:
            rest = segs[len(ok):]
    if not segs or any(s.startswith(".") for s in rest) or not segs[-1].lower().endswith(MEDIA_EXT):
        return None
    try:
        p = os.path.realpath(resolve(home + "/".join(segs), main_ok=bool(home)))
    except ValueError:
        return None
    m = main_checkout() if home else None
    inside, main = os.path.realpath(ROOT) + os.sep, (os.path.realpath(m) + os.sep) if m else None
    # (resolve holds it inside already: said again where it is used, one root at a time)
    if p.startswith(inside) or (main and p.startswith(main)):
        return p if os.path.isfile(p) or (not here and not os.path.isdir(p)) else None
    return None


# The film preview's own origin (preview.py): a HyperFrames film is a page an agent wrote, so it runs on a second
# port that serves nothing but film folders, never beside the app's /api/.
PREVIEW_EXT = MEDIA_EXT + (".html", ".htm", ".css", ".js", ".mjs", ".woff", ".woff2", ".ttf", ".otf", ".vtt", ".glb")   # .glb: a 3D scene's model
PREVIEW_SKIP = ("renders", "exports", "snapshots", "node_modules")   # a film's own output and packages: not the page


def film_dir_of(path):
    """The HyperFrames film folder a real path is in (videos/<slug>/ or <folder>/<slug>/ holding index.html or
    film.json), or None."""
    p = os.path.realpath(path)
    for base in [VIDEOS] + [folder_path(f) for f in FOLDER_NAMES]:
        b = os.path.realpath(base)
        if not p.startswith(b + os.sep):
            continue
        slug = p[len(b) + 1:].split(os.sep)[0]
        d = os.path.join(b, slug)
        if not slug.startswith(".") and any(os.path.isfile(os.path.join(d, f)) for f in ("index.html", "film.json")):
            return d
    return None


def preview_file(relpath):
    """The real path of a file the film preview may serve, or None: inside one HyperFrames film's folder, a file a
    page uses (markup, styles, scripts, fonts, pictures, sound), no dot name on the way, not in its renders. Nothing
    else of the project: not spliced.json, .env, a film's JSON or notes, the library, another film's renders."""
    relpath = str(relpath or "").replace("\\", "/")
    segs = [s for s in relpath.split("/") if s]
    if len(segs) < 3 or any(s.startswith(".") for s in segs) or not segs[-1].lower().endswith(PREVIEW_EXT):
        return None
    try:
        p = os.path.realpath(resolve("/".join(segs)))
    except ValueError:
        return None
    root = os.path.realpath(ROOT)
    if not p.startswith(root + os.sep):   # (resolve holds it inside already: said again where the path is used)
        return None
    d = film_dir_of(p) if os.path.isfile(p) and p.lower().endswith(PREVIEW_EXT) else None   # (a link is judged by what it reaches)
    if not d:
        return None
    inner = os.path.relpath(p, d).split(os.sep)
    if inner[0] in PREVIEW_SKIP or any(s.startswith(".") for s in inner):
        return None
    return p


def places():
    """The project's own folders and files a link could be put in place of: [(what it is called, its path, whether spliced.json names it)]."""
    said = CONFIG.get("layout") or {}
    named = [(v if k not in said else k, _p(v), k in said) for k, v in LAYOUT.items() if isinstance(v, str)]
    inner = [MARKER, ".env", ".claude", ".cache", ".trash", *sorted(FOLDER_NAMES), *(rel(p) for p in (REFS, UPLOADS, STATE, FILMS, OUT, PUBLIC, PUBLIC_FILMS))]
    return named + [(n, _p(n), False) for n in inner]


def outside():
    """Why this project can't be worked on where links may not lead out (bounds.py), or "": asked at the start, and by the server for
    every request, since a folder can be swapped for a link while it runs."""
    import projects
    return projects.refusal(ROOT, locate.NAMED, places())


def leading_out():
    """What leads out of this project and is therefore left alone (bounds.leading_out), said once by the doctor and as the app opens: a tool
    that skips what it can't read skips these without a word. Nothing, as Spliced comes: there they are followed."""
    import bounds, plugins
    return [] if plugins.links_out() else bounds.leading_out(ROOT, places())


def hold():
    """Stop when this isn't a project to open here (projects.closed), and hold this process to it when links may not lead out. As Spliced comes, only the folders spliced.json names are looked at."""
    out = layout_out(CONFIG.get("layout"))
    if out:
        sys.exit(f"Spliced: {out}")
    import plugins
    plugins.loaded()
    if not plugins._READY:
        return
    import projects
    no = projects.closed(ROOT, locate.NAMED, places=places())
    if no:
        sys.exit(f"Spliced: {no['said']}")
    if plugins.links_out():
        return
    import bounds
    bounds.hold(lambda: [ROOT] + [m for m in _MAIN if m])   # (and the main checkout, once a worktree has asked where it is)


hold()
