"""A browser's sign-in for links that need one: off unless the person turns it on.

Some sites (Reddit among them) only show a video to a signed-in account. With this on, a link that a site refuses
for want of a sign-in is tried once more with yt-dlp's --cookies-from-browser <browser>: yt-dlp reads that browser's
cookies on this machine and downloads the video as you. A link that downloads without a sign-in never gets them.
Nothing is sent to Spliced, kept in a project or shown to an agent; the choice itself is the only thing saved.

The setting is the person's on this machine, for every project (~/.config/spliced/settings.json, or under
XDG_CONFIG_HOME), never in spliced.json, which a team may share. It is turned on by a person: in the app (Settings,
Links) or `spliced reference cookies <browser>` in their own terminal, never by an agent. Turning it off works anywhere:
`spliced reference cookies off`, or Off in Settings.
"""
import json, os

# The browsers yt-dlp can read a sign-in from, as it names them, and as a person does.
BROWSERS = {"chrome": "Chrome", "safari": "Safari", "firefox": "Firefox", "edge": "Edge", "brave": "Brave",
            "chromium": "Chromium", "opera": "Opera", "vivaldi": "Vivaldi"}

NOTICE = ("Some sites, Reddit among them, only show a video to a signed-in account. With this on, Spliced asks yt-dlp to "
          "use the sign-in of a browser on this machine for those links: yt-dlp reads that browser's cookies here and "
          "downloads the video as you, so the site sees your account. It is only used when a site says a link needs a "
          "sign-in. Nothing is sent to Spliced, saved in the project or shown to your AI. Your computer may ask to let it "
          "read the browser's saved logins (Chrome and the like), and Safari needs Full Disk Access for the app that "
          "runs Spliced. Only download what you have the right to.")


def _file():
    home = os.environ.get("XDG_CONFIG_HOME") or os.path.join(os.path.expanduser("~"), ".config")
    return os.path.join(home, "spliced", "settings.json")


def _read():
    try:
        with open(_file()) as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def browser():
    """The browser whose sign-in links may use, or None (the default)."""
    b = _read().get("link_signin")
    return b if b in BROWSERS else None


def name(b=None):
    b = b or browser()
    return BROWSERS.get(b, "") if b else ""


def set_browser(b):
    """Turn it on with a browser, or off with None / "off". Returns the browser now in use, or None."""
    b = None if b in (None, "", "off") else str(b).lower()
    if b is not None and b not in BROWSERS:
        raise ValueError(f"unknown browser {b!r}: one of {', '.join(BROWSERS)}, or off")
    d = _read()
    if b is None:
        d.pop("link_signin", None)
    else:
        d["link_signin"] = b
    path = _file()
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w") as f:
        json.dump(d, f, indent=2)
        f.write("\n")
    os.replace(tmp, path)
    return b


def status():
    """What the app's Settings shows: the browser in use (or None), the choices, and what it does."""
    return {"browser": browser(), "browsers": [{"id": k, "name": v} for k, v in BROWSERS.items()], "notice": NOTICE}
