# /// script
# requires-python = ">=3.12"
# dependencies = []
# ///
"""The library toolbox (Spliced): browse, preview, review and collect reference scenes in the browser,
and work on boards live with Claude.

usage:
  spliced open              # serves the app and the project on http://localhost:8765 (or the next free port) and opens it
  spliced --project ~/films/acme open     # another project than the one you are in
  spliced open --port 9000 --no-open
  spliced open --background # start it and return: for an agent, or a terminal you want back. It says where it runs
  spliced open --stop       # stop this project's app, however it was started

Run it in your own terminal so it stays up as long as you like (Ctrl+C stops it). Each project keeps the port it
got (.cache/port), so its tabs and the page's own memory (theme, what you have seen) stay with it.

Live: every change (from a browser tab, or from Claude via board.py) is a small operation applied to the
latest state and pushed to every open tab at once, so nobody's edits overwrite anyone else's. Claude can also ask
the app to show a board or a scene (`board.py show`). State: library/state.json (shared through git).

No restarts: when toolbox.py, toolbox_state.py or film.py change (an edit, a git pull), the server compiles them
and restarts itself on the same port (if the new code doesn't compile it keeps running the old code and the tabs say
so). When the app's own files (library/toolbox/*.js, .css, .html) or the library index change, open tabs reload themselves as
soon as nobody is typing or playing a video.

API:
  GET  /api/state            the whole state (rev, reviews, boards, log)
  GET  /api/elsewhere        the project's other checkouts (git worktrees) and the boards they made: {checkouts, boards, newer};
                             an event {type: "family"} says one of them changed
  POST /api/ops              {by, client, ops: [...]}  see toolbox_state.py for the operations
  POST /api/focus            {by, target}  target = "#/boards/<name>" | "#/scene/<film>/<sNN>" | any app route
  GET  /api/events           server-sent events: {type: "state", rev, by, client, summary} | {type: "focus", target, by}
  GET  /api/info             root folder, rev, live tabs
  GET  /api/media?file=<path>   a media file the app can't play: here or not, what to do, how far it has come
  POST /api/media {file}     bring it, when a plug-in can (bring.py, plugins.missing_media and bring_media)
  GET  /api/projects         the projects opened on this machine   POST /api/projects/open {root}   start one, answer its address
  POST /api/projects/new {folder} or {name}   a new project in a new or empty folder (or ~/Spliced/<name>), started   POST /api/pick-folder {for}   the system's folder picker
  GET  /api/connect          the agents and chat apps this project is connected to   POST /api/connect {agents, apps: {id: bool}}
  GET  /api/update           is a newer Spliced out (updates.py)
  GET  /api/profiles         the project's profiles (profiles.py)   POST /api/profiles {op: new|set|default|learn|forget|pin|unpin|remove|house|
                             motion-save|motion-remove|draft|site, ...}   POST /api/profiles/<slug>/sources (raw file, X-Filename)  what one is drafted from
                             (site: {profile, url}, a website Spliced reads into its sources, website.py)
  GET  /api/own-films        the project's own films with a whole render, their beats as scenes, for the Library
  GET  /api/changelogs       What's new from installed plug-ins: [{plugin, name, text, leaves_out}] (plugins.changelogs);
                             their pictures at /api/changelogs/<plugin>/pictures/<n>
  GET  /api/analytics        whether usage is shared from this machine, and what it holds (analytics.py)
  POST /api/analytics {event, props}   one usage event, kept only when the person shares usage
  POST /api/analytics/choice {on: bool}   the person's choice (Settings, or the one-time ask); {told: true}: a plug-in's notice was seen
  GET  /api/feedback   what goes with a report from this copy   POST /api/feedback {text, email?, ...}   Share feedback, sent on (feedback.py)
  GET  /api/fonts            the font families on this machine, and whether Google Fonts may be offered (spliced.json "google_fonts")
Film previews: HyperFrames films are pages an agent wrote, so they are served by preview.py on a second port (its
number in /api/boot.js and .cache/server.json, "preview"), sandboxed, and nothing from that origin is answered here.
Data: .cache/library.json, built by `spliced library` (run it after changing breakdowns) and served as
/api/library.js; the server builds it itself when it is missing or older than the breakdowns.

Studio pairs films in production with their renders (storyboard beat <-> render slice <-> reference scenes).
Its data comes live from film.py: Remotion films in remotion/src/films/<slug>/storyboard.json and the
HyperFrames films in videos/. Frame thumbnails are cut with ffmpeg and cached in .cache/frames.
  GET  /api/productions, /api/productions/<slug>, /api/frame?file=&t=&w=   POST /api/productions   PATCH .../beats/<id>
  PATCH /api/productions/<slug> {notes_mode: auto|manual}   (who picks up the notes: spliced film mode / watch)
  POST /api/productions/<slug>/pins {t, note, render?, x?, y?, end?, what?}   PATCH/DELETE .../pins/<id> {note?, t?, status?, done?,
       x?, y?, end?, what?, sent?}  (notes at a moment)   POST .../pins/sent {ids, sent}  (notes handed to an AI)
       (sent and DELETE also take scene:<beat>, words:<beat>, sound:<id>: a scene's note, changed words, a sound note)
  POST /api/productions/<slug>/seen {beats: {id: epoch}}  (scenes watched; GET /api/productions serves "new" and "looked" per film)
  PATCH .../beats/<id> {status?, review?, copy?, vo?, refs?, by?}   (approved locks the scene: locked_at, locked_by)
  GET  /api/productions/<slug>/making   how far a film being made has come, also before there is one
  POST /api/productions/<slug>/hand {scene, field, was, to} | {scene, dur, was} | {look, was, to, more?}
       | {undo: true} | {redo: true} | {all: [those, in order]} as the page closes   (hand.py)
  POST /api/productions/<slug>/rename {title}   another title for a film (spliced film rename)
  POST /api/reveal {path, how: reveal|open|folder}   show a repo file in Finder, or open it
  POST /api/assets/upload (raw file; X-Filename, X-Kind for a sound: music|effect; X-Film)   the person's own files into the project, or into a film
  GET  /api/skills   GET /api/skill/<name>   DELETE /api/skill/<name>   the project's skills (skillstore.py; Settings, Skills)
  POST /api/skills/upload (raw .zip, .skill or SKILL.md; X-Filename)   POST /api/skills/stage {github, skill?} | {folder}
       staged, never installed: what it is, its files and scripts   POST /api/skills/install {token, names, replace?}
  GET  /api/skills/local   skills on this computer   GET /api/skills/search?q=   skills.sh   POST /api/skills/builtin
  GET  /api/stock/search?q=&kind=photo|video&source=   POST /api/stock/get {id, film, name?}   free footage (stock.py)
  GET  /api/uploads   POST /api/uploads (raw file, X-Filename)   POST /api/uploads/url {url}   PATCH/DELETE /api/uploads/<id>
                                         uploaded references: images, GIFs, clips (uploads.py), shown in Scenes as uploads/<id>
  GET  /api/assets                      the asset library: every still, clip and sound across films (film.py)
  GET  /api/imports   POST /api/imports {urls, slug?, breakdown?}   POST .../<id>/cancel|retry   DELETE .../<id>
                                         Add reference: paste a link, it's downloaded, analysed, broken down (importer.py)
  GET  /api/references/<film>   what removing it would take out, and where its scenes are still used
  DELETE /api/references/<film>   take it out of the library, to the trash   POST .../<film>/restore   put it back
                                         (remove_reference.py; the event {type: "library", removed: [film]} lets tabs drop its scenes)
  GET  /api/trash   what was deleted and can be put back (trash.py): {entries, size}   POST /api/trash/<id>/restore
  POST /api/trash/empty {ids}   for good, after the person's yes. The event {type: "restored", kind, name} follows a restore
  GET  /api/asks    what an AI asked to delete and waits for the person's answer (asks.py): {things}
  POST /api/asks/decide {yes, things}   the person's answer, for the things the card showed. The event {type: "asks"} follows every change
  A delete that isn't the person's own click (person.py) is answered 202 {asked, summary}: a question is filed, nothing is deleted
  GET  /api/productions/<slug>/assets   every still and clip the film uses (spliced film assets)
  GET  /api/productions/<slug>/takes   PATCH /api/productions/<slug>/takes/<track> {take}   (sound takes: spliced film takes)
What installed plug-ins add (plugins.py): their routes under /api/, matched after these and behind the same guard,
and their web files at /app/plugins/<plugin>/<file> (JavaScript and CSS only), loaded by the page before app.js
"""
import atexit, gzip, http.server, json, os, re, signal, socketserver, subprocess, sys, threading, time, traceback, urllib.request, webbrowser
from urllib.parse import parse_qs, unquote, urlsplit

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)


def _mtimes(paths):
    out = {}
    for p in paths:
        try:
            st = os.stat(p)
            out[p] = (st.st_mtime, st.st_size)
        except FileNotFoundError:
            out[p] = None
    return out


# The server's own Python, stamped before it is imported: an edit that lands while the server is (re)starting
# is then seen as a change by the code watcher, instead of being missed until the next edit.
PY_FILES = [os.path.join(HERE, f) for f in ("toolbox.py", "toolbox_state.py", "film.py", "preview.py", "importer.py", "stock.py", "uploads.py", "paths.py", "starts.py", "runners.py", "limits.py", "connected.py", "blenderlock.py", "plugins.py", "locate.py", "cli.py", "doctor.py", "folder.py", "kit.py", "apikeys.py", "signin.py", "analytics.py", "remove_reference.py", "build_library.py", "handoff.py", "skillstore.py", "hosted.py", "trash.py", "keep.py", "asks.py", "person.py", "webget.py", "website.py", "reshape.py", "hfshapes.py", "gif.py")]
PY_AT_START = _mtimes(PY_FILES)

import paths, starts
import toolbox_state as ts
import film
import hand
import importer
import uploads
import stock
import connected
import limits
import runners
import plugins
import bring
import folder
import folders
import profiles
import doctor
import npmkit
import apikeys
import signin
import analytics
import updates
import projects
import skillset
import skillstore
import connect
import preview
import handoff
import hosted
import remove_reference
import asks
import person
import gif
import reshape
import trash
import secrets
import shlex
import shutil
import socket

ROOT = paths.ROOT
ROUTES = plugins.routes()   # what installed plug-ins answer under /api/ (plugins.py), after Spliced's own routes
CONFIG_FILE = os.path.join(ROOT, paths.MARKER)   # the project's settings: a change restarts the server like a code change does
CONFIG_AT_START = _mtimes([CONFIG_FILE])
# how the app writes a Spliced command in the prompts and hints it shows: short while the tool lives in the project
CLI = paths.CLI
SOUND_LOCKS = {}


def sound_why(said):
    """Why the sound tool stopped, in a sentence of ours; its own words go to the server's log only (they can be a programmer's, or name a
    folder). uv's errors come before the tool runs: it couldn't get the Python or the packages."""
    lines = [x.strip() for x in said.splitlines() if x.strip()]
    ran = next((i for i, x in enumerate(lines) if x.startswith("Traceback")), len(lines))
    setup = any(x.startswith(("error:", "\u00d7")) for x in lines[:ran])   # (a warning may come first)
    print(f"sound.py {'could not be set up' if setup else 'stopped'}: " + (" ".join(lines)[-1000:] or "it didn't say why"), file=sys.stderr, flush=True)
    if setup:
        return "the tool for it couldn't be set up. The first time, it fetches Python and some packages, so this computer has to be online"
    if lines and lines[-1].startswith("nothing to analyse"):
        return "there is no sound in it yet, and no full render to listen to"
    return "the tool for it stopped before it was done"


def sound_map(slug, separate=False, force=False):
    """Run sound.py (its own environment: numpy, librosa) and return the cached sound map."""
    quiet = film.silent_map(slug)   # nothing to analyse yet: no need to run anything
    if quiet:
        return quiet
    lock = SOUND_LOCKS.setdefault(slug, threading.Lock())
    with lock:
        cmd = starts.uv(paths.tool("sound"), "analyze", slug, *(["--separate"] if separate else []), *(["--force"] if force else []), root=ROOT, at=ROOT)
        try:
            r = __import__("subprocess").run(**cmd, capture_output=True, text=True, timeout=1800)
        except FileNotFoundError:
            raise RuntimeError(f"it needs uv, which isn't on this computer. {paths.CLI} doctor says how to get it") from None
        except __import__("subprocess").TimeoutExpired:
            raise RuntimeError(sound_why("it took more than half an hour")) from None
        if r.returncode:
            raise RuntimeError(sound_why(r.stderr or r.stdout))
        with open(r.stdout.strip().splitlines()[-1], encoding="utf-8") as f:
            m = json.load(f)
    # the picture's cuts against the beat: worked out now, as a beat's times can change without the sound changing
    cuts = film.sound_cuts(film.production(slug), m.get("tempo"))
    if cuts is not None:
        m["cuts"] = cuts
    return m

LOCK = threading.Lock()
LIB_LOCK, LIB_BODY = threading.Lock(), {}  # the library index as last served, by ETag
COND = threading.Condition(LOCK)
EVENTS = []          # (seq, payload) ring
SEQ = [0]
LIVE = [0]           # open event streams
STATE = [ts.load()]
KNOWN = [ts.known_scenes()]


def publish(payload):
    """Call with LOCK held."""
    SEQ[0] += 1
    EVENTS.append((SEQ[0], payload))
    del EVENTS[:-200]
    COND.notify_all()


LOCAL_NAMES = ("localhost", "127.0.0.1", "[::1]")
PREVIEW = [None]   # the film preview's server (preview.py), on its own port
LOCAL_KEY = [None]   # hosted: the key the engine's own processes show (hosted.LOCAL_HEADER), in .cache/server.json


def from_preview(headers):
    """Did this request come from a film's page? A HyperFrames film is a page an agent wrote: it is shown from the
    preview's own port, sandboxed, and whatever it asks of the app is refused, even a picture. A sandboxed page has
    no origin and says "null" (the app's own page never does); a page on the preview's address says that address."""
    origin = (headers.get("Origin") or "").strip().lower()
    if origin == "null":
        return True
    if hosted.on():   # the preview's public address (hosted.preview_url), whether or not it is serving
        there = {hosted.origin(hosted.preview_url())} - {""}
    elif not PREVIEW[0]:
        return False
    else:
        there = {f"http://{n}:{PREVIEW[0].server_port}" for n in LOCAL_NAMES}
    ref = urlsplit(headers.get("Referer") or "")
    return origin in there or f"{ref.scheme}://{ref.netloc}".lower() in there
WEB_REAL = os.path.realpath(paths.WEB)
NOTHING = os.path.join(WEB_REAL, ".nothing")  # a path that never exists: what a URL we don't serve translates to
OLD_APP = "/library/toolbox"                  # where the app used to be served; bookmarks and open tabs are sent on


def served(upath):
    """The file a URL stands for, or None. Three kinds of URL, and nothing else on disk is reachable:
      /app/<file>        Spliced's own web files (paths.WEB)
      /project/<path>    a picture, clip or sound of the project, by its project-relative path (paths.media's rule:
                         inside the project, a media file, no dot name on the way)
      /api/...           handled before this is asked"""
    p = unquote(upath).replace("\\", "/")
    if p.startswith("/project/"):
        return paths.media(p[len("/project/"):])
    if p.startswith("/app/plugins/"):   # an installed plug-in's own .js and .css, from its own folder (plugins.web_file)
        plugin, _, rest = p[len("/app/plugins/"):].partition("/")
        return plugins.web_file(plugin, rest) if plugin and rest else None
    if not p.startswith("/app/"):
        return None
    name = p[len("/app/"):] or "index.html"
    segs = name.split("/")
    if any(not x or x.startswith(".") for x in segs):
        return None
    f = os.path.realpath(os.path.join(WEB_REAL, *segs))
    return f if f.startswith(WEB_REAL + os.sep) and os.path.isfile(f) else None


def attachment(name):
    """A Content-Disposition header that saves a file under its own name: a plain ASCII fallback, and the name itself
    (RFC 5987) for a browser that reads it. No quote, backslash or line break reaches the header."""
    from urllib.parse import quote
    plain = re.sub(r'[^A-Za-z0-9._ -]+', "_", name).strip() or "film.mp4"
    return f"attachment; filename=\"{plain}\"; filename*=UTF-8''{quote(name, safe='')}"


class Handler(handoff.Handler, http.server.SimpleHTTPRequestHandler):   # (handoff: a restart answers what it took)
    extensions_map = {**http.server.SimpleHTTPRequestHandler.extensions_map, ".js": "text/javascript", ".webmanifest": "application/manifest+json",
                      ".md": "text/markdown; charset=utf-8", ".avif": "image/avif", ".webp": "image/webp", ".m4a": "audio/mp4", ".m4v": "video/mp4", ".mov": "video/quicktime"}

    def _guard(self):
        """Only this machine's own Spliced pages and command line may talk to the server; called first in every do_*.
        Host must be localhost on our port (so a web page can't reach us through a domain it points at 127.0.0.1).
        Anything that changes something, and every /api/ read, must also come from our own page or from no page at
        all (board.py, curl): another site's page sends its Origin and a cross-site Sec-Fetch-Site, and is refused.
        Hosted (hosted.py), the localhost rules are replaced by the plug-in's verifier: _hosted_why."""
        hosted.end()   # (this thread's last request said nothing about this one)
        own = {f"{n}:{self.server.server_port}" for n in LOCAL_NAMES}
        why = ""
        if hosted.on():
            why = self._hosted_why()
        elif (self.headers.get("Host") or "").strip().lower() not in own:
            why = "Spliced only answers on localhost"
        elif from_preview(self.headers):
            why = "A film's page can't talk to Spliced"   # the film preview's origin (preview.py) gets nothing here, not even a picture
        elif self.command not in ("GET", "HEAD") or self.path.startswith("/api/"):
            origin, site = self.headers.get("Origin"), (self.headers.get("Sec-Fetch-Site") or "").lower()
            if (origin is not None and origin.lower() not in {f"http://{o}" for o in own}) or site not in ("", "same-origin", "none"):
                why = "Spliced only takes requests from its own page"
        if not why and (self.path.startswith("/api/") or self.path.startswith("/project/")):
            why = paths.outside()   # (a folder swapped for a link since the start, where links may not lead out)
        if not why:
            return True
        if self.command == "HEAD":
            self.send_error(403)
        else:
            self._json(403, {"error": why})
        return False

    def _hosted_why(self):
        """Hosted, the guard's question: "" to answer, or why not. The engine's own processes show the per-run key
        (from this machine's own address, sent straight to its own name: hosted.direct); everything else is shown to the plug-in's verifier
        (plugins.verify), whose identity is then who sent it (hosted.begin) for the length of the request. A film's
        page (the preview's origin, or none) still gets nothing, and a change or /api/ read must still come from the
        app's own page (SPLICED_PUBLIC_URL's origin, when set) or from no page at all."""
        if from_preview(self.headers):
            return "A film's page can't talk to Spliced"
        key = self.headers.get(hosted.LOCAL_HEADER) or ""
        own = {f"{n}:{self.server.server_port}" for n in LOCAL_NAMES}
        if (key and LOCAL_KEY[0] and hosted.loopback(self.client_address[0]) and hosted.direct(self.headers, own)
                and secrets.compare_digest(key.encode(), LOCAL_KEY[0].encode())):
            hosted.begin(None)
            return ""
        who = plugins.verify(hosted.request("app", self))
        if not who:
            return "Spliced only answers requests its host has signed"
        if self.command not in ("GET", "HEAD") or self.path.startswith("/api/"):
            origin, site = self.headers.get("Origin"), (self.headers.get("Sec-Fetch-Site") or "").lower()
            # the app's own page: SPLICED_PUBLIC_URL's origin, or else the name the request was sent to
            public = hosted.origin(hosted.public_url())
            ok = lambda o: o.strip().lower() == public if public else urlsplit(o.strip()).netloc.lower() == (self.headers.get("Host") or "").strip().lower()
            if (origin is not None and not ok(origin)) or site not in ("", "same-origin", "none"):
                return "Spliced only takes requests from its own page"
        hosted.begin(who)
        return ""

    def _desktop(self):
        """Hosted, a desktop endpoint (hosted.OFF) answers with a short sentence instead: True when it did."""
        said = hosted.refusal(urlsplit(self.path).path)
        if said:
            self._json(*said)
        return bool(said)

    def _by(self, body, default):
        """Who did this, as the change records it: the verified identity when hosted, else what the page said."""
        return hosted.by(body.get("by") if isinstance(body, dict) else None, default)

    def list_directory(self, path):  # no folder listings: the app never asks for one
        self.send_error(404)
        return None

    def translate_path(self, path):  # the one place a URL becomes a file: see served()
        return served(urlsplit(path).path) or NOTHING

    def _moved(self):
        """/ and the app's old address go to /app/ (the #route survives the redirect in the browser)."""
        u = urlsplit(self.path)
        to = "/app/" if u.path in ("/", "/app") else "/app" + (u.path[len(OLD_APP):] or "/") if (u.path + "/").startswith(OLD_APP + "/") else ""
        if not to:
            return False
        to = (to + ("?" + u.query if u.query else "")).replace("\r", "").replace("\n", "")   # (a request line holds no line break: said again where a header is made)
        self.send_response(302); self.send_header("Location", to); self.send_header("Content-Length", "0"); self.end_headers()
        return True

    def do_HEAD(self):
        if not self._guard() or self._moved():
            return
        return super().do_HEAD()

    def log_message(self, fmt, *args):  # quiet, except errors
        if args and str(args[1])[:1] in "45":
            super().log_message(fmt, *args)

    def send_response(self, code, message=None):
        self._code = code   # (end_headers: a file that isn't here now may be soon, so that answer is never kept)
        super().send_response(code, message)

    def end_headers(self):
        if not self.path.startswith(("/api/frame", "/api/library")):  # these set their own (a frame's URL carries the render's mtime; the library has an ETag)
            gone = getattr(self, "_code", 200) >= 400   # (a film's video a plug-in is bringing: bring.py)
            self.send_header("Cache-Control", "no-store" if gone or self.path.startswith(("/api/", "/app")) else "max-age=3600")
        self.send_header("X-Content-Type-Options", "nosniff")
        if self.path.startswith("/project/") and getattr(self, "_code", 200) in (200, 206) and "download=1" in (urlsplit(self.path).query or "").split("&"):
            # ?download=1: saved as a file, not played (Build's Export; the Mac app saves it into Downloads)
            self.send_header("Content-Disposition", attachment(os.path.basename(served(urlsplit(self.path).path) or "film.mp4")))
        if self.path.startswith("/project/") and (served(urlsplit(self.path).path) or "").lower().endswith(".svg"):
            # an uploaded SVG is a picture, never a page that runs: judged by the file served, not by how its URL is
            # written (logo.sv%67 and logo.svg/ reach the same file as logo.svg)
            self.send_header("Content-Security-Policy", "sandbox; default-src 'none'; style-src 'unsafe-inline'")
        super().end_headers()

    def _json(self, code, obj):
        body = json.dumps(obj, ensure_ascii=False).encode()
        self.send_response(code); self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body))); self.end_headers(); self.wfile.write(body)

    def _body(self):
        try:
            return json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
        except json.JSONDecodeError:
            return None

    def do_GET(self):
        if not self._guard() or self._moved() or self._desktop():
            return
        if self.path == "/api/state":
            with LOCK:
                return self._json(200, STATE[0])
        if self.path == "/api/info":
            with LOCK:
                return self._json(200, {"root": ROOT, "rev": STATE[0]["rev"], "live_tabs": LIVE[0], "boards": list(STATE[0]["boards"]),
                                        "plugins": {"loaded": [n for n, _ in plugins.loaded()], "web": plugins.web(), "problems": plugins.problems()},
                                        "allows": plugins.allowed(), "hosted": hosted.on()})
        if self.path == "/api/feedback":   # what goes with a report from this copy, shown before it is sent (feedback.py)
            import feedback
            return self._json(200, feedback.about())
        if self.path.startswith("/api/events"):
            return self._events()
        url = urlsplit(self.path)
        if url.path == "/api/boot.js":  # what the app needs to know about the project before anything else runs
            boot = {"project": paths.NAME, "brand": paths.BRAND, "profiles": paths.PROFILES, "default_profile": paths.DEFAULT_PROFILE, "google_fonts": paths.CONFIG.get("google_fonts", True) is not False, "analytics": analytics.status(paths.CONFIG)["on"], "cli": CLI, "ai": runners.called(), "version": paths.VERSION, "build": paths.BUILD, "product": plugins.product(),
                    "preview": PREVIEW[0].url if PREVIEW[0] else None,   # where the film preview serves (preview.py, its secret in the address): Build frames HyperFrames films from there
                    "folders": paths.reload_folders(),   # how the project sorts its films, boards and assets (spliced folders)
                    "allows": plugins.allowed(),   # what a plug-in may have turned off: stock, a generated voice (SP.allows)
                    "engine": paths.ENGINE,
                    "hosted": hosted.on()}   # served to a team from elsewhere (hosted.py): what only a person's own computer has is hidden   # what the project's films are made with: a reference's build brief says how (SP.filmBrief)
            if os.path.isfile(os.path.join(WEB_REAL, "intro.mp4")):  # the introduction film, when the app ships one: the welcome plays it
                boot["intro"] = "/app/intro.mp4"
                if os.path.isfile(os.path.join(WEB_REAL, "intro.jpg")):   # the frame it shows before it plays
                    boot["intro_poster"] = "/app/intro.jpg"
            loops = os.path.join(WEB_REAL, "explainers")   # a short loop per view, when the app ships them (web/explain.js)
            if os.path.isdir(loops):
                boot["explainers"] = {f[:-4]: f"/app/explainers/{f}" for f in sorted(os.listdir(loops)) if f.endswith(".mp4") and not f.startswith(".")}
            body = ("window.SPLICED = " + json.dumps(boot, ensure_ascii=False) + ";\n").encode()
            self.send_response(200); self.send_header("Content-Type", "text/javascript; charset=utf-8")
            self.send_header("Content-Length", str(len(body))); self.end_headers(); self.wfile.write(body); return
        if url.path == "/api/changelogs":  # What's new from installed plug-ins (plugins.changelogs): their text, never a path
            return self._json(200, {"changelogs": plugins.changelogs()})
        m = re.fullmatch(r"/api/changelogs/([a-z0-9_-]+)/pictures/(\d{1,4})", url.path)
        if m:  # a picture in a plug-in's changelog, by its place in the file: only one the plug-in's changelog shows
            pic = plugins.changelog_picture(m.group(1), int(m.group(2)))
            if not pic:
                return self._json(404, {"error": "no such picture"})
            with open(pic[0], "rb") as f:
                data = f.read()
            self.send_response(200); self.send_header("Content-Type", pic[1]); self.send_header("Content-Length", str(len(data)))
            self.end_headers(); self.wfile.write(data); return
        if url.path == "/api/keys":  # which service keys the project has: names and state, never a value
            return self._json(200, {"keys": apikeys.status()})
        if url.path == "/api/link-signin":  # whether links that need a sign-in may use a browser's (signin.py): off unless the person chose one
            return self._json(200, signin.status())
        if url.path == "/api/limits":  # what the person's AI is kept from in this project (limits.py)
            return self._json(200, limits.status())
        if url.path == "/api/connected-tools":  # the apps here the person's AI may use in this project (connected.py)
            return self._json(200, connected.status())
        if url.path == "/api/analytics":  # whether usage is shared from here (analytics.py): off until the person chooses
            return self._json(200, analytics.status(paths.CONFIG))
        if url.path == "/api/doctor":  # what this machine and project can do now (the Setup view; spliced doctor)
            return self._json(200, doctor.check(fresh="fresh=1" in url.query))
        if url.path == "/api/kit":  # are the packages Remotion films render with what this Spliced ships (npmkit.py; the notice and Setup's button)
            return self._json(200, npmkit.state())
        if url.path == "/api/projects":  # the projects this person has opened, for the sidebar's menu (projects.py)
            return self._json(200, {"current": ROOT, "projects": [{**p, "here": os.path.realpath(p["root"]) == os.path.realpath(ROOT)} for p in projects.recent()]})
        if url.path == "/api/skills":  # the project's skills, Spliced's own first (skillstore.py; Settings, Skills)
            return self._json(200, {"skills": skillstore.listing(ROOT), "folder": plugins.allows("folder")})
        if url.path == "/api/skills/local":  # skills already on this computer, to bring in (never where nobody may look)
            if not plugins.allows("folder"):
                return self._json(403, {"error": "Looking for skills on this computer is off here"})
            return self._json(200, {"found": skillstore.find_local(ROOT)})
        if url.path == "/api/skills/search":  # skills.sh, asked only when the person searches
            try:
                return self._json(200, {"results": skillstore.search(parse_qs(url.query).get("q", [""])[0])})
            except skillstore.Refused as e:
                return self._json(502, {"error": str(e)})
        skm = re.fullmatch(r"/api/skill/([^/]+)", url.path)
        if skm:
            try:
                return self._json(200, skillstore.detail(ROOT, unquote(skm.group(1))))
            except KeyError:
                return self._json(404, {"error": "There is no skill of that name here"})
        if url.path == "/api/connect":  # the Connect your AI sheet: what is connected now (connect.py, skillset.py)
            return self._json(200, connect_status())
        if url.path == "/api/update":  # is a newer Spliced out, and how this copy gets it (updates.py; asked once a day at most)
            return self._json(200, updates.check(fresh="fresh=1" in url.query))
        if url.path in ("/api/library.js", "/api/library"):
            return self._library(url.path.endswith(".js"))
        if url.path == "/api/elsewhere":   # what the project's other checkouts (git worktrees, the main checkout) have made
            with LOCK:
                st = STATE[0]
            other = ts.elsewhere(st)
            return self._json(200, {"checkouts": [{**c, "label": paths.checkout_label(c)} for c in paths.checkouts()], **other})
        if url.path == "/api/folders":
            return self._json(200, {"folders": paths.reload_folders()})
        if url.path == "/api/profiles":  # the looks the project's films are made in (profiles.py; spliced profile)
            return self._json(200, {"profiles": profiles.every(), "default": profiles.default(), "motion": paths.PROFILES,
                                    "knobs": {k: {"allowed": list(profiles.LISTS[k]) if k in profiles.LISTS else list(v[0]), "about": v[1]} for k, v in profiles.MOTION.items()}, "kit": profiles.motion_rows(),
                                    "motions": profiles.motions()})
        if url.path == "/api/fonts":  # what the typeface picker offers: this machine's families, and Google Fonts unless the project says no
            return self._json(200, {"installed": profiles.installed_fonts(), "google": paths.CONFIG.get("google_fonts", True) is not False})
        if url.path == "/api/productions":
            paths.reload_folders()   # (a command may have added one since)
            return self._json(200, film.summaries())
        if url.path == "/api/own-films":  # the project's own films, beat by beat, for the Library (film.own_films)
            return self._json(200, {"films": film.own_films()})
        if url.path == "/api/asks":   # what an AI asked to delete, waiting for the person's answer (asks.py)
            with LOCK:
                return self._json(200, {"things": asks.pending(STATE[0]) if plugins.allows("delete") else []})
        if url.path == "/api/trash":   # what was deleted, newest first, and how big it is (trash.py)
            return self._json(200, trash.listing())
        rm = re.fullmatch(r"/api/references/([a-z0-9-]+)", url.path)
        if rm:   # what removing a reference film would take out, and where its scenes are still used (remove_reference.plan)
            try:
                return self._json(200, remove_reference.plan(rm.group(1)))
            except remove_reference.Refused as e:
                return self._json(404, {"error": str(e)})
        m = re.fullmatch(r"/api/productions/([\w.-]+)", url.path)
        if m:
            p = film.production(m.group(1))
            if p and not p["renders"]:   # nothing rendered: how far it has come, for the stage to say
                p["making"] = film.making(m.group(1), p)
            return self._json(200, p) if p else self._json(404, {"error": f"no film called {m.group(1)}"})
        m = re.fullmatch(r"/api/productions/([\w.-]+)/making", url.path)
        if m:   # a film that may not be there yet: how far it has come (film.making)
            try:
                paths.reload_folders()
                return self._json(200, film.making(m.group(1)))
            except KeyError as e:
                return self._json(404, {"error": str(e).strip("'\"")})
        m = re.fullmatch(r"/api/productions/([\w.-]+)/export", url.path)
        if m:   # what the Export sheet shows (film.export_info): the sizes, the length, whether the render on screen will do
            try:
                return self._json(200, film.export_info(m.group(1), parse_qs(url.query).get("file", [""])[0]))
            except KeyError as e:
                return self._json(404, {"error": str(e).strip("'\"")})
        m = re.fullmatch(r"/api/productions/([\w.-]+)/gif", url.path)
        if m:   # about how large a GIF of the film would be in each size (gif.about), asked when GIF is picked in the Export sheet
            p = film.production(m.group(1))
            return self._json(200, gif.about(p, parse_qs(url.query).get("file", [""])[0])) if p else self._json(404, {"error": f"no film called {m.group(1)}"})
        m = re.fullmatch(r"/api/productions/([\w.-]+)/shapes/(\w+)\.jpg", url.path)
        if m:   # the still kept of the film laid out in a shape (reshape.look made it)
            at = reshape.still(*m.groups()) if film.SLUG_RE.match(m[1]) else None
            return self._jpg(at) if at else self._json(404, {"error": "no picture of that shape"})
        m = re.fullmatch(r"/api/productions/([\w.-]+)/render", url.path)
        if m:   # how the film's last background render is going (Build's Export follows it): film.render_progress
            return self._json(200, {"job": film.render_progress(m.group(1))})
        if url.path == "/api/frame":
            return self._frame(parse_qs(url.query))
        if url.path == "/api/media":  # a video the app can't play: is it here, and if not, why and what to do (bring.py)
            st = bring.status(parse_qs(url.query).get("file", [""])[0])
            return self._json(200, st) if st else self._json(404, {"error": "not a media file of this project"})
        if url.path in ("/api/stock/search", "/api/stock/sources"):
            if not plugins.allows("stock"):   # turned off by a plug-in (plugins.allows): built-in routes win, so it is asked here
                return self._json(403, {"error": plugins.refused("stock"), "capability": "stock"})
            q = parse_qs(url.query)
            try:
                if url.path.endswith("sources"):
                    return self._json(200, {"sources": stock.sources()})
                return self._json(200, stock.search(q.get("q", [""])[0], q.get("kind", ["video"])[0],
                                                    [x for x in q.get("source", [""])[0].split(",") if x] or None, int(q.get("n", ["18"])[0])))
            except Exception as e:  # noqa: BLE001
                return self._json(500, {"error": str(e)})
        if url.path == "/api/uploads":
            return self._json(200, {"items": uploads.items()})
        if url.path == "/api/assets":
            paths.reload_folders()
            return self._json(200, film.library_assets())
        if url.path == "/api/imports":
            return self._json(200, {"jobs": importer.jobs(), "worker": bool(importer.worker_pid()), "runner": runners.name(), "claude": runners.available()})
        m = re.fullmatch(r"/api/productions/([\w.-]+)/assets", url.path)
        if m:
            try:
                return self._json(200, film.assets(m.group(1)))
            except KeyError as e:
                return self._json(404, {"error": str(e).strip("'\"")})
        m = re.fullmatch(r"/api/productions/([\w.-]+)/takes", url.path)
        if m:  # a film's takes (alternatives per sound track), see spliced film takes
            try:
                return self._json(200, film.takes(m.group(1)))
            except KeyError as e:
                return self._json(404, {"error": str(e).strip("'\"")})
        m = re.fullmatch(r"/api/sound/([\w.-]+)", url.path)
        if m:
            q = parse_qs(url.query)
            try:
                return self._json(200, sound_map(m.group(1), q.get("separate") == ["1"], q.get("force") == ["1"]))
            except Exception as e:
                return self._json(500, {"error": str(e)})
        if url.path.startswith("/api/") and self._plugin_route("GET", url.path, None):
            return
        if url.path in ("/app/", "/app/index.html") and plugins.web():
            return self._index()
        rng = self.headers.get("Range")
        path = self.translate_path(self.path)
        if rng and os.path.isfile(path):
            return self._range(path, rng)
        return super().do_GET()

    def _library(self, as_js):
        """The library as the app reads it (.cache/library.json): as a script that sets window.LIBRARY, or as JSON.
        Compressed, and with an ETag, so a reload costs a 304 instead of the megabyte."""
        try:
            st = os.stat(paths.LIBRARY_JSON)
        except FileNotFoundError:
            return self._json(503, {"error": "the library index isn't built yet: run `spliced library`"})
        gz = "gzip" in (self.headers.get("Accept-Encoding") or "")
        etag = f'"{int(st.st_mtime * 1000):x}-{st.st_size:x}{"-js" if as_js else ""}{"-gz" if gz else ""}"'
        if self.headers.get("If-None-Match") == etag:
            self.send_response(304); self.send_header("ETag", etag); self.send_header("Cache-Control", "no-cache"); self.end_headers(); return
        with LIB_LOCK:
            body = LIB_BODY.get(etag)
            if body is None:
                try:
                    body = paths.read_bytes(paths.LIBRARY_JSON)
                except (OSError, ValueError):
                    return self._json(503, {"error": "the library index can't be read: run `spliced library`"})
                if as_js:
                    body = b"window.LIBRARY = " + body + b";\n"
                if gz:
                    body = gzip.compress(body, 6, mtime=0)
                LIB_BODY.clear() if len(LIB_BODY) > 6 else None
                LIB_BODY[etag] = body
        self.send_response(200)
        self.send_header("Content-Type", "text/javascript; charset=utf-8" if as_js else "application/json; charset=utf-8")
        if gz:
            self.send_header("Content-Encoding", "gzip")
        self.send_header("Vary", "Accept-Encoding"); self.send_header("ETag", etag); self.send_header("Cache-Control", "no-cache")
        self.send_header("Content-Length", str(len(body))); self.end_headers(); self.wfile.write(body)

    def _events(self):
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Connection", "keep-alive")
        self.end_headers()
        with LOCK:
            last = SEQ[0]
            LIVE[0] += 1
            hello = {"type": "hello", "rev": STATE[0]["rev"], "web": CODE["web"], "data": CODE["data"], "error": CODE["error"], "unread": UNREAD[0], "leads": LEADS[0]}
        try:
            self.wfile.write(f"data: {json.dumps(hello)}\n\n".encode()); self.wfile.flush()
            while True:
                with COND:
                    COND.wait_for(lambda: SEQ[0] > last, timeout=15)
                    new = [(s, p) for s, p in EVENTS if s > last]
                    last = SEQ[0]
                if new:
                    for _, p in new:
                        self.wfile.write(f"data: {json.dumps(p, ensure_ascii=False)}\n\n".encode())
                else:
                    self.wfile.write(b": keep-alive\n\n")
                self.wfile.flush()
        except (BrokenPipeError, ConnectionResetError, OSError):
            pass
        finally:
            with LOCK:
                LIVE[0] -= 1

    def _plugin_route(self, method, path, body):
        """An installed plug-in's route (plugins.routes), after Spliced's own and behind the same guard: True when one
        answered. A handler returns (status, object) for a JSON answer, or None when it answered itself."""
        for m, pattern, fn, name in ROUTES:
            match = pattern.fullmatch(path) if m == method else None
            if not match:
                continue
            try:
                said = fn(self, match, body)
            except Exception as e:  # noqa: BLE001  (a plug-in that breaks says so, in the server's log; the server stays up)
                print(f"Spliced: the plug-in {name} failed on {method} {path}: {type(e).__name__}: {e}", file=sys.stderr, flush=True)
                said = (500, {"error": f"the plug-in {name} failed ({type(e).__name__}): the server's log says more"})
            if said is not None:
                code, obj = said
                self._json(int(code), obj)
            return True
        return False

    def _index(self):
        """The app's page with the plug-ins' web files in it: their CSS at the end of the head, their scripts before
        app.js, so a plug-in is in place before the app starts."""
        with open(os.path.join(WEB_REAL, "index.html"), encoding="utf-8") as f:
            page = f.read()
        q = lambda u: u.replace("&", "&amp;").replace('"', "&quot;").replace("<", "&lt;")
        css = "".join(f'<link rel="stylesheet" href="{q(w["url"])}">\n' for w in plugins.web() if w["kind"] == "css")
        js = "".join(f'<script src="{q(w["url"])}"></script>\n' for w in plugins.web() if w["kind"] == "js")
        page = page.replace("</head>", css + "</head>", 1).replace('<script src="app.js"></script>', js + '<script src="app.js"></script>', 1)
        body = page.encode()
        self.send_response(200); self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body))); self.end_headers(); self.wfile.write(body)

    def _range(self, path, rng):
        """Byte ranges, so <video> can seek (SimpleHTTPRequestHandler doesn't support them)."""
        size = os.path.getsize(path)
        m = re.match(r"bytes=(\d*)-(\d*)", rng)
        if not m:
            return super().do_GET()
        a, b = m.group(1), m.group(2)
        start = int(a) if a else max(0, size - int(b))
        end = min(int(b), size - 1) if a and b else size - 1
        if start >= size:
            self.send_response(416); self.send_header("Content-Range", f"bytes */{size}"); self.end_headers(); return
        self.send_response(206)
        self.send_header("Content-Type", self.guess_type(path))
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
        self.send_header("Content-Length", str(end - start + 1))
        self.end_headers()
        with open(path, "rb") as f:
            f.seek(start); left = end - start + 1
            try:
                while left > 0:
                    chunk = f.read(min(1 << 20, left))
                    if not chunk: break
                    self.wfile.write(chunk); left -= len(chunk)
            except (BrokenPipeError, ConnectionResetError):
                pass

    def _frame(self, q):
        """One frame of a render as a JPEG: /api/frame?file=<repo path>&t=<seconds>&w=<px>."""
        path = paths.media(unquote(q.get("file", [""])[0]))
        if not path or not path.lower().endswith(film.VIDEO_EXT):
            return self._json(404, {"error": "no such video"})
        try:
            jpg = film.frame_jpg(path, float(q.get("t", ["0"])[0]), min(960, max(80, int(q.get("w", ["320"])[0]))))
        except Exception as e:
            return self._json(500, {"error": str(e)})
        if not jpg:
            return self._json(404, {"error": "no frame there"})
        self._jpg(jpg)

    def _jpg(self, at):
        with open(at, "rb") as f:
            body = f.read()
        self.send_response(200); self.send_header("Content-Type", "image/jpeg"); self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "max-age=86400"); self.end_headers(); self.wfile.write(body)

    def do_PATCH(self):
        """Review a beat: {status?, review?}. Writes the film's storyboard.json (Remotion) or review.json (HyperFrames).
        Sound notes: /api/productions/<slug>/sound/<id> with {kind, label, start, end, ref, note} or {done}."""
        if not self._guard():
            return
        um = re.fullmatch(r"/api/uploads/(\w+)", urlsplit(self.path).path)
        if um:
            try:
                return self._uploaded(uploads.update(um.group(1), self._body() or {}))
            except (KeyError, ValueError) as e:
                return self._json(400, {"error": str(e).strip("'\"")})
        tm = re.fullmatch(r"/api/productions/([\w.-]+)/takes/([\w.:@-]+)", urlsplit(self.path).path)
        if tm:  # use a take: {take: <id>} writes it into sound.json (Remotion) and records it as chosen
            try:
                with LOCK:
                    return self._json(200, film.use_take(tm.group(1), tm.group(2), str((self._body() or {}).get("take", ""))))
            except (KeyError, ValueError) as e:
                return self._json(400, {"error": str(e).strip("'\"")})
        sm = re.fullmatch(r"/api/productions/([\w.-]+)/sound/([\w.:@-]+)", urlsplit(self.path).path)
        if sm:
            try:
                b = self._body()
                with LOCK:
                    return self._json(200, film.update_sound_note(sm.group(1), sm.group(2), b, done=b.get("done")))
            except (KeyError, ValueError) as e:
                return self._json(400, {"error": str(e).strip("'\"")})
        pm = re.fullmatch(r"/api/productions/([\w.-]+)/pins/([\w-]+)", urlsplit(self.path).path)
        if pm:
            try:
                b = self._body() or {}
                with LOCK:
                    if b.get("reply"):   # the person's answer on a note the AI replied to: it goes with the next notes sent
                        film.update_pin(pm.group(1), pm.group(2), reply=str(b["reply"])[:2000], by=self._by(b, "person"))
                        b = {k: v for k, v in b.items() if k == "sent"}
                        if not b:
                            return self._json(200, self._pins(pm.group(1)))
                    film.update_pin(pm.group(1), pm.group(2), {k: v for k, v in b.items() if k in ("note", "t", "status", "x", "y", "end", "what", "sent")},
                                    done=b.get("done"), done_in=b.get("done_in"))
                    return self._json(200, self._pins(pm.group(1)))
            except (KeyError, ValueError) as e:
                return self._json(400, {"error": str(e).strip("'\"")})
        fm = re.fullmatch(r"/api/productions/([\w.-]+)", urlsplit(self.path).path)
        if fm:  # the film's notes mode: {notes_mode: "auto"|"manual"} (spliced film mode)
            try:
                with LOCK:
                    film.set_notes_mode(fm.group(1), str((self._body() or {}).get("notes_mode", "")))
                return self._json(200, {"notes_mode": film.notes_mode(fm.group(1)), "watcher": film.watcher(fm.group(1))})
            except (KeyError, ValueError) as e:
                return self._json(400, {"error": str(e).strip("'\"")})
        m = re.fullmatch(r"/api/productions/([\w.-]+)/beats/([\w.-]+)", urlsplit(self.path).path)
        if not m:
            return self._json(404, {"error": "not found"})
        try:
            body = self._body() or {}
            patch = {k: v for k, v in body.items() if k in ("status", "review", "copy", "vo", "refs")}
            with LOCK:
                p = film.update_beat(m.group(1), m.group(2), patch, by=self._by(body, "person"))
                if ("copy" in patch or "vo" in patch) and str(body.get("by") or "person") == "person":
                    p = film.words_edited(m.group(1), m.group(2))
                return self._json(200, p)
        except (KeyError, ValueError) as e:
            return self._json(400, {"error": str(e).strip("'\"")})

    def _pins(self, slug):
        """A film's notes as the app gets them: each with its frame and its render's version."""
        p = film.remotion_film(slug) or film.hf_film(slug)
        return film.served_pins(p, film.pins(slug, p))

    def _asked(self, *things):
        """Before anything is deleted: False when it is the person's own click. Anyone else is answered here, and nothing is
        deleted: a command or an agent gets its question filed for the person (asks.py), a page in a browser that an AI
        runs is told so."""
        if person.clicked(self):
            return False
        if not plugins.allows("delete"):
            self._json(403, {"error": plugins.refused("delete")})
        elif self.headers.get("Origin"):
            self._json(403, {"error": person.refusal(self, "This window is run by an AI, and deleting is the person's own: do it in your own browser or in the app")})
        else:
            with LOCK:
                try:
                    found = asks.check(things, STATE[0])
                    if found:
                        asks.file(found, by=self._by(None, "agent"), state=STATE[0])
                        publish({"type": "asks"})
                except ValueError as e:
                    self._json(400, {"error": str(e)})
                    return True
            self._json(202, {"asked": found, "summary": asks.asked(found, True) if found else "There is nothing to delete."})
        return True

    def _changed(self, ops, by, tab=None):
        """Operations of Spliced's own on the state (what a deleted or a restored film changes). Call with LOCK held. `tab`:
        the open tab whose click this is, which says itself what it did (the others say who changed what)."""
        if not ops:
            return []
        new, _, summary, kept = trash.change(STATE[0], ops, by=by)
        ts.save(new)   # (first: when it can't be saved, what the app holds is still what is on disk)
        STATE[0] = new
        publish({"type": "state", "rev": new["rev"], "by": by, "client": None, "tab": tab, "summary": summary})
        return [e["id"] for e in kept]

    def _restore(self, tid, by, tab=None):
        """Put one entry of the trash back, and tell the open tabs (`tab`: as _changed). Call with LOCK held."""
        try:
            r = trash.put_right(tid, STATE[0], lambda ops: self._changed(ops, by, tab), person=person.clicked(self))
        except trash.PersonOnly as e:
            raise trash.Refused(person.refusal(self, str(e))) from None
        if r["kind"] == "reference":
            library_changed()
        elif r["kind"] == "upload":
            KNOWN[0] = ts.known_scenes()
            publish({"type": "uploads", "id": r["name"]})
        publish({"type": "restored", "kind": r["kind"], "name": r["name"]})
        return r

    def _uploaded(self, it):
        with LOCK:
            KNOWN[0] = ts.known_scenes()
            publish({"type": "uploads", "id": it["id"]})
        return self._json(200, it)

    def do_POST(self):
        if not self._guard() or self._desktop():
            return
        if urlsplit(self.path).path == "/api/assets/upload":
            # A file of the person's own into the project (Assets), or into a film (X-Film): the raw file as the body, X-Filename and X-Film url-encoded
            n = int(self.headers.get("Content-Length", 0))
            if n > stock.MAX_FILE:
                return self._json(413, {"error": f"{n / 1e6:.0f} MB is too big for the repo (under 95 MB, please)"})
            data = self.rfile.read(n)
            if len(data) < n:   # the browser stopped sending (the upload was cancelled): keep nothing
                return self._json(400, {"error": "the upload was cancelled"})
            try:
                return self._json(200, stock.add_file(unquote(self.headers.get("X-Film", "")), data, unquote(self.headers.get("X-Filename", "file")),
                                                       kind=self.headers.get("X-Kind", "")))
            except ValueError as e:
                return self._json(400, {"error": str(e)})
        sm = re.fullmatch(r"/api/profiles/([a-z0-9][a-z0-9-]{0,47})/sources", urlsplit(self.path).path)
        if sm:
            # A file a profile is drafted from (a brand book, logo, screenshot, film): the raw file as the body, its name in X-Filename
            n = int(self.headers.get("Content-Length", 0))
            if n > profiles.SOURCE_MAX:
                return self._json(413, {"error": "that file is too big (under 400 MB, please)"})
            data = self.rfile.read(n)
            if len(data) < n:
                return self._json(400, {"error": "the upload was cancelled"})
            try:
                with LOCK:
                    f = profiles.add_source(sm.group(1), unquote(self.headers.get("X-Filename", "source")), data)
                profiles.digest_later(sm.group(1))   # digested for an agent in the background (digest.py)
                return self._json(200, {"file": f, "sources": profiles.sources(sm.group(1))})
            except (KeyError, ValueError, OSError) as e:
                return self._json(400, {"error": str(e.args[0]) if e.args else str(e)})
        if urlsplit(self.path).path == "/api/skills/upload":
            # A skill the person brought as a file (.zip, .skill or SKILL.md): staged, never installed (skillstore.py)
            n = int(self.headers.get("Content-Length", 0))
            if n > skillstore.MAX_ARCHIVE:
                return self._json(413, {"error": "That file is too big to be a skill (over 100 MB)"})
            data = self.rfile.read(n)
            if len(data) < n:
                return self._json(400, {"error": "the upload was cancelled"})
            try:
                return self._json(200, skillstore.stage_file(ROOT, data, unquote(self.headers.get("X-Filename", "skill"))))
            except skillstore.Refused as e:
                return self._json(400, {"error": str(e)})
        if urlsplit(self.path).path == "/api/uploads":
            # Upload a reference: the raw file as the body, its name in X-Filename (url-encoded), optional X-Title / X-Note
            n = int(self.headers.get("Content-Length", 0))
            if n > uploads.MAX:
                return self._json(413, {"error": f"{n / 1e6:.0f} MB is too big for the repo (under 95 MB, please)"})
            data = self.rfile.read(n)
            if len(data) < n:   # the browser stopped sending (the upload was cancelled): keep nothing
                return self._json(400, {"error": "the upload was cancelled"})
            try:
                it = uploads.add_bytes(data, unquote(self.headers.get("X-Filename", "upload")), title=unquote(self.headers.get("X-Title", "")),
                                       note=unquote(self.headers.get("X-Note", "")))
            except ValueError as e:
                return self._json(400, {"error": str(e)})
            importer.add_uploads_job()  # read it like a film scene, in the background
            return self._uploaded(it)
        body = self._body()
        if body is None:
            return self._json(400, {"error": "expected JSON"})
        if urlsplit(self.path).path in ("/api/skills/stage", "/api/skills/install", "/api/skills/builtin"):
            # Skills from outside: staged first ({github, skill?} or {folder}), installed only when the person says (skillstore.py)
            try:
                if self.path.endswith("/builtin"):
                    return self._json(200, {**skillstore.restore_builtin(ROOT), "skills": skillstore.listing(ROOT)})
                if self.path.endswith("/install"):
                    with LOCK:
                        r = skillstore.install(ROOT, body.get("token"), body.get("names") or [], replace=body.get("replace") is True)
                    return self._json(200, {**r, "skills": skillstore.listing(ROOT)})
                if body.get("folder"):
                    if not plugins.allows("folder"):
                        return self._json(403, {"error": "Bringing skills from this computer is off here"})
                    return self._json(200, skillstore.stage_folder(ROOT, str(body["folder"])))
                return self._json(200, skillstore.stage_github(ROOT, str(body.get("github") or ""), body.get("skill") or None))
            except skillstore.Refused as e:
                return self._json(400, {"error": str(e)})
        if urlsplit(self.path).path == "/api/feedback":
            # Share feedback: {text, title, email?, where, details, errors, logs, screenshot?}, sent on (feedback.py)
            import feedback
            return self._json(*feedback.send(body))
        if urlsplit(self.path).path == "/api/media":
            # bring a missing media file, when a plug-in can (bring.py): {file}; GET /api/media says how far it has come
            st, _ = bring.start(str(body.get("file") or ""))
            return self._json(200, st) if st else self._json(404, {"error": "not a media file of this project"})
        if urlsplit(self.path).path == "/api/imports":
            # Add reference: {urls: [...], slug?, breakdown?} -> queued jobs (importer.py runs them)
            urls = [u for u in (body.get("urls") or []) if str(u).strip()]
            if not urls:
                return self._json(400, {"error": "paste a link (YouTube, Vimeo, X, LinkedIn...)" + ("" if hosted.on() else " or a file path")})
            no = hosted.links_refusal(urls)
            if no:
                return self._json(*no)
            try:
                return self._json(200, {"jobs": importer.add(urls, body.get("slug") or None, body.get("breakdown", True) is not False)})
            except (OSError, ValueError) as e:
                return self._json(400, {"error": str(e)})
        if urlsplit(self.path).path in ("/api/folder/look", "/api/folder/import"):
            # A folder of things already collected (folder.py): look says what is in it; import queues bringing it in
            try:
                found = folder.look(str(body.get("folder", "")))
                if self.path.endswith("/look") or not found["pictures"] + found["videos"]:
                    return self._json(200, {**found, "clip_under": folder.CLIP_UNDER})
                return self._json(200, {"jobs": [importer.add_folder(found["folder"], reading=body.get("reading", True) is not False)]})
            except (OSError, ValueError) as e:
                return self._json(400, {"error": str(e)})
        im = re.fullmatch(r"/api/imports/(\w+)/(cancel|retry)", urlsplit(self.path).path)
        if im:
            try:
                if im.group(2) == "cancel":
                    return self._json(200, importer.cancel(im.group(1)))
                j = importer.load(im.group(1)) or {}
                if j.get("type") != "uploads":   # (before the job goes, so a refused one stays in the list)
                    importer.allowed([j["src"]] if j.get("type") != "folder" else (), folder=j.get("type") == "folder")
                importer.remove(im.group(1))
                if j.get("type") == "uploads":
                    return self._json(200, {"jobs": [importer.add_uploads_job()]})
                if j.get("type") == "folder":
                    return self._json(200, {"jobs": [importer.add_folder(j["src"], j.get("clip_under"), j.get("breakdown", True))]})
                return self._json(200, {"jobs": importer.add([j["src"]], j.get("slug"), j.get("breakdown", True))})
            except hosted.Off as e:
                return self._json(403, {"error": str(e), "hosted": True})
            except (KeyError, ValueError) as e:
                return self._json(400, {"error": str(e).strip("'\"")})
        sn = re.fullmatch(r"/api/productions/([\w.-]+)/seen", urlsplit(self.path).path)
        if sn:   # the person watched these scenes: "new since you looked" (summaries' "new") counts from here
            try:
                with LOCK:
                    return self._json(200, {"seen": film.mark_scenes_seen(sn.group(1), (body or {}).get("beats"))})
            except (KeyError, ValueError, TypeError) as e:
                return self._json(400, {"error": str(e).strip("'\"")})
        pm = re.fullmatch(r"/api/productions/([\w.-]+)/pins/sent", urlsplit(self.path).path)
        if pm:   # notes handed to an AI (Send): {ids, sent: true|false}
            try:
                ids = body.get("ids")
                if not isinstance(ids, list):
                    raise ValueError("ids is a list of the notes' ids")
                with LOCK:
                    film.mark_sent(pm.group(1), ids, body.get("sent", True) is not False)
                    return self._json(200, self._pins(pm.group(1)))
            except (KeyError, ValueError, TypeError) as e:
                return self._json(400, {"error": str(e).strip("'\"")})
        pm = re.fullmatch(r"/api/productions/([\w.-]+)/pins", urlsplit(self.path).path)
        if pm:
            try:
                with LOCK:
                    film.add_pin(pm.group(1), float(body.get("t", 0)), body.get("note", ""), by=self._by(body, "person"),
                                 render=body.get("render"), x=body.get("x"), y=body.get("y"), end=body.get("end"), what=body.get("what"))
                    return self._json(200, self._pins(pm.group(1)))
            except (KeyError, ValueError, TypeError) as e:
                return self._json(400, {"error": str(e).strip("'\"")})
        if urlsplit(self.path).path == "/api/folders":
            # Make one of the project's folders: {name, folder?} (the folder's path defaults to the name, kebab-cased)
            try:
                with LOCK:
                    f = folders.add(body.get("folder") or film.slugify(str(body.get("name", "")), 48), str(body.get("name", "")))
                return self._json(200, {"folder": f, "folders": paths.FOLDERS})
            except (OSError, ValueError) as e:
                return self._json(400, {"error": str(e).strip("'\"")})
        hm = re.fullmatch(r"/api/productions/([\w.-]+)/hand", urlsplit(self.path).path)
        if hm:   # a scene's words or length, or the film's colours and typefaces, changed by the person in the film's plan, and undo and redo (hand.py)
            if not person.clicked(self):   # what is kept as the person's own must be the person's own
                return self._json(403, {"error": person.refusal(self, "Changing a film by hand is the person's own. An AI changes it with `film edit`")})
            try:
                with LOCK:
                    body, by = body if isinstance(body, dict) else {}, self._by(body, "person")
                    r = hand.change_all(hm.group(1), body["all"], by=by) if isinstance(body.get("all"), list) else hand.change(hm.group(1), body, by=by)
                    return self._json(200, {**r, "film": film.production(hm.group(1))})
            except hand.HandError as e:
                return self._json(409 if e.stale else 400, {"error": str(e)})
            except (KeyError, ValueError, OSError) as e:
                return self._json(400, {"error": str(e).strip("'\"")})
        nm = re.fullmatch(r"/api/productions/([\w.-]+)/rename", urlsplit(self.path).path)
        if nm:   # another title for a film (film.rename_film); its folder and slug stay
            try:
                with LOCK:
                    paths.reload_folders()
                    r = film.rename_film(nm.group(1), body.get("title"))
                return self._json(200, r)
            except KeyError as e:
                return self._json(404, {"error": str(e).strip("'\"")})
            except ValueError as e:
                return self._json(400, {"error": str(e)})
        sm = re.fullmatch(r"/api/productions/([\w.-]+)/shapes", urlsplit(self.path).path)
        if sm:   # a shape ticked in the Export sheet: do the film's words fit in it? {shape} -> {look, looked}
            try:
                got = reshape.look(sm.group(1), body.get("shape"))
                return self._json(200, {"look": got, "looked": reshape.seen(film.production(sm.group(1)))})
            except KeyError as e:
                return self._json(404, {"error": str(e).strip("'\"")})
            except (ValueError, OSError) as e:
                return self._json(400, {"error": str(e)})
        rm = re.fullmatch(r"/api/productions/([\w.-]+)/render", urlsplit(self.path).path)
        if rm:
            # Render the whole film for Export, in the background, at full size: `spliced film render <slug> --background`
            # (one at a time per film). GET on the same address says how it is going.
            slug = rm.group(1)
            p = film.production(slug)
            if not p:
                return self._json(404, {"error": f"no film called {slug}"})
            args = ["film", "render", slug, "--scale", "1", "--note", "Export", "--background"]
            wanted, options, shapes = body.get("resolution"), body.get("options"), body.get("shapes")
            if p.get("engine") == "cut":   # what `film render` hands over: test frames, some of its scenes, its scenes alone, and what the render is for
                test, beat, part = body.get("test"), body.get("beat"), body.get("assemble") is False
                if test not in (None, True, False) or beat is not None and not (isinstance(beat, str) and {x.strip() for x in beat.split(",")} <= {b["id"] for b in p["beats"]}):
                    return self._json(400, {"error": "test is true or false, and beat the ids of scenes in the film, comma-separated"})
                if (test or beat or part) and (wanted or options or shapes or body.get("format") or body.get("of")):
                    return self._json(400, {"error": "test frames and single scenes are rendered as they are: no size, shape or format goes with them"})
                said = {k: body.get(k) for k in ("note", "fixes", "done") if body.get(k)}
                if not all(isinstance(v, str) and len(v) <= 4000 and "\0" not in v for v in said.values()):
                    return self._json(400, {"error": "note, fixes and done are text"})
                if said or test or beat or part:
                    args[args.index("--note"):args.index("--background")] = [f"--{k}={v}" for k, v in said.items()]
                args += [*(["--test"] if test else []), *([f"--beat={beat}"] if beat else []), *(["--no-assemble"] if part else [])]
            if shapes:   # the film in these shapes, one after another; its own alone is the usual render
                try:
                    if not isinstance(shapes, list) or not all(isinstance(x, str) for x in shapes):
                        raise reshape.No("shapes is a list of names")
                    names = reshape.wanted(p, ",".join(shapes))
                except reshape.No as e:
                    return self._json(400, {"error": str(e)})
                if names != [reshape.about(p)["own"]]:
                    args += ["--shape", ",".join(names)]
            kind, of = body.get("format") or "mp4", body.get("of")   # gif: made from a finished video, the one named in `of` or one rendered now
            try:
                good = kind in ("mp4", "gif") and (not of or kind == "gif" and isinstance(of, str) and gif.source(p, 0, of))
            except gif.Refused as e:   # (a plug-in's reason)
                return self._json(400, {"error": str(e)})
            if not good:
                return self._json(400, {"error": "a format is mp4 or gif, and `of` a whole render of the film to make a GIF from"})
            if of and "--shape" in args:
                return self._json(400, {"error": "`of` names a render in the film's own shape, so it goes with that shape alone"})
            if kind == "gif":
                args += ["--format", "gif", *(["--of", of] if of else [])]
            if wanted:
                if wanted not in [x["id"] for x in (gif.sizes(*film.film_size(p)) if kind == "gif" else film.export_sizes(p))]:
                    return self._json(400, {"error": f"{p['title']} doesn't render at {str(wanted)[:20]}"})
                args += ["--resolution", wanted]
            if options:   # what a plug-in's rows chose, told to its rendered(): names only
                name = lambda x: isinstance(x, str) and re.fullmatch(r"[\w-]{1,40}", x)
                if not isinstance(options, dict) or len(options) > 10 or not all(name(k) and name(v) for k, v in options.items()):
                    return self._json(400, {"error": "export options are names: {row: choice}"})
                args += ["--export-options", json.dumps(options)]
            if p.get("engine") == "hyperframes":
                args += ["--quality", "delivery"]
            # (SPLICED_RENDER_HERE: this is the app starting it, so `film render --background` must not hand it back to the app)
            # A film made as a cut may have Blender scenes: whose click this is goes along with it (person.passing)
            with person.passing(slug, p.get("engine") == "cut" and person.clicked(self)) as how:
                ok, out = cli(*args, root=ROOT, timeout=60, env={"SPLICED_RENDER_HERE": "1", **how["env"]}, pass_fds=how["pass_fds"])
            if not ok:
                return self._json(409, {"error": out.strip().splitlines()[-1] if out.strip() else "The render couldn't start"})
            return self._json(200, {"job": film.render_progress(slug)})
        fm = re.fullmatch(r"/api/productions/([\w.-]+)/folder", urlsplit(self.path).path)
        if fm:
            # Put a film in one of the project's folders: {folder} ("" for none). Its renders move with it.
            try:
                with LOCK:
                    paths.reload_folders()
                    return self._json(200, film.move_film(fm.group(1), str(body.get("folder") or "")))
            except (KeyError, ValueError, FileExistsError, OSError) as e:
                return self._json(400, {"error": str(e).strip("'\"")})
        if urlsplit(self.path).path == "/api/productions":
            # Start a film from a board: {slug, board, items, profile, folder?, style?, brief?, unique?}.
            try:
                with LOCK:
                    p = film.new_from_board(body.get("slug", ""), body.get("board", ""), body.get("items"), body.get("profile"), body.get("folder"), body.get("style"),
                                            body.get("brief"), bool(body.get("unique")))
                return self._json(200, p)
            except (KeyError, ValueError, FileExistsError) as e:
                return self._json(400, {"error": str(e).strip("'\"")})
        if self.path == "/api/ops":
            ops = body.get("ops") or []
            by, client = self._by(body, "browser"), body.get("client")
            try:
                with LOCK:
                    ops = ts.expand_bring(ops, STATE[0])   # (board.bring: another workspace's board, brought here)
                    gone = trash.loose(STATE[0], ops)
            except (ts.OpError, KeyError, TypeError, ValueError) as e:
                return self._json(400, {"error": str(e)})
            if gone and len(ops) != len(gone) and not person.clicked(self):
                return self._json(403, {"error": person.refusal(self, asks.mixed(gone))})
            if gone and self._asked(*gone):
                return
            with LOCK:
                try:
                    new, results, summary, kept = trash.change(STATE[0], ops, by=by, known=KNOWN[0])   # (a deleted storyboard or collection: to the trash)
                    ts.save(new)   # (first: when it can't be saved, what the app holds is still what is on disk)
                except (ts.OpError, KeyError, TypeError, ValueError) as e:
                    return self._json(400, {"error": str(e)})
                except OSError as e:
                    return self._json(500, {"error": ts.unsaved(e)})
                STATE[0] = new
                publish({"type": "state", "rev": new["rev"], "by": by, "client": client, "summary": summary})
                return self._json(200, {"rev": new["rev"], "results": results, "summary": summary, **({"trash": [e["id"] for e in kept]} if kept else {})})
        if self.path == "/api/profiles":
            # A change to the project's profiles, the same operations as `spliced profile`: {op, profile?, ...}
            op, slug = str(body.get("op", "")), str(body.get("profile", ""))
            if op == "site":   # a website read into its sources (website.py): seconds of fetching, so not under the lock
                try:
                    site = profiles.add_site(slug, str(body.get("url", "")))
                except (KeyError, ValueError, OSError) as e:
                    return self._json(400, {"error": str(e.args[0]) if e.args else str(e)})
                profiles.digest_later(slug)
                return self._json(200, {"profile": slug, "site": site, "sources": profiles.sources(slug), "profiles": profiles.every(), "default": profiles.default()})
            if op == "remove" and self._asked(("profile", slug)):
                return
            if op == "bring" and body.get("replace") and not person.clicked(self):   # (this workspace's own goes to the trash for it)
                return self._json(403, {"error": person.refusal(self, f"Replacing {slug} deletes this workspace's own, which waits for the person's yes: {paths.CLI} delete profile:{slug}")})
            profiles.BROUGHT.clear()
            gone = ""
            try:
                with LOCK:
                    if op == "bring":   # another workspace's profile, copied into this one (changing one does it first anyway)
                        profiles.bring(slug, body.get("from") or None, bool(body.get("replace")))
                    elif op == "new":
                        p = profiles.create(body.get("name", ""), body.get("motion"), body.get("about", ""), body.get("from_film"), is_default=bool(body.get("default")))
                        slug = p["slug"]
                    elif op == "house":
                        p = profiles.take_in_house()
                        slug = p["slug"] if p else slug
                    elif op == "set":
                        profiles.update(slug, {k: body.get(k) for k in ("name", "about", "font", "font_source", "text_font", "text_font_source", "type", "palette", "md", "motion")})
                    elif op == "motion-save":
                        profiles.save_motion(slug, body.get("name", ""))
                    elif op == "motion-remove":
                        profiles.remove_motion(str(body.get("motion", "")))
                    elif op == "draft":
                        profiles.draft(slug, body.get("request", ""))
                    elif op == "default":
                        profiles.set_default("" if slug == profiles.NONE else slug)
                    elif op == "learn":
                        profiles.learn(slug, body.get("text", ""), body.get("from", ""))
                    elif op == "forget":
                        profiles.forget(slug, body.get("n", 0))
                    elif op in ("pin", "unpin"):
                        profiles.pin(slug, body.get("scene", ""), op == "pin")
                    elif op == "remove":
                        gone = profiles.remove(slug, by=self._by(body, "browser"))["id"]
                    else:
                        return self._json(400, {"error": "op is new, set, default, learn, forget, pin, unpin, remove, house, bring, motion-save, motion-remove, draft or site"})
            except (KeyError, ValueError, OSError) as e:
                return self._json(400, {"error": str(e.args[0]) if e.args else str(e)})
            return self._json(200, {"profile": slug, "profiles": profiles.every(), "default": profiles.default(), "motions": profiles.motions(),
                                    "brought": list(profiles.BROUGHT), **({"trash": gone} if gone else {})})
        if self.path == "/api/keys":
            # Save or remove a service key: {id: "elevenlabs", value} or {id, remove: true} -> .env (owner-only, git ignores it).
            # The answer says what changed and never carries the value back. Hosted, the host sets keys (GET still answers).
            if hosted.keys_refusal():
                return self._json(*hosted.keys_refusal())
            try:
                k = str(body.get("id", ""))
                r = apikeys.remove_key(k) if body.get("remove") else apikeys.set_key(k, str(body.get("value", "")))
            except ValueError as e:
                return self._json(400, {"error": str(e)})
            return self._json(200, {**r, "keys": apikeys.status()})
        if self.path == "/api/analytics":
            # one usage event from the page: a view's or a command's name. Kept only when the person shares usage, and
            # only names from the tool get through (analytics.clean); the server sends them now and then (send_usage)
            if isinstance(body, dict):
                analytics.note(body.get("event"), body.get("props"), project_config=paths.CONFIG)
            return self._json(200, {"ok": True})
        if self.path == "/api/analytics/choice":
            # the person's choice, from Settings or the one-time ask: {on: true|false}. Theirs on this machine
            # (~/.config/spliced/settings.json). {told: true}: they saw a plug-in's notice that it is on (not a choice)
            if isinstance(body, dict) and isinstance(body.get("on"), bool):
                analytics.choose(body["on"])
            elif isinstance(body, dict) and body.get("told") is True:
                analytics.told()
            return self._json(200, analytics.status(paths.CONFIG))
        if self.path == "/api/connected-tools":
            # Settings, Connected tools: {tool: "blender", on: true | false}, for this project, kept with the person's own settings
            body, whose = body if isinstance(body, dict) else {}, person.whose(self)
            if whose == "ai" or not whose and body.get("on") is not False:   # (when it can't be told, a tool can still be turned off)
                return self._json(403, {"error": person.refusal(self, "Which tools an AI may use here is the person's to change, in Settings, Connected tools")})
            try:
                with LOCK:
                    connected.choose(body.get("tool"), body.get("on"))
            except ValueError as e:
                return self._json(400, {"error": str(e)})
            return self._json(200, connected.status())
        if self.path == "/api/limits":
            # Settings, AI models: {switch: "fence" | "web", lifted: true | false}, for this project, kept with the person's own settings
            body, whose = body if isinstance(body, dict) else {}, person.whose(self)
            if whose == "ai" or not whose and body.get("lifted") is not False:   # (when it can't be told, a limit can still be turned back on)
                return self._json(403, {"error": person.refusal(self, "What an AI may do here is the person's to change, in Settings, AI models")})
            said = ""
            try:
                if body.get("lifted") is True:   # a limit goes off only after a yes in a window of the system's own, whoever sent this
                    kept = limits.ask(body.get("switch"))
                    if kept:
                        return self._json(403, {"error": kept})
                with LOCK:
                    limits.choose(body.get("switch"), body.get("lifted"))
                if body["switch"] == "fence" and not body["lifted"]:
                    said = importer.stop_free()
            except ValueError as e:
                return self._json(400, {"error": str(e)})
            return self._json(200, {**limits.status(), **({"said": said} if said else {})})
        if self.path == "/api/link-signin":
            # Settings, Links: {browser: "chrome"} turns a browser's sign-in on for links that need one, {browser: "off"} turns it off.
            # The person's own choice on this machine (~/.config/spliced/settings.json), never a project's.
            try:
                signin.set_browser(body.get("browser"))
            except ValueError as e:
                return self._json(400, {"error": str(e)})
            return self._json(200, signin.status())
        if self.path == "/api/stock/key":
            if not plugins.allows("stock"):
                return self._json(403, {"error": plugins.refused("stock"), "capability": "stock"})
            # Save a library's API key: {source: "unsplash", value} -> .env (git ignores it). Hosted, the host sets keys.
            if hosted.keys_refusal():
                return self._json(*hosted.keys_refusal())
            try:
                return self._json(200, stock.set_key(str(body.get("source", "")), str(body.get("value", ""))))
            except ValueError as e:
                return self._json(400, {"error": str(e)})
        if self.path == "/api/stock/get":
            if not plugins.allows("stock"):
                return self._json(403, {"error": plugins.refused("stock"), "capability": "stock"})
            # Pull a stock photo or clip into a film: {id: "pexels:video:123", film, name?} (stock.py)
            try:
                return self._json(200, stock.get(str(body.get("id", "")), str(body.get("film", "")), body.get("name") or None))
            except Exception as e:  # noqa: BLE001
                return self._json(400, {"error": str(e)})
        if self.path == "/api/uploads/analyse":
            # (Re)analyse uploads: {ids?: [...]} clears those analyses first; then every unanalysed upload is queued
            for uid in body.get("ids") or []:
                try:
                    uploads.clear_analysis(uid)
                except KeyError:
                    pass
                except ValueError as e:   # (the list can't be understood: paths.to_change)
                    return self._json(400, {"error": str(e)})
            return self._json(200, {"job": importer.add_uploads_job(), "pending": len(uploads.pending())})
        if self.path == "/api/uploads/url":
            # An image, GIF or clip by its link: {url, title?, note?}
            try:
                it = uploads.add_url(str(body.get("url", "")), title=str(body.get("title", "")), note=str(body.get("note", "")))
            except Exception as e:  # noqa: BLE001
                return self._json(400, {"error": str(e)})
            importer.add_uploads_job()
            return self._uploaded(it)
        if self.path == "/api/projects/open":
            # Switch to another project: one this person has opened before, never a path the page made up. Its own
            # server is started if it isn't running (as `spliced open --background` does), and the page goes there.
            want = os.path.realpath(str(body.get("root") or ""))
            known = next((p for p in projects.recent() if os.path.realpath(p["root"]) == want), None)
            fam = paths.checkout(want) if os.path.isabs(want) else None   # or another checkout of this project (a workspace git knows)
            if not known and fam:
                known = {"root": fam["path"], "name": paths.checkout_label(fam)}
            if not known:
                return self._json(404, {"error": "that isn't a project that has been opened on this machine"})
            no = projects.closed(known["root"])
            if no:
                return self._json(403, {**no, "error": no["said"]})
            url_, why = start_project(known["root"])
            if not url_:
                return self._json(500, {"error": why})
            known = {**known, "url": url_}
            return self._json(200, {"url": known["url"], "name": known["name"]})
        if self.path == "/api/projects/new":
            # A new project in a folder the person chose: a new or empty folder (never one that holds their files), or a
            # folder that is a project already. `spliced setup` makes it and gives its AI the skills; then its app starts.
            # Or, from the workspace switcher, {name} alone: the folder is Spliced's, in ~/Spliced (projects.place_for).
            where = str(body.get("folder") or "").strip()   # (not `folder`: that is a module here)
            if not where and "name" in body:
                try:
                    where = projects.place_for(body.get("name"))
                except ValueError as e:
                    return self._json(400, {"error": str(e)})
            root = os.path.realpath(os.path.expanduser(where)) if where else ""
            if not root or not os.path.isabs(os.path.expanduser(where)):
                return self._json(400, {"error": "name the folder with its whole path, like ~/films/mine"})
            no = projects.closed(root, os.path.expanduser(where), new=not os.path.isfile(os.path.join(root, paths.MARKER)))
            if no:
                return self._json(403, {**no, "error": no["said"]})
            if not os.path.isfile(os.path.join(root, paths.MARKER)):
                if os.path.isfile(root) or (os.path.isdir(root) and any(not n.startswith(".") for n in os.listdir(root))):
                    return self._json(400, {"error": f"{where} has files in it. Choose a new or empty folder for the project"})
                ok, out = cli("setup", root, "--no-kit", "--no-render", "--no-open")
                if not ok or not os.path.isfile(os.path.join(root, paths.MARKER)):
                    return self._json(500, {"error": out[-400:] or "the project wasn't made"})
            projects.note(root)
            url_, why = start_project(root)
            if not url_:
                return self._json(500, {"error": why})
            return self._json(200, {"url": url_, "name": projects.name_of(root), "root": root})
        if self.path == "/api/pick-folder":
            path = pick_folder(str(body.get("for") or "import"))
            if path is None:
                return self._json(501, {"error": "this machine has no folder picker Spliced knows: type the folder's path"})
            return self._json(200, {"path": path or None})
        if self.path == "/api/connect":
            # Connect your AI, as the Mac app's sheet does it: {agents: true} runs `agents install`; {apps: {id: true|false}}
            # adds this project to a chat app's tools or takes it out. Each is the command a person could run.
            steps = ([["agents", "install"]] if body.get("agents") else [])
            known = {a["id"]: a["connected"] for a in connect_status()["apps"]}
            for app, want in (body.get("apps") or {}).items() if isinstance(body.get("apps"), dict) else []:
                if app in known and bool(want) != known[app]:
                    steps.append(["connect", app] if want else ["connect", app, "--remove"])
            done = []
            for st in steps:
                ok, out = cli(*st, root=ROOT)
                done.append({"step": " ".join(st), "ok": ok, "said": out.splitlines()[-1] if out else ""})
            return self._json(200, {"ok": all(d["ok"] for d in done), "done": done, **connect_status()})
        if self.path == "/api/reveal":
            # Show a file of the repo in Finder ({path, how: "reveal" (select it) | "open" (default app) | "folder"})
            try:
                p = paths.resolve(str(body.get("path") or ""), main_ok=True)   # (a render this worktree sent to the main checkout)
            except ValueError:
                p = ""
            if not p or not os.path.exists(p):
                return self._json(404, {"error": "no such file in the repo"})
            how = body.get("how") or "reveal"
            target = os.path.dirname(p) if how == "folder" and os.path.isfile(p) else p
            cmd = (["open", "-R", target] if how == "reveal" else ["open", target]) if sys.platform == "darwin" else ["xdg-open", os.path.dirname(p) if how == "reveal" else target]
            try:
                __import__("subprocess").Popen(cmd)
            except OSError as e:
                return self._json(500, {"error": str(e)})
            return self._json(200, {"ok": True, "path": paths.rel(target)})
        if self.path == "/api/kit":   # the person's answer: {do: "update"} (npmkit.py, in a process of its own) or {do: "later"}
            if not person.clicked(self):
                return self._json(403, {"error": person.refusal(self, "Updating a project's packages is the person's own: in their own browser or in the app")})
            if body.get("do") == "later":
                npmkit.later()
            elif body.get("do") != "update":
                return self._json(400, {"error": "do: update or later"})
            elif npmkit.state()["kind"] in ("offer", "lock", "failed"):   # (not one that is running, or a project it leaves alone)
                npmkit.start("update")
            return self._json(200, npmkit.state())
        if self.path == "/api/focus":
            target = str(body.get("target") or "")
            if not target.startswith("#/"):
                return self._json(400, {"error": "target is an app route like #/boards/<name> or #/scene/<film>/<sNN>"})
            with LOCK:
                publish({"type": "focus", "target": target, "by": self._by(body, "claude"), "note": body.get("note", "")})
            return self._json(200, {"ok": True})
        if urlsplit(self.path).path == "/api/asks/decide":   # the person's answer to what an AI asked to delete: {yes, things: [{kind, name}], as the card showed them, client: the tab}
            if not person.clicked(self):
                return self._json(403, {"error": person.refusal(self, "Only the person answers this, in their own browser or in the app")})
            if not plugins.allows("delete"):
                return self._json(403, {"error": plugins.refused("delete")})
            shown = body.get("things")
            if not isinstance(shown, list) or not isinstance(body.get("yes"), bool):
                return self._json(400, {"error": "yes: true or false, and things: what the card showed"})
            by = self._by(None, "browser")
            with LOCK:
                paths.reload_folders()
                shown = {(str(x.get("kind")), str(x.get("name"))) for x in shown if isinstance(x, dict)}
                things = [(x["kind"], x["name"]) for x in asks.pending(STATE[0]) if (x["kind"], x["name"]) in shown]   # (both asked for and shown)
                done = asks.do_all(things, by, lambda: STATE[0], lambda ops: self._changed(ops, by, body.get("client"))) if body["yes"] else None
                asks.settle(things, body["yes"], by, done)
                kinds = {x["kind"] for x in done or [] if not x.get("error")}
                if "reference" in kinds:
                    library_changed()
                if "upload" in kinds:
                    KNOWN[0] = ts.known_scenes()
                    publish({"type": "uploads"})
                publish({"type": "asks", "deleted": [{"kind": x["kind"], "name": x["name"]} for x in done or [] if not x.get("error")]})
                return self._json(200, {"done": done or [], "asks": asks.pending(STATE[0])})
        tm = re.fullmatch(r"/api/trash/([\w.-]+)/restore", urlsplit(self.path).path)
        if tm:   # one thing out of the trash and back where it was (trash.restore)
            try:
                e, by = trash.entry(tm.group(1)), self._by(body, "browser")
                if e and e["kind"] in trash.SWAPPED:   # (never the state's, and the plug-in may hold a lock of its own around it: without LOCK)
                    r = trash.put_right(e["id"], None, None, by=by)
                    with LOCK:
                        publish({"type": "restored", "kind": r["kind"], "name": r["name"]})
                    return self._json(200, {**r, "trash": trash.listing()})
                with LOCK:
                    return self._json(200, {**self._restore(tm.group(1), by, body.get("client")), "trash": trash.listing()})
            except (KeyError, ValueError, OSError) as e:
                return self._json(400, {"error": str(e).strip("'\"")})
        if urlsplit(self.path).path == "/api/trash/empty":   # for good: the person's own click only, and only what they were shown
            ids = body.get("ids")
            if not isinstance(ids, list):
                return self._json(400, {"error": "ids: the entries to delete for good"})
            if not plugins.allows("delete"):
                return self._json(403, {"error": plugins.refused("delete")})
            if self._asked(*[("trash", str(i)) for i in ids]):
                return
            with LOCK:
                return self._json(200, {**trash.empty({str(i) for i in ids}), "trash": trash.listing()})
        rm = re.fullmatch(r"/api/references/([a-z0-9-]+)/restore", urlsplit(self.path).path)
        if rm:   # put back a film removed from the library (remove_reference.restore): open tabs reload with it
            try:
                r = remove_reference.restore(rm.group(1))
                with LOCK:
                    library_changed()
                return self._json(200, r)
            except (remove_reference.Refused, OSError) as e:
                return self._json(400, {"error": str(e)})
        if self.path == "/api/reload-library":
            with LOCK:
                KNOWN[0] = ts.known_scenes()
                publish({"type": "library"})
            return self._json(200, {"scenes": len(KNOWN[0])})
        if self._plugin_route("POST", urlsplit(self.path).path, body):
            return
        return self._json(404, {"error": "not found"})

    def do_DELETE(self):
        if not self._guard():
            return
        skm = re.fullmatch(r"/api/skill/([a-z0-9][a-z0-9-]{0,63})", urlsplit(self.path).path)
        if skm and self._asked(("skill", skm.group(1))):
            return
        if skm:   # a skill out of the project, to its trash (skillstore.remove; never one of Spliced's own)
            try:
                with LOCK:
                    r = skillstore.remove(ROOT, skm.group(1), by=self._by(None, "browser"))
                return self._json(200, {**r, "skills": skillstore.listing(ROOT)})
            except KeyError:
                return self._json(404, {"error": "There is no skill of that name here"})
            except skillstore.Refused as e:
                return self._json(400, {"error": str(e)})
        um = re.fullmatch(r"/api/uploads/(\w+)", urlsplit(self.path).path)
        if um and self._asked(("upload", um.group(1))):
            return
        if um:
            try:
                with LOCK:
                    it = uploads.remove(um.group(1), by=self._by(None, "browser"))
                return self._uploaded(it)
            except KeyError as e:
                return self._json(404, {"error": str(e).strip("'\"")})
            except ValueError as e:
                return self._json(400, {"error": str(e)})
        fm = re.fullmatch(r"/api/productions/([\w.-]+)", urlsplit(self.path).path)
        if fm and self._asked(("film", fm.group(1))):
            return
        if fm:   # a film moved to the trash (film.delete_film), and out of the boards, collections and moments
            try:
                with LOCK:
                    paths.reload_folders()
                    by = self._by(None, "browser")
                    r = film.delete_film(fm.group(1), STATE[0], by=by, person=person.clicked(self))
                    self._changed(r.pop("ops"), by, parse_qs(urlsplit(self.path).query).get("client", [None])[0])
                return self._json(200, r)
            except KeyError as e:
                return self._json(404, {"error": str(e).strip("'\"")})
            except ValueError as e:
                return self._json(400, {"error": str(e)})
            except OSError as e:
                return self._json(500, {"error": f"the film is in the trash, but the project's storyboards and collections couldn't be saved without it: {e.strerror or e}"})
        rm = re.fullmatch(r"/api/references/([a-z0-9-]+)", urlsplit(self.path).path)
        if rm and self._asked(("reference", rm.group(1))):
            return
        if rm:   # take a reference film out of the library, with all its scenes (remove_reference.remove; kept to restore)
            try:
                r = remove_reference.remove(rm.group(1), by=self._by(None, "browser"))
                with LOCK:
                    library_changed()
                return self._json(200, r)
            except remove_reference.Refused as e:
                return self._json(400, {"error": str(e)})
            except OSError as e:
                return self._json(500, {"error": f"the film couldn't be removed: {e}"})
        im = re.fullmatch(r"/api/imports/(\w+)", urlsplit(self.path).path)
        if im:
            try:
                importer.remove(im.group(1))
                return self._json(200, {"jobs": importer.jobs()})
            except ValueError as e:
                return self._json(400, {"error": str(e)})
        # (a pin's id, or a note that isn't a pin: scene:<beat>, words:<beat>, sound:<id>, film.HANDED)
        pm = re.fullmatch(r"/api/productions/([\w.-]+)/pins/([\w-]+|(?:scene|words|sound):[\w.:@-]+)", unquote(urlsplit(self.path).path))
        if not pm:
            return self._json(404, {"error": "not found"})
        try:
            with LOCK:
                if pm.group(2).startswith(film.HANDED):
                    film.drop_note(pm.group(1), pm.group(2))
                    return self._json(200, self._pins(pm.group(1)))
                film.update_pin(pm.group(1), pm.group(2), delete=True)
                return self._json(200, self._pins(pm.group(1)))
        except KeyError as e:
            return self._json(404, {"error": str(e).strip("'\"")})

    def do_PUT(self):
        if not self._guard():
            return
        return self._json(410, {"error": "whole-state saves are gone: send operations to POST /api/ops"})


PICK_PROMPTS = {"import": "Choose a folder of pictures, clips and films to bring in", "project": "Choose a new or empty folder for the project"}


def pick_folder(what):
    """Ask the person for a folder with the system's own picker: what a browser can't do, since a page is never told
    where a folder is. The path, "" when they cancel, None when this machine has no picker we know (the page then
    asks for the path in words). The prompt is one of ours, never the page's."""
    prompt = PICK_PROMPTS.get(what, PICK_PROMPTS["import"])
    stand = paths.env("PICKER")   # SPLICED_PICKER: a command that prints a path, for checks of this code
    if stand:
        cmd = shlex.split(stand)
    elif sys.platform == "darwin":
        cmd = ["osascript", "-e", "tell me to activate", "-e", f'POSIX path of (choose folder with prompt "{prompt}")']
    elif shutil.which("zenity"):
        cmd = ["zenity", "--file-selection", "--directory", f"--title={prompt}"]
    elif shutil.which("kdialog"):
        cmd = ["kdialog", "--getexistingdirectory", os.path.expanduser("~"), "--title", prompt]
    else:
        return None
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=900)
    except (OSError, subprocess.SubprocessError):
        return None
    path = r.stdout.strip()
    return (path.rstrip("/") or "/") if r.returncode == 0 and path else ""


def cli(*args, root=None, timeout=300, env=None, pass_fds=()):
    """Run a `spliced` command on a project as its own process, as the Mac app does: (ok, what it printed). env adds to
    the environment it runs in."""
    env = {**{k: v for k, v in os.environ.items() if k not in ("SPLICED_RESTARTED", "SPLICED_PORT", "SPLICED_PARENT_PID", "SPLICED_FOLDER", "SPLICED_PROJECT", "SPLICED_LOCAL_KEY")}, "SPLICED_STARTED_BY": "app", **(env or {})}
    try:
        r = subprocess.run([sys.executable, paths.tool("cli"), *(["--project", root] if root else []), *args], env=env, capture_output=True, text=True, timeout=timeout, pass_fds=pass_fds)
    except (OSError, subprocess.SubprocessError) as e:
        return False, str(e)
    return r.returncode == 0, (r.stdout + r.stderr).strip()


def start_project(root):
    """Start another project's app if it isn't running, as `spliced open --background` does: (its address, or None; why not)."""
    live = projects.running(root)
    if live:
        return live["url"], ""
    ok, out = cli("open", "--background", "--no-open", root=root, timeout=150)
    live = projects.running(root)
    return (live["url"], "") if live else (None, out[-400:] or "it didn't start")


def connect_status():
    """What the Connect your AI sheet shows: the agents that open the folder (are the skills in?), and each chat app on this machine."""
    skills = skillset.status(ROOT)
    return {"project": paths.NAME, "agents": bool(skills) and all(s in ("current", "edited") for s in skills.values()),
            "apps": [{"id": a["id"], "name": a["name"], "connected": a["connected"]} for a in connect.status() if a["present"]],
            "worktree": bool(paths.main_checkout())}


class Server(handoff.Server, socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True
    allow_reuse_address = True
    # A page asks for some twenty files at once, each on its own connection. The default queue holds five: on a busy
    # machine the rest were refused, and the app came up without half its scripts.
    request_queue_size = 128


def watch_uploads():
    """uploads.json changed (an analysis landed, uploads.py from the chat, a git pull): tell the tabs."""
    def stamp():   # 0 while there is no index yet: its first appearance is a change too (a new project's first uploads)
        try:
            return os.path.getmtime(uploads.INDEX)
        except OSError:
            return 0

    last = stamp()
    while True:
        time.sleep(1.5)
        m = stamp()
        if m != last:
            with LOCK:
                lost = trash.notice("uploads", uploads.INDEX)
                if lost:
                    publish({"type": "kept", "title": lost["title"], "id": lost["id"]})
                KNOWN[0] = ts.known_scenes()
                publish({"type": "uploads"})
        last = m


def send_usage():
    """Send the usage queue now and then, when the person shares usage (analytics.py). Offline, it waits."""
    common = {"version": paths.VERSION, "install": updates.kind(), "engine": paths.ENGINE}
    while True:
        time.sleep(45)
        try:
            analytics.flush(common, project_config=paths.CONFIG)
            analytics.trim()
        except Exception:   # noqa: BLE001  (never a reason for the server to stop)
            pass


def watch_asks():
    """A delete somebody asked for from a command (asks.py): tell the tabs, so the card shows."""
    last = asks.stamp()
    while True:
        time.sleep(1)
        now = asks.stamp()
        if now != last:
            last = now
            with LOCK:
                publish({"type": "asks"})


def watch_kit():
    """The packages Remotion films render with: a step of an install or an update, or a package.json or lock that git brought."""
    files, last = [npmkit.JOB, npmkit.LOCK, npmkit.PACKAGE, npmkit.ASKED], None
    while True:
        now = _mtimes(files)
        if last is not None and now != last:
            with LOCK:
                publish({"type": "kit"})
        last = now
        time.sleep(1)


def unread():
    """The person's own lists that are there and can't be read, by path: the app shows without them and never saves over one
    (paths.to_change), and says so for as long as it is so."""
    out = []
    for p in (paths.state_file(), uploads.INDEX):
        try:
            paths.to_change(p)
        except paths.Unreadable:
            out.append(paths.rel(p))
            paths.odd(paths.rel(p), "it can't be read, so the app shows without what is in it, and the file stays as it is")
    return out


UNREAD = [unread()]


LEADS = [""]   # what leads out of this project and is left alone, where links may not (paths.leading_out)


def look_for_links():
    """Said once as the app opens: in its log, and in each tab. On the side: it looks through every folder of the project."""
    import bounds
    said = bounds.told(paths.leading_out(), 3)
    if said:
        print(f"Spliced: {said}. Spliced keeps to what is in the project, so it leaves that alone", flush=True)
        with LOCK:
            LEADS[0] = said
            publish({"type": "leads", "said": said})


def watch_unread():
    """Tell the tabs when one of those lists can't be read any more, or can again."""
    last = None
    while True:
        time.sleep(1.5)
        now = _mtimes([ts.STATE, paths.STATE_OLD, uploads.INDEX])
        if now != last:
            last, files = now, unread()
            if files != UNREAD[0]:
                with LOCK:
                    UNREAD[0] = files
                    publish({"type": "unread", "files": files})


def watch_file():
    """Pick up edits made to state.json while the server runs (e.g. board.py with the server down, or a git pull). Storyboards
    and collections an edit took out are kept in the trash (trash.notice)."""
    last = os.path.getmtime(ts.STATE) if os.path.exists(ts.STATE) else 0
    while True:
        time.sleep(1.5)
        try:
            m = os.path.getmtime(ts.STATE)
        except FileNotFoundError:
            continue
        if m != last:
            if ts.unreadable():   # half written, or with a merge's marks in it: what the app has stays until it is whole
                continue
            last = m
            with LOCK:
                lost = trash.notice("boards", ts.STATE)
                if lost:
                    publish({"type": "kept", "title": lost["title"], "id": lost["id"]})
                disk = ts.load()
                if disk.get("rev", 0) != STATE[0].get("rev", 0) or disk != STATE[0]:
                    STATE[0] = disk
                    publish({"type": "state", "rev": disk["rev"], "by": "file", "client": None, "summary": "state.json changed on disk"})


def watch_family():
    """Tell open tabs when another checkout of the project (a git worktree, the main checkout) changes its boards,
    profiles or films, so what they list under In other workspaces stays current. Looks every few seconds."""
    def stamp():
        out = []
        for c in paths.checkouts():
            for p in (paths.in_checkout(c, ts.STATE), paths.in_checkout(c, paths.PROFILE_DIR), paths.in_checkout(c, os.path.join(paths.REMOTION, "src", "films"))):
                try:
                    st = os.stat(p)
                    out.append((p, st.st_mtime))
                    if os.path.isdir(p):   # a profile's or film's own folder changes without its parent's mtime moving
                        out += [(e.path, e.stat().st_mtime) for e in os.scandir(p) if e.is_dir()]
                except OSError:
                    pass
        return out
    last = stamp()
    while True:
        time.sleep(3)
        try:
            m = stamp()
        except Exception:   # never let the watcher die
            continue
        if m != last:
            last = m
            with LOCK:
                publish({"type": "family"})


# ---------- live code: the server restarts itself when its Python changes, tabs reload when the app changes ----------
WEB_DIR = paths.WEB
HTTPD = [None]


def _web_files():
    try:
        return sorted(os.path.join(WEB_DIR, f) for f in os.listdir(WEB_DIR) if f.endswith((".js", ".css", ".html")))
    except FileNotFoundError:
        return []


def _stamp(paths):
    import hashlib
    return hashlib.sha1(json.dumps(sorted((os.path.basename(k), v) for k, v in _mtimes(paths).items())).encode()).hexdigest()[:10]


DATA_JS = paths.LIBRARY_JSON  # the library index: when it changes, open tabs reload
CODE = {"web": _stamp(_web_files()), "data": _stamp([DATA_JS]), "error": ""}


def _library_films():
    """The films' slugs in the library index as it is on disk (None when it can't be read)."""
    try:
        return {x.get("slug") for x in paths.read_json(DATA_JS).get("films", []) if isinstance(x, dict)}
    except (OSError, ValueError, AttributeError):
        return None


LIB_FILMS = [_library_films()]


def library_changed():
    """The library index changed: tell open tabs. When films only went (a film removed from the library), they take
    those films' scenes out where they stand, with no reload; anything else and they reload. Call with LOCK held."""
    data, now = _stamp([DATA_JS]), _library_films()
    was, LIB_FILMS[0] = LIB_FILMS[0], now
    KNOWN[0] = ts.known_scenes()
    film._LIB = None   # (film.library() keeps the scenes it read: missing references are judged on the new library)
    CODE["data"] = data
    gone = sorted(was - now) if was is not None and now is not None and now < was else []
    publish({"type": "library", "data": data, **({"removed": gone} if gone else {})})


def library_is_stale():
    """True when the library index is missing, older than a breakdown, STYLES.md or TAXONOMY.md, or from before its
    films were held to their shape (paths.LIBRARY_FORMAT)."""
    try:
        built = os.path.getmtime(DATA_JS)
        if paths.read_json(DATA_JS).get("format") != paths.LIBRARY_FORMAT:
            return True
    except (OSError, ValueError, AttributeError):
        return True
    src = [paths.STYLES, paths.TAXONOMY]
    if os.path.isdir(paths.REFS):
        src += [os.path.join(paths.REFS, d, "breakdown.json") for d in os.listdir(paths.REFS)]
    return any(os.path.exists(p) and os.path.getmtime(p) > built for p in src)


def running():
    """The server already serving this project, from .cache/server.json, if it is still up and still ours."""
    try:
        info = paths.read_json(paths.SERVER_FILE)
        if int(info["pid"]) == os.getpid():
            return None
        os.kill(int(info["pid"]), 0)
        req = urllib.request.Request(f"http://127.0.0.1:{int(info['port'])}/api/info", headers=hosted.local_headers(info))   # (hosted: the per-run key)
        with urllib.request.urlopen(req, timeout=1.5) as r:
            return info if os.path.realpath(str(json.load(r).get("root") or "")) == os.path.realpath(ROOT) else None
    except (OSError, ValueError, KeyError, TypeError):
        return None


def announce(port, url):
    """Say where this project is served, so its command line (spliced board) and the Mac app find it on any port."""
    os.makedirs(paths.CACHE, exist_ok=True)
    info = {"port": port, "url": url, "pid": os.getpid(), "root": ROOT, "preview": PREVIEW[0].server_port if PREVIEW[0] else None}
    if LOCAL_KEY[0]:   # hosted: what the engine's own processes show the server (hosted.local_headers)
        info["local_key"] = LOCAL_KEY[0]
    with paths.writing(paths.SERVER_FILE, private=True) as f:   # owner only, from the first byte
        json.dump(info, f)

    def gone():
        try:
            if paths.read_json(paths.SERVER_FILE).get("pid") == os.getpid():
                os.remove(paths.SERVER_FILE)
        except (OSError, ValueError):
            pass
    atexit.register(gone)

    def stopped(*_):   # the Mac app and `open --stop` stop us with SIGTERM: out of serve(), then handoff.leave()
        handoff.deaf()
        sys.exit(0)
    signal.signal(signal.SIGTERM, stopped)
    if signal.getsignal(signal.SIGINT) is signal.default_int_handler:   # Ctrl+C, unless whoever started us keeps it from us
        signal.signal(signal.SIGINT, stopped)
    if hasattr(signal, "pthread_sigmask"):   # a stop that came while restart() was replacing us waited for this: it lands now
        signal.pthread_sigmask(signal.SIG_UNBLOCK, {signal.SIGTERM})
    parent = paths.env("PARENT_PID")
    if parent and parent.isdigit():   # started by the Mac app: if it goes away without stopping us (a crash), go too

        def orphaned():
            while True:
                time.sleep(2)
                try:
                    os.kill(int(parent), 0)
                except ProcessLookupError:
                    os.kill(os.getpid(), signal.SIGTERM)
                    return
                except OSError:
                    pass
        threading.Thread(target=orphaned, daemon=True).start()


def restart():
    """Replace this process with a fresh one on the same port and arguments. The requests in hand are answered first,
    and the ports stay open across it, so a tab's request waits for the new process instead of being refused
    (handoff.py); the open tabs' event streams reconnect on their own."""
    print("Spliced: code changed, restarting", flush=True)
    handoff.settle(say=lambda s: print(s, flush=True))
    os.environ["SPLICED_RESTARTED"] = "1"
    if HTTPD[0]:
        os.environ["SPLICED_PORT"] = str(HTTPD[0].server_address[1])   # come back on the port the tabs are on
        handoff.pass_on(HTTPD[0], "SPLICED_LISTEN_FD")
    if LOCAL_KEY[0]:   # hosted: the same key, so a command that read .cache/server.json still gets in
        os.environ["SPLICED_LOCAL_KEY"] = LOCAL_KEY[0]
    if PREVIEW[0]:   # and the film previews where the tabs' frames are
        os.environ["SPLICED_PREVIEW_PORT"], os.environ["SPLICED_PREVIEW_TOKEN"] = str(PREVIEW[0].server_port), PREVIEW[0].token
        handoff.pass_on(PREVIEW[0], "SPLICED_PREVIEW_FD")
    sys.stdout.flush(); sys.stderr.flush()
    # A SIGTERM while the new process starts would kill it before it can tidy up, leaving .cache/server.json behind
    # under its (unchanged) pid. Held back across the exec instead, and let in by announce() once the handler is set.
    if hasattr(signal, "pthread_sigmask"):
        signal.pthread_sigmask(signal.SIG_BLOCK, {signal.SIGTERM})
    handoff.GOING.acquire()   # (stopping already: wait here for the end, so a server that was asked to stop never comes back)
    try:
        os.execv(sys.executable, [sys.executable, os.path.abspath(__file__)] + sys.argv[1:])
    except OSError:
        handoff.GOING.release()   # (it didn't happen: this process goes on)
        raise


FIRST_PORT, PORTS = 8765, 40          # where a project's app is served when nothing says otherwise, and how far to look
PORT_FILE = os.path.join(paths.CACHE, "port")


def port_free(port):
    """Nothing answers on this port and it can be bound: free for us."""
    try:
        with socket.create_connection(("127.0.0.1", port), timeout=0.25):   # (hosted on every address: 127.0.0.1 answers too)
            return False   # something is listening (on this address or on every address)
    except OSError:
        pass
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as t:
            # as the server itself binds: a port just let go (this project stopped a moment ago) counts as free,
            # so a quick stop and start comes back on the same port and the page keeps what it remembers
            t.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            t.bind((hosted.host(), port))
        return True
    except OSError:
        return False


def pick_port():
    """This project's port: the one it had last time if it is free, else the first free one from 8765 up. Another
    project open at the same time, or another program on 8765, no longer stops this one from starting. Always one of
    FIRST_PORT's PORTS (the Mac app's too), so what must keep away from the app knows where it can be before it starts;
    only a port named with --port is anywhere else."""
    try:
        last = int(paths.read_text(PORT_FILE).strip())
    except (OSError, ValueError):
        last = None
    for port in ([last] if last and FIRST_PORT <= last < FIRST_PORT + PORTS else []) + list(range(FIRST_PORT, FIRST_PORT + PORTS)):
        if port_free(port):
            if port != last:
                try:
                    os.makedirs(paths.CACHE, exist_ok=True)
                    with paths.writing(PORT_FILE) as f:
                        f.write(str(port))
                except OSError:
                    pass
            return port
    sys.exit(f"Spliced: no free port between {FIRST_PORT} and {FIRST_PORT + PORTS - 1}. Name one: {paths.CLI} open --port <number>")


def background(args):
    """`spliced open --background`: start the server as its own process, wait until it answers, say where, return."""
    live = running()
    if live:
        print(f"Spliced: already running for this project at {live['url']}", flush=True)
        return 0
    os.makedirs(paths.CACHE, exist_ok=True)
    log = os.path.join(paths.CACHE, "server.log")
    with paths.adding(log, "ab") as out:
        p = subprocess.Popen([sys.executable, os.path.abspath(__file__), *args], stdout=out, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, start_new_session=True)
    for _ in range(300):   # up to a minute: a big library's index is built before the server answers
        time.sleep(0.2)
        live = running()
        if live or p.poll() is not None:
            break
    if not live:
        try:
            with open(log, errors="replace") as f:
                tail = "".join(f.readlines()[-8:]).strip()
        except OSError:
            tail = ""
        print(f"Spliced: the app didn't start.{chr(10) + tail if tail else ''}\nThe whole log: {log}", file=sys.stderr)
        return 1
    print(f"Spliced: {live['url']}  (serving {ROOT} in the background; stop it with: {paths.CLI} open --stop)", flush=True)
    import bounds
    away = bounds.told(paths.leading_out())
    if away:
        print(f"Spliced: {away}. Spliced keeps to what is in the project, so it leaves that alone", flush=True)
    return 0


def stop():
    """`spliced open --stop`: ask this project's server to go, and wait until it has."""
    live = running()
    if not live:
        print("Spliced: the app isn't running for this project")
        return 0
    try:
        os.kill(int(live["pid"]), signal.SIGTERM)
    except OSError as e:
        print(f"Spliced: couldn't stop it ({e})", file=sys.stderr)
        return 1
    for _ in range(50):
        time.sleep(0.1)
        if not running():
            break
    print(f"Spliced: stopped the app that was at {live['url']}")
    return 0


def refresh_skills():
    """Bring the project's copies of Spliced's skills up to date when the app starts (Spliced may have been updated
    since). Only skills the project already has, and only files that are still as Spliced left them: one a person
    changed is theirs and stays (skillset.py). The film kit is left for the person to update, since it can change how
    a film in production moves."""
    try:
        if skillset.unreadable(ROOT):
            print("Spliced: .claude/skills/.spliced.json can't be read, so this project's skills stay as they are", flush=True)
        done, _ = skillset.install(ROOT, asked=False)
        import cli as commands
        if commands.keys_md(ROOT):   # (own keys are off here: AGENTS.md stops saying where to add one)
            print("Spliced: this project's AGENTS.md no longer asks for service keys", flush=True)
    except OSError:
        return
    for name in sorted({rel.split("/", 1)[0] for rel, what in done if what in ("new", "updated")}):
        print(f"Spliced: this project's {name} skill is now the one from Spliced {paths.VERSION}", flush=True)


def watch_code():
    """Keep the code watcher alive: a surprise in it must never stop the server noticing new code."""
    while True:
        try:
            _watch_code()
        except Exception as e:  # noqa: BLE001
            print(f"Spliced: code watcher hiccup ({e}), carrying on", flush=True)
            time.sleep(2)


def _watch_code():
    """Python changed: compile it, then restart (or keep the old code and say so). App files changed: tell the tabs."""
    watched = PY_FILES + [CONFIG_FILE]
    py = {**PY_AT_START, **CONFIG_AT_START}
    while True:
        time.sleep(1.0)
        now = _mtimes(watched)
        if now != py:
            time.sleep(1.0)  # debounce: let an editor or a git pull finish writing
            while _mtimes(watched) != now:
                now = _mtimes(watched)
                time.sleep(1.0)
            py = now
            errs = []
            for p in PY_FILES:
                try:
                    with open(p, encoding="utf-8") as f:
                        compile(f.read(), p, "exec")
                except (SyntaxError, ValueError, OSError) as e:
                    errs.append(f"{os.path.relpath(p, ROOT)}: {type(e).__name__}: {e}")
            if errs:
                print("Spliced: the new code has an error, still running the old version:\n  " + "\n  ".join(errs), flush=True)
                with LOCK:
                    CODE["error"] = "; ".join(errs)
                    publish({"type": "code-error", "error": CODE["error"]})
                continue
            with LOCK:
                publish({"type": "restart"})
            time.sleep(0.4)  # let the event reach the tabs
            restart()
        web, data = _stamp(_web_files()), _stamp([DATA_JS])
        if web != CODE["web"] or data != CODE["data"]:
            time.sleep(0.6)
            web, data = _stamp(_web_files()), _stamp([DATA_JS])
            with LOCK:
                if data != CODE["data"]:
                    library_changed()
                if web != CODE["web"]:
                    publish({"type": "code", "web": web})
                CODE["web"], CODE["data"] = web, data


def serve(a):
    """Serve this project until told to stop. The threads started here are still running when it returns or exits, so the
    process ends with handoff.leave()."""
    restarted = paths.env("RESTARTED") == "1"
    plugins.prepare()   # (started without the command line, as the tests do: what plug-ins bring, for what the server runs)
    plugins.warn()      # a plug-in that couldn't be loaded, in one sentence
    if library_is_stale():  # a fresh clone, a pull that brought breakdowns, or a breakdown edited while we were down
        print("Spliced: building the library index...", flush=True)
        r = subprocess.run(**starts.uv(paths.tool("build_library"), "--index-only", root=ROOT), capture_output=True, text=True)
        if not os.path.exists(DATA_JS):
            sys.exit("Spliced: couldn't build the library index (spliced library):\n" + (r.stdout + r.stderr).strip()[-1500:])
        if r.returncode:
            print(f"Spliced: some films have problems and are left out until fixed ({paths.CLI} library --check):\n  "
                  + "\n  ".join((r.stdout + r.stderr).strip().splitlines()[:12]), flush=True)
        CODE["data"] = _stamp([DATA_JS])
        LIB_FILMS[0] = _library_films()
    threading.Thread(target=paths.sweep, args=(paths.ROOT,), daemon=True).start()   # what killed runs left, days ago
    threading.Thread(target=importer.sweep, daemon=True).start()   # what a cancelled import left running
    trash.notice("boards", ts.STATE)   # (what an edit took out of them while the app was closed)
    trash.notice("uploads", uploads.INDEX)
    if not os.path.exists(ts.STATE):
        try:
            ts.save(STATE[0])
        except (paths.Unreadable, paths.LeadsOut) as e:   # (the boards are still where an older Spliced kept them)
            print(f"Spliced: {e}", file=sys.stderr, flush=True)
    if not restarted and not running():   # a fresh clone or worktree: its films can't render until remotion/ has its packages
        npmkit.on_open()
    threading.Thread(target=watch_file, daemon=True).start()
    threading.Thread(target=watch_unread, daemon=True).start()
    if not plugins.links_out():
        threading.Thread(target=look_for_links, daemon=True).start()
    threading.Thread(target=watch_kit, daemon=True).start()
    threading.Thread(target=watch_family, daemon=True).start()
    threading.Thread(target=watch_uploads, daemon=True).start()
    threading.Thread(target=watch_asks, daemon=True).start()
    threading.Thread(target=watch_code, daemon=True).start()
    threading.Thread(target=send_usage, daemon=True).start()
    os.environ.pop("SPLICED_STARTED_BY", None)   # (it was said of the command that opened the app, not of what starts from here)
    if hosted.on():   # served to a team from elsewhere (hosted.py): no browser is opened here, and requests are signed
        a = a + ["--no-open"]
        LOCAL_KEY[0] = (paths.env("LOCAL_KEY") if restarted else None) or secrets.token_urlsafe(32)
        os.environ.pop("SPLICED_LOCAL_KEY", None)
        if len(plugins.verifiers()) != 1:
            print("Spliced: hosted mode is on, but " + ("no plug-in verifies requests" if not plugins.verifiers() else "more than one plug-in verifies requests")
                  + ": every request will be refused.", file=sys.stderr, flush=True)
    live = running()
    if live and not restarted:   # this project is already served (the Mac app, another terminal): use that one
        print(f"Spliced: already running for this project at {live['url']}", flush=True)
        if "--no-open" not in a:
            webbrowser.open(live["url"])
        sys.exit(0)
    # the port: the one asked for, the one a restart came from, or this project's own (the last it had, else a free one)
    named = int(a[a.index("--port") + 1]) if "--port" in a and a.index("--port") + 1 < len(a) and a[a.index("--port") + 1].isdigit() else None
    # (hosted: SPLICED_PORT from the first start, the port the host forwards)
    port = named or (int(paths.env("PORT")) if restarted and str(paths.env("PORT") or "").isdigit() else None) or hosted.port("PORT") or pick_port()
    url = (hosted.public_url() + "app/") if hosted.public_url() else f"http://localhost:{port}/app/"
    for tries in range(40):  # after a self-restart the old socket can take a moment to let go
        try:
            httpd = handoff.adopt(Server, (hosted.host(), port), Handler, "SPLICED_LISTEN_FD")   # (after a restart: the same socket)
            break
        except OSError:
            if restarted and tries < 39:
                time.sleep(0.25)
                continue
            sys.exit(f"Spliced: port {port} is already in use, by another program or another project's Spliced.\n"
                     + (f"Leave out --port and Spliced picks a free one: {paths.CLI} open" if named else f"Name another: {paths.CLI} open --port <number>"))
    refresh_skills()
    HTTPD[0] = httpd
    # the film preview's own origin: HyperFrames films run there, never beside /api/ (preview.py)
    PREVIEW[0] = preview.start(port, int(paths.env("PREVIEW_PORT")) if restarted and str(paths.env("PREVIEW_PORT") or "").isdigit() else hosted.port("PREVIEW_PORT") or 0,
                               paths.env("PREVIEW_TOKEN") if restarted else None)
    announce(port, url)
    projects.note(ROOT)   # so another project's app can offer this one (the sidebar's menu of projects)
    with httpd:
        print(f"Spliced: {url}  (serving {ROOT}; {'restarted with new code' if restarted else 'Ctrl+C to stop'})", flush=True)
        if "--no-open" not in a and not restarted:
            threading.Timer(0.4, lambda: webbrowser.open(url)).start()
        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    a = sys.argv[1:]
    if "--stop" in a:
        sys.exit(stop())
    if "--background" in a:
        sys.exit(background([x for x in a if x != "--background"]))
    code = 0
    try:
        serve(a)
    except SystemExit as e:
        code = e.code if isinstance(e.code, int) else 1 if e.code else 0
        if code and not isinstance(e.code, int):
            print(e.code, file=sys.stderr, flush=True)
    except KeyboardInterrupt:   # (Ctrl+C before it served)
        code = 130
    except BaseException:  # noqa: BLE001
        traceback.print_exc()
        code = 1
    handoff.leave(code, LOCK)
