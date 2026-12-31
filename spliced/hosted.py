"""Hosted mode: the engine served to a team from a machine that isn't any of theirs, behind a host that signs requests.

Off unless SPLICED_HOSTED=1. Off, nothing here changes what Spliced does: the server binds 127.0.0.1 and answers
only its own page on localhost. On:

  - The servers bind the address the environment names (SPLICED_HOST, SPLICED_PREVIEW_HOST) on fixed ports
    (SPLICED_PORT, SPLICED_PREVIEW_PORT), and the localhost Host and Origin rules are replaced by a verifier a plug-in
    supplies (plugins.verify): every request, to the app and to the film preview, is shown to it, and only one it
    answers with an identity is served. No verifier, one that fails or one that says no: refused. Fail closed.
  - The page learns where it is served (SPLICED_PUBLIC_URL) and where the film preview is (SPLICED_PREVIEW_URL, its
    own origin, never the app's), instead of http://127.0.0.1:<port>.
  - What only makes sense on a person's own computer is off (OFF): the system's folder picker, Finder, other projects
    on this machine, chat apps, this machine's fonts, a browser's sign-in, the doctor's look at this machine.
  - Who did something (`by`) is the identity the verifier gave for the request (by()).
  - A key in the environment wins over one in the project's .env (apikeys.value).

The engine's own processes on the same machine (`spliced board`, `film render` handing a render to the app, `open
--stop`) are not the person's browser and carry no signature: they show the per-run key the server writes into
.cache/server.json (LOCAL_HEADER), and only from this machine's own address.

Standard library only, and no project needed: plugins.py asks before a project is known. AGENTS.md, "Hosted mode
and extension points", is the hosting plug-in's contract.
"""
import ipaddress, os, re, threading
from urllib.parse import urlsplit

LOCAL_HEADER = "X-Spliced-Local"   # the engine's own processes: the per-run key from .cache/server.json ("local_key")


def env(name, default=None):
    """A setting from the environment, read as paths.env reads one (which needs a project)."""
    return os.environ.get("SPLICED_" + name) or os.environ.get("CUTTING_ROOM_" + name) or default


def on():
    """Is this engine hosted? SPLICED_HOSTED=1. Asked each time, so a test can switch it."""
    return str(env("HOSTED", "")).strip() == "1"


def host():
    """The address the app's server binds: SPLICED_HOST when hosted (0.0.0.0 for every address), else 127.0.0.1."""
    return (str(env("HOST", "")).strip() or "127.0.0.1") if on() else "127.0.0.1"


def preview_host():
    """The address the film preview binds: SPLICED_PREVIEW_HOST when hosted, else the app's."""
    return (str(env("PREVIEW_HOST", "")).strip() or host()) if on() else "127.0.0.1"


def port(name):
    """A fixed port from the environment when hosted (SPLICED_PORT, SPLICED_PREVIEW_PORT), else None. Locally these
    are only read across a restart (toolbox.restart), as before."""
    v = str(env(name, "")).strip()
    return int(v) if on() and v.isdigit() and 0 < int(v) < 65536 else None


def _url(name):
    """An http(s) address from the environment, ending in "/", or "" when it is missing or isn't one."""
    v = str(env(name, "")).strip()
    u = urlsplit(v)
    if not on() or u.scheme not in ("http", "https") or not u.hostname or u.query or u.fragment or re.search(r"\s", v):
        return ""
    return v if v.endswith("/") else v + "/"


def public_url():
    """Where the person's browser reaches the app (SPLICED_PUBLIC_URL), or "" when not hosted or not set."""
    return _url("PUBLIC_URL")


def preview_url():
    """Where the browser reaches the film preview (SPLICED_PREVIEW_URL): another origin than the app's. "" when not
    hosted, not set, or the same origin as the app (agent-written HTML is never served from the app's origin)."""
    u = _url("PREVIEW_URL")
    return u if u and origin(u) != origin(public_url()) else ""


def origin(url):
    """scheme://host[:port] of an address, in lower case, or ""."""
    u = urlsplit(str(url or "").strip())
    return f"{u.scheme}://{u.netloc}".lower() if u.scheme in ("http", "https") and u.netloc else ""


# ---------- what is off when hosted ----------
OFF = {
    "/api/pick-folder": "There is no folder picker here: Spliced is hosted, not on your computer",
    "/api/reveal": "There is no Finder here: Spliced is hosted, not on your computer",
    "/api/folder/look": "A folder is brought in on your own computer: here, add files or paste links",
    "/api/folder/import": "A folder is brought in on your own computer: here, add files or paste links",
    "/api/projects/new": "Workspaces are made by the host here, not from the app",
    "/api/projects/open": "Workspaces are opened by the host here, not from the app",
    "/api/connect": "Chat apps connect to hosted Spliced through the host, not from here",
    "/api/fonts": "This server's fonts aren't yours: Google Fonts and a profile's own fonts still work",
    "/api/limits": "What an AI may do here is set by the host, not from the app",
    "/api/connected-tools": "The apps on a person's own computer aren't here: Spliced is hosted",
    "/api/link-signin": "A browser's sign-in can't be borrowed here: Spliced is hosted, not on your computer",
}


class Off(ValueError):
    """What a hosted engine doesn't do, in a sentence for the person."""


def links_refusal(urls):
    """(status, answer) for references to add that aren't all web links, asked of a hosted engine, or None. A file on this machine is
    a person's own only on their own computer. A link is what add_reference.add takes for one, to the letter."""
    if on() and not all(re.match(r"https?://", str(u).strip()) for u in urls):
        return 403, {"error": "Only web links can be added here, starting with http:// or https://. Add a file of yours by choosing or dropping it", "hosted": True}


# Service keys: the host puts them in the environment (apikeys.value), so the app and the command line don't write them
KEYS = "Service keys are set by the host here, not in the workspace"


def keys_refusal():
    """(status, answer) for a request to save or remove a service key in a hosted engine, or None when not hosted."""
    return (403, {"error": KEYS, "hosted": True}) if on() else None


def refusal(path):
    """(status, answer) for a desktop endpoint asked of a hosted engine, or None when the path isn't one."""
    said = OFF.get(path)
    return (403, {"error": said, "hosted": True}) if said and on() else None


# ---------- the request being answered, and who sent it ----------
_HERE = threading.local()   # one request per thread at a time (ThreadingMixIn): the verifier's answer for it


def request(server, handler):
    """What the verifier is shown of a request: {server: "app"|"preview", method, path (with its query), headers
    {lower-case name: value} (a header sent twice is joined with ", "), client (the peer's address)}."""
    heads = {}
    for k, v in handler.headers.items():
        k = k.lower()
        heads[k] = f"{heads[k]}, {v}" if k in heads else v
    return {"server": server, "method": handler.command, "path": handler.path, "headers": heads,
            "client": (handler.client_address or ("",))[0]}


def begin(identity):
    """The identity the verifier gave for the request this thread now answers (None: the engine's own process)."""
    _HERE.who = identity


def end():
    _HERE.who = None


def who():
    """The verified identity of the request being answered, or None."""
    return getattr(_HERE, "who", None)


def by(claimed, default):
    """Who did something, as the change records it. Hosted, the verified identity's name; else what the request
    said (claimed), or default."""
    w = who() if on() else None
    if w and w.get("name"):
        return w["name"]
    return str(claimed or default)


def loopback(addr):
    """Is this peer address this machine's own?"""
    try:
        return ipaddress.ip_address(str(addr).split("%")[0]).is_loopback
    except ValueError:
        return False


# What a proxy adds to a request it passes on. The engine's own processes ask this machine themselves, and send none.
PASSED_ON = ("Forwarded", "X-Forwarded-For", "X-Forwarded-Host", "X-Forwarded-Proto", "X-Real-IP", "Via")


def direct(headers, names):
    """Did this request come straight to one of this machine's own names (names: {"127.0.0.1:8765", ...}), with no
    proxy in between? The engine's own processes ask http://127.0.0.1:<port> themselves. A host whose proxy reaches
    the server over this machine's own address would look local by its peer alone: its requests name the public
    address, or say they were passed on, so they never count as the engine's own, run key or not."""
    if (headers.get("Host") or "").strip().lower() not in names:
        return False
    return not any(headers.get(h) for h in PASSED_ON)


def local_headers(info):
    """The header the engine's own processes send to the running server, from .cache/server.json as read (a dict):
    {LOCAL_HEADER: key} when the server is hosted, else {}."""
    key = info.get("local_key") if isinstance(info, dict) else None
    return {LOCAL_HEADER: key} if isinstance(key, str) and key else {}


def local_info(root=None):
    """.cache/server.json of a project (paths.SERVER_FILE's place), as a dict, or {}."""
    import json
    if root is None:
        import paths
        f = paths.SERVER_FILE
    else:
        f = os.path.join(root, ".cache", "server.json")
    try:
        with open(f) as fh:
            got = json.load(fh)
        return got if isinstance(got, dict) else {}
    except (OSError, ValueError):
        return {}
