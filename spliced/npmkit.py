"""The packages a project's Remotion films render with (remotion/node_modules): installed when they are missing, and brought to what
this Spliced ships when the person says so.

A project's remotion/ carries package.json and its lock, never node_modules (a fresh clone, a new worktree, a teammate's machine).
Whatever npm does here, it does the same way:

  - in a room of Spliced's own, outside the project (writefile.room), from a copy of package.json and the lock. What it made comes
    into the project whole, by a rename, or not at all: an install that fails leaves the packages that were there.
  - without the project's own .npmrc, without any package's install script, and with no git: what the project's lock names comes from
    npm's public registry, or it is left alone (`_why_not`).
  - a package Spliced ships has to hold what it held when Spliced was released (kit/lock.json, made by scripts/kit_lock.py).

An update (`plan`, `update`) moves the versions Spliced itself once wrote to the ones it writes now, all of Remotion together, and
brings the kit's own files with them. It is the person's: a click in the app, or a command at their own keyboard. What they chose
themselves is never moved (`plan`'s "why").

Standard library only.
"""
import contextlib, datetime, hashlib, json, os, re, secrets, shlex, shutil, subprocess, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kit, paths, writefile

# When the update happens. "ask": the app offers it, once per project after a Spliced that brings something. "open": by itself, when the
# project is opened. "hold": as "ask", and Remotion films don't render until it is answered.
TRIGGER = "ask"

# What a project's package.json may still say because an older Spliced wrote it. When a version in kit/project/package.json moves, the
# one it had goes in here ("remotion" stands for every @remotion package too). Anything else is the person's own choice.
WAS = {"remotion": ("4.0.527",)}

JOB = os.path.join(paths.CACHE, "npm-install.json")
LOG = os.path.join(paths.CACHE, "npm-install.log")
ASKED = os.path.join(paths.CACHE, "kit-asked.json")
BEFORE = os.path.join(paths.CACHE, "packages-before")   # the package.json and the lock an update replaced
MODULES = os.path.join(paths.REMOTION, "node_modules")
PACKAGE, LOCK = (os.path.join(paths.REMOTION, n) for n in ("package.json", "package-lock.json"))
SECTIONS = ("dependencies", "devDependencies")
PUBLIC = "https://registry.npmjs.org/"
SPACE = 2 << 30   # what an update wants free: the new packages, npm's own copy of them, and the old ones until the end
FLAGS = ["--ignore-scripts", "--no-audit", "--no-fund", f"--git={os.devnull}"]
OURS = ("userconfig", "globalconfig")   # what of npm's settings a program npm itself started still takes from it (see `clean_env`)
KEEP_ENV = (*OURS, "cache", "registry", "proxy", "https_proxy", "noproxy", "ca", "cafile", "strict_ssl", "offline", "prefer_offline")


class Stopped(Exception):
    """Why it didn't happen, in a sentence for the person."""


# ---------- what the project has ----------
def _read(p):
    """A JSON table of the project's, or None when it isn't there. Stopped when it can't be read."""
    try:
        d = paths.read_json(p)
    except FileNotFoundError:
        return None
    except (OSError, ValueError):
        raise Stopped(f"{paths.rel(p)} can't be read") from None
    if not isinstance(d, dict):
        raise Stopped(f"{paths.rel(p)} can't be read")
    return d


def _deps(pkg):
    """[(section, name, version)] of what a package.json lists."""
    return [(s, n, v) for s in SECTIONS for n, v in (pkg.get(s) if isinstance(pkg.get(s), dict) else {}).items()]


def _shipped(name):
    with open(os.path.join(kit.KIT, name), encoding="utf-8") as f:
        return json.load(f)


def _family(name):
    return name == "remotion" or name.startswith("@remotion/")


def _named(where):
    """The package a key of a lock's "packages" is about: node_modules/a/node_modules/@b/c -> @b/c."""
    return where.rsplit("node_modules/", 1)[-1]


def _packages(lock):
    p = lock.get("packages") if isinstance(lock, dict) else None
    return {k: v for k, v in p.items() if isinstance(v, dict)} if isinstance(p, dict) else {}


def _installed(name):
    try:
        v = paths.read_json(os.path.join(MODULES, *name.split("/"), "package.json")).get("version")
        return v if isinstance(v, str) else None
    except (OSError, ValueError, AttributeError):
        return None


def _drift(pkg, lock):
    """[(name, what is installed, what the lock names)] where the two differ: somebody brought another lock (git, a teammate)."""
    held, out = _packages(lock), []
    for _, n, _ in _deps(pkg):
        want, have = (held.get("node_modules/" + n) or {}).get("version"), _installed(n)
        if isinstance(want, str) and have and have != want:
            out.append((n, have, want))
    return out


def _lists_all(pkg, lock):
    top = _packages(lock).get("")
    if not top:   # (no lock, or one in npm's old form)
        return False
    held = {(s, n): v for s, n, v in _deps(top)}
    return all(held.get((s, n)) == v for s, n, v in _deps(pkg))


def _npmrc():
    """What in the project's own npm settings keeps Spliced's npm out of it, or None: a registry other than the public one, or a sign-in.
    Those beside its spliced.json count as well as remotion/'s."""
    for d in (paths.REMOTION, paths.ROOT):
        p = os.path.join(d, ".npmrc")
        if not os.path.lexists(p):
            continue
        try:
            lines = paths.read_text(p).splitlines()
        except (OSError, ValueError):
            return f"{paths.rel(p)} can't be read, so Spliced can't tell where this project's packages come from"
        for line in lines:
            key, _, value = (x.strip().strip("\"'") for x in line.partition("="))
            if key.startswith("//") or (key.lower().split(":")[-1] == "registry" and value.rstrip("/") != PUBLIC.rstrip("/")):
                return f"{paths.rel(p)} names a package registry of this project's own, and Spliced doesn't use a project's npm settings"
    return None


def _outside(v):
    """Is a version one that npm would get from somewhere other than a registry (git, a folder, an address)?"""
    return not isinstance(v, str) or bool(re.search(r"[:/\\]", re.sub(r"^npm:(@[\w.~-]+/)?", "", v.removeprefix("$"))))


def _overridden(table):
    """[(name, version)] of a package.json's overrides, however deep."""
    out = []
    for n, v in table.items() if isinstance(table, dict) else ():
        out += _overridden(v) if isinstance(v, dict) else [(n, v)]
    return out


def _elsewhere(pkg, lock, hosts=(PUBLIC,)):
    """A package that comes from somewhere other than npm's public registry (git, a folder, another address), or None. hosts: what else
    counts, for a lock npm made just now, which names the registry of this person's own settings."""
    for _, n, v in _deps(pkg):
        if not re.fullmatch(r"(@[\w.~-]+/)?[\w.~-]+", n) or n in (".", "..") or _outside(v):
            return n
    for n, v in _overridden(pkg.get("overrides")):
        if _outside(v):
            return str(n)
    for k, v in _packages(lock).items():
        if k and (not k.startswith("node_modules/") or ".." in k.split("/") or v.get("link")
                  or (v.get("resolved") and not str(v["resolved"]).startswith(hosts))):
            return _named(k)
    return None


def _why_not(pkg, lock):
    """Why Spliced doesn't run npm in this project, or None. The same for an install and an update."""
    where = paths.rel(paths.REMOTION)
    if os.path.islink(MODULES):
        return f"{where}/node_modules is a link to another folder"
    for name, what in (("pnpm-lock.yaml", "pnpm"), ("yarn.lock", "yarn"), ("bun.lock", "bun"), ("bun.lockb", "bun"), ("npm-shrinkwrap.json", "npm's shrinkwrap file")):
        if os.path.lexists(os.path.join(paths.REMOTION, name)):
            return f"This project uses {what} for its packages ({where}/{name})"
    own = _npmrc()
    if own:
        return own
    if pkg.get("workspaces"):
        return f"{where}/package.json has npm workspaces"
    odd = _elsewhere(pkg, lock)
    return f"{odd} comes from somewhere other than npm's public registry" if odd else None


def _scripted(lock):
    """Packages with an install script that Spliced doesn't know: it doesn't run them, so they may not work."""
    known = {_named(k) for k, v in _packages(_shipped("lock.json")).items() if v.get("hasInstallScript")}
    return sorted({_named(k) for k, v in _packages(lock).items() if k and v.get("hasInstallScript") and not v.get("optional")} - known)


def _job():
    try:
        j = paths.read_json(JOB)
        return j if isinstance(j, dict) else {}
    except (OSError, ValueError):
        return {}


def _alive(pid):
    try:
        os.kill(int(pid), 0)
        return True
    except (OSError, OverflowError, TypeError, ValueError):
        return False


def _working(j):
    if not j or "exit" in j:
        return False
    try:   # (just started: `start` hasn't said which process yet)
        new = j.get("pid") is None and abs((datetime.datetime.now() - datetime.datetime.fromisoformat(j["started"])).total_seconds()) < 10
    except (KeyError, TypeError, ValueError):
        new = False
    return new or _alive(j.get("pid"))


def packages():
    """{state: none|ok|older|installing|failed|left|missing|no-npm, ...}. none: no remotion/package.json, nothing to install. older:
    they are there, at other versions than the lock names. left: Spliced doesn't install them here (`why`)."""
    if not os.path.isfile(PACKAGE):
        return {"state": "none"}
    j = _job()
    if _working(j) and j.get("what") != "update":
        return {"state": "installing", "started": j.get("started"), "log": paths.rel(LOG)}
    try:
        pkg, lock = _read(PACKAGE) or {}, _read(LOCK)
    except Stopped as e:
        return {"state": "left", "why": str(e)}
    names = [n for _, n, _ in _deps(pkg)] or ["remotion"]
    if all(os.path.isdir(os.path.join(MODULES, *n.split("/"))) for n in names):
        drift = _drift(pkg, lock)
        return {"state": "older", "drift": drift} if drift else {"state": "ok"}
    why = _why_not(pkg, lock)
    if why:
        return {"state": "left", "why": why}
    if j.get("exit") and j.get("what") != "update":
        try:
            tail = [x for x in paths.read_text(LOG).splitlines() if x.strip()][-6:]
        except (OSError, ValueError):
            tail = []
        return {"state": "failed", "ended": j.get("ended"), "log": paths.rel(LOG), "tail": tail, "said": str(j.get("said") or "")[:400]}
    return {"state": "missing" if shutil.which("npm") else "no-npm"}


def by_hand():
    """What a person runs themselves where Spliced leaves the packages to them."""
    return f"cd {shlex.quote(paths.rel(paths.REMOTION))} && npm install"


# ---------- what an update would do ----------
def plan():
    """None when there is nothing to bring. Else {moves: {name: [from, to]}, files: [the kit's files that are older], edited: [kept],
    package: the new package.json, why: why Spliced leaves this project's packages alone, or None}."""
    if not os.path.isfile(PACKAGE):
        return None
    try:
        pkg, lock = _read(PACKAGE) or {}, _read(LOCK)
    except Stopped as e:
        return {"moves": {}, "files": [], "edited": [], "package": None, "why": str(e)} if kit.remotion_behind() else None
    want = {n: v for _, n, v in _deps(_shipped("project/package.json"))}
    new, moves, own = json.loads(json.dumps(pkg)), {}, []
    for s, n, v in _deps(pkg):
        key = "remotion" if _family(n) else n
        to = want.get(key)
        if to is None or v == to:
            continue
        if v in WAS.get(key, ()):
            new[s][n], moves[n] = to, [v, to]
        elif not (kit._exact(v) and kit._exact(to) and kit._exact(v) > kit._exact(to)):
            own.append(f"{'Remotion' if _family(n) else n} {v}"[:80])
        elif _family(n):
            own.append(f"Remotion {v}"[:80])
    own += [k for k in ("overrides", "resolutions") if pkg.get(k)] if moves else []
    st = kit.status()
    files = st["stale"] + st["missing"] if st["installed"] else []
    if files:   # (what the kit's new files import, and this project lacks)
        listed = {n for _, n, _ in _deps(new)}
        for s, wanted in kit.kit_packages(new).items():
            for n, v in wanted.items():
                if n not in listed:
                    new.setdefault(s, {})[n], moves[n] = v, ["", v]
    if not moves and not (own and kit.remotion_behind()) and not files:
        return None
    why = None
    if moves or (own and kit.remotion_behind()):
        why = _why_not(pkg, lock)
        if not why and own:
            why = f"This project has versions of its own: {', '.join(sorted(set(own))[:4])}"
        odd = [] if why else _scripted(lock)
        if odd:
            why = f"{', '.join(odd[:3])} needs an install script, which Spliced doesn't run"
    if why and not (moves or own):
        return None
    return {"moves": moves, "files": files, "edited": st["edited"], "package": new, "why": why}


def _words(moves):
    """ "Remotion 4.0.527 to 4.0.550, react 19.2.0 to 19.3.0" """
    out = []
    for n, (a, b) in sorted(moves.items(), key=lambda x: (not _family(x[0]), x[0])):
        line = f"{'Remotion' if _family(n) and a else n} " + (f"{a} to {b}" if a else f"{b} (new)")
        if line not in out:
            out.append(line)
    return ", ".join(out[:4]) + (f" and {len(out) - 4} more" if len(out) > 4 else "")


def state():
    """What the app and the doctor say about it: {kind: none|current|offer|lock|left|working|failed, detail, why, ask, step, said}.
    offer: older than this Spliced's. lock: other versions than the project's own lock names. ask: the person hasn't answered yet."""
    pk = packages()
    if pk["state"] == "none":
        return {"kind": "none"}
    j = _job()
    if _working(j) and j.get("what") == "update":
        return {"kind": "working", "step": str(j.get("step") or "Getting ready")[:80], "started": j.get("started")}
    p = plan()
    if pk["state"] == "older":
        out = {"kind": "lock", "detail": _words({n: [a, b] for n, a, b in pk["drift"]})}
        try:
            out["why"] = _why_not(_read(PACKAGE) or {}, _read(LOCK))
        except Stopped as e:
            out["why"] = str(e)
        if out["why"]:
            out["kind"] = "left"
    elif not p or pk["state"] not in ("ok", "left"):   # (missing: the install comes first)
        return {"kind": "current"}
    elif p["why"]:
        out = {"kind": "left", "detail": _words(p["moves"]) or "Remotion is older than the one Spliced's film kit brings", "why": p["why"]}
    else:
        n = len(p["files"])
        out = {"kind": "offer", "detail": "; ".join(x for x in (_words(p["moves"]), f"{n} of the film kit's own files" if n else "") if x)}
        if p["edited"]:
            out["edited"] = p["edited"][:5]
    if out["kind"] == "left":
        return out
    out["key"] = hashlib.sha256(json.dumps([paths.VERSION, out["kind"], out["detail"]]).encode()).hexdigest()[:16]
    try:
        seen = paths.read_json(ASKED).get("key")
    except (OSError, ValueError, AttributeError):
        seen = None
    out["ask"] = seen != out["key"] and paths.ENGINE == "remotion"
    if j.get("what") == "update" and j.get("exit") != 0:
        out.update(kind="failed", placed=bool(j.get("placed")), said=str(j.get("said") or "The update stopped before it was done")[:400], log=paths.rel(LOG))
    return out


def said():
    """The same in a sentence or two for a terminal; "" when there is nothing to say."""
    s, own = state(), f"{paths.CLI} kit packages --update"
    how = f"Press Update packages in the app's Setup view, or run this in your own terminal: {own}"
    if s["kind"] in ("offer", "failed"):
        return f"This project's packages are older than this Spliced's ({s['detail']}). " + (f"The last update didn't finish: {s['said']}. " if s["kind"] == "failed" else "") + how
    if s["kind"] == "lock":
        return f"The packages on this machine aren't the ones {paths.rel(LOCK)} names ({s['detail']}). {how}"
    if s["kind"] == "left":
        return f"This project's packages are older ({s['detail']}), and Spliced leaves them alone: {s['why']}."
    return f"This project's packages are being updated: {s['step']}." if s["kind"] == "working" else ""


def later():
    """The person's "Not now": the app doesn't ask again until a Spliced brings something else."""
    os.makedirs(paths.CACHE, exist_ok=True)
    with paths.writing(ASKED) as f:
        json.dump({"key": state().get("key")}, f)


# ---------- npm, in a room of its own ----------
def clean_env(node_options=False):
    """This person's environment, without what npm was told on the way here (`npx` hands on the settings of the folder it was run in that
    way, a project's too), and with no program looked for in the project."""
    low = {k.lower(): v for k, v in os.environ.items()}
    by_npm = any(k in low for k in ("npm_execpath", "npm_command", "npm_lifecycle_event"))
    theirs, home = [os.path.realpath(paths.ROOT)], os.path.realpath(os.path.expanduser("~"))
    ran = os.path.realpath(low.get("npm_config_local_prefix") or paths.ROOT)
    if not _within(home, ran):   # (the folder npx was run in, when the project is a part of it. A home folder is the person's)
        theirs.append(ran)
    out = {}
    for k, v in os.environ.items():
        m = re.match(r"npm_config_(.+)", k, re.I)
        name = m[1].lower().replace("-", "_") if m else ""
        if (k.upper() == "NODE_OPTIONS" and not node_options) or k.lower().startswith("npm_package_") or (m and not name.startswith("//") and name not in (OURS if by_npm else KEEP_ENV)):
            continue
        if name in OURS and not (os.path.isabs(v) and not any(_within(v, d) for d in theirs)):
            continue
        out[k] = v
    out["PATH"] = os.pathsep.join(p for p in out.get("PATH", "").split(os.pathsep)
                                  if os.path.isabs(p) and not _within(p, theirs[0]) and not os.path.normpath(p).endswith(os.path.join("node_modules", ".bin")))
    return out


def _within(p, d):
    return (os.path.realpath(p) + os.sep).startswith(os.path.join(d, ""))


def _run(cmd, cwd, out, wait=None):
    """Run a program; what it prints goes to `out` (None: this terminal). Its exit code."""
    try:
        return subprocess.run(cmd, cwd=cwd, env=clean_env(), stdin=subprocess.DEVNULL, stdout=out, stderr=subprocess.STDOUT if out else None, timeout=wait).returncode
    except subprocess.TimeoutExpired:
        return 124
    except OSError:
        return 127


def _npm(args, d, out):
    npm = shutil.which("npm", path=clean_env()["PATH"])
    if not npm:
        raise Stopped("npm isn't on this machine. It comes with Node.js: https://nodejs.org/en/download")
    if _run([npm, *args, *FLAGS, "--prefix", d], d, out):
        full = writefile.full(d, paths.REMOTION)
        raise Stopped(full[:1].upper() + full[1:] if full else f"npm couldn't get the packages. Check the connection, then try again (what it said: {paths.rel(LOG)})")


def _own_registry(d):
    """The registry of this person's own npm settings, as npm says it from the room d, or the public one."""
    npm = shutil.which("npm", path=clean_env()["PATH"])
    try:
        said = subprocess.run([npm, "config", "get", "registry", "--prefix", d], cwd=d, env=clean_env(), stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=60).stdout.strip()
    except (OSError, subprocess.TimeoutExpired, UnicodeDecodeError):
        return PUBLIC
    return said.rstrip("/") + "/" if re.fullmatch(r"https?://[^\s/]+\S*", said) else PUBLIC


def _put(d, name, table):
    with paths.writing(os.path.join(d, name)) as f:
        json.dump(table, f, indent=2, ensure_ascii=False)
        f.write("\n")


def _as_released(lock):
    """The lock with the hash Spliced was released with on every package it ships at that version: npm refuses one that holds anything
    else. Stopped when the lock itself says it holds something else."""
    ours = {(_named(k), v.get("version")): v.get("integrity") for k, v in _packages(_shipped("lock.json")).items() if k}
    for k, v in _packages(lock).items():
        want = ours.get((str(v.get("name") or _named(k)), v.get("version"))) if k else None
        if want and v.get("integrity") not in (None, want):
            raise Stopped(f"{_named(k)} {v.get('version')} isn't the one Spliced was released with ({paths.rel(LOCK)}), so nothing was installed")
        if want:
            v["integrity"] = want
    return lock


def _make(d, pkg, lock, out, step, updating=False):
    """Install what `pkg` lists into the folder d. The lock to keep with it, or None when the project's own named everything."""
    ours = _shipped("lock.json")
    fresh = not _lists_all(pkg, lock)
    if fresh and _lists_all(pkg, ours) and len(_deps(pkg)) == len(_deps(_packages(ours)[""])):   # just what the kit lists: the lock it ships
        lock = ours
        lock["name"] = lock["packages"][""]["name"] = str(pkg.get("name") or "films")
    _put(d, "package.json", {k: v for k, v in pkg.items() if k != "scripts"})
    if lock:
        _put(d, "package-lock.json", _as_released(lock))
    if not _lists_all(pkg, lock):
        step("Finding the versions")
        _npm(["install", "--package-lock-only"], d, out)
        lock = _read(os.path.join(d, "package-lock.json"))
        odd = _elsewhere(pkg, lock) and _elsewhere(pkg, lock, (PUBLIC, _own_registry(d)))
        if not lock or odd:
            raise Stopped(f"{odd} comes from somewhere other than npm's public registry" if odd else "npm made no lock file, so nothing was installed")
        _put(d, "package-lock.json", _as_released(lock))
    if updating:
        odd, many = _scripted(lock), {v.get("version") for k, v in _packages(lock).items() if k and _family(_named(k))}
        if odd:
            raise Stopped(f"{', '.join(odd[:3])} needs an install script, which Spliced doesn't run")
        if len(many) > 1:
            raise Stopped(f"Remotion's packages would be at {len(many)} versions ({', '.join(sorted(map(str, many)))}), and it needs them all at one")
    step("Downloading the packages")
    _npm(["ci"], d, out)
    gone = [n for _, n, _ in _deps(pkg) if not os.path.isdir(os.path.join(d, "node_modules", *n.split("/")))]
    if gone:
        raise Stopped(f"npm finished without {', '.join(gone[:3])}")
    return lock if fresh else None


def _bundles(cwd, modules, to, out):
    """Do the project's films bundle with these packages? What a render does first."""
    empty = os.path.join(os.path.dirname(to), "nothing")
    os.makedirs(empty, exist_ok=True)
    return _run([os.path.join(modules, ".bin", "remotion"), "bundle", "src/index.ts", f"--out-dir={to}", f"--public-dir={empty}"], cwd, out, 600) == 0


def _check(d, edited, out):
    """The films, with the kit's new files, on the new packages, beside each other in the room d."""
    if not os.path.isfile(os.path.join(paths.REMOTION, "src", "index.ts")):
        return
    import profiles
    profiles.write_code()
    shutil.copytree(os.path.join(paths.REMOTION, "src"), os.path.join(d, "src"), symlinks=True)
    for n in os.listdir(paths.REMOTION):
        if n == "tsconfig.json" or n.startswith("remotion.config."):
            paths.copy(os.path.join(paths.REMOTION, n), os.path.join(d, n))
    if kit.manifest():
        for rel in kit._files(kit.MANAGED):
            if rel.startswith("src" + os.sep) and rel not in edited:
                os.makedirs(os.path.dirname(os.path.join(d, rel)), exist_ok=True)
                paths.copy(os.path.join(kit.MANAGED, rel), os.path.join(d, rel))
    if _bundles(d, os.path.join(d, "node_modules"), os.path.join(d, "bundle"), out):
        return
    if os.path.isdir(MODULES) and not _bundles(paths.REMOTION, MODULES, os.path.join(d, "bundle-now"), out):
        raise Stopped(f"This project's films don't build with the packages they have either. Mend that first (what Remotion said: {paths.rel(LOG)})")
    raise Stopped(f"This project's films don't build with the new packages, so they weren't put in (what Remotion said: {paths.rel(LOG)})")


# ---------- into the project: by renames, and finished or undone if it is cut off ----------
def _journal():
    """Where a swap under way is written down: in this person's own cache, never in the project, which others write in."""
    return os.path.join(os.path.dirname(writefile.rooms()), "updates", hashlib.sha256(os.path.realpath(paths.REMOTION).encode()).hexdigest()[:32] + ".json")


def _text(p):
    try:
        return paths.read_text(p)
    except FileNotFoundError:
        return None


def _real(p):
    return os.path.isdir(p) and not os.path.islink(p)


def _place(j):
    """Put a swap in place, from wherever it was cut off. An error leaves it for `_back`."""
    new, old = (os.path.join(paths.REMOTION, j[k]) for k in ("new", "old"))
    if _real(new):
        if os.path.lexists(MODULES):
            os.rename(MODULES, old)
        os.rename(new, MODULES)
    elif not _real(MODULES) or os.lstat(MODULES).st_ino != j["is"]:
        raise Stopped("The new packages are gone")
    for p, was, now in ((LOCK, j["lock"][0], j["lock"][1]), (PACKAGE, j["package"][0], j["package"][1])):
        have = _text(p)
        if now is None or have == now:
            continue
        if have != was:
            raise Stopped(f"{paths.rel(p)} was changed meanwhile")
        with paths.writing(p, keep=True) as f:
            f.write(now)


def _back(j):
    """Undo a swap, from wherever it stopped."""
    new, old = (os.path.join(paths.REMOTION, j[k]) for k in ("new", "old"))
    for p, was, now in ((PACKAGE, *j["package"]), (LOCK, *j["lock"])):
        if now is not None and _text(p) == now and now != was:
            if was is None:
                os.remove(p)
            else:
                with paths.writing(p, keep=True) as f:
                    f.write(was)
    if _real(old):
        if os.path.lexists(MODULES):
            writefile._clear(new)
            os.rename(MODULES, new)
        os.rename(old, MODULES)
    writefile._clear(new)


def _swap(made, package, lock, files=None, noted=True):
    """The packages made in a room, and the package.json and lock that go with them (None: as they are), into the project. `files`:
    the kit's own files too, except these. `noted`: written down first, so a swap that is cut off is finished at the next start."""
    new = writefile.bring(made, paths.REMOTION)
    j = {"new": os.path.basename(new), "old": f".spliced-{secrets.token_hex(8)}.d", "is": os.lstat(new).st_ino,
         "package": [_text(PACKAGE), package], "lock": [_text(LOCK), lock], "files": files}
    note = _journal()
    try:
        if noted:
            writefile._rooms(os.path.dirname(note))
            with paths.writing(note, private=True) as f:
                json.dump(j, f)
        _place(j)
    except BaseException:
        _back(j)
        with contextlib.suppress(OSError):
            os.remove(note)
        raise
    _say(placed=True)
    _done(j)


def _done(j):
    """The rest, once the packages are in: what they replaced is kept to put back, the kit's files, and the old packages go."""
    if j["package"][1] is not None:
        os.makedirs(BEFORE, exist_ok=True)
        for p, (was, _) in ((PACKAGE, j["package"]), (LOCK, j["lock"])):
            if was is not None:
                with paths.writing(os.path.join(BEFORE, os.path.basename(p))) as f:
                    f.write(was)
    if j["files"] is not None:
        _files(j["files"])
    writefile._clear(os.path.join(paths.REMOTION, j["old"]))
    with contextlib.suppress(OSError):
        os.remove(_journal())


def _files(edited):
    if kit.manifest():
        kit.bring_files(edited)
        import profiles
        profiles.write_code(always=True)


def recover():
    """A swap that was cut off (the machine went off, the app was ended): finished, or undone when it can't be. What was done, or ""."""
    note = _journal()
    if not os.path.lexists(note):
        return ""
    try:
        with _alone():
            writefile._own(os.path.dirname(note))
            j = paths.read_json(note)
            try:
                _place(j)
            except (Stopped, OSError, ValueError):
                _back(j)
                os.remove(note)
                return "An update of this project's packages was cut off. The packages it had are back"
            _done(j)
            _say(exit=0, step="", said="")
            return "An update of this project's packages was cut off, and is finished now"
    except (Stopped, OSError, ValueError, KeyError, TypeError):   # (one is running, or it can't be done from here: the next start tries again)
        return ""


# ---------- doing it ----------
def _alone():
    os.makedirs(paths.CACHE, exist_ok=True)

    @contextlib.contextmanager
    def held():
        with contextlib.ExitStack() as hold:
            try:
                hold.enter_context(writefile.alone(os.path.realpath(paths.CACHE), "npm.lock", 1, "This project's packages are being installed already"))
            except ValueError as e:
                raise Stopped(str(e)) from None
            yield
    return held()


def _say(**now):
    with paths.writing(JOB) as f:
        json.dump({**_job(), **now}, f, indent=1)


def _begin(what, pid):
    with paths.writing(JOB) as f:
        json.dump({"what": what, "started": datetime.datetime.now().isoformat(timespec="seconds"), "pid": pid}, f, indent=1)


def _rendering():
    import film
    names = sorted(os.listdir(paths.FILMS)) if os.path.isdir(paths.FILMS) else []
    return next((n for n in names if film.rendering(n)), None)


def _may_start():
    slug = _rendering()
    if slug:
        raise Stopped(f"{slug} is rendering. Update the packages when it is done")
    if os.path.realpath(paths.REMOTION) != os.path.join(os.path.realpath(paths.ROOT), os.path.relpath(paths.REMOTION, paths.ROOT)):
        raise Stopped(f"{paths.rel(paths.REMOTION)} is a link to another folder, so its packages are left alone")
    for p, whose in ((paths.REMOTION, "the project's disk"), (os.path.expanduser("~"), "this computer's own disk")):
        free = shutil.disk_usage(p).free
        if free < SPACE:
            raise Stopped(f"The update needs about {SPACE >> 30} GB free, and {whose} has {free / (1 << 30):.1f} GB. Make room on it, then try again")


def _install(out, step):
    """The packages package.json lists, where they are missing."""
    pkg, lock = _read(PACKAGE) or {}, _read(LOCK)
    why = _why_not(pkg, lock)
    if why:
        raise Stopped(f"{why}, so its packages are yours to install: {by_hand()}")
    with paths.room(PACKAGE) as d:
        made = _make(d, pkg, lock, out, step)
        text = _text(os.path.join(d, "package-lock.json")) if made else None
        _swap(os.path.join(d, "node_modules"), None, text, noted=False)
    odd = _scripted(made or lock)
    if odd:
        _say(note=f"{', '.join(odd[:3])} has an install script of its own, which Spliced doesn't run. If a film needs it, run it yourself: "
                  f"cd {paths.rel(paths.REMOTION)} && npm rebuild {' '.join(odd[:3])}")


def _update(out, step, asked=True):
    """What `plan` says, or for packages that aren't the lock's, the lock's. asked: the person did, just now."""
    _may_start()
    p, pk = plan(), packages()
    if pk["state"] == "older":   # the project's own lock first: a teammate has done the update already
        pkg, lock, move = _read(PACKAGE) or {}, _read(LOCK), False
        why = _why_not(pkg, lock)
    elif p is None:
        return "The packages are current"
    else:
        pkg, lock, move, why = p["package"], _read(LOCK), bool(p["moves"]), p["why"]
    if why:
        raise Stopped(f"{why}, so Spliced leaves this project's packages alone")
    st = kit.status()
    edited = st["edited"]
    if pk["state"] != "older" and not move:   # only the kit's own files
        step("Bringing the film kit's files")
        _files(edited)
        return "The film kit's files are current"
    with paths.room(PACKAGE) as d:
        if not d.startswith(os.path.join(os.path.realpath(writefile.rooms()), "")):
            raise Stopped("Spliced's own cache folder can't be written in from here, so nothing was updated")
        made = _make(d, pkg, lock, out, step, updating=True)
        step("Getting Remotion's Chrome")   # (it lives in node_modules; one that can't be had now comes with the next render)
        chrome = _run([os.path.join(d, "node_modules", ".bin", "remotion"), "browser", "ensure"], d, out, 900) == 0
        if asked:   # (it runs the project's own Remotion settings, as a render does: only when the person asked)
            step("Checking that the films build")
            _check(d, edited, out)
        slug = _rendering()
        if slug:
            raise Stopped(f"{slug} started rendering meanwhile, so nothing was changed. Try again when it is done")
        step("Putting them in place")
        package = json.dumps(pkg, indent=2, ensure_ascii=False) + "\n" if move else None
        _swap(os.path.join(d, "node_modules"), package, _text(os.path.join(d, "package-lock.json")) if made else None, edited)
    return "The packages are up to date" + ("" if chrome else ". Remotion's Chrome couldn't be fetched now: the next render gets it")


def go(what, quiet=False, log=False, asked=True):
    """Install or update, here and now, one at a time per project. True when it is done; why not is in the job (and printed)."""
    recover()
    try:
        with _alone():
            _begin(what, os.getpid())

            def step(s):
                _say(step=s)
                if not quiet:
                    print(f"{s}...", flush=True)
            with contextlib.ExitStack() as hold:
                out = hold.enter_context(writefile.anew(LOG)) if log or quiet else None
                try:
                    done = _update(out, step, asked) if what == "update" else _install(out, step)
                    _say(exit=0, step="", said=done or "", ended=datetime.datetime.now().isoformat(timespec="seconds"))
                except (Stopped, OSError, ValueError, shutil.Error) as e:
                    _say(exit=1, step="", said=str(e)[:400], ended=datetime.datetime.now().isoformat(timespec="seconds"))
                    raise Stopped(str(e)) from e
    except Stopped as e:
        if not quiet:
            print(f"Spliced: {e}.")
        return False
    if not quiet:
        j = _job()
        print("\n".join(x for x in (done and done + ".", j.get("note")) if x))
    return True


def start(what, asked=True):
    """The same in a process of its own, which outlives this one. Its steps are in the job, what npm says in the log."""
    os.makedirs(paths.CACHE, exist_ok=True)
    _begin(what, None)
    p = subprocess.Popen([sys.executable, os.path.abspath(__file__), what, *([] if asked else ["--by-itself"])], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                         stderr=subprocess.DEVNULL, start_new_session=True, cwd=paths.ROOT, env={**os.environ, "SPLICED_PROJECT": paths.ROOT})
    j = _job()
    if not j.get("pid") and "exit" not in j:
        _say(pid=p.pid)


def install(background=False, quiet=False):
    """remotion/'s packages when they are missing. True: they are in, or on their way."""
    say = (lambda s: None) if quiet else (lambda s: print("Spliced: " + s, flush=True))
    st, where = packages(), paths.rel(paths.REMOTION)
    if st["state"] in ("none", "ok"):
        return True
    if st["state"] == "older":
        say(said())
        return True
    if st["state"] == "installing":
        say(f"{where}/'s packages are being installed already (since {st['started']}; {st['log']})")
        return True
    if st["state"] == "no-npm":
        say(f"npm isn't on this machine, so {where}/'s packages aren't installed. Install Node.js, then {paths.CLI} kit packages")
        return False
    if st["state"] == "left":
        say(f"{st['why']}, so its packages are yours to install: {by_hand()}")
        return False
    say(f"installing {where}/'s packages (Remotion, React, three.js){' in the background' if background else ''}. {kit.LICENCE}")
    if background:
        start("install")
        return True
    return go("install", quiet)


def update_here():
    """`spliced kit packages --update`: the person's own command. Its exit code."""
    import person
    if not person.at_keyboard():
        print("Updating a project's packages is the person's own to do: ask them to open Setup in Spliced and press Update packages"
              f" (or to run `{paths.CLI} kit packages --update` in their own terminal). Nothing was changed.")
        return 1
    if state()["kind"] in ("none", "current"):
        print("This project's packages are current.")
        return 0
    return 0 if go("update") else 1


def on_open():
    """When the app opens a project: finish what was cut off, install what is missing, and with TRIGGER "open" update."""
    told = recover()
    if told:
        print(f"Spliced: {told}", flush=True)
    if packages()["state"] == "missing":
        start("install")
    elif TRIGGER == "open" and state()["kind"] in ("offer", "lock"):
        start("update", asked=False)


def before_render():
    """Why a Remotion film can't render just now, or None."""
    if _working(_job()):
        return "This project's packages are being installed. Render again when they are in"
    if TRIGGER == "hold" and state().get("ask"):
        return "This project's packages are older than this Spliced's. Answer that in the app first (Update packages, or Not now)"
    if packages()["state"] not in ("ok", "older") and not install():
        return f"Remotion's packages aren't installed in {paths.rel(paths.REMOTION)}/, so nothing was rendered ({paths.CLI} kit packages)"
    return None


if __name__ == "__main__":   # (what `start` runs)
    sys.exit(0 if go(sys.argv[1], quiet=True, asked="--by-itself" not in sys.argv) else 1)
