"""Shared by the tests: where things are, and a throwaway copy of the fixture project."""
import atexit, hashlib, os, re, shlex, shutil, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
TOOLS = os.path.join(REPO, "spliced")   # the package: the tools are its modules
FIXTURE = os.path.join(HERE, "fixture")
SENTINEL = "SENTINEL_DO_NOT_SERVE"

# The list of projects a person has opened lives with their settings (projects.py): the tests keep their own, so the
# throwaway projects they open never show up in the menu of the person running them.
os.environ["XDG_CONFIG_HOME"] = tempfile.mkdtemp(prefix="spliced-cfg-")
atexit.register(shutil.rmtree, os.environ["XDG_CONFIG_HOME"], ignore_errors=True)
# So does their home, where renders are made first (writefile.rooms: ~/Library/Caches/Spliced on a Mac). What uv and Playwright keep in
# the real one is still found there.
_HOME, _CACHE = os.path.expanduser("~"), os.environ.pop("XDG_CACHE_HOME", "")
_CACHE = _CACHE if os.path.isabs(_CACHE) else os.path.join(_HOME, ".cache")
os.environ.setdefault("UV_CACHE_DIR", os.path.join(_CACHE, "uv"))
os.environ.setdefault("UV_PYTHON_INSTALL_DIR", os.path.join(os.environ.get("XDG_DATA_HOME") or os.path.join(_HOME, ".local", "share"), "uv", "python"))
os.environ.setdefault("PLAYWRIGHT_BROWSERS_PATH", os.path.join(os.path.join(_HOME, "Library", "Caches") if sys.platform == "darwin" else _CACHE, "ms-playwright"))
os.environ["HOME"] = tempfile.mkdtemp(prefix="spliced-home-")
atexit.register(shutil.rmtree, os.environ["HOME"], ignore_errors=True)
# Usage analytics (analytics.py) never leave a test, whatever the person running them chose: test_analytics.py lifts
# this for itself and sends to a stand-in.
os.environ["DO_NOT_TRACK"] = "1"

# Nor is the GitHub sign-in of whoever runs them looked up (doctor.py asks `gh auth token`, and gh may keep its token in
# the Mac's keychain): a stand-in first on the PATH answers that nobody is signed in.
_QUIET = tempfile.mkdtemp(prefix="spliced-quiet-")
atexit.register(shutil.rmtree, _QUIET, ignore_errors=True)
with open(os.path.join(_QUIET, "gh"), "w") as _f:
    _f.write("#!/bin/sh\nexit 1\n")
os.chmod(os.path.join(_QUIET, "gh"), 0o755)
os.environ["PATH"] = _QUIET + os.pathsep + os.environ.get("PATH", "")

# Tests that import a tool in this process need a project to exist: the fixture, which they only read.
os.environ.setdefault("SPLICED_PROJECT", FIXTURE)
if TOOLS not in sys.path:
    sys.path.insert(0, TOOLS)


# Names that must never appear in the tool: a company, a person, a private product. Kept as hashes, so the tests don't
# write them out either: sha256 of the lowercased word, first 16 hex digits. Add one with:
#   python3 -c 'import hashlib,sys; print(hashlib.sha256(sys.argv[1].lower().encode()).hexdigest()[:16])' <word>
UNNAMED = {"0d31bc618d289b7e", "bbae7d24e16ffb81", "bd558de5f7945767", "ee4ee75a73756629"}
LENGTHS = (5, 8, 10)   # how long those names are: a longer word that starts with one of them counts too
# The one word among them that is also a CSS keyword (a blend mode): allowed where it is that.
CSS_BLEND = re.compile(r"(mix-blend-mode|--hw-grit-mode|background-blend-mode):\s*[a-z]+")


def named(text):
    """Does this text hold one of those names, as a word of its own or as part of a longer one (name, name-film, Nameco)?"""
    low = CSS_BLEND.sub("", str(text).lower())
    words = set(re.findall(r"[a-z0-9]+", low))
    if any(hashlib.sha256(w.encode()).hexdigest()[:16] in UNNAMED for w in words):
        return True
    return any(hashlib.sha256(w[:n].encode()).hexdigest()[:16] in UNNAMED for w in words for n in LENGTHS if len(w) > n)


def project(test):
    """Copy the fixture to a temp folder (removed when the test ends) and give it a .env no response may ever contain."""
    d = os.path.realpath(tempfile.mkdtemp(prefix="spliced-fx-"))
    test.addCleanup(shutil.rmtree, d, ignore_errors=True)
    root = os.path.join(d, "project")
    shutil.copytree(FIXTURE, root)
    with open(os.path.join(root, ".env"), "w") as f:
        f.write(f"UNSPLASH_ACCESS_KEY={SENTINEL}\n")
    return root


def as_person(script):
    """How to start one of Spliced's scripts as a person would, whoever runs the tests (asperson.py): the start of a command line."""
    return [sys.executable, os.path.join(HERE, "asperson.py"), str(os.getpid()), os.path.join(TOOLS, script)]


def at_keyboard(root, *args, answer="y", under=(), **extra):
    """A `spliced` command typed by a person in a terminal of their own, who answers what it asks. What subprocess.run returns,
    with everything said in stdout. `under`: a program that runs the command instead of the person (a stand-in for an AI)."""
    import cli, person, pty, subprocess
    env = {k: v for k, v in os.environ.items() if not k.startswith(("SPLICED_", "CUTTING_ROOM_")) and k not in person.SIGNS}
    argv = [*under, *as_person(cli.COMMANDS[args[0]][0]), *args[1:]]
    ours, theirs = pty.openpty()
    p = subprocess.Popen(argv, stdin=theirs, stdout=theirs, stderr=theirs, cwd=root, start_new_session=True, env={**env, "SPLICED_PROJECT": root, **extra})
    os.close(theirs)
    os.write(ours, (answer + "\n").encode())
    out = b""
    while True:
        try:
            got = os.read(ours, 65536)
        except OSError:   # (Linux says it this way when the other end closes)
            break
        if not got:
            break
        out += got
    os.close(ours)
    code = p.wait(timeout=60)
    return subprocess.CompletedProcess(argv, code, out.decode("utf-8", "replace").replace("\r\n", "\n"), "")


def fake_npm(bin_dir):
    """A stand-in for npm in bin_dir: `npm ci|install` in a folder puts every package its package.json lists (or just
    remotion) in node_modules/, as the real one would."""
    npm = os.path.join(bin_dir, "npm")
    put = ("import json, os\ntry:\n    p = json.load(open('package.json'))\nexcept (OSError, ValueError):\n    p = {}\n"
           "for n in [d for k in ('dependencies', 'devDependencies') for d in p.get(k) or {}] or ['remotion']:\n"
           "    os.makedirs(os.path.join('node_modules', n), exist_ok=True)\n")
    with open(npm, "w") as f:
        f.write(f"#!/bin/sh\necho \"npm $1 (stand-in)\"\n{shlex.quote(sys.executable)} -c {shlex.quote(put)}\necho 'added 1 package'\n")
    os.chmod(npm, 0o755)
    return npm


def next_import(ask, timeout=300):
    """`imports next` once a job is ready for an agent: a profile job digests its sources first (digest.py), which
    takes a while on a machine where the digest's packages aren't installed yet. ask() runs it: (code, output)."""
    import time
    end = time.time() + timeout
    while True:
        code, out = ask()
        if "Nothing is waiting" not in out or time.time() > end:
            return code, out
        time.sleep(1)
