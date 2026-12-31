"""Shared by the tests: where things are, and a throwaway copy of the fixture project."""
import atexit, contextlib, hashlib, os, re, runpy, shlex, shutil, subprocess, sys, tempfile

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
# The limits are kept in the account's own home, whatever the environment says (limits.folder), so no environment a test makes would
# keep it from the real ones. Here that home is the one above, and the real settings are closed, whatever a test does (run_on_top/).
os.environ.pop("TESTS_ACCOUNT", None)
_SEAM = os.path.join(HERE, "run_on_top")
_TOP = runpy.run_path(os.path.join(_SEAM, "sitecustomize.py"))
_TOP["keep_out"]()
REAL_HOME = _TOP["home"]()   # (only to say that something isn't there)
_TOP["account"](os.environ["HOME"])


# And so it is for every command a test starts, with whatever environment: its account's home is the test's own, or the HOME it is given.
def _with_seam(env):
    env = {os.fsdecode(k): os.fsdecode(v) for k, v in (os.environ if env is None else env).items()}
    home = env.get("HOME") or ""
    env.setdefault("TESTS_ACCOUNT", home if os.path.isabs(home) and os.path.realpath(home) != os.path.realpath(_HOME) else os.environ["HOME"])
    env["PYTHONPATH"] = os.pathsep.join([*(p for p in env.get("PYTHONPATH", "").split(os.pathsep) if p and p != _SEAM), _SEAM])
    return env


_START = subprocess.Popen.__init__
_LAUNCHER = os.path.join(HERE, "launcher_seam.js")   # (the npm command starts its Python clean, without that: it is put in there)


def _launches(args):
    return not isinstance(args, (str, bytes)) and any(os.path.basename(os.fsdecode(a)) == "spliced.js" for a in args if isinstance(a, (str, bytes, os.PathLike)))


def _started(self, args, *more, **kw):
    if len(more) > 9:
        raise TypeError("a test names Popen's env")
    env = _with_seam(kw.get("env"))
    if not isinstance(args, (str, bytes, os.PathLike)):
        args = list(args)
        if _launches(args):
            env["NODE_OPTIONS"] = f'{env.get("NODE_OPTIONS", "")} --require "{_LAUNCHER}"'.strip()
    _START(self, args, *more, **{**kw, "env": env})


subprocess.Popen.__init__ = _started


def _reached():
    try:
        return os.path.getsize(_TOP["REAL"])
    except OSError:
        return 0


def _none_reached(before=_reached()):   # (code that lets an error pass can hide that it was stopped)
    if _reached() > before:
        print(f"A test, or what it started, reached for the real settings: {_TOP['REAL']}", file=sys.stderr, flush=True)
        os._exit(1)


atexit.register(_none_reached)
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


def on_top(home, *more):
    """For a test's environment: what runs the tests isn't above them, and `home` is this account's (run_on_top/). `more`: folders to go on the
    PYTHONPATH too."""
    return {"TESTS_RUN": str(os.getpid()), "TESTS_ACCOUNT": home, "PYTHONPATH": os.pathsep.join([_SEAM, *more])}


AN_AI = f"#!{sys.executable}\nimport os, subprocess, sys\nsys.exit(subprocess.call(sys.argv[1:], close_fds=False))\n"   # (written as <folder>/claude, and run with a command after it)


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


FAKE_NPM = r"""
import json, os, sys, time
if sys.argv[1:3] == ["config", "get"]:   # (this person's own registry)
    print(os.environ.get("FAKE_NPM_REGISTRY") or "https://registry.npmjs.org/"); sys.exit(0)
print("npm " + " ".join(sys.argv[1:2]) + " (stand-in)")
say = os.environ.get("FAKE_NPM", "")          # fail: the registry is away
says = os.environ.get("FAKE_NPM_SAYS", "")    # (or a file that says it, which a test can change: "wait" until it says something else)
while says and os.path.exists(says):
    say = open(says).read().strip()
    if say != "wait":
        break
    time.sleep(.05)
with open(os.path.join(os.environ.get("FAKE_NPM_LOG") or os.devnull), "a") as f:
    f.write(json.dumps({"args": sys.argv[1:], "cwd": os.getcwd(), "npmrc": os.path.exists(".npmrc"), "env": sorted(k for k in os.environ if k.lower().startswith("npm_config_") or k == "NODE_OPTIONS")}) + "\n")
if say == "fail":
    print("npm error network"); sys.exit(1)
try:
    pkg = json.load(open("package.json"))
except (OSError, ValueError):
    pkg = {}
wants = {n: v for k in ("dependencies", "devDependencies") for n, v in (pkg.get(k) or {}).items()} or {"remotion": "1.0.0"}
try:
    lock = json.load(open("package-lock.json"))["packages"]
except (OSError, ValueError, KeyError):
    lock = {}
if "--package-lock-only" in sys.argv:
    top = {k: pkg[k] for k in ("dependencies", "devDependencies") if pkg.get(k)}
    lock = {"": top, **{f"node_modules/{n}": {**({} if (lock.get(f"node_modules/{n}") or {}).get("version") != v.lstrip("^") else lock[f"node_modules/{n}"]),
                                              "version": v.lstrip("^"), "resolved": os.environ.get("FAKE_NPM_FROM", "https://registry.npmjs.org/") + n} for n, v in wants.items()}}
    json.dump({"lockfileVersion": 3, "packages": lock}, open("package-lock.json", "w"))
    sys.exit(0)
hashes = os.environ.get("FAKE_NPM_LOCK")   # (the lock an install is held to, to look at)
if hashes:
    json.dump(lock, open(hashes, "w"))
for n, v in wants.items():
    d = os.path.join("node_modules", *n.split("/"))
    os.makedirs(d, exist_ok=True)
    json.dump({"name": n, "version": (lock.get(f"node_modules/{n}") or {}).get("version") or v.lstrip("^")}, open(os.path.join(d, "package.json"), "w"))
os.makedirs(os.path.join("node_modules", ".bin"), exist_ok=True)
with open(os.path.join("node_modules", ".bin", "remotion"), "w") as f:   # (its films build unless a source file says they don't)
    f.write('#!/bin/sh\necho "remotion $1"\n[ "$1" = bundle ] && grep -rq WONT_BUILD src && { echo "Error: WONT_BUILD"; exit 1; }\nexit 0\n')
os.chmod(os.path.join("node_modules", ".bin", "remotion"), 0o755)
print("added 1 package")
"""


def fake_npm(bin_dir):
    """A stand-in for npm in bin_dir: it writes a lock, and puts every package package.json lists (or just remotion) in node_modules/, as
    the real one would, with a stand-in for Remotion's own command. FAKE_NPM=fail: the registry is away. FAKE_NPM_LOG: how it was run."""
    npm = os.path.join(bin_dir, "npm")
    with open(npm + ".py", "w") as f:
        f.write(FAKE_NPM)
    with open(npm, "w") as f:
        f.write(f"#!/bin/sh\nexec {shlex.quote(sys.executable)} {shlex.quote(npm + '.py')} \"$@\"\n")
    os.chmod(npm, 0o755)
    return npm


@contextlib.contextmanager
def no_import_worker(root):
    """What a request queues stays queued: importer.py takes this process for its worker. The jobs are gone again after."""
    jobs = os.path.join(root, ".cache", "imports")
    os.makedirs(jobs, exist_ok=True)
    with open(os.path.join(jobs, "worker.pid"), "w") as f:
        f.write(str(os.getpid()))
    try:
        yield
    finally:
        shutil.rmtree(jobs)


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
