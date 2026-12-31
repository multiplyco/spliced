"""How Blender is started for a film's scene (cut.render_scene), and who may have it started.

  may(person)       a sentence that says why not, or None. Hosted: nobody. On a Mac an AI's render needs the person's switch
                    (connected.py) and no plug-in's no (allows("blender")); the person's own never asks for it
  look()            "ok", "missing" or "unsigned": the Blender on this Mac, for the row in Settings. Never started
  held(...)         on a Mac: the command and the environment that start it inside the lock

The lock is macOS's own sandbox, with one fixed text (blender/render.sb): Blender writes in the take's folder, a room outside the
project and its own cache of compiled graphics code, reads no home folder but this project, and has no web and no other program.
It is the same whoever asked. Each path in it is a parameter, never a part of the text, and one it can't hold is refused. Only the
Blender Foundation's own Blender is started, its signature checked each time. No lock, no render.

Off a Mac there is no such lock: `here()` is False, and Blender starts as it always did. Standard library only.
"""
import os, re, shutil, stat, subprocess, sys

import paths

PROFILE = os.path.join(paths.TOOLS, "blender", "render.sb")
SANDBOX, CODESIGN, GETCONF = "/usr/bin/sandbox-exec", "/usr/bin/codesign", "/usr/bin/getconf"
TRUE = "/usr/bin/true"
PROGRAM = os.path.join("Contents", "MacOS", "Blender")
ID = "org.blenderfoundation.blender"
SIGNED = (f'identifier "{ID}" and anchor apple generic and certificate 1[field.1.2.840.113635.100.6.2.6] exists and '
          'certificate leaf[field.1.2.840.113635.100.6.1.13] exists and certificate leaf[subject.OU] = "68UA947AUU"')
PLAIN = {"PATH": "/usr/bin:/bin", "LC_ALL": "en_US.UTF-8"}
CLOSED = re.compile(r"/\.(env[^/]*|git|cache)(/|$)", re.I)   # (what the lock never lets Blender read, wherever it is)

OFF = ("Blender is off for this project. The person turns it on in Settings, Connected tools, or presses Export. "
       "Say so once, don't try another way, and carry on without it")
NOT_HERE = "Blender isn't available for this film"
MISSING = "this scene is made in Blender, which isn't on this Mac: get it from blender.org and put it in Applications"
UNSIGNED = ("the Blender on this Mac isn't signed by the Blender Foundation, or was changed since, so Spliced doesn't start it. "
            "The one from blender.org works")
PLACE = "Blender can't be started safely with this folder's name or place, so it wasn't started"
OLD_MAC = "Spliced can't keep Blender to this project on this version of macOS, so it wasn't started. A newer macOS can"
NO_LOCK = "Blender can't be started safely from here. Open Spliced, then render again with --background, or press Export. If Spliced is open, this command couldn't reach it: the film_render tool can"


class No(Exception):
    """Why Blender isn't started, in a sentence."""


def here():
    """Is Blender started inside the lock on this computer?"""
    return sys.platform == "darwin"


def may(person):
    import connected, hosted, plugins
    if hosted.on():
        return NOT_HERE
    if person or not here():
        return None
    if not plugins.allows("blender"):
        return NOT_HERE
    return None if connected.on("blender") else OFF


def _apps(person):
    """The places a Blender.app may be. The environment's (SPLICED_BLENDER, the PATH) only for the person: an AI can set it."""
    out = []
    for c in (os.environ.get("SPLICED_BLENDER"), shutil.which("blender")) if person else ():
        real = os.path.realpath(c) if c else ""
        if real.endswith(".app" + os.sep + PROGRAM):
            out.append(real[:-len(PROGRAM) - 1])
    return out + ["/Applications/Blender.app", os.path.expanduser("~/Applications/Blender.app")]


def _app(person):
    return next((os.path.realpath(a) for a in _apps(person) if os.path.isfile(os.path.join(a, PROGRAM))), None)


def signed(app, whole=True):
    """Is this the Blender Foundation's own, as they made it? `whole`: every file in it, which takes seconds; else the program alone."""
    try:
        return subprocess.run([CODESIGN, "--verify", "--strict", *([] if whole else ["--ignore-resources"]), f"-R={SIGNED}", app],
                              env=PLAIN, stdin=subprocess.DEVNULL, capture_output=True, timeout=180).returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False


def look():
    app = _app(False)
    return "missing" if not app else "ok" if signed(app, whole=False) else "unsigned"


def spelled(path):
    """A folder that is there, as the disk itself spells it: links followed, and upper and lower case as they are."""
    import fcntl
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_CLOEXEC)
    try:
        return os.fsdecode(fcntl.fcntl(fd, getattr(fcntl, "F_GETPATH", 50), bytes(1024)).split(b"\0", 1)[0])
    finally:
        os.close(fd)


def _fits(p):
    """Can the lock hold this path? The top of a disk, a home folder, or everybody's, would open far more than a project."""
    try:
        p.encode()
    except UnicodeEncodeError:
        return False
    home = os.path.realpath(os.path.expanduser("~"))
    return (os.path.isabs(p) and p.isprintable() and p.count(os.sep) > 1 and not (home + os.sep).startswith(p + os.sep)
            and not re.fullmatch(r"/(Users|Volumes|private/(tmp|var))(/[^/]+)?", p))


def _in(p, folder):
    return p.startswith(folder + os.sep)


def cache():
    """Blender's folder for compiled graphics code, in this person's own cache folder as macOS gives it (asked with an empty environment)."""
    try:
        said = subprocess.run([GETCONF, "DARWIN_USER_CACHE_DIR"], env={}, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=10).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        said = ""
    top = os.path.realpath(said) if os.path.isabs(said) else ""
    at = os.path.join(top, ID)
    if not re.fullmatch(r"/private/var/folders/[\w+-]+/[\w+-]+/C", top) or os.path.realpath(at) != at or (os.path.lexists(at) and not stat.S_ISDIR(os.lstat(at).st_mode)):
        raise No(NO_LOCK)
    return at


def places(project, take, room, person):
    """The folders the lock is made for, each as the disk spells it. No, for one it can't hold."""
    try:
        project, take, room, tools = (spelled(p) for p in (project, take, room, paths.TOOLS))
    except (OSError, ValueError):
        raise No(PLACE) from None
    # (a person may keep a film's takes on another disk, by a link of their own; an AI's render writes in the project)
    if (not all(map(_fits, (project, take, room, tools))) or CLOSED.search(project) or CLOSED.search(take) or not (person or _in(take, project))
            or room == project or _in(room, project) or _in(project, room) or _in(project, take) or project == take):
        raise No(PLACE)
    return {"PROJECT": project, "TAKE": take, "ROOM": room, "TOOLS": tools}


def _starts(cmd):
    try:
        return subprocess.run(cmd, env=PLAIN, stdin=subprocess.DEVNULL, capture_output=True, timeout=20).returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False


def held(args, project, take, room, person):
    """(command, environment) that start Blender with `args` inside the lock. No, in a sentence, when it can't be."""
    app = _app(person)
    if not app:
        raise No(MISSING)
    where = {**places(project, take, room, person), "APP": app, "BLENDER": os.path.join(app, PROGRAM), "GPU": cache()}
    if not (app.isprintable() and signed(app)):
        raise No(UNSIGNED)
    lock = [SANDBOX, *(x for k, v in where.items() for x in ("-D", f"{k}={v}")), "-f", PROFILE]
    # Tried first on a program that does nothing. A lock can't be put on inside another (an AI's own sandbox, for one): then a plain one fails too
    if not _starts([SANDBOX, *(x for k, v in {**where, "BLENDER": TRUE}.items() for x in ("-D", f"{k}={v}")), "-f", PROFILE, TRUE]):
        raise No(OLD_MAC if _starts([SANDBOX, "-p", "(version 1)(allow default)", TRUE]) else NO_LOCK)
    env = {**PLAIN, "HOME": os.path.join(where["ROOM"], "home"), "TMPDIR": os.path.join(where["ROOM"], "tmp"), "PYTHONDONTWRITEBYTECODE": "1"}
    env.update({f"BLENDER_USER_{k}": os.path.join(where["ROOM"], "blender", k.lower()) for k in ("RESOURCES", "CONFIG", "SCRIPTS", "DATAFILES", "EXTENSIONS")})
    for k, v in env.items():
        if v.startswith(where["ROOM"] + os.sep):
            os.makedirs(v, exist_ok=True)
    return [*lock, where["BLENDER"], *args], env
