"""One way to ask for generated media: voice, music, sound effects, pictures, video and 3D, from whichever provider
this project can use, filed in the film's folder with a record of what made it.

usage:
  spliced make                                   what each kind can use here, in order, and why not
  spliced make list [<kind>] [--json]            the same, for one kind
  spliced make <kind> "<prompt>" [--film <slug>] [--provider <id>] [--name <name>] [--model <model>] [--voice <id>]
                    [--seconds <n>] [--size WxH] [--seed <n>] [--instrumental] [--dry-run] [--go-ahead] [--json]
  spliced make <kind> --file <path> [--from <connector>] [--film <slug>] [--name <name>] [--prompt ..] [--model ..]
                    [--seed <n>] [--licence ..] [--licence-url ..] [--cost <usd>] [--json]

kinds: voice, music, effect (a sound effect), image, video, 3d.

Each kind has providers in an order of preference: a service Spliced calls with a key in the project's .env, your AI's
own connector (your AI makes it, then files it here with --file and --from), a tool on this machine, and a file you
bring (--file). With no --provider, the first service that is ready is used; with none ready, nothing is made and
the choices are said. No service is ever required. A key goes to its service's own address only; where a service has
a second one (Vercel AI Gateway's for the EU), the project picks it by name: spliced.json "make": {"hosts":
{"ai-gateway": "eu"}}.

A call that costs money shows its estimate first (--dry-run shows only that). A call above the project's ceiling
for one call (spliced.json "make": {"ceiling": 0.5}, in US dollars) is refused unless --go-ahead, which is for the
person to give. Calls stop for the day when the day's estimates reach "daily" (default 5); only the person raises it,
in spliced.json. Nothing is ever replaced: a new file gets a name of its own.

The file lands in the film's folder (no --film: the project's assets/made/), and its record goes into the film's
assets.json, the register `spliced film assets` and the app's Assets view read: source, model, prompt, licence,
and under "made" the kind, provider, seed, the estimate and when.
"""
import base64, datetime, hashlib, http.client, json, math, os, re, shlex, socket, sys, tempfile, time, urllib.error, urllib.parse, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import apikeys  # noqa: E402
import paths  # noqa: E402
import plugins  # noqa: E402
import reads  # noqa: E402

AUDIO = (".mp3", ".wav", ".m4a", ".aac", ".ogg")
KINDS = {   # kind: what a person calls it, the folder under made/, the files it may be
    "voice": {"label": "voice-over", "a": "a voice-over", "folder": "voice", "ext": AUDIO},
    "music": {"label": "music", "a": "music", "folder": "music", "ext": AUDIO},
    "effect": {"label": "sound effect", "a": "a sound effect", "folder": "sfx", "ext": AUDIO},
    "image": {"label": "picture", "a": "a picture", "folder": "images", "ext": (".png", ".jpg", ".jpeg", ".webp", ".gif")},
    "video": {"label": "video clip", "a": "a video clip", "folder": "video", "ext": (".mp4", ".webm", ".mov", ".m4v")},
    "3d": {"label": "3D model", "a": "a 3D model", "folder": "3d", "ext": (".glb", ".gltf")},
}
ALIASES = {"sfx": "effect", "sound": "effect", "effects": "effect", "images": "image", "picture": "image", "still": "image",
           "clip": "video", "model": "3d", "speech": "voice", "voiceover": "voice"}
TIERS = ("service", "connector", "local", "file")
TIER_WORDS = {"service": "a service Spliced calls", "connector": "your AI's own connector", "local": "a tool on this machine", "file": "a file you bring"}
MAX_BYTES = 95_000_000            # what a project keeps in one file (stock.MAX_FILE: GitHub refuses over 100 MB)
DEFAULT_CEILING = 0.50            # US dollars for one call: see docs/make.md, "What it costs"
DEFAULT_DAILY = 5.00              # US dollars of estimates in one day, across every kind
HOST_ENV = "SPLICED_MAKE_HOST_"   # + a service's name, in the environment: the address a host running this engine names for it
KEY_OK = re.compile(r"[\x21-\x7e]+")   # what a key is made of: printable characters and no space (anything else can't go in a header)
UA = "Spliced (spliced make)"
NOTE = ("What made each asset: source, model or author, prompt, credits, licence. Keys are paths under remotion/public "
        "(what staticFile() takes). Spliced's Assets view reads this.")
NOTE_HERE = "What made each asset: source, model, prompt, licence. Keys are paths inside the assets/ folder beside this file. Spliced's Assets view reads this."
SLUG = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,99}\Z")


class MakeError(Exception):
    """Something to say to the person in a sentence, and stop: nothing was filed."""


class Handoff(Exception):
    """Nothing was made here: the lines say what to do instead (a connector, Blender)."""

    def __init__(self, lines):
        super().__init__("\n".join(lines))
        self.lines = lines


# ---------- the registry: Spliced's recipes, a plug-in's, in an order ----------
def _spine(kind):
    """The two ways in every kind has, with no network: your AI's own connector, and a file you bring."""
    return [{"id": "connector", "kind": kind, "tier": "connector", "name": "Your AI's own connector", "builtin": True},
            {"id": "file", "kind": kind, "tier": "file", "name": "A file you bring", "builtin": True}]


def _https_host(url):
    """Whether this is an https host and nothing more (no path, no query, no name and password)."""
    try:
        u = urllib.parse.urlsplit(str(url or ""))
        return bool(u.scheme == "https" and u.hostname and u.path in ("", "/") and not u.query and not u.fragment and "@" not in u.netloc)
    except ValueError:
        return False


def _valid(r):
    """Why a recipe (a plug-in's) can't be used, or None."""
    if not isinstance(r, dict):
        return "a recipe is a table"
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,39}", str(r.get("id", ""))) or r.get("id") in ("connector", "file"):
        return f"its id {r.get('id')!r} isn't a short lower-case name of its own"
    if r.get("kind") not in KINDS:
        return f"its kind {r.get('kind')!r} isn't one of {', '.join(KINDS)}"
    if r.get("tier") not in ("service", "local"):
        return "its tier is service or local (your AI's connector and a file you bring are Spliced's own)"
    if not callable(r.get("make")) or not callable(r.get("estimate")):
        return "it has no make or estimate"
    if r.get("hosts") is not None:
        hs = r["hosts"]
        if not isinstance(hs, dict) or not all(isinstance(n, str) and re.fullmatch(r"[a-z0-9][a-z0-9-]{0,19}", n) and _https_host(u) for n, u in hs.items()):
            return 'its other addresses are "hosts": {"<a short lower-case name>": "<an https host>"}'
    if r.get("key"):
        if not _https_host(r.get("host")):
            return "a recipe with a key names the https host its key goes to, and only that"
        a = r.get("auth")
        if not (isinstance(a, (list, tuple)) and len(a) == 2 and all(isinstance(x, str) for x in a) and "{key}" in a[1]
                and re.fullmatch(r"[A-Za-z0-9-]+", a[0])):
            return "a recipe with a key says how it is sent: auth = (header, \"... {key}\")"
    return None


def recipes():
    """{kind: {id: recipe}}: Spliced's own (makers.py), then each plug-in's MAKE_PROVIDERS (same kind and id: the
    plug-in's replaces Spliced's), then the connector and a file you bring."""
    import makers
    out = {k: {} for k in KINDS}
    for r in makers.RECIPES:
        out[r["kind"]][r["id"]] = dict(r)
    for name, r in plugins.make_providers():
        why = _valid(r)
        if why:
            plugins.left_out(name, f"its make provider {r.get('id') if isinstance(r, dict) else r!r} was left out ({why})")
            continue
        out[r["kind"]][r["id"]] = {**r, "plugin": name}
    for k in KINDS:
        for r in _spine(k):
            out[k][r["id"]] = r
    return out


def keyless(r):
    """Whether a provider needs a key nobody can give it here: own keys are off (apikeys.own) and no host has set it.
    Such a provider isn't offered at all, so nothing ever asks for its key."""
    return bool(r.get("key")) and not apikeys.own() and not apikeys.from_environment(r["key"])


def order(kind, rs=None):
    """The ids of a kind's providers in the order they are tried: services, your AI's connector, tools here, a file
    you bring (each tier in the order its recipes came, without the keyless), then as plug-ins reorder or drop them
    (make_order)."""
    rs = rs or recipes()
    ids = sorted((i for i in rs[kind] if not keyless(rs[kind][i])), key=lambda i: TIERS.index(rs[kind][i]["tier"]))
    return plugins.make_order(kind, ids)


def not_yet(kind, rs=None):
    """What to say when own keys are off and that left no service to make a kind with (plugins.refused("make"), a
    plug-in's own words), else None. A plug-in that adds a service of its own for the kind ends it by doing so."""
    rs = rs or recipes()
    if not any(keyless(r) for r in rs[kind].values()) or any(rs[kind][i]["tier"] == "service" for i in order(kind, rs)):
        return None
    return plugins.refused("make")


def kind_of(word):
    k = ALIASES.get(str(word).lower(), str(word).lower())
    if k not in KINDS:
        raise MakeError(f"Spliced makes {', '.join(KINDS)}; not {word!r}")
    return k


def host_env(r):
    """The name a host sets to send a recipe's service to an address of its own: SPLICED_MAKE_HOST_<SERVICE>."""
    return HOST_ENV + re.sub(r"[^A-Z0-9]", "_", str(r.get("service") or r["id"]).upper())


def _elsewhere(r):
    """The address the environment names for a recipe's service, or ""."""
    return os.environ.get(host_env(r), "").strip()


def _picked(r):
    """The name this project picks among a service's own addresses (spliced.json "make": {"hosts": {"<service>":
    "<name>"}}), lower-case, or "" for its usual one."""
    cfg = paths.CONFIG.get("make") if isinstance(paths.CONFIG.get("make"), dict) else {}
    picks = cfg.get("hosts") if isinstance(cfg.get("hosts"), dict) else {}
    said = picks.get(str(r.get("service") or r["id"]))
    return "" if said is None else str(said).strip().lower()


def own_host(r):
    """A recipe's own address here: its host, or the one of its other addresses (its "hosts": a provider's own, by
    name, such as the one for an account that keeps its requests in a region) this project picks. A project's files
    only ever choose among the addresses the recipe itself names; "" when it picks one the recipe doesn't have."""
    name = _picked(r)
    others = r.get("hosts") if isinstance(r.get("hosts"), dict) else {}
    return str(others.get(name) or "") if name else str(r.get("host") or "")


def host_trouble(r):
    """Why the address this project picks for a recipe's service can't be used, in a few words, or None. An address
    the environment names is used instead of the pick, so a pick is not looked at then."""
    name = _picked(r)
    if not name or _elsewhere(r) or own_host(r):
        return None
    service = str(r.get("service") or r["id"])
    others = sorted(str(n) for n in r["hosts"]) if isinstance(r.get("hosts"), dict) else []
    said = ascii(name[:40])
    if not others:
        return f'spliced.json picks an address called {said} for {service}, which has only its own. Take it out of "make": {{"hosts": ...}}'
    return f'spliced.json picks an address called {said} for {service}, which has: {", ".join(others)} ("make": {{"hosts": {{"{service}": "{others[0]}"}}}})'


def key_for(r):
    """A recipe's key, for where its requests go here. The project's own key (the one in its .env) goes to the recipe's
    own host (or the one of its own other addresses the project picks) and nowhere else. An address the environment
    names gets only a key the environment holds too: whoever can run a command can name an address, and must not be
    handed the person's key by doing so."""
    if not r.get("key"):
        return ""
    return apikeys.from_environment(r["key"]) if _elsewhere(r) else apikeys.value(r["key"], env_first=True)


def key_trouble(r):
    """Why a recipe's key can't be sent, in a few words (the names of settings, never a value), or None."""
    key = key_for(r)
    if key and KEY_OK.fullmatch(key):
        return None
    k = next((x for x in apikeys.KEYS if x["env"] == r["key"]), None)
    how = "in the environment" if not apikeys.own() else f"{paths.CLI} keys set {k['id']}, or Settings, Service keys" if k else "in the environment or the project's .env"
    if key:
        return f"{r['key']} holds a character no key has (a space, a line break, or something that came with a paste). Set it again ({how})"
    if _elsewhere(r) and apikeys.value(r["key"], env_first=True):
        own = urllib.parse.urlsplit(own_host(r)).hostname or "its own address"
        return (f"this project's key is only sent to {own}, and {host_env(r)} names an address of its own. Put {r['key']} in the "
                f"environment beside it, or take {host_env(r)} out")
    return f"needs {r['key']} " + (f"({how})" if k else how)


def why_not(r, req=None):
    """None when a provider can be used here now, else why not in a few words."""
    if r["tier"] in ("connector", "file"):
        return None
    if r["kind"] == "voice" and not plugins.allows("voice"):
        return plugins.refused("voice")
    if host_trouble(r):
        return host_trouble(r)
    if r.get("key") and key_trouble(r):
        return key_trouble(r)
    ready = r.get("ready")
    if callable(ready):
        try:
            said = ready(req or {})
        except Exception as e:  # noqa: BLE001  (a recipe that can't tell is not ready)
            said = f"couldn't tell ({type(e).__name__})"
        if said:
            return str(said)
    return None


# ---------- money ----------
def limits():
    """(ceiling for one call, ceiling for a day), in US dollars, from spliced.json "make"."""
    cfg = paths.CONFIG.get("make") if isinstance(paths.CONFIG.get("make"), dict) else {}
    num = lambda v, d: float(v) if isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) and v >= 0 else d
    return num(cfg.get("ceiling"), DEFAULT_CEILING), num(cfg.get("daily"), DEFAULT_DAILY)


def _cache(*parts):
    """A file in .cache/make/ (its folder made)."""
    p = os.path.join(paths.CACHE, "make", *parts)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    return p


LEDGER = ("spend.jsonl",)   # .cache/make/spend.jsonl: one line per paid call a service answered (when, what, the estimate or what it counts as, the file)


def priced():
    """Whether what a call costs is said, recorded and held to the project's limits here. A plug-in whose own service
    counts and limits use turns it off (plugins.allows("prices"))."""
    return plugins.allows("prices")


def spent_today(day=None):
    """What today's paid calls count for, added up (US dollars): each one's estimate, or counts_as() with no known price."""
    day = day or datetime.date.today().isoformat()
    total = 0.0
    try:
        with open(_cache(*LEDGER), encoding="utf-8") as f:
            for line in f:
                try:
                    e = json.loads(line)
                except ValueError:
                    continue
                if not isinstance(e, dict) or str(e.get("at", ""))[:10] != day:
                    continue
                v = e.get("counts_usd", e.get("estimate_usd"))
                if isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) and v > 0:   # (a line nobody's call wrote never lowers the count)
                    total += v
    except FileNotFoundError:
        pass
    return round(total, 4)


def money(v):
    """$0.075, $0.50, $1.50; "free"; "unknown"."""
    if v is None:
        return "unknown"
    if v == 0:
        return "free"
    s = f"{v:.4f}".rstrip("0") if v < 1 else f"{v:.2f}"
    return "$" + (f"{v:.2f}" if len(s.split(".")[1]) < 2 else s)


def counts_as(estimate):
    """What a paid call counts for towards the day: its estimate, or, with no known price, the ceiling for one call
    (never less than the usual one), so that calls nobody can price still stop at the day's limit."""
    return max(limits()[0], DEFAULT_CEILING) if estimate is None else estimate


def gate(estimate, go_ahead):
    """The sentence that refuses a paid call (the day's limit, or the ceiling for one call), or None. The day's limit
    is said first: no go-ahead lifts it."""
    ceiling, daily = limits()
    today, counts = spent_today(), counts_as(estimate)
    if counts > 0 and today + counts > daily:
        this = f"this one to {money(estimate)}" if estimate is not None else f"a call with no known price counts as {money(counts)}"
        return (f"Today's calls come to {money(today) if today else '$0'} and {this}, past this project's {money(daily)} "
                f"for a day. Only the person raises that, in spliced.json (\"make\": {{\"daily\": ...}}).")
    if estimate is None and not go_ahead:
        return ("Spliced doesn't know what this costs, so it asks first. Ask the person; with their yes, run it again "
                "with --go-ahead.")
    if estimate is not None and estimate > ceiling and not go_ahead:
        return (f"This is estimated at {money(estimate)}, above this project's ceiling of {money(ceiling)} for one call "
                f"(spliced.json \"make\": {{\"ceiling\": ...}}). Ask the person; with their yes, run it again with --go-ahead.")
    return None


# ---------- the one way out: a provider's own host, its key in its own header ----------
class _NoRedirect(urllib.request.HTTPRedirectHandler):
    """A redirect is never followed with a key in the request: it is an error, said as one."""

    def redirect_request(self, *a, **k):
        return None


_OPENER = urllib.request.build_opener(_NoRedirect)


def base_url(r):
    """Where a recipe's requests go: its own host (own_host: a project's files pick only among the recipe's own
    addresses), or the address a host running this engine names for that service in the environment
    (SPLICED_MAKE_HOST_<SERVICE>, never in a project's files): https, or http on this machine."""
    base = (_elsewhere(r) or own_host(r)).rstrip("/")
    u = urllib.parse.urlsplit(base)
    local = u.scheme == "http" and u.hostname in ("127.0.0.1", "localhost", "::1")
    if not u.hostname or not (u.scheme == "https" or local) or u.query or u.fragment or "@" in u.netloc:
        raise MakeError(f"{r['name']} has no address Spliced may send its key to")
    return base


def _read(resp, limit, what, whole=True):
    chunks, n = [], 0
    while True:
        b = resp.read(1 << 20)
        if not b:
            break
        n += len(b)
        if n > limit:
            raise MakeError(f"{what} sent back more than {limit // 1_000_000} MB, which is more than a file here may be. Nothing was filed.")
        chunks.append(b)
    said = str(resp.headers.get("Content-Length") or "").strip()
    if whole and said.isdigit() and n < int(said):   # (http.client hands over an answer that was cut short as if it were all of it)
        raise MakeError(f"{what} stopped part way through its answer ({n} of {said} bytes). Nothing was filed (the service may still count the call).")
    return b"".join(chunks)


def _message(body):
    """The provider's own words for what went wrong, in a line (its JSON's detail, message or error)."""
    text = body.decode("utf-8", "replace") if isinstance(body, bytes) else str(body)
    try:
        j = json.loads(text)
        for path in (("detail", 0, "msg"), ("detail", "message"), ("error", "message"), ("detail",), ("message",), ("error",)):
            v = j
            for p in path:
                v = v[p] if isinstance(v, (dict, list)) and (isinstance(p, int) and isinstance(v, list) and len(v) > p or isinstance(p, str) and isinstance(v, dict) and p in v) else None
            if isinstance(v, str) and v.strip():
                text = v
                break
    except ValueError:
        if "<html" in text.lower():
            text = ""
    return re.sub(r"\s+", " ", text).strip()[:300]


def _refusal(r, code, body):
    name, msg = r["name"], _message(body)
    tail = f": {msg}" if msg else ""
    low = msg.lower()
    if code in (401, 403):
        # a provider that says which of its own other addresses the account must use (one that keeps its requests in a
        # region): that is a setting, not a wrong key. Only an address the recipe itself names is ever offered.
        others = r.get("hosts") if isinstance(r.get("hosts"), dict) and not _elsewhere(r) else {}
        there = next((n for n, u in sorted(others.items()) if n != _picked(r) and (urllib.parse.urlsplit(str(u)).hostname or "\0") in low), None)
        if there:
            return (f"{name} says this account's requests go to its {there} address ({code}){tail}. Set that in spliced.json "
                    f"(\"make\": {{\"hosts\": {{\"{r.get('service') or r['id']}\": \"{there}\"}}}}), then run it again. Nothing was made.")
        check = f" Check {r.get('key') or 'its key'} (Settings, Service keys)." if apikeys.own() else ""
        return f"{name} refused the key ({code}){tail}.{check} Nothing was made."
    if code == 402 or (code == 429 and re.search(r"quota|credit|balance|limit reached|insufficient", low)):
        return f"{name} says the account is out of credit or over its quota ({code}){tail}. Nothing was filed."
    if code == 429:
        return f"{name} is busy or asked too often ({code}){tail}. Try again in a minute."
    if 300 <= code < 400:
        return f"{name} answered with a redirect ({code}), which Spliced never follows with a key in the request. Nothing was filed."
    if code in (400, 404, 413, 422):
        return f"{name} couldn't take the request ({code}){tail}."
    return f"{name} answered {code}{tail}. Nothing was filed."


def sender(r, limit=MAX_BYTES):
    """send(method, path, body=None, query=None, headers=None, timeout=180) -> {status, type, body, headers}: one
    request to the recipe's own host, with its key in its own header (the recipe never sees the key), no redirect
    followed, the answer held to `limit` bytes. Raises MakeError with a sentence; the key is never in one. send.took
    turns True once the service has answered a request that isn't a GET with a 2xx: it took an order."""
    key = key_for(r)
    for trouble in (host_trouble(r), key_trouble(r) if r.get("key") else None):   # (run() says these first; here for whoever calls the sender itself)
        if trouble:
            raise MakeError(f"{r['name']} can't be used here: {trouble}.")
    base = base_url(r) if r.get("key") or r.get("host") else ""
    host = urllib.parse.urlsplit(base).netloc

    def hide(s):
        return s.replace(key, "<key>") if key else s

    def send(method, path, body=None, query=None, headers=None, timeout=180):
        if not base:
            raise MakeError(f"{r['name']} has no host to send to")
        if not str(path).startswith("/") or "//" in str(path) or "@" in str(path) or "\\" in str(path) or re.search(r"[^\x21-\x7e]", str(path)):
            raise MakeError(f"{r['name']} asked for {path!r}, which isn't a path on its own host")
        url = base + str(path) + ("?" + urllib.parse.urlencode(query) if query else "")
        if urllib.parse.urlsplit(url).netloc != host:   # (the guard: nothing a recipe builds reaches another host)
            raise MakeError(f"{r['name']} asked for another host than its own")
        h = {"User-Agent": UA, "Accept": "*/*"}
        for k, v in (headers or {}).items():
            if r.get("auth") and str(k).lower() == r["auth"][0].lower():
                raise MakeError(f"{r['name']} tried to set its own key header")
            if not re.fullmatch(r"[A-Za-z0-9!#$%&'*+.^_`|~-]+", str(k)) or not re.fullmatch(r"[\x20-\x7e]*", str(v)):
                raise MakeError(f"{r['name']} was given something that can't be sent: its {ascii(str(k))[1:-1][:40]} header takes plain "
                                f"letters, digits and signs only (check --model and --voice). Nothing was made.")
            h[str(k)] = str(v)
        if key:
            h[r["auth"][0]] = r["auth"][1].replace("{key}", key)
        data = None
        if body is not None:
            data = json.dumps(body, ensure_ascii=False).encode("utf-8")
            h["Content-Type"] = "application/json"
        cap = os.environ.get("SPLICED_MAKE_TIMEOUT", "")   # a host (or a test) may hold every call to fewer seconds
        if cap.replace(".", "", 1).isdigit() and float(cap) > 0:
            timeout = min(timeout, float(cap))
        req = urllib.request.Request(url, data=data, headers=h, method=method)
        began = False   # the answer's first line came: what goes wrong after that is an answer cut short, not a host that can't be reached
        try:
            with _OPENER.open(req, timeout=timeout) as resp:
                began = True
                if str(method).upper() not in ("GET", "HEAD"):
                    send.took = True   # the service took an order: run() counts it towards the day, whatever comes back
                got = _read(resp, limit, r["name"], whole=str(method).upper() != "HEAD")
                return {"status": resp.status, "type": resp.headers.get("Content-Type", ""), "body": got,
                        "headers": {k.lower(): v for k, v in resp.headers.items()}}
        except urllib.error.HTTPError as e:
            try:
                said = e.read(20_000)
            except Exception:  # noqa: BLE001
                said = b""
            finally:
                e.close()
            raise MakeError(hide(_refusal(r, e.code, said))) from None
        except (socket.timeout, TimeoutError):
            raise MakeError(f"{r['name']} didn't answer within {timeout:g} s. Nothing was filed (the service may still count the call).") from None
        except http.client.HTTPException as e:
            what = "stopped part way through its answer" if began else "sent back an answer Spliced couldn't read"
            raise MakeError(f"{r['name']} {what} ({type(e).__name__}). Nothing was filed (the service may still count the call).") from None
        except (urllib.error.URLError, ConnectionError, OSError) as e:
            why = getattr(e, "reason", e)
            if isinstance(why, (socket.timeout, TimeoutError)):
                raise MakeError(f"{r['name']} didn't answer within {timeout:g} s. Nothing was filed (the service may still count the call).") from None
            if began:
                raise MakeError(f"{r['name']} stopped part way through its answer ({type(why).__name__}). Nothing was filed (the service may still count the call).") from None
            raise MakeError(hide(f"{r['name']} couldn't be reached ({type(why).__name__}). Nothing was filed.")) from None
    send.took = False
    return send


def answer_json(r, ans, limit=MAX_BYTES * 4 // 3 + 4096):
    """A provider's answer as JSON, or a sentence for one that isn't."""
    if "json" not in (ans.get("type") or "").lower() and not ans["body"][:1] in (b"{", b"["):
        raise MakeError(f"{r['name']} answered with something that isn't JSON ({ans.get('type') or 'no type'}). Nothing was filed.")
    try:
        return json.loads(ans["body"].decode("utf-8"))
    except (ValueError, UnicodeDecodeError):
        raise MakeError(f"{r['name']} answered with JSON that couldn't be read. Nothing was filed.") from None


def b64(r, s):
    try:
        data = base64.b64decode(str(s), validate=True)
    except (ValueError, TypeError):
        raise MakeError(f"{r['name']} answered with a file that couldn't be read. Nothing was filed.") from None
    if len(data) > MAX_BYTES:
        raise MakeError(f"{r['name']} sent back more than {MAX_BYTES // 1_000_000} MB. Nothing was filed.")
    return data


# ---------- what a file is, from what it holds ----------
def sniff(data, kind=None):
    """The extension a file's first bytes say it is, or None."""
    h = data[:16]
    if h.startswith(b"\x89PNG\r\n\x1a\n"):
        return ".png"
    if h.startswith(b"\xff\xd8\xff"):
        return ".jpg"
    if h.startswith(b"GIF87a") or h.startswith(b"GIF89a"):
        return ".gif"
    if h[:4] == b"RIFF" and h[8:12] == b"WEBP":
        return ".webp"
    if h[:4] == b"RIFF" and h[8:12] == b"WAVE":
        return ".wav"
    if h.startswith(b"OggS"):
        return ".ogg"
    if h.startswith(b"ID3") or (len(h) > 1 and h[0] == 0xFF and (h[1] & 0xE6) in (0xE2, 0xE4, 0xE6)):
        return ".mp3"
    if len(h) > 1 and h[0] == 0xFF and (h[1] & 0xF6) == 0xF0:
        return ".aac"
    if h[4:8] == b"ftyp":
        brand = h[8:12]
        if kind in ("voice", "music", "effect") or brand in (b"M4A ", b"M4B "):
            return ".m4a"
        return ".mov" if brand == b"qt  " else ".mp4"
    if h.startswith(b"\x1aE\xdf\xa3"):
        return ".webm"
    if h.startswith(b"glTF"):
        return ".glb"
    return None


def check_file(kind, data, ext_hint=None, who="that file"):
    """The extension to file `data` under, or MakeError: it must be the kind's sort of file, by what it holds."""
    ok = KINDS[kind]["ext"]
    got = sniff(data, kind)
    if got is None and kind == "3d" and ext_hint == ".gltf":
        try:
            if isinstance(json.loads(data.decode("utf-8")).get("asset"), dict):
                return ".gltf"
        except (ValueError, UnicodeDecodeError, AttributeError):
            pass
    if got == ".jpg" and ext_hint == ".jpeg":
        got = ".jpg"
    if got not in ok:
        raise MakeError(f"{who} isn't {KINDS[kind]['a']} ({', '.join(ok)})" + (f": it holds a {got} file" if got else "") + ". Nothing was filed.")
    return got


# ---------- where a file goes, and its record ----------
def place(kind, film):
    try:
        return _place(kind, film)
    except ValueError as e:   # (paths.inside: a name, or a link on the way, that would lead out of the project)
        raise MakeError(f"Spliced won't write there: {e}") from None


def _place(kind, film):
    """(folder for the file, the register (assets.json), its key for a file, film label). A film is a Remotion film
    (remotion/public/films/<slug>/made/<kind>/, music in audio/takes/ where soundkit reads takes, register remotion/src/films/<slug>/assets.json, keys under
    remotion/public) or a HyperFrames film or cut (<its folder>/assets/made/<kind>/, register <its folder>/assets.json,
    keys inside assets/). No film: the project's assets/made/<kind>/, register assets/assets.json."""
    sub = ("made", KINDS[kind]["folder"])
    if not film:
        top = os.path.join(paths.ROOT, "assets")
        return paths.inside(top, *sub), os.path.join(top, "assets.json"), lambda p: os.path.relpath(p, top).replace(os.sep, "/"), "", NOTE_HERE
    film = str(film)
    if not SLUG.match(film) or ".." in film:
        raise MakeError(f"{film!r} isn't a film's name ({paths.CLI} film list)")
    try:
        src = paths.inside(paths.FILMS, film)
    except ValueError:
        src = ""
    if src and os.path.dirname(src) == os.path.realpath(paths.FILMS) and os.path.isdir(src):
        pub = os.path.realpath(paths.PUBLIC)
        if kind == "music":   # a Remotion film's music takes are where `spliced soundkit` reads them (the kit's SOUND.md)
            sub = ("audio", "takes")
        return (paths.inside(paths.PUBLIC_FILMS, film, *sub), os.path.join(src, "assets.json"),
                lambda p: os.path.relpath(p, pub).replace(os.sep, "/"), film, NOTE)
    import film as films
    d = films.hf_dirs().get(film)
    if d:
        top = os.path.join(d, "assets")
        return paths.inside(top, *sub), os.path.join(d, "assets.json"), lambda p: os.path.relpath(p, os.path.realpath(top)).replace(os.sep, "/"), film, NOTE_HERE
    raise MakeError(f"There is no film called {film!r} here ({paths.CLI} film list)")


def name_for(kind, words):
    s = re.sub(r"[^a-z0-9]+", "-", str(words or "").lower()).strip("-")[:48].strip("-")
    return s or f"{kind}-{datetime.datetime.now().strftime('%Y%m%d-%H%M%S')}"


class _Lock:
    """One writer at a time for a register (and the day's spend), across processes: flock on a file in .cache/make/locks."""

    def __init__(self, what):
        self.path = _cache("locks", hashlib.sha1(os.path.realpath(what).encode()).hexdigest()[:16] + ".lock")
        self.f = None

    def __enter__(self):
        self.f = paths.adding(self.path)
        try:
            import fcntl
            fcntl.flock(self.f, fcntl.LOCK_EX)
        except ImportError:   # (no flock here: two makes at the same moment are rare)
            pass
        return self

    def __exit__(self, *a):
        self.f.close()


def _load_register(reg):
    try:
        with open(reg, encoding="utf-8") as f:
            meta = json.load(f)
    except FileNotFoundError:
        return {}
    except ValueError:
        raise MakeError(f"{paths.rel(reg)} isn't valid JSON, so Spliced won't write over it. Fix it, then make this again.") from None
    if not isinstance(meta, dict):
        raise MakeError(f"{paths.rel(reg)} isn't a table of records, so Spliced won't write over it.")
    return meta


def _sweep():
    """Leftovers of a make that stopped half way (in .cache/make/tmp) older than a day are taken away."""
    d = os.path.dirname(_cache("tmp", "x"))
    for f in os.listdir(d):
        p = os.path.join(d, f)
        try:
            if time.time() - os.path.getmtime(p) > 86400:
                os.remove(p)
        except OSError:
            pass


def file_it(kind, film, stem, ext, data, entry):
    """Write `data` into the film's folder under a name nothing has (no file there, no record for it), and its record
    into the register, as one step for anyone else filing into the same film. Returns (real path, register key)."""
    folder, reg, key_of, _, note = place(kind, film)
    os.makedirs(folder, exist_ok=True)
    _sweep()
    fd, tmp = tempfile.mkstemp(prefix="make-", suffix=ext, dir=os.path.dirname(_cache("tmp", "x")))
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        with _Lock(reg):
            meta = _load_register(reg)
            n = 1
            while True:
                name = f"{stem}{'-' + str(n) if n > 1 else ''}{ext}"
                try:
                    p = paths.inside(folder, name)
                except ValueError as e:
                    raise MakeError(f"Spliced won't write there: {e}") from None
                k = key_of(p)
                n += 1
                if os.path.lexists(p) or k in meta:
                    continue
                try:
                    os.link(tmp, p)   # whole or not at all, and never over a file that appeared meanwhile
                except FileExistsError:
                    continue
                except OSError:      # (no hard links here: create it new, then fill it)
                    try:
                        out = os.open(p, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o644)
                    except FileExistsError:
                        continue
                    with os.fdopen(out, "wb") as f:
                        f.write(data)
                break
            meta.setdefault("_note", note)
            meta[k] = entry
            os.makedirs(os.path.dirname(reg), exist_ok=True)
            with paths.writing(reg) as f:
                json.dump(meta, f, indent=2, ensure_ascii=False)
                f.write("\n")
    finally:
        try:
            os.remove(tmp)
        except OSError:
            pass
    return p, k


def _ledger(entry):
    with _Lock(_cache(*LEDGER)):
        with paths.adding(_cache(*LEDGER)) as f:
            f.write(json.dumps(entry, ensure_ascii=False) + "\n")


def record(r, req, result, estimate, basis):
    """The entry in the register: the keys `film assets` and the Assets view already read, and "made"."""
    tier = r["tier"]
    source = {"service": r.get("service") or r["id"], "local": r.get("service") or r["id"], "connector": req.get("from") or "connector",
              "file": "upload"}[tier]
    prompt = req.get("prompt") or ""
    e = {"source": source, "label": (req.get("name") or prompt or "").strip().replace("\n", " ")[:120],
         **({"model": result.get("model")} if result.get("model") else {}), **({"prompt": prompt} if prompt else {}),
         **({"voice": result["voice"]} if result.get("voice") else {}),
         **({"license": result.get("licence")} if result.get("licence") else {}),
         **({"license_url": result.get("licence_url")} if result.get("licence_url") else {}),
         "made": {"kind": req["kind"], "provider": r["id"], "tier": tier, "via": _via(r, req), "seed": result.get("seed"),
                  **({"estimate_usd": estimate, **({"cost_basis": basis} if basis else {})} if priced() else {}), **({"amount": result["amount"]} if result.get("amount") else {}),
                  "at": datetime.datetime.now().astimezone().isoformat(timespec="seconds"), "by": paths.env("BY", "person")}}
    return e


def _via(r, req):
    if r["tier"] == "connector":
        return f"your AI's {req.get('from') or 'own'} connector"
    if r["tier"] == "file":
        return "a file brought in"
    return ("Spliced called " if r["tier"] == "service" else "made on this machine with ") + r["name"]


def _info(r, req, estimate, basis, amount=None, **more):
    return {"kind": req["kind"], "provider": r["id"], "tier": r["tier"], "service": r.get("service") or "", "model": req.get("model") or r.get("model") or "",
            "estimate_usd": estimate, "basis": basis or "", "amount": amount or {}, "film": req.get("film") or "", **more}


# ---------- the command ----------
def choices(kind, rs=None, req=None):
    """Every provider of a kind in order: {id, name, tier, ready, why, model}."""
    rs = rs or recipes()
    out = []
    for i in order(kind, rs):
        r = rs[kind][i]
        why = why_not(r, req)
        out.append({"id": i, "name": r["name"], "tier": r["tier"], "ready": why is None, "why": why or "", "model": r.get("model") or "",
                    **({"plugin": r["plugin"]} if r.get("plugin") else {})})
    return out


def _bring_line(kind, req=None):
    return (f"{KINDS[kind]['a'][:1].upper() + KINDS[kind]['a'][1:]} the person already has can be filed: {paths.CLI} make {kind} --file <the file>"
            + (f" --film {req['film']}" if req and req.get("film") else ""))


def say_choices(kind, rs=None, req=None, prompt=""):
    """No service is ready: what the person (or their AI) can do instead, plainly."""
    rs = rs or recipes()
    if not_yet(kind, rs):
        return [not_yet(kind, rs), _bring_line(kind, req)]
    cs = choices(kind, rs, req)
    q = shlex.quote(prompt) if prompt else '"<what it is>"'
    film = f" --film {req['film']}" if req and req.get("film") else ""
    lines = [f"No service Spliced calls can make {KINDS[kind]['a']} here yet, so nothing was made. The choices:"]
    n = 0
    for c in cs:
        if c["tier"] == "service":
            lines.append(f"  - {c['name']} ({c['id']}): {c['why']}")
        elif c["tier"] == "local":
            lines.append(f"  - {c['name']} on this machine: " + (f"{paths.CLI} make {kind} {q} --provider {c['id']}{film}" if c["ready"] else c["why"]))
        elif c["tier"] == "connector":
            lines.append(f"  - Your AI's own connector (any service it reaches): make it there, then file it with what made it:\n"
                         f"      {paths.CLI} make {kind} --file <the file> --from <the service> --prompt {q} --model <model>{film}")
        elif c["tier"] == "file":
            lines.append(f"  - A file you bring: {paths.CLI} make {kind} --file <the file>{film}")
        n += 1
    return lines


def _amount(r, req):
    try:
        got = r["estimate"](req)
    except MakeError as e:   # what was asked for is something it can't make (a length out of range): its own sentence, before any price
        raise MakeError(f"{r['name']}: {e}") from None
    except Exception:  # noqa: BLE001
        return None, "its price couldn't be worked out"
    if isinstance(got, tuple):
        usd, basis = (got + ("",))[:2]
    else:
        usd, basis = got, ""
    known = isinstance(usd, (int, float)) and not isinstance(usd, bool) and math.isfinite(usd) and usd >= 0
    return (round(float(usd), 4) if known else None), str(basis or "")


def run(kind, req, provider=None, dry=False, go_ahead=False):
    """Make one file of `kind` (req: prompt, film, name, model, voice, seconds, size, seed, instrumental). Returns a dict
    of what happened: {made, file, record...} or {dry_run...}. Raises MakeError, Handoff."""
    req = {**req, "kind": kind}
    rs = recipes()
    ids = order(kind, rs)
    if provider:
        if provider not in rs[kind]:
            raise MakeError(f"No provider called {provider!r} makes {KINDS[kind]['a']}: {', '.join(ids)} ({paths.CLI} make list {kind})")
        if provider not in ids and keyless(rs[kind][provider]):
            raise Handoff([not_yet(kind, rs) or f"{rs[kind][provider]['name']} isn't offered in this copy of Spliced.", _bring_line(kind, req)])
        if provider not in ids:
            raise MakeError(f"{rs[kind][provider]['name']} isn't offered in this copy of Spliced.")
        r = rs[kind][provider]
    else:
        r = next((rs[kind][i] for i in ids if rs[kind][i]["tier"] == "service" and why_not(rs[kind][i], req) is None), None)
        if not r:
            raise Handoff(say_choices(kind, rs, req, req.get("prompt") or ""))
    if r["tier"] == "file":
        raise Handoff([f"A file you bring is filed with: {paths.CLI} make {kind} --file <the file>" + (f" --film {req['film']}" if req.get("film") else "")])
    if r["tier"] == "connector":
        q = shlex.quote(req.get("prompt") or "<what it is>")
        raise Handoff([f"Make {KINDS[kind]['a']} with your AI's own connector (Spliced doesn't call it):",
                       f"  prompt: {req.get('prompt') or '(say what it is)'}",
                       f"Then file what it made, with what made it (the model{', the seed and what it cost' if priced() else ' and the seed'}, when the service says):",
                       f"  {paths.CLI} make {kind} --file <the file> --from <the service> --prompt {q} --model <model> [--seed <n>] [--licence <terms>]" + (" [--cost <usd>]" if priced() else "")
                       + (f" --film {req['film']}" if req.get("film") else "")])
    why = why_not(r, req)
    if why:
        raise MakeError(f"{r['name']} can't be used here: {why.rstrip('.')}.")
    _load_register(place(kind, req.get("film"))[1])   # (a film that isn't there, or a register that can't be read, is said before anything is spent)
    estimate, basis = _amount(r, req)   # (asked for also when prices are off: a length it can't make is refused here, and a plug-in is told)
    counted = priced() and r["tier"] == "service"
    refusal = gate(estimate, go_ahead) if counted else None
    asked = plugins.before_make(_info(r, req, estimate, basis, dry_run=bool(dry)))
    out = {"kind": kind, "provider": r["id"], "name": r["name"], "tier": r["tier"], "model": req.get("model") or r.get("model") or "",
           **({"estimate_usd": estimate, "basis": basis} if priced() else {}), "film": req.get("film") or ""}
    if dry:
        return {**out, "dry_run": True, "refused": asked or refusal or ""}
    if asked:
        raise MakeError(asked)
    if refusal:
        raise MakeError(refusal)
    send = sender(r) if r["tier"] == "service" else None
    filed, result = "", None
    try:
        result = _answer(r, req, send)
        data = result["data"]
        ext = check_file(kind, data, who=f"What {r['name']} sent back")
        result = {"model": out["model"], "licence": r.get("licence"), "licence_url": r.get("licence_url"), **result}
        entry = record(r, req, result, estimate, basis)
        path, key = file_it(kind, req.get("film"), name_for(kind, req.get("name") or req.get("prompt")), ext, data, entry)
        filed = paths.rel(path)
    finally:
        if counted and (filed or send.took):   # a service that took the order is counted towards the day, also when what it sent back couldn't be filed
            _ledger({"at": datetime.datetime.now().astimezone().isoformat(timespec="seconds"), "kind": kind, "provider": r["id"],
                     "model": (result.get("model") if isinstance(result, dict) else "") or out["model"], "estimate_usd": estimate,
                     **({"counts_usd": counts_as(estimate)} if estimate is None else {}), "file": filed})
    plugins.made(_info(r, req, estimate, basis, amount=result.get("amount"), model=result.get("model") or "", file=filed))
    return {**out, "model": result.get("model") or out["model"], "file": filed, "key": key, "record": entry, **({"spent_today": spent_today()} if priced() else {}),
            **({"counts_usd": counts_as(estimate)} if counted and estimate is None else {}),
            **({"notes": req["notes"]} if req.get("notes") else {})}


def own_service(kind, req):
    """The first service a plug-in brings for a kind that can be used here now, or None: what another command of
    Spliced's (voice.py's record) asks when the person has no key of their own. Spliced's own recipes never count."""
    rs = recipes()
    return next((rs[kind][i] for i in order(kind, rs) if rs[kind][i].get("plugin") and rs[kind][i]["tier"] == "service"
                 and why_not(rs[kind][i], req) is None), None)


def take(r, req):
    """One file from a plug-in's service (own_service), not filed: whoever asked puts it where it belongs. The same
    limits, checks and word to the plug-in as run(). Returns the recipe's answer with "ext". Raises MakeError."""
    kind = req["kind"]
    estimate, basis = _amount(r, req)
    counted = priced()
    no = plugins.before_make(_info(r, req, estimate, basis, dry_run=False)) or (gate(estimate, False) if counted else None)
    if no:
        raise MakeError(no)
    send, result = sender(r), None
    try:
        result = _answer(r, req, send)
        result["ext"] = check_file(kind, result["data"], who=f"What {r['name']} sent back")
    finally:
        if counted and (result or send.took):
            _ledger({"at": datetime.datetime.now().astimezone().isoformat(timespec="seconds"), "kind": kind, "provider": r["id"],
                     "model": (result or {}).get("model") or r.get("model") or "", "estimate_usd": estimate,
                     **({"counts_usd": counts_as(estimate)} if estimate is None else {}), "file": ""})
    plugins.made(_info(r, req, estimate, basis, amount=result.get("amount"), model=result.get("model") or "", file=""))
    return result


def _answer(r, req, send):
    """What a recipe's make gave: {"data": bytes, ...}, or MakeError with a sentence."""
    try:
        result = r["make"](req, send)
    except (MakeError, Handoff):
        raise
    except Exception as e:  # noqa: BLE001  (a recipe's own mistake: a sentence with none of the error's words, which can quote what was sent)
        raise MakeError(f"{r['name']} failed in a way Spliced didn't expect ({type(e).__name__}). Nothing was filed.") from None
    if not isinstance(result, dict) or not isinstance(result.get("data"), (bytes, bytearray)):
        raise MakeError(f"{r['name']} gave nothing to file.")
    return {**result, "data": bytes(result["data"])}


def bring(kind, req, path):
    """File a file someone brings (or that their AI's connector made: req["from"]), with what made it."""
    req = {**req, "kind": kind}
    src = os.path.abspath(os.path.expanduser(str(path)))
    if not os.path.isfile(src):
        raise MakeError(f"There is no file at {path}")
    import person
    if reads.renamed(src) and not person.at_keyboard():
        raise MakeError(f"{os.path.basename(src)} is a link to a file of another name and kind. Nothing was filed. Give the file itself, or ask the person to")
    if os.path.getsize(src) > MAX_BYTES:
        raise MakeError(f"{os.path.basename(src)} is {os.path.getsize(src) / 1e6:.0f} MB; a file here is under {MAX_BYTES // 1_000_000} MB")
    ext_hint = os.path.splitext(src)[1].lower()
    if ext_hint not in KINDS[kind]["ext"]:
        raise MakeError(f"{os.path.basename(src)} isn't {KINDS[kind]['a']} ({', '.join(KINDS[kind]['ext'])})")
    with open(src, "rb") as f:
        data = f.read()
    ext = check_file(kind, data, ext_hint, who=os.path.basename(src))
    rs = recipes()
    r = rs[kind]["connector" if req.get("from") else "file"]
    if r["id"] not in order(kind, rs):
        raise MakeError(f"{r['name']} isn't offered in this copy of Spliced.")
    if r["tier"] == "connector" and kind == "voice" and not plugins.allows("voice"):
        raise MakeError(plugins.refused("voice") + f" A recording of a person is filed without --from: {paths.CLI} make voice --file <the file>")
    _load_register(place(kind, req.get("film"))[1])
    cost = req.get("cost")
    asked = plugins.before_make(_info(r, req, cost, "said by whoever filed it" if cost is not None else "", dry_run=False))
    if asked:
        raise MakeError(asked)
    result = {"model": req.get("model") or "", "seed": req.get("seed"), "licence": req.get("licence") or "", "licence_url": req.get("licence_url") or ""}
    entry = record(r, req, result, cost, "said by whoever filed it" if cost is not None else "")
    stem = next((name_for(kind, w) for w in (req.get("name"), req.get("prompt")) if w and name_for(kind, w) != name_for(kind, "")),
                name_for(kind, os.path.splitext(os.path.basename(src))[0]))   # (words with no Latin letters give no name: the file's own)
    path_, key = file_it(kind, req.get("film"), stem, ext, data, entry)
    plugins.made(_info(r, req, cost, "", model=req.get("model") or "", file=paths.rel(path_)))
    out = {"kind": kind, "provider": r["id"], "name": r["name"], "tier": r["tier"], "model": req.get("model") or "", **({"estimate_usd": cost} if priced() else {}),
           "film": req.get("film") or "", "file": paths.rel(path_), "key": key, "record": entry}
    if kind == "3d":   # what `spliced model` would say: parts, clips, and what to fix before a film shows it
        try:
            import model as models
            out["model_problems"] = models.inspect(path_).get("problems") or []
        except Exception as e:  # noqa: BLE001
            out["model_problems"] = [f"couldn't be read as a model: {e}"]
    return out


def listing(kinds):
    rs = recipes()
    return {k: choices(k, rs) for k in kinds}


def _print_list(data):
    rs = recipes()
    later = {k: not_yet(k, rs) for k in data}
    for said in dict.fromkeys(v for v in later.values() if v):
        print(f"{said}\n{_bring_line(next(k for k in data if later[k]))}\n")
    for k, cs in data.items():
        if later[k]:
            continue
        print(f"{k} ({KINDS[k]['label']}):")
        for c in cs:
            state = "ready" if c["ready"] else c["why"]
            word = {"connector": "always: your AI makes it, Spliced files it", "file": "always"}.get(c["tier"], state)
            print(f"  {c['id']:<20} {TIER_WORDS[c['tier']]:<24} {word}" + (f"  (model {c['model']})" if c["model"] and c["ready"] else ""))
    if not priced():
        return
    if not any(c["tier"] == "service" for k, cs in data.items() if not later[k] for c in cs) and any(later.values()):
        return   # (nothing here costs money yet, so there is no limit to speak of)
    ceiling, daily = limits()
    print(f"\nA call is refused above {money(ceiling)} unless the person says go ahead (--go-ahead); calls stop for the day at "
          f"{money(daily)} (today so far: {money(spent_today()) if spent_today() else '$0'}). spliced.json \"make\" sets both.")


HELP_NO_KEYS = """Generated media, filed in the film's folder with a record of what made it.

{said}

usage:
  spliced make                                   what each kind can use here
  spliced make list [<kind>] [--json]            the same, for one kind
  spliced make <kind> "<prompt>" [--film <slug>] [--name <name>] [--dry-run] [--json]
  spliced make <kind> --file <path> [--film <slug>] [--name <name>] [--prompt ..] [--licence ..] [--json]

kinds: voice, music, effect (a sound effect), image, video, 3d.

--file puts a file you have in the film's folder (no --film: the project's assets/made/) and records it in the film's
assets.json, which `spliced film assets` and the app's Assets view read. Nothing is ever replaced.
"""


OPTS = {"--film": "film", "--provider": "provider", "--name": "name", "--model": "model", "--voice": "voice", "--seconds": "seconds",
        "--size": "size", "--seed": "seed", "--prompt": "prompt", "--file": "file", "--from": "from", "--licence": "licence",
        "--license": "licence", "--licence-url": "licence_url", "--license-url": "licence_url", "--cost": "cost"}
FLAGS = {"--dry-run": "dry", "--go-ahead": "go_ahead", "--json": "json", "--instrumental": "instrumental"}


def parse(argv):
    """[kind, prompt words...] and options. A value after an option is taken as it is, even when it starts with a dash."""
    pos, o, i = [], {}, 0
    while i < len(argv):
        a = argv[i]
        if a in OPTS:
            if i + 1 >= len(argv):
                raise MakeError(f"{a} needs a value")
            o[OPTS[a]] = argv[i + 1]
            i += 2
            continue
        if "=" in a and a.split("=", 1)[0] in OPTS:
            o[OPTS[a.split("=", 1)[0]]] = a.split("=", 1)[1]
        elif a in FLAGS:
            o[FLAGS[a]] = True
        elif a.startswith("--"):
            raise MakeError(f"no option called {a} ({paths.CLI} make --help)")
        else:
            pos.append(a)
        i += 1
    for k, conv in (("seconds", float), ("seed", int), ("cost", float)):
        if k in o:
            said = o[k]
            try:
                o[k] = conv(said)
            except ValueError:
                raise MakeError(f"--{k} is a number, not {said!r}") from None
            if isinstance(o[k], float) and not math.isfinite(o[k]):   # (float() takes nan and inf: in a record they would make the register JSON no browser reads)
                raise MakeError(f"--{k} is a number, not {said!r}")
    if o.get("seed") is not None and not 0 <= o["seed"] <= 4294967295:
        raise MakeError("--seed is a whole number from 0 to 4294967295")
    if o.get("cost") is not None and o["cost"] < 0:
        raise MakeError("--cost is what it cost, in US dollars")
    if o.get("size") and not re.fullmatch(r"\d{2,5}x\d{2,5}", o["size"]):
        raise MakeError("--size is WIDTHxHEIGHT, like 1024x1024")
    for k in ("from", "licence", "licence_url", "model", "voice", "name"):
        if k in o:
            o[k] = re.sub(r"[\x00-\x1f\x7f]+", " ", str(o[k])).strip()[:300]
    return pos, o


def _say(res):
    if res.get("dry_run"):
        print(f"Would make {KINDS[res['kind']]['a']} with {res['name']} ({res['provider']})" + (f", model {res['model']}" if res["model"] else "")
              + (f", for {res['film']}" if res["film"] else ""))
        if "estimate_usd" in res:
            print(f"  estimate: {money(res['estimate_usd'])}" + (f" ({res['basis']})" if res["basis"] else ""))
        print(f"  {'refused: ' + res['refused'] if res['refused'] else 'nothing stops it: run it again without --dry-run'}")
        return
    rec = res["record"]
    print(f"Made {res['file']}")
    print(f"  {res['name']}" + (f", model {res['model']}" if res.get("model") else "") + (f", seed {rec['made']['seed']}" if rec["made"].get("seed") is not None else "")
          + (f"; estimate {money(res['estimate_usd'])}" if res["tier"] == "service" and "estimate_usd" in res else f"; cost said {money(res['estimate_usd'])}" if res.get("estimate_usd") is not None else "")
          + (f" (it counts as {money(res['counts_usd'])} towards the day)" if res.get("counts_usd") else "") + (f"; licence: {rec['license']}" if rec.get("license") else ""))
    print(f"  recorded in the register as {res['key']}" + (f" (today's calls so far: {money(res['spent_today'])})" if res.get("spent_today") else ""))
    for n in res.get("notes") or []:
        print(f"  ({n})")
    for p in res.get("model_problems") or []:
        print(f"  ! {p}")


def _warn():
    """A plug-in's part in making that was left out, in a sentence on stderr (the command line said the rest)."""
    for line in plugins.problems():
        if " make" in line or "before_make" in line or "made" in line:
            print(line, file=sys.stderr)


def usage():
    """The help: without keys where a person's own are off, and without what a call costs where prices are."""
    if not apikeys.own():
        return HELP_NO_KEYS.format(said=next((s for s in map(not_yet, KINDS) if s), "The first service that is ready is used; --dry-run says which."))
    if priced():
        return __doc__
    said = "\n\n".join(p for p in __doc__.split("\n\n") if not p.startswith("A call that costs money"))
    for words, instead in ((" [--go-ahead]", ""), (" [--cost <usd>]", ""), ("seed, the estimate and when", "seed and when")):
        said = said.replace(words, instead)
    return said


def main(argv):
    if argv[:1] in (["-h"], ["--help"], ["help"]):
        return print(usage())
    try:
        pos, o = parse(argv)
        if not pos or pos[0] == "list":
            kinds = [kind_of(pos[1])] if len(pos) > 1 else list(KINDS)
            data = listing(kinds)
            _warn()
            return print(json.dumps(data, indent=1)) if o.get("json") else _print_list(data)
        kind = kind_of(pos[0])
        prompt = o.get("prompt") if o.get("prompt") is not None else " ".join(pos[1:])
        req = {k: o[k] for k in ("film", "name", "model", "voice", "seconds", "size", "seed", "from", "licence", "licence_url", "cost", "instrumental") if k in o}
        req["prompt"] = prompt
        if o.get("file"):
            res = bring(kind, req, o["file"])
        else:
            if not prompt.strip():
                raise MakeError(f"Say what to make: {paths.CLI} make {kind} \"<what it is>\" (or file one: --file <path>)")
            res = run(kind, req, provider=o.get("provider"), dry=bool(o.get("dry")), go_ahead=bool(o.get("go_ahead")))
    except Handoff as h:
        if "--json" in argv:
            print(json.dumps({"made": False, "said": h.lines}, ensure_ascii=False, indent=1))
        else:
            print("\n".join(h.lines))
        sys.exit(3)
    except MakeError as e:
        _warn()
        sys.exit(f"Spliced: {e}")
    _warn()
    if o.get("json"):
        return print(json.dumps(res, ensure_ascii=False, indent=1))
    _say(res)


if __name__ == "__main__":   # (run as `make`, the module makers.py imports, so both raise the same MakeError)
    import make
    make.main(sys.argv[1:])
