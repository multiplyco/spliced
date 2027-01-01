"""A film's sound_events.py (remotion/src/films/<film>/), run in a process of its own. It says which sounds play when, and hands back a
list: `spliced soundkit sfx` checks the list, makes the sounds and writes the files.

  ask(folder, cues)          what the script says: {"events": [[id, name, [[seconds, kind], ...]], ...], "files": [...], "levels": {...}}
  checked(said, kinds)       the same, every value looked at. No, in a sentence, for one that can't be used

On a Mac the script runs inside macOS's own sandbox, with one fixed text (soundevents.sb): it reads this project and the packages
`spliced soundkit` has, writes only in a room of its own, and has no web and no other program. No lock, no run, and nothing has changed
then. Elsewhere it runs without one. What it prints is shown; its answer comes through a file of its own.

Run as a program, this file is that process: `python soundevents.py <sound_events.py> <file descriptor>`, the cues on stdin. Standard library only.
"""
import contextlib, json, math, os, re, signal, subprocess, sys, tempfile

PROFILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "soundevents.sb")
SECONDS, LARGEST = 120, 16 * 1024 * 1024   # how long it may take, and the most it may say
EVENTS, HITS, LONGEST, LATEST = 5000, 200000, 1800, 36000   # events; hits in all; seconds one event spans; seconds from the film's start
SOUNDS = (".wav", ".mp3", ".m4a", ".aac", ".ogg", ".oga", ".opus", ".flac", ".aif", ".aiff")

NO_LOCK = ("sound_events.py can't be started safely from here, so nothing was changed. Run this command in a terminal of your own")
FOR_ANOTHER = ("sound_events.py isn't started from here, so nothing was changed: this Spliced runs inside a sandbox, where its own lock can't be put on. "
               "Run the command in a terminal of your own")
IN_PLACE = "sound_events.py runs inside the sandbox this command was started from, without Spliced's own lock."
OLD_MAC = "Spliced can't keep sound_events.py to this project on this version of macOS, so it wasn't started and nothing was changed. A newer macOS can"
PLACE = ("sound_events.py can't be started safely with the project where it is, or named as it is, so it wasn't started and nothing was changed. "
         "Move the project to a folder of its own with a plain name, in your home folder or on another disk, and try again")


class No(Exception):
    """Why the film's sounds aren't made, in a sentence."""


class Events:
    """What a film's sound_events.py gets: `at(beat, s)` turns a beat cue into film time (beat None: `s` is already film
    time); one/many/typing add kit events; `file` places one of the film's own sounds as it is (a played note, a sound
    made for this film), so a curated sound survives the lane being rebuilt."""
    def __init__(self, C):
        self.C, self.ev, self.files = C, [], []

    def at(self, beat, local):
        if beat is None:
            return local
        sc = self.C["scenes"][beat]
        return (sc["start"] if isinstance(sc, dict) else sc[0]) + local

    def file(self, i, name, path, beat, local, gain=1.0, offset=0.0):
        """The film's own sound file (project-relative), untouched, starting at the cue."""
        self.files.append({"id": f"sfx-{i}", "lane": "sfx", "name": name, "file": path, "start": round(self.at(beat, local), 4),
                           "offset": offset, "gain": gain})

    def one(self, i, name, kind, beat, local):
        self.ev.append((i, name, [(self.at(beat, local), kind)]))

    def many(self, i, name, beat, hits):
        self.ev.append((i, name, [(self.at(beat, l), k) for l, k in hits]))

    def typing(self, i, text, beat, start, cps, every=1):
        """One key per letter as the scene types it (letter n appears at start + n / cps); `every` thins fast runs."""
        hs = [(start + n / cps, "space" if ch == " " else "key") for n, ch in enumerate(text) if n % every == 0]
        self.ev.append((i, f"typing: {text}", [(self.at(beat, l), k) for l, k in hs]))


# ---------- the process the script runs in ----------
def _plain(v):
    """A number or a list of numpy's, or a path, as JSON has it."""
    if hasattr(v, "tolist"):
        return v.tolist()
    if isinstance(v, (set, frozenset)):
        return sorted(v)
    if hasattr(v, "__fspath__"):
        return os.fspath(v)
    raise TypeError(f"{type(v).__name__} can't be handed back")


def _inside(script, fd):
    import importlib.util
    cues = json.load(sys.stdin)
    spec = importlib.util.spec_from_file_location("sound_events", script)
    mod = importlib.util.module_from_spec(spec)
    with os.fdopen(int(fd), "w", encoding="utf-8") as f:
        try:
            spec.loader.exec_module(mod)
            E = Events(cues)
            mod.events(cues, E)
            levels = getattr(mod, "LEVELS", None) or {}
            f.write(json.dumps({"events": [[i, name, list(hits)] for i, name, hits in E.ev], "files": E.files, "levels": dict(levels)}, default=_plain))
        except Exception as e:   # (Python's own words follow, on stderr)
            f.write(json.dumps(_why(e)))
            raise


def _why(e):
    """What the script lacked, or what it stopped on, for the sentence its caller says."""
    if isinstance(e, ImportError) and e.name:
        return {"package": str(e.name)}
    if isinstance(e, PermissionError) and isinstance(e.filename, (str, bytes)):
        return {"file": os.fsdecode(e.filename)}
    return {"error": f"{type(e).__name__}: {e}"[:2000]}


def stopped(said, locked):
    """The sentence for a script that ended before it was done, from what it left behind: words of its own, so only shown."""
    try:
        said = json.loads(said)
        (kind, what), = said.items()
        what = "".join(c if c.isprintable() else " " for c in what)[:300].strip(" :")
    except (ValueError, RecursionError, AttributeError, TypeError):
        kind, what = None, ""
    if kind == "package" and what:
        return (f"sound_events.py needs the package {what}, which it can't load here. It can use Python's own modules and the packages Spliced gives it "
                "(numpy, scipy, soundfile and librosa). Nothing was changed")
    if kind == "file" and what:
        return f"sound_events.py can't open {what}. " + ("On a Mac it reads this project only, and writes nothing in it: put what it reads in the project. " if locked else "") + "Nothing was changed"
    return ("sound_events.py stopped before it was done" + (f" ({what})" if kind == "error" and what else "") + ". What it said is above. Nothing was changed"
            + (". On a Mac it can read this project only, and has no web and no other program" if locked else ""))


# ---------- starting it ----------
def _places(room):
    """The folders and programs the lock is made for, each as the disk spells it."""
    import maclock, paths
    try:
        out = {k: maclock.spelled(p) for k, p in (("PROJECT", paths.ROOT), ("TOOLS", paths.TOOLS), ("ROOM", room), ("PACKAGES", sys.prefix), ("PYTHON", sys.base_prefix))}
    except (OSError, ValueError):
        raise No(PLACE) from None
    project, r = out["PROJECT"], out["ROOM"]
    # (a Python of the system's own is somewhere a lock never closes: /usr, /Library, /opt)
    asked = [p for k, p in out.items() if k not in ("PYTHON", "PACKAGES") or re.match(r"/(Users|Volumes|private)(/|$)", p)]
    if not all(map(maclock.fits, asked)) or maclock.CLOSED.search(project) or (r + os.sep).startswith(project + os.sep) or (project + os.sep).startswith(r + os.sep):
        raise No(PLACE)
    runs = os.path.realpath(sys.executable)
    app = os.path.join(out["PYTHON"], "Resources", "Python.app", "Contents", "MacOS", "Python")   # (python.org's and Homebrew's start this one)
    return {**out, "RUNS": runs, "RUNS_APP": app if os.path.isfile(app) else runs}


def _locked(room):
    """(what comes before the command, its environment) inside the lock. No, in a sentence, when it can't be put on."""
    import maclock
    where = _places(room)
    # Tried first on a program that does nothing. When a plain lock fails too, it isn't these rules that this macOS can't read
    if not maclock.starts([*maclock.command(maclock.SANDBOX, PROFILE, {**where, "RUNS": maclock.TRUE}), maclock.TRUE]):
        raise No(OLD_MAC if maclock.starts([maclock.SANDBOX, "-p", "(version 1)(allow default)", maclock.TRUE]) else NO_LOCK)
    env = {**maclock.PLAIN, "HOME": "home", "TMPDIR": "tmp", "XDG_CACHE_HOME": "cache", "NUMBA_CACHE_DIR": "numba", "MPLCONFIGDIR": "mpl"}
    for k in ("HOME", "TMPDIR", "XDG_CACHE_HOME", "NUMBA_CACHE_DIR", "MPLCONFIGDIR"):
        env[k] = os.path.join(where["ROOM"], env[k])
        os.makedirs(env[k], exist_ok=True)
    return maclock.command(maclock.SANDBOX, PROFILE, where), {**env, "PYTHONDONTWRITEBYTECODE": "1"}


def _end(p):
    """End it, and whatever it started."""
    try:
        os.killpg(p.pid, signal.SIGKILL) if hasattr(os, "killpg") else p.kill()
    except OSError:
        pass
    p.wait()


def ask(folder, cues):
    import maclock, paths
    script = os.path.join(folder, "sound_events.py")
    if not os.path.isfile(script):
        raise No(f"the film has no sound_events.py, which says which sounds play when ({paths.rel(script)}; the kit's SOUND.md, section 5). Nothing was changed")
    # Already in a sandbox (an AI's own, for one) no other lock can be put on. A command its caller started itself then runs the script where
    # it is: with the caller's limits, and no more. One that a tool or the app started may have wider limits than who asked, so it doesn't
    placed = maclock.here() and maclock.inside()
    if placed and os.environ.get(maclock.STARTED_BY):
        raise No(FOR_ANOTHER)
    if placed:
        print(IN_PLACE)
    locked = maclock.here() and not placed
    try:
        answer = tempfile.TemporaryFile()
    except OSError:
        raise No("sound_events.py has nowhere to leave its answer: this command can't write a temporary file. Nothing was changed") from None
    with answer, (paths.room(os.path.join(folder, "sound.json")) if locked else contextlib.nullcontext()) as room:
        before, env = _locked(room) if locked else ([], None)
        fd = answer.fileno()
        sys.stdout.flush()
        p = subprocess.Popen([*before, sys.executable, os.path.abspath(__file__), script, str(fd)], stdin=subprocess.PIPE, pass_fds=(fd,), env=env,
                             cwd=paths.ROOT if locked else None, start_new_session=True)
        try:
            p.communicate(json.dumps(cues).encode(), timeout=SECONDS)
        except subprocess.TimeoutExpired:
            raise No(f"sound_events.py was stopped after {SECONDS} seconds. Nothing was changed") from None
        finally:
            _end(p)
        answer.seek(0)
        if p.returncode:
            raise No(stopped(answer.read(64 * 1024), locked))
        said = answer.read(LARGEST + 1)
    try:
        if len(said) > LARGEST:
            raise ValueError
        return json.loads(said)
    except (ValueError, RecursionError):
        raise No("what sound_events.py handed back couldn't be read. Nothing was changed") from None


# ---------- its answer ----------
def _number(v, least=-math.inf, most=math.inf):
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) and least <= v <= most


def _name(v):
    """Can this be a file's name? Spaces can; a slash, a leading dot and what can't be seen can't."""
    return isinstance(v, str) and 0 < len(v.encode("utf-8", "replace")) <= 200 and v.isprintable() and not v.startswith(".") and not re.search(r'[/\\]', v)


def sound_file(path):
    """The film's own sound, by the rule the engine has for one: a path in the project, a sound, no dot name on the way. A folder the
    person linked in is theirs to use, except where links may not lead out (paths.links_held)."""
    import paths
    if not isinstance(path, str) or not path.isprintable():
        return False
    at = os.path.normpath(os.path.join(paths.ROOT, path))
    if not at.startswith(paths.ROOT + os.sep) or not at.lower().endswith(SOUNDS) or any(x.startswith(".") for x in os.path.relpath(at, paths.ROOT).split(os.sep)):
        return False
    return not paths.links_held() or os.path.realpath(at).startswith(os.path.realpath(paths.ROOT) + os.sep)


def checked(said, kinds):
    def no(what):
        raise No(f"sound_events.py {what}. Nothing was changed")
    if not isinstance(said, dict) or not all(isinstance(said.get(k), t) for k, t in (("events", list), ("files", list), ("levels", dict))):
        no("handed back something that isn't a list of sounds")
    events, hits = [], 0
    if len(said["events"]) + len(said["files"]) > EVENTS:
        no(f"has more than {EVENTS} events")
    for e in said["events"]:
        if not (isinstance(e, list) and len(e) == 3 and isinstance(e[2], list)):
            no("has an event that isn't an id, a name and its hits")
        i, name, hs = str(e[0]) if isinstance(e[0], int) else e[0], str(e[1]), e[2]
        if not _name(i):
            no(f"has an event whose id can't be a file's name: {str(i)[:80]!r}")
        if not hs:
            no(f"has an event with no hits: {i!r}")
        hits += len(hs)
        if hits > HITS:
            no(f"has more than {HITS} hits")
        for h in hs:
            if not (isinstance(h, list) and len(h) == 2 and _number(h[0], -LATEST, LATEST)):
                no(f"has a hit in {i!r} whose time isn't a number of seconds in the film")
            if not isinstance(h[1], str) or h[1] not in kinds:
                no(f"has a hit in {i!r} of a kind the kit doesn't have: {str(h[1])[:40]!r} (it has {', '.join(sorted(kinds))})")
        if max(t for t, _ in hs) - min(t for t, _ in hs) > LONGEST:
            no(f"has an event longer than {LONGEST // 60} minutes: {i!r}")
        events.append((i, name, [(t, k) for t, k in hs]))
    for f in said["files"]:
        if not isinstance(f, dict) or not sound_file(f.get("file")):
            no(f"places a file that isn't a sound in this project: {str(f.get('file') if isinstance(f, dict) else f)[:200]!r}")
        if not (_number(f.get("start"), -LATEST, LATEST) and _number(f.get("offset"), 0, LATEST) and _number(f.get("gain"), 0, 100)):
            no(f"places {f['file']!r} with a time or a level that isn't a number it can have")
    files = [{"id": str(f.get("id")), "lane": "sfx", "name": str(f.get("name")), **{k: f[k] for k in ("file", "start", "offset", "gain")}} for f in said["files"]]
    levels = {}
    for k, v in said["levels"].items():
        if not (isinstance(v, list) and len(v) == 2 and _number(v[0], -200, 20) and _number(v[1], 1, 200000)):
            no(f"has a level that isn't a peak in dB and a low-pass in Hz: {k[:40]!r}")
        levels[k] = tuple(v)
    return events, files, levels


if __name__ == "__main__":
    _inside(*sys.argv[1:3])
