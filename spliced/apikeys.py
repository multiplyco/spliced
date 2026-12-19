"""The service keys a project holds, in its .env (which git ignores). Spliced writes them and says which are set;
it never shows, prints or returns a key's value, and no agent tool can set or read one.

usage:
  spliced keys                     which keys this project has (names only, never values)
  spliced keys set <service>       paste a key; it isn't shown or echoed, and goes straight into .env
  spliced keys remove <service>    take one out of .env

services: elevenlabs, ai-gateway, pexels, pixabay, unsplash. Settings in the app (Keys) does the same.
`set` asks the person at the keyboard: run by an agent, or with the key on the command line, it refuses, so a key
never passes through an agent's transcript or a shell's history.
"""
import getpass, os, re, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import paths

# What Spliced reads, by the name it reads it under. `what` is what the key unlocks, in the person's terms.
KEYS = [
    {"id": "elevenlabs", "name": "ElevenLabs", "env": "ELEVENLABS_API_KEY", "for": "voice", "url": "https://elevenlabs.io/app/settings/api-keys",
     "what": "Voice-over, music and sound effects made by Spliced itself (spliced make). Optional: without a key, your AI can use a service it is connected to, or you can bring your own files"},
    {"id": "ai-gateway", "name": "Vercel AI Gateway", "env": "AI_GATEWAY_API_KEY", "url": "https://vercel.com/docs/ai-gateway",
     "what": "Pictures and voice made by Spliced itself through one account (spliced make). Optional, like every service"},
    {"id": "pexels", "for": "stock", "name": "Pexels", "env": "PEXELS_API_KEY", "url": "https://www.pexels.com/api/",
     "what": "Free photos and video in the Assets search"},
    {"id": "pixabay", "for": "stock", "name": "Pixabay", "env": "PIXABAY_API_KEY", "url": "https://pixabay.com/api/docs/",
     "what": "Free photos and video in the Assets search"},
    {"id": "unsplash", "for": "stock", "name": "Unsplash", "env": "UNSPLASH_ACCESS_KEY", "url": "https://unsplash.com/developers",
     "what": "Free photos in the Assets search (the Access Key)"},
]
BY_ID = {k["id"]: k for k in KEYS}
SHAPE = re.compile(r"[A-Za-z0-9_\-.]{10,300}")


def _lines():
    try:
        with open(paths.ENV) as f:
            return f.read().splitlines()
    except FileNotFoundError:
        return []


def _names():
    return {l.split("=", 1)[0].strip().removeprefix("export ").strip() for l in _lines() if "=" in l and not l.lstrip().startswith("#")}


def own():
    """Whether a person's own service keys may be used here: a plug-in can turn them off (plugins.allows("keys")). Off,
    nothing offers, takes or reads one, and what a project's .env holds stays there as it is. The one place every tool
    asks, through value(), from_environment() and status()."""
    import plugins
    return plugins.allows("keys")


def _refusal(x):
    """The capability that turns a key off here, or None."""
    import plugins
    return next((c for c in ("keys", x.get("for")) if c and not plugins.allows(c)), None)


def from_environment(env):
    """A key's value when the environment holds it, else "": never the project's .env. For a request that goes to an
    address the environment names (make.sender): such an address only ever gets a key that came the same way. With own
    keys off, only a hosted engine's environment counts: it is the host's, where a computer's is the person's."""
    import hosted
    return os.environ.get(env, "").strip() if hosted.on() or own() else ""


def _from_file(env):
    """A key's value in the project's .env, or "" (quotes and `export ` taken off). "" with own keys off."""
    if not own():
        return ""
    for l in _lines():
        k, eq, v = l.strip().partition("=")
        if eq and not l.lstrip().startswith("#") and k.strip().removeprefix("export ").strip() == env:
            return v.strip().strip("'\"")
    return ""


def value(env, env_first=None):
    """A key's value, for the tool that calls the service: from the environment or the project's .env, with the white
    space around it taken off. Which one wins: hosted (hosted.py), always the environment, where the host puts the
    team's keys; otherwise env_first says (True: the environment, as stock and `spliced make` do; False: .env, as voice
    does). Its shape is not checked here (a host may put a stand-in there and swap the real key in on the way out), and
    it is never printed, logged, written into a record or answered."""
    import hosted
    if hosted.on() or env_first is None:
        env_first = hosted.on() or bool(env_first)
    got = [from_environment(env), _from_file(env)]
    return next((v for v in (got if env_first else got[::-1]) if v), "")


def status():
    """Every key Spliced knows and may use here, and whether this project has it: names and state only."""
    have = _names()
    return [{**x, "set": x["env"] in have or bool(os.environ.get(x["env"]))} for x in KEYS if not _refusal(x)]


def _key(service, use=True):
    if service not in BY_ID:
        raise ValueError(f"Spliced has no key called {service!r}; one of: {', '.join(BY_ID)}")
    if use and _refusal(BY_ID[service]):
        import plugins
        raise ValueError(plugins.refused(_refusal(BY_ID[service])))
    return BY_ID[service]


def _write(lines):
    os.makedirs(os.path.dirname(paths.ENV), exist_ok=True)
    tmp = paths.ENV + ".tmp"
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)   # owner only, from the first byte
    with os.fdopen(fd, "w") as f:
        f.write("\n".join(lines) + ("\n" if lines else ""))
    os.replace(tmp, paths.ENV)
    os.chmod(paths.ENV, 0o600)


def _drop(lines, env):
    return [l for l in lines if l.split("=", 1)[0].strip().removeprefix("export ").strip() != env]


def _not_hosted():
    """Hosted (hosted.py), keys come from the host's environment: nothing here writes one."""
    import hosted
    if hosted.on():
        raise ValueError(hosted.KEYS)


def set_key(service, value):
    """Put one key in .env, replacing the one there. Returns {id, env}; never the value."""
    _not_hosted()
    k = _key(service)
    value = (value or "").strip().strip('"\'')
    if not SHAPE.fullmatch(value):
        raise ValueError("that doesn't look like an API key (letters, digits, - _ and . only, no spaces)")
    _write(_drop(_lines(), k["env"]) + [f"{k['env']}={value}"])
    return {"id": k["id"], "env": k["env"]}


def remove_key(service):
    _not_hosted()
    k = _key(service, use=False)   # (a key for something turned off can still be taken out)
    lines = _lines()
    left = _drop(lines, k["env"])
    if left != lines:
        _write(left)
    return {"id": k["id"], "env": k["env"], "removed": left != lines}


def main(a):
    cmd = a[0] if a else ""
    if cmd != "remove" and not own():   # (one saved before can still be taken out)
        import plugins
        sys.exit(plugins.refused("keys"))
    if cmd in ("-h", "--help", "help"):
        return print(__doc__)
    if not cmd or cmd == "list":
        for k in status():
            print(f"  {'✓ set' if k['set'] else '· not set':12} {k['id']:12} {k['env']:22} {k['what']}")
        return print(f"\nAdd one in Spliced (Settings, Service keys) or here: {paths.CLI} keys set <service>. Keys live in .env and are never shown.")
    if cmd in ("set", "remove") and len(a) < 2:
        sys.exit(f"usage: {paths.CLI} keys {cmd} <service>   ({', '.join(BY_ID)})")
    try:
        if cmd in ("set", "remove"):
            _not_hosted()   # before asking for a key that would not be kept
        if cmd == "remove":
            r = remove_key(a[1])
            return print(f"{r['env']} {'taken out of' if r['removed'] else 'was not in'} {paths.rel(paths.ENV)}")
        if cmd == "set":
            if len(a) > 2:
                sys.exit("Spliced: don't put a key on the command line (it stays in your shell's history). Run it without, and paste when asked.")
            if not sys.stdin.isatty():
                sys.exit("Spliced: a key is pasted by a person, not passed in. Run this in your own terminal, or use Settings, Service keys in the app.")
            k = _key(a[1])
            v = getpass.getpass(f"Paste your {k['name']} key (it won't show): ")
            r = set_key(a[1], v)
            return print(f"Saved {r['env']} in {paths.rel(paths.ENV)} (only you can read it; git ignores it).")
    except ValueError as e:
        sys.exit(f"Spliced: {e}")
    sys.exit(__doc__)


if __name__ == "__main__":
    main(sys.argv[1:])
