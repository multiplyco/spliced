"""The HyperFrames command line, as Spliced runs it: one pinned version, nothing sent home.

HyperFrames (npm `hyperframes`, Apache-2.0) checks, snapshots and renders HTML films. Spliced runs it:
  - from HYPERFRAMES_CLI when that names a binary (the hosted image, the tests),
  - else a `hyperframes` on the PATH,
  - else `npx --yes hyperframes@<VERSION>`, so every machine runs the same version without installing anything.
Every run has its telemetry, update check and skill installs switched off.
"""
import glob, os, re, shutil, subprocess

VERSION = "0.10.52"
CHROME = "158.0.8127.107"   # the Chrome headless shell hyperframes@VERSION pins (its managedChromeVersion): moves with VERSION
# Moving them: README.md, "Keeping its Chrome current". CI has no HyperFrames, so tests/test_hfshapes.py and tests/test_hf.py must be
# run by hand with HYPERFRAMES_CLI set to the new one: `film check --shapes` answers a question HyperFrames asks inside its page.
QUIET = {"HYPERFRAMES_NO_TELEMETRY": "1", "DO_NOT_TRACK": "1", "HYPERFRAMES_NO_UPDATE_CHECK": "1", "HYPERFRAMES_SKIP_SKILLS": "1"}


def argv(*args):
    """The command to run `hyperframes <args>`."""
    own = os.environ.get("HYPERFRAMES_CLI")
    if own and os.path.isfile(own) and os.access(own, os.X_OK):
        return [own, *map(str, args)]
    found = shutil.which("hyperframes")
    if found:
        return [found, *map(str, args)]
    return ["npx", "--yes", f"hyperframes@{VERSION}", *map(str, args)]


def env(base=None):
    """The environment it runs in: the caller's, with HyperFrames kept quiet."""
    return {**(os.environ if base is None else base), **QUIET}


def available():
    """Can HyperFrames run here (its own binary, or npx to fetch it)?"""
    own = os.environ.get("HYPERFRAMES_CLI")
    return bool(own and os.path.isfile(own)) or bool(shutil.which("hyperframes")) or bool(shutil.which("npx"))


def node_major(ask=None):
    """Node's major version on the PATH (22 for v22.3.0): 0 when it doesn't say, None when there is no Node.
    ask(cmd) -> the first line it prints (the doctor passes its cached one)."""
    if not shutil.which("node"):
        return None
    try:
        said = (ask or (lambda cmd: subprocess.run(cmd, capture_output=True, text=True, timeout=8).stdout))(["node", "--version"])
    except (OSError, subprocess.SubprocessError):
        return 0
    m = re.search(r"(\d+)\.\d+", said or "")
    return int(m.group(1)) if m else 0


def chrome(cache=None):
    """The Chrome headless shell the pinned HyperFrames renders with, if it has fetched it: in `cache`, or where
    HyperFrames keeps it (HYPERFRAMES_CACHE_DIR, else ~/.cache/hyperframes). None when it hasn't yet (another
    version doesn't count): the first render fetches it. Looked for on disk only, so asking is quick."""
    roots = [cache] if cache else [os.environ.get("HYPERFRAMES_CACHE_DIR") or os.path.expanduser("~/.cache/hyperframes")]
    for root in roots:
        for p in sorted(glob.glob(os.path.join(root, "chrome", "chrome-headless-shell", f"*-{CHROME}", "*", "chrome-headless-shell"))):
            if os.path.isfile(p) and os.access(p, os.X_OK):
                return p
    return None


def readiness(cli="spliced", ask=None, brew=False):
    """Can HyperFrames films render here? {state: ok|missing, detail, fix}. Needs Node 22 or newer and the command
    line (its own binary, or npx to fetch the pinned version on the first render); its Chrome is fetched on the first
    render when it isn't here yet. Asked locally: nothing is fetched. cli: how to write a Spliced command for this
    person; ask(cmd): the first line a program prints (the doctor's, cached); brew: Homebrew is on this machine."""
    import plugins
    major = node_major(ask)
    own = argv("--version")[0]
    said = lambda cmd: (ask(cmd) if ask else subprocess.run(cmd, capture_output=True, text=True, timeout=8).stdout.strip()) or "?"
    via = f"hyperframes {said([own, '--version'])} ({own})" if own != "npx" else f"npx fetches hyperframes {VERSION} on the first render"
    found = chrome()
    via += f"; its Chrome is here ({found})" if found else "; its Chrome comes with the first render"
    get = plugins.install_hint("node") or "Install Node.js 22 or newer from https://nodejs.org/en/download"   # (a plug-in may bring its own)
    if major is None:
        return {"state": "missing", "detail": "Needs Node.js 22 or newer, and Node isn't installed", "fix": "brew install node" if brew else get}
    if major < 22:
        return {"state": "missing", "detail": f"Node {major or '(version unknown)'}: HyperFrames needs 22 or newer", "fix": "brew upgrade node" if brew else get}
    if not available():
        return {"state": "missing", "detail": f"Node {major}, but npx isn't on the PATH", "fix": get}
    return {"state": "ok", "detail": f"Node {major}; {via}", "fix": ""}


def warm(say=print):
    """Have the pinned command line and its Chrome ready before the first render: `hyperframes --version` (npx
    fetches the package the first time) and `hyperframes browser ensure`. Returns True when both went through."""
    for args, what in ((("--version",), f"HyperFrames {VERSION}"), (("browser", "ensure"), "its Chrome")):
        try:
            r = subprocess.run(argv(*args), env=env(), capture_output=True, text=True, timeout=900, stdin=subprocess.DEVNULL)
        except (OSError, subprocess.SubprocessError) as e:
            say(f"  {what}: couldn't run ({e})")
            return False
        if r.returncode:
            last = [l.strip() for l in (r.stdout + "\n" + r.stderr).splitlines() if l.strip()]
            say(f"  {what}: failed" + (f" ({last[-1][:160]})" if last else ""))
            return False
        say(f"  {what}: ready" + (f" ({chrome()})" if args[0] == "browser" and chrome() else ""))
    return True
