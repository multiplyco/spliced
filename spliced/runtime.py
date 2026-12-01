"""Spliced's own tools for making films: Node.js 22, the HyperFrames command line and the Chrome it renders with, and
ffmpeg, kept in a folder of Spliced's own. A Mac with none of them renders films after one `runtime install`, and
nothing outside that folder changes: no Homebrew, no shell profile, no password.

  spliced runtime                    what is in it, and what is missing
  spliced runtime --json             the same, for the Mac app
  spliced runtime install [--json]   get what is missing (--json: one line of progress at a time, for the Mac app)

The folder: ~/Library/Application Support/Spliced/runtime on a Mac, ~/.local/share/spliced/runtime elsewhere
(SPLICED_SUPPORT_DIR names another place for Spliced's own files, for checks). Its bin/ goes first on the PATH of
everything Spliced runs (activate(), called by cli.py; the Mac app's Engine.swift does the same for what it starts).

  Node.js     the pinned release from nodejs.org for this machine, its SHA-256 checked against the one written here
              and against nodejs.org's SHASUMS256.txt for that release
  HyperFrames the pinned version (hfcli.VERSION), installed with that Node's npm
  Chrome      `hyperframes browser ensure`: the Chrome headless shell HyperFrames pins, kept in this folder
  ffmpeg      only when the machine has none: a ready-built one, installed with uv into this folder

Goes online only when asked to install, and never with SPLICED_OFFLINE set. Needs no project.
Standard library only.
"""
import functools, json, os, platform, re, shutil, subprocess, sys, tempfile   # (the rest only when installing: cli.py imports this for every command)

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import hfcli  # noqa: E402

NODE_VERSION = "22.23.5"
# nodejs.org/dist/v<NODE_VERSION>/SHASUMS256.txt, copied in when the pin moves: a download must match both this and
# the published list. To move the pin: change NODE_VERSION and these four lines together.
NODE_SHA256 = {
    "darwin-arm64": "e7131995759b61a0170b646010d2ad35a5d37b4cb0d471f3e8317eac6f742f3d",
    "darwin-x64": "c53383238206b9ae4db23c5d8a63645e2e753bec8ab51a49cc81939aa64e9422",
    "linux-arm64": "8bd3dc69eee8f3f226315a80d7d1d4faccf217a4c8fae500168ac2e38f3bdba3",
    "linux-x64": "c54118104acc524633b5abe106bbf44a53126ec8b4e5fa105cb92b5d7de8a1a1",
}
NODE_DIST = "https://nodejs.org/dist"
STEPS = (("node", "Node.js"), ("hyperframes", "HyperFrames"), ("chrome", "Chrome for rendering"), ("ffmpeg", "ffmpeg"))


def support_dir():
    named = os.environ.get("SPLICED_SUPPORT_DIR", "").strip()
    if named:
        return os.path.abspath(os.path.expanduser(named))
    if sys.platform == "darwin":
        return os.path.expanduser("~/Library/Application Support/Spliced")
    return os.path.join(os.environ.get("XDG_DATA_HOME") or os.path.expanduser("~/.local/share"), "spliced")


def where():
    """The runtime's places: {root, bin, node, hyperframes, cache, ffmpeg}."""
    root = os.path.join(support_dir(), "runtime")
    return {"root": root, "bin": os.path.join(root, "bin"), "node": os.path.join(root, "node"),
            "hyperframes": os.path.join(root, "hyperframes"), "cache": os.path.join(root, "hyperframes-cache"),
            "ffmpeg": os.path.join(root, "ffmpeg")}


def activate(env=None):
    """Put the runtime's bin/ first on the PATH, and point HyperFrames at the Chrome kept there, when they exist.
    Changes os.environ (or the dict given), so everything Spliced starts from here on finds them."""
    env = os.environ if env is None else env
    w = where()
    if os.path.isdir(w["bin"]):
        parts = [p for p in env.get("PATH", "").split(os.pathsep) if p and p != w["bin"]]
        env["PATH"] = os.pathsep.join([w["bin"], *parts])
    if os.path.isdir(os.path.join(w["cache"], "chrome")) and not env.get("HYPERFRAMES_CACHE_DIR"):
        env["HYPERFRAMES_CACHE_DIR"] = w["cache"]
    return env


@functools.lru_cache(maxsize=None)
def machine():
    """nodejs.org's name for this machine: darwin-arm64, darwin-x64, linux-x64, linux-arm64; None when it has none.
    An Intel Python on an Apple silicon Mac still gets the arm64 Node: the hardware decides, not this process."""
    system = {"darwin": "darwin", "linux": "linux"}.get(sys.platform)
    if not system:
        return None
    arch = platform.machine().lower()
    if system == "darwin":
        try:
            if subprocess.run(["/usr/sbin/sysctl", "-n", "hw.optional.arm64"], capture_output=True, text=True, timeout=5).stdout.strip() == "1":
                arch = "arm64"
        except (OSError, subprocess.SubprocessError):
            pass
    arch = {"arm64": "arm64", "aarch64": "arm64", "x86_64": "x64", "amd64": "x64"}.get(arch)
    return f"{system}-{arch}" if arch and f"{system}-{arch}" in NODE_SHA256 else None


# ---------- what is here ----------

def _read(p):
    try:
        with open(p) as f:
            return f.read().strip()
    except OSError:
        return ""


def _hf_version():
    try:
        with open(os.path.join(where()["hyperframes"], "node_modules", "hyperframes", "package.json")) as f:
            return json.load(f).get("version")
    except (OSError, ValueError, AttributeError):
        return None


def status():
    """Each part: {id, label, ready, detail}. Asks nothing online and runs nothing slow."""
    w = where()
    node = os.path.join(w["node"], "bin", "node")
    node_ok = os.access(node, os.X_OK) and _read(os.path.join(w["node"], ".spliced-version")) == NODE_VERSION
    hf = _hf_version()
    chrome = hfcli.chrome(w["cache"])
    ff = _ffmpeg_here()
    rows = {
        "node": (node_ok, f"{NODE_VERSION}, in Spliced's folder" if node_ok else f"{NODE_VERSION} from nodejs.org" + ("" if machine() else ": not made for this machine")),
        "hyperframes": (hf == hfcli.VERSION, f"{hf}, in Spliced's folder" if hf == hfcli.VERSION else f"{hfcli.VERSION} from npm"),
        "chrome": (bool(chrome), "The Chrome headless shell HyperFrames pins, in Spliced's folder" if chrome else "The Chrome headless shell HyperFrames pins"),
        "ffmpeg": (bool(ff), ff or "A ready-built ffmpeg, only when this machine has none"),
    }
    return [{"id": k, "label": label, "ready": rows[k][0], "detail": rows[k][1]} for k, label in STEPS]


def _ffmpeg_here():
    """Where ffmpeg is, said briefly, or "" when there is no ffmpeg and ffprobe pair on the PATH (runtime's first)."""
    path = activate({"PATH": os.environ.get("PATH", "")})["PATH"]
    ff, fp = shutil.which("ffmpeg", path=path), shutil.which("ffprobe", path=path)
    if not (ff and fp):
        return ""
    return "In Spliced's folder" if os.path.realpath(ff).startswith(os.path.realpath(where()["root"]) + os.sep) else f"Already on this machine ({ff})"


def ready():
    return all(s["ready"] for s in status())


# ---------- getting it ----------

class Failed(Exception):
    """A step that couldn't be done, said as a sentence a person can act on."""


def _offline():
    if os.environ.get("SPLICED_OFFLINE"):
        raise Failed("Spliced is set to stay offline (SPLICED_OFFLINE), so it can't download anything")


def _get(url, dest, progress=None):
    """Download url to dest, reporting progress(fraction). Returns the SHA-256 of what arrived."""
    import hashlib, urllib.request
    _offline()
    h = hashlib.sha256()
    req = urllib.request.Request(url, headers={"User-Agent": "Spliced"})
    try:
        with urllib.request.urlopen(req, timeout=60) as r, open(dest, "wb") as f:
            total, done, last = int(r.headers.get("Content-Length") or 0), 0, -1
            while True:
                chunk = r.read(1 << 16)
                if not chunk:
                    break
                f.write(chunk)
                h.update(chunk)
                done += len(chunk)
                if progress and total:
                    pct = int(done * 100 / total)
                    if pct != last:
                        last = pct
                        progress(done / total)
    except OSError as e:
        raise Failed(f"The download from {url.split('/')[2]} didn't finish ({getattr(e, 'reason', None) or e}). Check the internet connection and try again")
    return h.hexdigest()


def _published_sha(name):
    """The SHA-256 nodejs.org publishes for a file of the pinned release, or None when the list can't be read."""
    try:
        with tempfile.TemporaryDirectory() as t:
            p = os.path.join(t, "SHASUMS256.txt")
            _get(f"{NODE_DIST}/v{NODE_VERSION}/SHASUMS256.txt", p)
            with open(p) as f:
                m = re.search(r"(?m)^([0-9a-f]{64})\s+" + re.escape(name) + r"$", f.read())
    except Failed:
        return None
    return m.group(1) if m else None


def _extract(archive, into):
    import tarfile
    with tarfile.open(archive) as tf:
        if hasattr(tarfile, "data_filter"):   # 3.12, and the security releases of 3.10 and 3.11
            tf.extractall(into, filter="data")
            return
        root = os.path.realpath(into)
        for m in tf.getmembers():   # an older Python: refuse anything that would land outside the folder
            target = os.path.realpath(os.path.join(into, m.name))
            if not (target == root or target.startswith(root + os.sep)) or m.isdev() or (m.issym() and os.path.isabs(m.linkname)):
                raise Failed(f"The Node.js archive has an entry Spliced won't unpack ({m.name})")
        tf.extractall(into)


def install_node(progress=None):
    m = machine()
    if not m:
        raise Failed(f"nodejs.org has no Node.js {NODE_VERSION} for this machine ({sys.platform} {platform.machine()}): install Node.js 22 yourself from https://nodejs.org/en/download")
    w = where()
    os.makedirs(w["root"], exist_ok=True)
    name = f"node-v{NODE_VERSION}-{m}.tar.gz"
    published = _published_sha(name)
    if published and published != NODE_SHA256[m]:
        raise Failed(f"nodejs.org lists a different checksum for {name} than the one this Spliced pins, so it wasn't installed. Update Spliced and try again")
    with tempfile.TemporaryDirectory(dir=w["root"], prefix=".node-") as t:
        archive = os.path.join(t, name)
        sha = _get(f"{NODE_DIST}/v{NODE_VERSION}/{name}", archive, progress)
        if sha != NODE_SHA256[m]:
            raise Failed(f"The Node.js download doesn't match its checksum, so it wasn't installed. Try again; if it keeps happening, something between this Mac and nodejs.org is changing it")
        _extract(archive, t)
        unpacked = os.path.join(t, name[:-len(".tar.gz")])
        if not os.access(os.path.join(unpacked, "bin", "node"), os.X_OK):
            raise Failed("The Node.js archive has no bin/node in it")
        with open(os.path.join(unpacked, ".spliced-version"), "w") as f:
            f.write(NODE_VERSION + "\n")
        old = w["node"] + ".old"
        shutil.rmtree(old, ignore_errors=True)
        if os.path.exists(w["node"]):
            os.rename(w["node"], old)
        os.rename(unpacked, w["node"])
        shutil.rmtree(old, ignore_errors=True)
    _link()


def _quiet_env():
    """What the runtime's own npm and HyperFrames run with: the runtime first, npm's cache kept in the runtime, and
    HyperFrames' Chrome kept there too, nothing sent home."""
    w = where()
    env = hfcli.env(dict(os.environ))
    env["PATH"] = os.pathsep.join([os.path.join(w["node"], "bin"), w["bin"], env.get("PATH", "")])
    env.update(npm_config_cache=os.path.join(w["root"], "npm-cache"), npm_config_update_notifier="false",
               npm_config_fund="false", npm_config_audit="false", HYPERFRAMES_CACHE_DIR=w["cache"], CI="1")
    return env


def _run(cmd, what, cwd=None, env=None, timeout=900):
    try:
        r = subprocess.run(cmd, cwd=cwd, env=env or _quiet_env(), capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        raise Failed(f"{what} took longer than {timeout // 60} minutes and was stopped. Check the internet connection and try again")
    except OSError as e:
        raise Failed(f"{what} couldn't start: {e}")
    if r.returncode:
        last = [l.strip() for l in (r.stdout + "\n" + r.stderr).splitlines() if l.strip()]
        raise Failed(f"{what} failed" + (f": {last[-1][:200]}" if last else f" (exit {r.returncode})"))
    return r.stdout


def install_hyperframes(progress=None):
    _offline()
    w = where()
    npm = os.path.join(w["node"], "bin", "npm")
    if not os.access(npm, os.X_OK):
        raise Failed("HyperFrames is installed with Spliced's own Node.js, which isn't here yet")
    os.makedirs(w["hyperframes"], exist_ok=True)
    with open(os.path.join(w["hyperframes"], "package.json"), "w") as f:
        json.dump({"name": "spliced-runtime", "private": True, "description": "HyperFrames, as Spliced runs it (spliced runtime)"}, f, indent=1)
    _run([npm, "install", "--omit=dev", "--no-audit", "--no-fund", f"hyperframes@{hfcli.VERSION}"], f"Installing HyperFrames {hfcli.VERSION}", cwd=w["hyperframes"])
    shutil.rmtree(os.path.join(w["root"], "npm-cache"), ignore_errors=True)   # only needed while installing
    if _hf_version() != hfcli.VERSION:
        raise Failed(f"npm finished, but HyperFrames {hfcli.VERSION} isn't where it should be")
    _link()


def install_chrome(progress=None):
    _offline()
    w = where()
    hf = os.path.join(w["hyperframes"], "node_modules", ".bin", "hyperframes")
    if not os.access(hf, os.X_OK):
        raise Failed("Chrome is fetched by HyperFrames, which isn't here yet")
    os.makedirs(w["cache"], mode=0o755, exist_ok=True)
    _run([hf, "browser", "ensure"], "Getting Chrome for rendering", cwd=w["root"])
    if not hfcli.chrome(w["cache"]):
        raise Failed("HyperFrames finished, but its Chrome isn't where it should be")


def install_ffmpeg(progress=None):
    if _ffmpeg_here():
        return
    _offline()
    uv = shutil.which("uv")
    if not uv:
        raise Failed("A ready-built ffmpeg is installed with uv, which isn't on this machine")
    w = where()
    tools, bins = os.path.join(w["ffmpeg"], "tools"), os.path.join(w["ffmpeg"], "bin")
    env = {**os.environ, "UV_TOOL_DIR": tools, "UV_TOOL_BIN_DIR": bins}
    _run([uv, "tool", "install", "--quiet", "static-ffmpeg"], "Installing a ready-built ffmpeg", env=env)
    out = _run([os.path.join(bins, "static_ffmpeg_paths")], "Unpacking ffmpeg", env=env)   # the first call unpacks the binaries
    found = dict(re.findall(r"(?m)^(FFMPEG|FFPROBE)=(.+)$", out))
    real = {"ffmpeg": found.get("FFMPEG", "").strip(), "ffprobe": found.get("FFPROBE", "").strip()}
    if not all(os.path.isfile(p) for p in real.values()):
        raise Failed("ffmpeg was installed, but its programs aren't where it said")
    _link(real)


def _link(extra=None):
    """bin/: links to node, npm, npx, hyperframes and (when the runtime has them) ffmpeg and ffprobe."""
    w = where()
    os.makedirs(w["bin"], exist_ok=True)
    want = {n: os.path.join(w["node"], "bin", n) for n in ("node", "npm", "npx")}
    want["hyperframes"] = os.path.join(w["hyperframes"], "node_modules", ".bin", "hyperframes")
    for n in ("ffmpeg", "ffprobe"):
        cur = os.path.join(w["bin"], n)
        if extra and n in extra:
            want[n] = extra[n]
        elif os.path.islink(cur):
            want[n] = os.readlink(cur)
    for n, target in want.items():
        p = os.path.join(w["bin"], n)
        if not os.path.exists(target):
            continue
        if os.path.lexists(p):
            os.remove(p)
        os.symlink(target, p)


INSTALL = {"node": install_node, "hyperframes": install_hyperframes, "chrome": install_chrome, "ffmpeg": install_ffmpeg}


def install(say):
    """Get every part that is missing, in order, telling say(event) as it goes. Stops at the first that fails.
    Events: {"event": "step", "id", "label", "n", "of", "state": working|done|skipped|failed, "detail"},
    {"event": "progress", "id", "fraction"}, and last {"event": "end", "ok", "error"?}."""
    rows = status()
    for n, row in enumerate(rows, 1):
        base = {"event": "step", "id": row["id"], "label": row["label"], "n": n, "of": len(rows)}
        if row["ready"]:
            say({**base, "state": "skipped", "detail": row["detail"]})
            continue
        say({**base, "state": "working", "detail": row["detail"]})
        try:
            INSTALL[row["id"]](lambda f, i=row["id"]: say({"event": "progress", "id": i, "fraction": round(f, 3)}))
        except Failed as e:
            say({**base, "state": "failed", "detail": str(e)})
            say({"event": "end", "ok": False, "error": str(e)})
            return False
        now = next(s for s in status() if s["id"] == row["id"])
        say({**base, "state": "done", "detail": now["detail"]})
    say({"event": "end", "ok": True})
    return True


def _printer(as_json):
    if as_json:
        return lambda e: print(json.dumps(e), flush=True)

    def say(e):
        if e["event"] == "step":
            mark = {"working": "...", "done": "done", "skipped": "already here", "failed": "failed"}[e["state"]]
            print(f"[{e['n']}/{e['of']}] {e['label']}: {mark}" + (f"\n      {e['detail']}" if e["state"] in ("failed", "done") else ""), flush=True)
        elif e["event"] == "end" and e["ok"]:
            print(f"\nEverything is in {where()['root']}. Nothing else on this machine was changed.", flush=True)
    return say


def main(argv=None):
    a = list(sys.argv[1:] if argv is None else argv)
    as_json = "--json" in a
    a = [x for x in a if x != "--json"]
    if a[:1] in (["-h"], ["--help"], ["help"]):
        return print(__doc__.strip())
    if a[:1] == ["install"]:
        sys.exit(0 if install(_printer(as_json)) else 1)
    if a and a[0] != "status":
        sys.exit(f"spliced runtime: no subcommand {a[0]!r}\n\n{__doc__.strip()}")
    rows = status()
    if as_json:
        return print(json.dumps({"root": where()["root"], "ready": all(r["ready"] for r in rows), "parts": rows}, indent=1))
    print(f"Spliced's own tools, in {where()['root']}:")
    for r in rows:
        print(f"  {'✓' if r['ready'] else '✗'} {r['label']}: {r['detail']}")
    if not all(r["ready"] for r in rows):
        import cli   # how to write a Spliced command for this person (there may be no project, so not paths.CLI)
        print(f"\nGet what is missing (downloads it into that folder, nothing else changes): {cli._cli_name()} runtime install")


if __name__ == "__main__":
    main()
