"""A team's shared library: the project's house style kept on a server, so that every teammate's Spliced has it.

usage:
  spliced cloud                               where this project syncs, and what is out of step (same as status)
  spliced cloud login [<server>]              sign this machine in: an address and a code to approve in your browser
  spliced cloud logout                        sign this machine out (the server forgets this device)
  spliced cloud status [--json]               signed in as whom, the team, changes to push and to pull, copies kept
  spliced cloud teams                         the teams you are in
  spliced cloud link <team>                   the team whose library this project syncs with (`unlink` to stop)
  spliced cloud resolve <path> mine|theirs    after a pull kept both copies of a file: which one to use
  spliced push [--dry-run] [--references] [--yes]
                                              send this project's changes to the team
  spliced pull [--dry-run] [--references] [<path>...]
                                              bring the team's changes here; never over a change of yours

What is shared: profiles (profiles/), film templates, the project's own skills (.claude/skills/, not the ones
Spliced puts there), the team's settings in spliced.json (brand, default profile, profiles, voice, folders, where
the product's code is), music/, uploads, and the reference library (breakdowns always; the films themselves only
with --references, since they are big). spliced.json "cloud": {"include": ["brand/**"]} adds folders of the
project's own.

Never shared: .env and keys, .cache, renders, exports, node_modules, anything with a dot name (but the skills),
spliced.json's "agent" (what Spliced starts on this machine), and links. Nothing is sent until a person runs
`spliced push`.

A pull never writes over a file you changed: it keeps yours, puts the team's beside it as <file>.theirs, and says
so. `spliced cloud resolve <path> mine` keeps yours (push sends it), `theirs` takes the team's.

The server is any Spliced Cloud: spliced.json "cloud": {"url": ...}, or SPLICED_CLOUD_URL. Signing in keeps a
token for this device in your own settings (~/.config/spliced/cloud.json), never in a project, and never printed.
Standard library only.
"""
import hashlib, json, os, re, shutil, socket, sys, tempfile, time, urllib.error, urllib.parse, urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import paths  # noqa: E402

CLI = paths.CLI
STATE = os.path.join(paths.CACHE, "cloud.json")   # what was last in step with the team, per path (losing it is safe)
THEIRS = ".theirs"
MAX_BYTES = int(paths.env("CLOUD_MAX_MB", "500")) * 1024 * 1024
API = 1

# The settings in spliced.json a team shares. Everything else stays this machine's: its name, its layout, "agent"
# (what Spliced starts here), "updates", "worktree_*", and "cloud" itself.
TEAM_SETTINGS = ("brand", "default_profile", "profiles", "voice", "app", "folders", "google_fonts", "engine")

# What is shared, by kind: (kind, the project's folder it lives under (a LAYOUT key, or None for a literal path), patterns).
# A pattern is a folder ("x/**") or a file. Paths on the server are written with Spliced's own folder names, so
# a project that renamed its library (spliced.json "layout") still syncs with one that didn't.
SYNC = [
    ("settings", ["spliced.json"]),
    ("profile", ["profiles/**"]),
    ("template", ["templates/**", "library/templates/**"]),
    ("skill", [".claude/skills/**"]),
    ("asset", ["music/**", "library/uploads/**"]),
    ("library", ["library/references/**", "library/references.tsv", "library/TAXONOMY.md", "library/STYLES.md"]),
    ("reference", ["reference/**"]),
]
LAZY = {"reference"}   # their files are big: the list always, the files only when asked for
SKIP_NAMES = {"node_modules", "renders", "exports", "snapshots", "__pycache__", "out"}
SKIP_FILE = re.compile(r"(^\.|\.theirs$|\.tmp$|\.pem$|\.key$|\.p12$|^id_rsa|^credentials.*\.json$|\.env$|^\.env)", re.I)
MAPPED = ("library", "reference", "music", "profiles")   # first folders spliced.json "layout" may rename


class Problem(Exception):
    """Something to say to the person, in a sentence, and stop."""


# ---------- where things are ----------
def config():
    try:
        with open(os.path.join(paths.ROOT, paths.MARKER)) as f:
            c = json.load(f)
        return c if isinstance(c, dict) else {}
    except (OSError, ValueError):
        return {}


def link():
    c = config().get("cloud")
    return c if isinstance(c, dict) else {}


def server(given=None):
    url = (given or paths.env("CLOUD_URL") or link().get("url") or "").strip().rstrip("/")
    if not url:
        raise Problem("No Spliced Cloud is set for this project. Sign in with the address your team uses:\n"
                      f"  {CLI} cloud login https://<your team's Spliced Cloud>")
    u = urllib.parse.urlparse(url)
    if u.scheme not in ("http", "https") or not u.netloc:
        raise Problem(f"{url!r} isn't an address: it starts with https://")
    if u.scheme == "http" and u.hostname not in ("localhost", "127.0.0.1", "::1"):
        raise Problem(f"{url} isn't https: a sign-in is only ever sent over https (or to this machine)")
    return url


def write_config(update):
    """Change spliced.json's top-level keys (None removes one), keeping everything else as it is."""
    p = os.path.join(paths.ROOT, paths.MARKER)
    c = config()
    for k, v in update.items():
        if v is None:
            c.pop(k, None)
        else:
            c[k] = v
    _atomic(p, (json.dumps(c, indent=1, ensure_ascii=False) + "\n").encode())


def _atomic(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=os.path.dirname(path), prefix=".spliced-", suffix=".tmp")
    with os.fdopen(fd, "wb") as f:
        f.write(data)
    os.replace(tmp, path)


# ---------- this device's sign-in (the person's own settings, never a project) ----------
def _tokens_file():
    home = os.environ.get("XDG_CONFIG_HOME") or os.path.join(os.path.expanduser("~"), ".config")
    return os.path.join(home, "spliced", "cloud.json")


def _tokens():
    try:
        with open(_tokens_file()) as f:
            d = json.load(f)
        return d if isinstance(d, dict) and isinstance(d.get("servers"), dict) else {"servers": {}}
    except (OSError, ValueError):
        return {"servers": {}}


def _save_tokens(d):
    p = _tokens_file()
    os.makedirs(os.path.dirname(p), exist_ok=True)
    fd = os.open(p + ".tmp", os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as f:
        json.dump(d, f, indent=1)
    os.chmod(p + ".tmp", 0o600)
    os.replace(p + ".tmp", p)


def signin(url):
    s = _tokens()["servers"].get(url)
    return s if isinstance(s, dict) and s.get("token") else None


# ---------- talking to the server ----------
def _same_origin(a, b):
    x, y = urllib.parse.urlparse(a), urllib.parse.urlparse(b)
    return (x.scheme, x.netloc) == (y.scheme, y.netloc)


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):   # a redirect is followed by hand, so a token never goes to another host
        return None


_open = urllib.request.build_opener(_NoRedirect).open


def call(url, method, path, body=None, token=None, timeout=60):
    """One JSON request to the server: (status, the answer as JSON)."""
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url + path, data=data, method=method)
    req.add_header("Accept", "application/json")
    req.add_header("X-Spliced-Api", str(API))
    if data is not None:
        req.add_header("Content-Type", "application/json")
    if token:
        req.add_header("Authorization", "Bearer " + token)
    try:
        with _open(req, timeout=timeout) as r:
            status, raw = r.status, r.read()
    except urllib.error.HTTPError as e:
        status, raw = e.code, e.read()
    except (urllib.error.URLError, OSError) as e:
        raise Problem(f"Can't reach {url}: {getattr(e, 'reason', e)}")
    try:
        answer = json.loads(raw.decode() or "{}") if raw else {}
    except ValueError:
        answer = {"error": raw[:200].decode(errors="replace")}
    return status, answer if isinstance(answer, dict) else {"data": answer}


def api(url, method, path, body=None, ok=(200,)):
    s = signin(url)
    if not s:
        raise Problem(f"This machine isn't signed in to {url}. Sign in with: {CLI} cloud login")
    status, answer = call(url, method, path, body, s["token"])
    if status == 401:
        raise Problem(f"{url} no longer knows this machine's sign-in (it was signed out or revoked). Sign in again: {CLI} cloud login")
    if status == 403:
        raise Problem(answer.get("message") or "Your role in this team can't do that (a viewer can pull, not push)")
    if status == 404 and "/teams/" in path:
        raise Problem(answer.get("message") or f"No team {link().get('team')!r} for you on {url}: {CLI} cloud teams lists yours")
    if status not in ok:
        raise Problem(f"{url} answered {status}: {answer.get('message') or answer.get('error') or 'no reason given'}")
    return status, answer


def transfer(url, instr, method, body_path=None, dest=None, size=None, want=None):
    """Send a file to, or fetch one from, where the server says (a signed address, or the server itself). The device's
    token goes only to the server's own address, never to another host."""
    target = str(instr.get("url") or "")
    if not target.startswith(("https://", "http://")):
        target = url + target
    if target.startswith("http://") and urllib.parse.urlparse(target).hostname not in ("localhost", "127.0.0.1", "::1"):
        raise Problem(f"the server sent a plain-http address for a file; refused ({target[:60]})")
    for _ in range(4):
        headers = {str(k): str(v) for k, v in (instr.get("headers") or {}).items()}
        if _same_origin(target, url):
            headers["Authorization"] = "Bearer " + signin(url)["token"]
        if body_path is not None:
            f = open(body_path, "rb") if isinstance(body_path, str) else None
            data = f if f else body_path
            headers["Content-Length"] = str(size)
            headers.setdefault("Content-Type", "application/octet-stream")
            req = urllib.request.Request(target, data=data, method=method, headers=headers)
            try:
                with _open(req, timeout=600) as r:
                    r.read()
                return
            except urllib.error.HTTPError as e:
                raise Problem(f"An upload was refused ({e.code}): {e.read()[:200].decode(errors='replace')}")
            except (urllib.error.URLError, OSError) as e:
                raise Problem(f"An upload didn't get through: {getattr(e, 'reason', e)}")
            finally:
                if f:
                    f.close()
        req = urllib.request.Request(target, method="GET", headers=headers)
        try:
            r = _open(req, timeout=600)
        except urllib.error.HTTPError as e:
            if e.code in (301, 302, 303, 307, 308) and e.headers.get("Location"):
                target = urllib.parse.urljoin(target, e.headers["Location"])
                instr = {}
                continue
            raise Problem(f"A download was refused ({e.code})")
        except (urllib.error.URLError, OSError) as e:
            raise Problem(f"A download didn't get through: {getattr(e, 'reason', e)}")
        h = hashlib.sha256()
        n = 0
        with r, open(dest, "wb") as out:
            while True:
                chunk = r.read(1 << 20)
                if not chunk:
                    break
                n += len(chunk)
                if size is not None and n > size:
                    break
                h.update(chunk)
                out.write(chunk)
        if h.hexdigest() != want or (size is not None and n != size):
            os.remove(dest)
            raise Problem("A file from the server isn't what its record says (its content doesn't match); nothing was written")
        return
    raise Problem("A download was sent round too many redirects")


# ---------- what this project has ----------
def _layout_prefix(canon):
    """The project's own path for a path written with Spliced's folder names (spliced.json "layout" may rename them)."""
    first, _, rest = canon.partition("/")
    if first in MAPPED and rest:
        return paths.LAYOUT.get(first, first) + "/" + rest
    return canon


def _canonical(local_rel):
    first, _, rest = local_rel.partition("/")
    for k in MAPPED:
        if paths.LAYOUT.get(k, k) == first and rest:
            return k + "/" + rest
    return local_rel


def _shipped_skills():
    import skillset
    return {rel.split("/", 1)[0] for rel in skillset.shipped()}


def _extra():
    inc = link().get("include")
    return [str(x).strip().strip("/") for x in (inc if isinstance(inc, list) else [])
            if isinstance(x, str) and paths.clean_folder(str(x).replace("/**", "").strip("/"))]


def patterns():
    out = [(k, p) for k, ps in SYNC for p in ps]
    out += [("asset", p if p.endswith("/**") or "." in p.rsplit("/", 1)[-1] else p + "/**") for p in _extra()]
    return out


def kind_of(canon, shipped=None):
    """Which kind a path on the server is, or None when it is nothing this project shares (a pulled path is held to
    this, so a server can never write .env, .git, a link out, or a setting that runs something here)."""
    p = str(canon or "")
    segs = p.split("/")
    if not p or p.startswith("/") or "\\" in p or any(s in ("", ".", "..") for s in segs) or len(p) > 400:
        return None
    if p == "spliced.json":
        return "settings"
    skills = p.startswith(".claude/skills/")
    rest = segs[3:] if skills else segs
    if skills and (len(segs) < 4 or segs[2] in (shipped if shipped is not None else _shipped_skills())):
        return None
    if any(s.startswith(".") or s in SKIP_NAMES for s in rest) or SKIP_FILE.search(segs[-1]):
        return None
    for kind, pat in patterns():
        if kind == "settings":
            continue
        if pat.endswith("/**") and p.startswith(pat[:-2]) or p == pat:
            return kind
    return None


def _sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def settings_bytes(c=None):
    c = config() if c is None else c
    sub = {k: c[k] for k in TEAM_SETTINGS if k in c}
    return (json.dumps(sub, indent=1, sort_keys=True, ensure_ascii=False) + "\n").encode()


def scan(state):
    """{canonical path: {kind, hash, size, file}} for everything this project shares. Hashes are kept by size and
    time, so a big library isn't read again on every push."""
    out, cache, shipped, root = {}, state.setdefault("hashes", {}), _shipped_skills(), paths.ROOT
    data = settings_bytes()
    out["spliced.json"] = {"kind": "settings", "hash": hashlib.sha256(data).hexdigest(), "size": len(data), "data": data}
    seen = set()
    for kind, pat in patterns():
        if kind == "settings":
            continue
        local = _layout_prefix(pat[:-3] if pat.endswith("/**") else pat)
        start = os.path.join(root, local)
        files = []
        if pat.endswith("/**"):
            if os.path.isdir(start) and not os.path.islink(start):
                for d, dirs, names in os.walk(start):
                    dirs[:] = sorted(x for x in dirs if not os.path.islink(os.path.join(d, x)))
                    files += [os.path.join(d, n) for n in sorted(names)]
        elif os.path.isfile(start):
            files.append(start)
        for f in files:
            if os.path.islink(f) or not os.path.isfile(f):
                continue
            canon = _canonical(os.path.relpath(f, root).replace(os.sep, "/"))
            if canon in seen or kind_of(canon, shipped) != kind:
                continue
            seen.add(canon)
            st = os.stat(f)
            if st.st_size > MAX_BYTES:
                out[canon] = {"kind": kind, "too_big": True, "size": st.st_size, "file": f}
                continue
            c = cache.get(canon)
            h = c[2] if isinstance(c, list) and c[:2] == [st.st_size, st.st_mtime_ns] else _sha(f)
            cache[canon] = [st.st_size, st.st_mtime_ns, h]
            out[canon] = {"kind": kind, "hash": h, "size": st.st_size, "file": f}
    for k in [k for k in cache if k not in out]:
        del cache[k]
    return out


# ---------- what was last in step ----------
def load_state(url, team):
    try:
        with open(STATE) as f:
            s = json.load(f)
    except (OSError, ValueError):
        s = {}
    if not isinstance(s, dict) or s.get("server") != url or s.get("team") != team:
        s = {"server": url, "team": team}
    for k in ("items", "theirs", "hashes"):
        if not isinstance(s.get(k), dict):
            s[k] = {}
    return s


def save_state(s):
    _atomic(STATE, (json.dumps(s, indent=1) + "\n").encode())


def linked():
    url = server()
    team = str(link().get("team") or "")
    if not team:
        raise Problem(f"This project isn't linked to a team yet: {CLI} cloud teams lists yours, {CLI} cloud link <team> picks one")
    return url, team


def manifest(url, team):
    _, m = api(url, "GET", f"/api/teams/{urllib.parse.quote(team)}/manifest")
    items = {}
    for it in m.get("items") or []:
        if isinstance(it, dict) and isinstance(it.get("path"), str):
            items[it["path"]] = it
    return m, items


def _who(it):
    return str(it.get("updated_by") or "someone")


def _count(rows):
    by = {}
    for r in rows:
        by[r["kind"]] = by.get(r["kind"], 0) + 1
    names = {"profile": "profile file", "template": "template file", "skill": "skill file", "asset": "asset",
             "library": "library file", "reference": "reference film"}
    return ", ".join("the settings" if k == "settings" else f"{n} {names.get(k, k)}{'s' if n != 1 else ''}"
                     for k, n in sorted(by.items())) or "nothing"


def _size(n):
    return f"{n / 1e9:.1f} GB" if n >= 1e9 else f"{n / 1e6:.1f} MB" if n >= 1e6 else f"{max(1, round(n / 1e3))} KB"


# ---------- push ----------
def plan_push(local, remote, state, references=False):
    changes, conflicts, unchanged, too_big, record = [], [], [], [], {}
    base = state["items"]
    for p in sorted(set(local) | set(base)):
        L, B, R = local.get(p), base.get(p), remote.get(p)
        if L and L.get("too_big"):
            too_big.append((p, L["size"]))
            continue
        rv = int(R["version"]) if R else 0
        bv = int(B["version"]) if B else 0
        live = R and not R.get("deleted")
        if L and live and R.get("hash") == L["hash"]:
            record[p] = {"hash": L["hash"], "version": rv}
            if L["kind"] in LAZY and references and not R.get("stored"):
                changes.append({**_change(p, L, True), "base": rv})
            else:
                unchanged.append(p)
            continue
        if not L and not B:
            continue
        if not L and (not R or R.get("deleted")):
            continue
        if L and B and L["hash"] == B["hash"] and rv == bv:
            unchanged.append(p)
            continue
        if rv != bv:
            conflicts.append({"path": p, "kind": (L or {}).get("kind") or (R or {}).get("kind") or "", "by": _who(R or {})})
            continue
        if L:
            changes.append({**_change(p, L, L["kind"] not in LAZY or references), "base": bv})
        else:
            changes.append({"path": p, "kind": R.get("kind") or kind_of(p) or "", "deleted": True, "base": bv})
    return changes, conflicts, unchanged, too_big, record


def _change(p, L, stored):
    return {"path": p, "kind": L["kind"], "hash": L["hash"], "size": L["size"], "stored": bool(stored), "deleted": False}


def push(args):
    dry, refs, yes = "--dry-run" in args, "--references" in args, "--yes" in args or "-y" in args
    url, team = linked()
    state = load_state(url, team)
    local = scan(state)
    m, remote = manifest(url, team)
    role = (m.get("team") or {}).get("role")
    changes, conflicts, unchanged, too_big, record = plan_push(local, remote, state, refs)
    name = (m.get("team") or {}).get("name") or team
    for p, n in too_big:
        print(f"skipped    {p}: {_size(n)} is more than a push sends ({_size(MAX_BYTES)}; SPLICED_CLOUD_MAX_MB changes it)")
    for c in conflicts:
        print(f"not sent   {c['path']}: {c['by']} changed it on the team since you last pulled. Pull first: {CLI} pull")
    if not changes:
        state["items"].update(record)
        if not dry:
            save_state(state)
        print(f"Nothing was pushed to {name}: pull first, then push again." if conflicts
              else f"Nothing to push to {name}: it has everything this project shares.")
        return 1 if conflicts else 0
    lazy = [c for c in changes if c["kind"] in LAZY and not c.get("stored") and not c.get("deleted")]
    for c in changes:
        what = "remove" if c.get("deleted") else "update" if c["base"] else "add"
        extra = " (listed; the film itself with --references)" if c in lazy else f" ({_size(c['size'])})" if c.get("size") else ""
        print(f"{what:<10} {c['path']}{extra}")
    send = sum(c.get("size", 0) for c in changes if c.get("stored"))
    print(f"\n{len(changes)} change{'s' if len(changes) != 1 else ''} for {name}: {_count(changes)}; {_size(send)} to upload.")
    if dry:
        print("Nothing was sent (--dry-run).")
        return 0
    if role == "viewer":
        raise Problem(f"You are a viewer in {name}: you can pull its library, and an owner or editor pushes to it")
    if not yes:
        if not sys.stdin.isatty():
            raise Problem(f"A push is a person's decision. Run it in your own terminal, or add --yes: {CLI} push --yes")
        if input(f"Send these to {name}? [y/N] ").strip().lower() not in ("y", "yes"):
            print("Nothing was sent.")
            return 1
    up = [c for c in changes if c.get("stored") and not c.get("deleted")]
    if up:
        want = {}
        for c in up:
            want.setdefault(c["hash"], c)
        _, u = api(url, "POST", f"/api/teams/{urllib.parse.quote(team)}/uploads",
                   {"files": [{"hash": h, "size": c["size"], "path": c["path"]} for h, c in want.items()]})
        for ins in u.get("uploads") or []:
            c = want.get(ins.get("hash"))
            if not c:
                continue
            L = local[c["path"]]
            body = L.get("file") or L.get("data")
            print(f"uploading  {c['path']} ({_size(c['size'])})", flush=True)
            transfer(url, ins, str(ins.get("method") or "PUT").upper(), body_path=body, size=c["size"])
    status, answer = api(url, "POST", f"/api/teams/{urllib.parse.quote(team)}/commit", {"changes": changes}, ok=(200, 409))
    if status == 409:
        for c in answer.get("conflicts") or []:
            print(f"not sent   {c.get('path')}: {_who(c)} changed it on the team a moment ago")
        print(f"Nothing was pushed: the team's library moved while you pushed. Pull, then push again: {CLI} pull")
        return 1
    state["items"].update(record)
    if "spliced.json" in record or any(c["path"] == "spliced.json" for c in changes):
        state["settings_base"] = json.loads(settings_bytes().decode())
    for it in answer.get("items") or []:
        if it.get("deleted"):
            state["items"].pop(it["path"], None)
        else:
            state["items"][it["path"]] = {"hash": it.get("hash"), "version": int(it.get("version") or 0)}
    save_state(state)
    print(f"Pushed to {name}." + (f" {len(conflicts)} file{'s' if len(conflicts) != 1 else ''} not sent: pull first." if conflicts else ""))
    return 1 if conflicts else 0


# ---------- pull ----------
def _as_init_wrote(canon, L):
    """Is this file still exactly what `spliced init` put in a new project? Then it is no change of the person's, and
    the team's copy may replace it (a teammate's first pull)."""
    t = os.path.join(paths.TEMPLATES, "project", *canon.split("/"))
    try:
        return bool(L) and os.path.isfile(t) and _sha(t) == L.get("hash")
    except OSError:
        return False


def plan_pull(local, remote, state, references=False, only=()):
    acts, skipped_lazy = [], []
    shipped = _shipped_skills()
    base, theirs = state["items"], state["theirs"]
    for p in sorted(remote):
        R = remote[p]
        if only and not any(p == o or p.startswith(o.rstrip("/") + "/") for o in only):
            continue
        kind = kind_of(p, shipped)
        if not kind:
            acts.append(("refuse", p, R))
            continue
        L, B = local.get(p), base.get(p)
        rv = int(R.get("version") or 0)
        if B and int(B.get("version") or 0) == rv:
            continue
        if L and L.get("too_big"):
            continue
        if R.get("deleted"):
            if not L:
                acts.append(("forget", p, R))
            elif B and L["hash"] == B["hash"]:
                acts.append(("delete", p, R))
            elif B:
                acts.append(("keep-deleted", p, R))
            continue
        if L and L["hash"] == R.get("hash"):
            acts.append(("same", p, R))
            continue
        wanted = references or bool(only)
        if kind in LAZY and (not wanted or not R.get("stored")):
            skipped_lazy.append(R)
            continue
        if not R.get("stored", True):
            continue
        if p in theirs and int(theirs[p].get("version") or 0) == rv:
            acts.append(("waiting", p, R))
        elif not L or (B and L["hash"] == B["hash"]) or (not B and _as_init_wrote(p, L)):
            acts.append(("write", p, R))
        else:
            acts.append(("theirs", p, R))
    return acts, skipped_lazy


def _local_path(canon):
    return paths.resolve(_layout_prefix(canon))


def _team_settings(data):
    try:
        team = json.loads(data.decode())
    except ValueError:
        raise Problem("The team's settings aren't valid JSON; nothing was changed")
    return {k: v for k, v in (team if isinstance(team, dict) else {}).items() if k in TEAM_SETTINGS}


def _merge_settings(data, dest=None):
    """Take the team's settings whole: into spliced.json, or (dest) beside it to look at."""
    team = _team_settings(data)
    if dest:
        _atomic(dest, (json.dumps(team, indent=1, sort_keys=True, ensure_ascii=False) + "\n").encode())
        return
    write_config({**{k: None for k in TEAM_SETTINGS}, **team})


def merge3(base, mine, team):
    """Settings key by key: a key only one side changed since base takes that side's value; a key both changed to
    different values is a conflict and keeps mine. Returns (merged, conflicting keys)."""
    out, clash = {}, []
    for k in TEAM_SETTINGS:
        b, m, t = base.get(k, _NONE), mine.get(k, _NONE), team.get(k, _NONE)
        if m == t or m == b:
            v = t
        elif t == b:
            v = m
        else:
            v = m
            clash.append(k)
        if v is not _NONE:
            out[k] = v
    return out, clash


_NONE = object()


def _fetch(url, team, R, dest, have):
    """The team's copy of R, written to dest (atomically). A file with the same content here is copied, not downloaded."""
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    if os.path.islink(dest):
        raise Problem(f"{dest} is a link; Spliced doesn't write through links")
    fd, tmp = tempfile.mkstemp(dir=os.path.dirname(dest), prefix=".spliced-", suffix=".tmp")
    os.close(fd)
    try:
        src = have.get(R["hash"])
        if src and os.path.isfile(src) and _sha(src) == R["hash"]:
            shutil.copyfile(src, tmp)
        else:
            _, ins = api(url, "GET", f"/api/teams/{urllib.parse.quote(team)}/download?hash={urllib.parse.quote(str(R['hash']))}")
            transfer(url, ins, "GET", dest=tmp, size=int(R.get("size") or 0), want=R["hash"])
        os.replace(tmp, dest)
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)


def _fetch_bytes(url, team, R):
    with tempfile.TemporaryDirectory() as d:
        t = os.path.join(d, "settings.json")
        _fetch(url, team, R, t, {})
        with open(t, "rb") as f:
            return f.read()


def pull(args):
    dry, refs = "--dry-run" in args, "--references" in args
    only = [a.strip("/") for a in args if not a.startswith("-")]
    url, team = linked()
    state = load_state(url, team)
    local = scan(state)
    m, remote = manifest(url, team)
    name = (m.get("team") or {}).get("name") or team
    acts, lazy = plan_pull(local, remote, state, refs, only)
    have = {L["hash"]: L["file"] for L in local.values() if L.get("file") and L.get("hash")}
    wrote, kept, waiting = [], [], []
    for what, p, R in acts:
        if what == "refuse":
            print(f"refused    {p}: not something this project shares (nothing was written)")
            continue
        if what in ("same", "forget"):
            if not dry:
                if what == "same":
                    state["items"][p] = {"hash": R["hash"], "version": int(R["version"])}
                    if p == "spliced.json":
                        state["settings_base"] = json.loads(settings_bytes().decode())
                else:
                    state["items"].pop(p, None)
            continue
        if what == "waiting":
            waiting.append(p)
            continue
        if what == "keep-deleted":
            print(f"kept       {p}: {_who(R)} removed it from the team, but you changed it here. A push puts yours back")
            if not dry:
                state["items"][p] = {"hash": None, "version": int(R["version"])}
            continue
        if what == "delete":
            print(f"remove     {p} ({_who(R)} removed it)")
            if not dry:
                os.remove(_local_path(p))
                state["items"].pop(p, None)
            wrote.append(R)
            continue
        if p == "spliced.json" and what in ("write", "theirs"):
            mine = json.loads(settings_bytes().decode())
            team_now = _team_settings(_fetch_bytes(url, team, R))
            # never synced: the team's settings are why this project was linked, so the team's win on every key it has
            first = "spliced.json" not in state["items"] and not isinstance(state.get("settings_base"), dict)
            base = {k: v for k, v in mine.items() if k in team_now} if first else state.get("settings_base") or {}
            merged, clash = merge3(base, mine, team_now)
            for k in clash:
                print(f"both kept  spliced.json \"{k}\": you changed it and so did {_who(R)}. Theirs is in spliced.json{THEIRS}")
            if merged != mine:
                print(f"update     spliced.json (the team's settings: {', '.join(k for k in TEAM_SETTINGS if merged.get(k, _NONE) != mine.get(k, _NONE))})")
            if not dry:
                if merged != mine:
                    write_config({**{k: None for k in TEAM_SETTINGS}, **merged})
                if clash:
                    _merge_settings(json.dumps(team_now).encode(), paths.resolve(paths.MARKER) + THEIRS)
                    state["theirs"][p] = {"hash": R["hash"], "version": int(R["version"])}
                else:
                    state["items"][p] = {"hash": R["hash"], "version": int(R["version"])}
                    state["settings_base"] = team_now
                    state["theirs"].pop(p, None)
            if clash:
                kept.append(p)
            elif merged != mine:
                wrote.append(R)
            continue
        if what == "write":
            print(f"{'update' if p in local else 'add':<10} {p}" + (f" ({_size(int(R.get('size') or 0))})" if R.get("kind") in LAZY else ""))
            if not dry:
                _fetch(url, team, R, _local_path(p), have)
                state["items"][p] = {"hash": R["hash"], "version": int(R["version"])}
                state["theirs"].pop(p, None)
            wrote.append(R)
            continue
        if what == "theirs":
            print(f"both kept  {p}: you changed it and so did {_who(R)}. Theirs is beside it as {p}{THEIRS}")
            if not dry:
                _fetch(url, team, R, _local_path(p) + THEIRS, have)
                state["theirs"][p] = {"hash": R["hash"], "version": int(R["version"])}
            kept.append(p)
    if not dry:
        save_state(state)
    if lazy:
        stored = [R for R in lazy if R.get("stored")]
        unsent = [R for R in lazy if not R.get("stored")]
        films = lambda rows: f"{len(rows)} reference film{'s' if len(rows) != 1 else ''} ({_size(sum(int(R.get('size') or 0) for R in rows))})"
        if stored:
            print(f"\n{films(stored)} not downloaded, to keep this quick: {CLI} pull --references brings them, "
                  f"or {CLI} pull reference/<file> one.")
        if unsent:
            print(f"\n{films(unsent)} listed by the team but not uploaded: whoever has them can send them with {CLI} push --references.")
    for p in waiting:
        print(f"waiting    {p}: both copies are here ({p}{THEIRS}). Pick one: {CLI} cloud resolve {p} mine|theirs")
    if kept:
        print(f"\n{len(kept)} file{'s' if len(kept) != 1 else ''} changed both here and on the team: yours is as it was, theirs is beside it "
              f"as <file>{THEIRS}. Pick one for each: {CLI} cloud resolve <path> mine (push sends yours) or theirs.")
    verb = "would bring" if dry else "brought"
    if wrote or not (kept or waiting):
        print(f"{'From ' + name + ': ' if wrote else ''}" + (f"{verb} {_count(wrote)}." if wrote else f"{name} has nothing new for this project.")
              + (" Nothing was written (--dry-run)." if dry and wrote else ""))
    return 0


# ---------- resolve, link, sign in ----------
def resolve(args):
    pos = [a for a in args if not a.startswith("-")]
    if len(pos) != 2 or pos[1] not in ("mine", "theirs"):
        raise Problem(f"usage: {CLI} cloud resolve <path> mine|theirs")
    p, pick = pos[0].strip("/"), pos[1]
    if p.endswith(THEIRS):
        p = p[:-len(THEIRS)]
    url, team = linked()
    state = load_state(url, team)
    t = state["theirs"].get(p)
    dest = _local_path(p)
    side = dest + THEIRS
    if not os.path.exists(side) and not t:
        raise Problem(f"There is no team copy of {p} waiting (no {p}{THEIRS})")
    if pick == "theirs":
        if not os.path.exists(side):
            raise Problem(f"{p}{THEIRS} isn't there any more: {CLI} pull fetches the team's copy again")
        if p == "spliced.json":
            with open(side, "rb") as f:
                team_now = _team_settings(f.read())
            write_config({**{k: None for k in TEAM_SETTINGS}, **team_now})
            state["settings_base"] = team_now
            os.remove(side)
        else:
            os.replace(side, dest)
        if t:
            state["items"][p] = t
        print(f"{p}: the team's copy is used now.")
    else:
        if os.path.exists(side):
            if p == "spliced.json":
                with open(side, "rb") as f:
                    state["settings_base"] = _team_settings(f.read())
            os.remove(side)
        if t:
            state["items"][p] = t   # in step with the team's version, so a push sends yours over it
        print(f"{p}: yours is kept. Send it to the team with: {CLI} push")
    state["theirs"].pop(p, None)
    save_state(state)
    return 0


def login(args):
    pos = [a for a in args if not a.startswith("-")]
    url = server(pos[0] if pos else None)
    name = f"{socket.gethostname().split('.')[0] or 'this machine'} (Spliced {paths.VERSION or '?'})"
    status, start = call(url, "POST", "/api/device/start", {"device": name})
    if status != 200 or not start.get("device_code"):
        raise Problem(f"{url} didn't start a sign-in ({status}): {start.get('message') or start.get('error') or 'is it a Spliced Cloud?'}")
    page = str(start.get("verification_uri_complete") or start.get("verification_uri") or "")
    page = page if page.startswith(("https://", "http://")) else url + page
    code = str(start.get("user_code") or "")
    print(f"To sign this machine in, open this address and check that it shows the code {code}:\n\n  {page}\n", flush=True)
    if "--no-open" not in args and not paths.env("NO_BROWSER"):
        try:
            import webbrowser
            webbrowser.open(page)
        except Exception:  # noqa: BLE001  (no browser here: the address above is enough)
            pass
    wait = max(1, int(start.get("interval") or 5))
    end = time.time() + int(start.get("expires_in") or 600)
    print("Waiting for you to approve it in the browser...", flush=True)
    while time.time() < end:
        status, got = call(url, "POST", "/api/device/token", {"device_code": start["device_code"]})
        if status == 200 and got.get("token"):
            d = _tokens()
            d["servers"][url] = {"token": got["token"], "email": got.get("email"), "device": (got.get("device") or {}).get("id"), "at": int(time.time())}
            _save_tokens(d)
            if pos and link().get("url") != url:
                write_config({"cloud": {**link(), "url": url}})
            print(f"Signed in to {url} as {got.get('email') or 'you'}.")
            teams(["--after-login"], url)
            return 0
        err = got.get("error")
        if err == "slow_down":
            wait += 5
        elif err not in ("authorization_pending", None) or status not in (200, 400, 428):
            raise Problem({"access_denied": "The sign-in was turned down in the browser.", "expired_token": "The code ran out before it was approved. Try again."}
                          .get(err, f"The sign-in stopped: {got.get('message') or err or status}"))
        time.sleep(wait)
    raise Problem("The code ran out before it was approved. Try again.")


def logout(args):
    url = server()
    s = signin(url)
    if not s:
        print(f"This machine isn't signed in to {url}.")
        return 0
    try:
        call(url, "DELETE", "/api/device", None, s["token"], timeout=15)
    except Problem:
        print("The server couldn't be reached to forget this device; the sign-in is removed here anyway.")
    d = _tokens()
    d["servers"].pop(url, None)
    _save_tokens(d)
    print(f"Signed out of {url} on this machine.")
    return 0


def teams(args, url=None):
    url = url or server()
    _, me = api(url, "GET", "/api/me")
    rows = me.get("teams") or []
    here = link().get("team")
    if not rows:
        print(f"You aren't in a team on {url} yet: make one there, or open an invite link a teammate sent you.")
        return 0
    print("Your teams:" if "--after-login" not in args else "\nYour teams:")
    for t in rows:
        print(f"  {t.get('slug'):<24} {t.get('name') or ''}  ({t.get('role')})" + ("   <- this project" if t.get("slug") == here else ""))
    if not here:
        print(f"\nLink this project to one: {CLI} cloud link <team>")
    return 0


def link_team(args):
    pos = [a for a in args if not a.startswith("-")]
    if not pos:
        raise Problem(f"usage: {CLI} cloud link <team>   ({CLI} cloud teams lists yours)")
    url = server()
    _, me = api(url, "GET", "/api/me")
    t = next((x for x in me.get("teams") or [] if pos[0] in (x.get("slug"), x.get("name"))), None)
    if not t:
        raise Problem(f"You aren't in a team called {pos[0]!r} on {url}: {CLI} cloud teams lists yours")
    write_config({"cloud": {**link(), "url": url, "team": t["slug"]}})
    print(f"This project syncs with {t.get('name') or t['slug']} ({t.get('role')}).\n"
          f"  {CLI} pull       bring the team's profiles, templates, skills and settings here\n"
          f"  {CLI} push       send this project's to the team" + (" (an owner or editor can)" if t.get("role") == "viewer" else ""))
    return 0


def unlink(args):
    c = link()
    if not c.get("team"):
        print("This project isn't linked to a team.")
        return 0
    write_config({"cloud": {k: v for k, v in c.items() if k != "team"}})
    print(f"This project no longer syncs with {c['team']}. Its files stay as they are.")
    return 0


def status(args):
    url = server()
    s = signin(url)
    team = link().get("team")
    out = {"server": url, "signed_in": bool(s), "email": (s or {}).get("email"), "team": team}
    if s and team:
        state = load_state(url, team)
        local = scan(state)
        m, remote = manifest(url, team)
        changes, conflicts, *_ = plan_push(local, remote, state)
        acts, lazy = plan_pull(local, remote, state)
        out.update(role=(m.get("team") or {}).get("role"), name=(m.get("team") or {}).get("name"),
                   to_push=[c["path"] for c in changes], to_pull=[p for w, p, _ in acts if w in ("write", "delete", "theirs")],
                   both_kept=sorted(state["theirs"]), out_of_step=[c["path"] for c in conflicts if c["path"] not in state["theirs"]],
                   references_not_here=len(lazy))
    if "--json" in args:
        print(json.dumps(out, indent=1))
        return 0
    print(f"Spliced Cloud: {url}\nSigned in:     " + (out["email"] or "yes" if s else f"no ({CLI} cloud login)"))
    print("Team:          " + (f"{out.get('name') or team} ({out.get('role')})" if team and s else team or f"none ({CLI} cloud link <team>)"))
    if "to_push" in out:
        print(f"To push:       {len(out['to_push'])}" + (f"  ({CLI} push)" if out["to_push"] else ""))
        print(f"To pull:       {len(out['to_pull'])}" + (f"  ({CLI} pull)" if out["to_pull"] else ""))
        if out["out_of_step"]:
            print(f"Changed on both sides: {len(out['out_of_step'])} (pull first)")
        if out["both_kept"]:
            print(f"Both copies kept: {', '.join(out['both_kept'])}  ({CLI} cloud resolve <path> mine|theirs)")
        if out["references_not_here"]:
            print(f"Reference films not downloaded: {out['references_not_here']}  ({CLI} pull --references)")
    return 0


def main(argv=None):
    a = list(sys.argv[1:] if argv is None else argv)
    if a and a[0] in ("-h", "--help", "help"):
        return print(__doc__.strip())
    verb = a[0] if a else "status"
    rest = a[1:]
    fn = {"push": push, "pull": pull, "login": login, "logout": logout, "status": status, "teams": teams,
          "link": link_team, "unlink": unlink, "resolve": resolve}.get(verb)
    if not fn:
        sys.exit(f"spliced cloud: no {verb!r} here\n\n{__doc__.strip()}")
    if "-h" in rest or "--help" in rest:
        return print(__doc__.strip())
    try:
        code = fn(rest)
    except Problem as e:
        sys.exit(f"Spliced Cloud: {e}")
    except KeyboardInterrupt:
        sys.exit("Stopped.")
    sys.exit(code or 0)


if __name__ == "__main__":
    main()
