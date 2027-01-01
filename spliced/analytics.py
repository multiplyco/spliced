"""Usage analytics: which views and commands are used, sent to the makers of Spliced, only as the person chooses.
And the count of copies in use: how many copies of Spliced asked for the newest version today, with no id.

  spliced analytics              whether usage is shared from this machine, and what it holds
  spliced analytics on|off       share it, or stop (on: only at your own keyboard)
  spliced analytics off --all    stop, and leave this machine out of the count of copies too
  spliced analytics --json       the same, for the app

What is sent: the name of a view the app shows (Library, Build, Settings), the name of a command run (`film`,
`reference`, or a plug-in's) and whether an agent ran it, the name of a command picked from ⌘K, and with each the
version of Spliced, how it was installed, the system it runs on and the project's engine. Never a film, a file, a
board, a word typed, a link, a key, or anything that names the person or the project. Each machine is one random id,
made when sharing starts and thrown away when it stops. Events go to PostHog (EU), a few at a time, from the running
server; a command only adds a line to a small queue beside the setting.

Who decides: in Spliced, off until the person chooses. The app asks once (Share usage, or No thanks), and Settings
changes it. A plug-in may word the ask its own way and add a fixed name to each event (its edition: plugins.analytics(),
ANALYTICS). A plug-in whose ANALYTICS says "default": "on" (an edition sold with analytics on) has sharing on until the
person says no: the app tells them once, in the plug-in's words, with the way to turn it off, instead of asking. A
"no" already given stays no. Always off, whatever was chosen: DO_NOT_TRACK=1,
SPLICED_NO_ANALYTICS=1, SPLICED_OFFLINE=1, or "analytics": false in a project's spliced.json (for everyone who opens
that project).

The count of copies (count_on, updates.py): the once-a-day check for a newer Spliced asks spliced.video, which answers
with the newest version and counts the request: this version, how it was installed, the system, and whether this
machine has asked before. No id, nothing kept on the machine but that it has asked. It goes on whether or not usage
is shared, and stops with the same switches, with `spliced analytics off --all` or `spliced setup --no-analytics`.

The choice is the person's on this machine, for every project (~/.config/spliced/settings.json, or under
XDG_CONFIG_HOME), never in a project, and only a person turns it on: the app, or `spliced analytics on` in their
own terminal, never an agent.

Standard library only, and no project needed: the command line notes a command before it knows one.
"""
import contextlib, json, os, platform, re, sys, time, urllib.request, uuid

import writefile

KEY = os.environ.get("SPLICED_ANALYTICS_KEY") or "phc_u66YBN6BJunZRKMsdvhyaNGhCmBeCCXoGgKtpdjrxDei"   # a project's write-only key: it can send events, not read them
HOST = (os.environ.get("SPLICED_ANALYTICS_URL") or "https://eu.i.posthog.com").rstrip("/")   # SPLICED_ANALYTICS_URL: a stand-in, for checks of this code
QUEUE_MAX = 400          # lines kept while nothing sends them (the app hasn't been opened): the oldest are dropped
BATCH = 100
LOCK_WAIT = 5          # seconds a settings write waits for another one before it gives up (the person's own choice goes ahead)

ASK = ("Help make Spliced better by sharing anonymous usage: which views you open, which commands you and your AI run, "
       "and which version of Spliced runs on which system. Never your films, files, boards, words, links or keys, and "
       "nothing that names you or your project. It goes to PostHog (EU), the analytics service Spliced's makers use. "
       "Your choice on this machine, for every project, and you can change it any time in Settings.")

ABOUT = ("Which views you open and which commands you and your AI run, with the version of Spliced and your system, sent to "
         "PostHog (EU). Never your films, files, boards, words, links or keys, and nothing that names you or your project. "
         "Your choice on this machine, for every project.")   # what Settings says beside the switch
COUNTED = ("Apart from this, the daily check for a newer version is counted, with no id, so its makers know how many copies "
           "are in use.")   # what Settings and `spliced analytics` say about the count of copies
NAME = re.compile(r"^(\$pageview|[a-z][a-z0-9 _:.-]{0,47})\Z")
PROP = re.compile(r"^([a-z][a-z0-9_]{0,31}|\$current_url|\$pathname)\Z")   # (the two PostHog reads a view's name from)
WORD = re.compile(r"^[A-Za-z0-9_.:+-]{0,40}\Z")   # a value is a name from the tool (a view, a command's id), never free text or a path
PLACE = {"$current_url": re.compile(r"^app://spliced/[a-z-]{1,24}\Z"), "$pathname": re.compile(r"^/[a-z-]{1,24}\Z")}


def _dir():
    home = os.environ.get("XDG_CONFIG_HOME") or os.path.join(os.path.expanduser("~"), ".config")
    return os.path.join(home, "spliced")


def _file():
    return os.path.join(_dir(), "settings.json")


def _queue():
    return os.path.join(_dir(), "analytics-queue.jsonl")


def _read():
    try:
        with open(_file()) as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def _write(d):
    os.makedirs(_dir(), exist_ok=True)
    with writefile.writing(_file()) as f:
        json.dump(d, f, indent=2)
        f.write("\n")


class Busy(ValueError):
    """Something else holds the person's settings, and didn't let go."""


@contextlib.contextmanager
def _one_writer():
    """One change to the person's settings at a time, across threads and processes (several servers and commands share the
    file). The system lets go of the lock when its holder ends, however it ends. Yields False
    when a holder is stuck: it was waited for in vain. Where nothing can be locked (a disk with no locks, a file that can't be
    opened) nobody holds it either, and a write goes ahead."""
    f, mine = None, True
    try:
        import fcntl
        f = writefile.adding(_file() + ".lock")
        end = time.monotonic() + LOCK_WAIT
        while True:
            try:
                fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
                break
            except BlockingIOError:
                if time.monotonic() > end:
                    mine = False
                    break
                time.sleep(0.02)
    except (ImportError, OSError):   # (Windows has no fcntl: reading just before writing leaves only an instant there)
        pass
    try:
        yield mine
    finally:
        if f:
            f.close()


def _update(change, anyway=False):
    """Change the person's settings: change(d) is given them as they are now, with the lock held, so what another writer
    (signin.py too) just saved is kept. Returns them. change returns False when there is nothing to write. With a holder
    that is stuck nothing is written (Busy), or what this one read could undo a no that came just after. anyway: the
    choice itself (choose), which always wins."""
    os.makedirs(_dir(), exist_ok=True)
    with _one_writer() as mine:
        if not mine and not anyway:
            raise Busy("Settings are being changed just now. Try again")
        d = _read()
        if change(d) is not False:
            _write(d)
        return d


def _plugin():
    """What an installed plug-in says ({"notice": str, "properties": {name: value}}), or {} with none."""
    try:
        import plugins
        return plugins.analytics() or {}
    except Exception:   # noqa: BLE001  (analytics never stops anything)
        return {}


def edition():
    """The fixed names a plug-in adds to every event and to the count (its edition), cleaned like any property."""
    c = clean("edition", _plugin().get("properties"))
    return c[1] if c else {}


def blocked(project_config=None):
    """Why sharing is off whatever was chosen, in a few words, or "" when the choice holds."""
    on = lambda v: (os.environ.get(v) or "").strip() not in ("", "0", "false")
    if on("DO_NOT_TRACK"):
        return "DO_NOT_TRACK is set"
    if on("SPLICED_NO_ANALYTICS"):
        return "SPLICED_NO_ANALYTICS is set"
    if on("SPLICED_OFFLINE"):
        return "Spliced is offline (SPLICED_OFFLINE)"
    if isinstance(project_config, dict) and project_config.get("analytics") is False:
        return "this project turns it off (spliced.json)"
    return ""


def count_on(project_config=None):
    """Whether the daily check for a newer version may be counted (updates.py): yes, unless a switch says no."""
    return not blocked(project_config) and _read().get("count") is not False


def first_count():
    """Whether this machine has never been counted: the count's "first" (mark it with counted() once it went through)."""
    return not _read().get("counted")


def counted():
    """This machine has been counted once: from now on it isn't "first". Only that is kept, never an id."""
    if _read().get("counted"):
        return
    try:
        _update(lambda d: d.update(counted=True))
    except (OSError, Busy):   # (the next count says it)
        pass


def status(project_config=None):
    """{on, chosen, ask, tell, notice, blocked, about, counted}: what the app's Settings shows and whether it asks.
    chosen: True/False as the person chose, None before they have. ask: the app should ask now. tell: sharing is on by
    a plug-in's default and the app should say so once (told() after). counted: whether the daily check for a newer
    version is counted (count_on)."""
    p = _plugin()
    d = _read()
    chosen = d.get("analytics")
    chosen = chosen if isinstance(chosen, bool) else None
    default = bool(p.get("default_on"))
    why = blocked(project_config)
    counted = count_on(project_config)
    on = (default if chosen is None else chosen) and not why
    return {"on": bool(on), "chosen": chosen, "ask": chosen is None and not why and not default,
            "tell": chosen is None and not why and default and not d.get("analytics_told"),
            "notice": str(p.get("notice") or "").strip() or ASK, "blocked": why, "counted": counted,
            "about": ABOUT + (" " + COUNTED if counted else "")}


def choose(on, everything=False):
    """The person's choice: True shares usage from now on (and lets the daily check be counted again), False stops it
    and forgets this machine's id and queue. everything: also leave this machine out of the count of copies."""
    def change(d):
        if on and d.get("analytics") is False:
            _forget()   # what was noted just as they said no
        d["analytics"] = bool(on)
        if on:
            d.setdefault("analytics_id", str(uuid.uuid4()))
            d.pop("count", None)
        else:
            d.pop("analytics_id", None)
            if everything:
                d["count"] = False
    try:
        _update(change, anyway=True)
    finally:
        if not on:
            _forget()   # after the no is written: a send under way (flush) looks at it before it keeps anything
    return on


def _forget():
    """Drop what is queued, and what was being sent."""
    for f in (_queue(), _queue() + ".sending"):
        try:
            os.remove(f)
        except OSError:
            pass


def told():
    """The person has seen a plug-in's notice that sharing is on (status()["tell"]): it isn't shown again. Not a
    choice: without that plug-in, sharing is off until they choose."""
    try:
        _update(lambda d: d.update(analytics_told=True))
    except Busy:   # (they are told once more)
        pass


def _id():
    """This machine's id, made the first time it is needed. "" when none can be: the person has just said no, or the
    settings are held by something else (flush then sends nothing, and tries again)."""
    def change(d):
        if d.get("analytics_id") or d.get("analytics") is False:
            return False
        d["analytics_id"] = str(uuid.uuid4())
    try:
        return _read().get("analytics_id") or _update(change).get("analytics_id") or ""
    except Busy:
        return ""


def clean(event, props=None):
    """(event, props) as they may leave the machine, or None. Only short names from the tool get through."""
    event = str(event or "").strip()
    if not NAME.match(event):
        return None
    out = {}
    for k, v in (props or {}).items() if isinstance(props, dict) else ():
        if len(out) >= 12 or not PROP.match(str(k)):
            continue
        if isinstance(v, bool) or (isinstance(v, (int, float)) and abs(v) < 1e9):
            out[k] = v
        elif isinstance(v, str) and (PLACE[k].match(v) if k in PLACE else WORD.match(v)):
            out[k] = v
    return event, out


def note(event, props=None, project_config=None):
    """Add one event to the queue, when sharing is on. Cheap and silent: never an error, never online."""
    try:
        if not status(project_config)["on"]:
            return False
        c = clean(event, props)
        if not c:
            return False
        line = json.dumps({"event": c[0], "properties": c[1], "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}) + "\n"
        os.makedirs(_dir(), exist_ok=True)
        with writefile.adding(_queue()) as f:
            f.write(line)
        return True
    except Exception:   # noqa: BLE001
        return False


def _lines(path):
    try:
        with open(path) as f:
            return [x for x in f.read().splitlines() if x.strip()]
    except OSError:
        return []


def flush(common=None, project_config=None, send=None):
    """Send what the queue holds (the server calls this now and then). common: properties added to every event (the
    version, how Spliced was installed, the engine). Returns how many were sent; what couldn't be is kept for next time.
    The person may say no meanwhile, in the app or a terminal, and yes again: the choice and the id are looked at before
    each batch and before anything is kept, so what was queued before a no is neither sent nor kept after it."""
    q, sending = _queue(), _queue() + ".sending"
    if not status(project_config)["on"]:
        return 0
    who = _id()   # before the queue is read: what it holds is this id's
    still = lambda: status(project_config)["on"] and _read().get("analytics_id") == who
    try:
        if os.path.exists(q) and not os.path.exists(sending):
            os.replace(q, sending)
    except OSError:
        return 0
    rows = _lines(sending)[-QUEUE_MAX:]
    if not rows:
        try:
            os.remove(sending)
        except OSError:
            pass
        return 0
    base = {"$lib": "spliced", "os": platform.system().lower() or "other", **edition(), **(common or {})}
    batch = []
    for r in rows:
        try:
            e = json.loads(r)
        except ValueError:
            continue
        c = clean(e.get("event"), e.get("properties"))
        if c:
            batch.append({"event": c[0], "timestamp": e.get("timestamp"), "properties": {**base, **c[1], "distinct_id": who}})
    sent = 0
    for i in range(0, len(batch), BATCH):
        if not still():
            return sent
        if not (send or _post)(batch[i:i + BATCH]):
            if not still():
                return sent
            # keep what is left for next time, ahead of anything queued since
            left = [json.dumps({"event": b["event"], "properties": {k: v for k, v in b["properties"].items() if k not in base and k != "distinct_id"},
                                "timestamp": b["timestamp"]}) for b in batch[i:]]
            try:
                with writefile.writing(sending) as f:
                    f.write("\n".join(left[-QUEUE_MAX:]) + "\n")
                if not still():   # the no came while this was written
                    os.remove(sending)
            except OSError:
                pass
            return sent
        sent += len(batch[i:i + BATCH])
    if not still():   # the file there now, if any, is a later send's
        return sent
    try:
        os.remove(sending)
    except OSError:
        pass
    return sent


def _post(batch):
    try:
        body = json.dumps({"api_key": KEY, "batch": batch}).encode()
        req = urllib.request.Request(HOST + "/batch/", data=body, method="POST",
                                     headers={"Content-Type": "application/json", "User-Agent": "spliced"})
        with urllib.request.urlopen(req, timeout=6) as r:
            return 200 <= r.status < 300
    except Exception:   # noqa: BLE001  (offline: the queue keeps them)
        return False


def trim():
    """Keep the queue short while nothing sends it."""
    rows = _lines(_queue())
    if len(rows) > QUEUE_MAX:
        if not status()["on"]:   # turned off meanwhile: the queue was dropped
            return
        try:
            with writefile.writing(_queue()) as f:
                f.write("\n".join(rows[-QUEUE_MAX:]) + "\n")
        except OSError:
            pass


def _project_config():
    root = os.environ.get("SPLICED_PROJECT")
    try:
        with open(os.path.join(root, "spliced.json")) as f:
            d = json.load(f)
        return d if isinstance(d, dict) else None
    except (OSError, ValueError, TypeError):
        return None


def report(s):
    counted = ("\n  The daily check for a newer version is counted, with no id. Leave it out too: "
               f"{_cli()} analytics off --all") if s["counted"] else "\n  The daily check for a newer version isn't counted."
    if s["blocked"]:
        return f"Usage analytics: off ({s['blocked']}). Nothing is counted either."
    if s["on"]:
        return f"Usage analytics: on. {s['notice']}\n  Stop: {_cli()} analytics off" + counted
    if s["chosen"] is None:
        return f"Usage analytics: off until you choose.\n  {s['notice']}\n  Share it: {_cli()} analytics on" + counted
    return f"Usage analytics: off. Share it: {_cli()} analytics on" + counted


def _cli():
    return (os.environ.get("SPLICED_VIA") or "spliced").strip()


def main():
    a = sys.argv[1:]
    cfg = _project_config()
    if a and a[0] in ("on", "off"):
        if a[0] == "on":
            if os.environ.get("SPLICED_BY") or not sys.stdin.isatty():
                sys.exit("Only you can turn usage analytics on: run this in your own terminal, or use Settings in the app.")
            choose(True)
        else:
            choose(False, everything="--all" in a)
    elif a and a[0] not in ("--json",):
        sys.exit(f"{_cli()} analytics [on|off [--all]] [--json]")
    s = status(cfg)
    print(json.dumps(s, indent=1) if "--json" in a else report(s))


if __name__ == "__main__":
    main()
