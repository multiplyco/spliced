"""The film preview's own origin: a second, read-only server for HyperFrames films.

A HyperFrames film is a web page an agent wrote, scripts and all. Shown on the app's own origin it could call /api/
(change boards, read keys' names, start a render) as if it were the app. So the app never serves a film's page: this
server does, on another port of 127.0.0.1, and it serves nothing else.

  - Only GET and HEAD, only with Host 127.0.0.1 or localhost on its own port (so no web page reaches it through a
    domain that points at this machine), and only under a secret first segment (/<token>/videos/<slug>/index.html)
    that only the app's own page learns (/api/boot.js, which another site's page can't read). A sandboxed page sends
    no Referer, so the address itself is the key: another site's page can't guess it to embed or read a film.
  - Only files paths.preview_file allows: inside one film's folder, a file a page uses, no dot name, not its renders.
    No /api/, no spliced.json, no .env, no film.json or review notes, nothing of the library.
  - Every answer is sandboxed by its Content-Security-Policy (no origin of its own, so no cookies or storage), may
    only be framed by the app, may connect only to this server (a 3D scene's model and pictures, read with
    Access-Control-Allow-Origin: null since the page has no origin) and loads scripts only from itself and the exact
    GSAP and three.js folders the compiled films pin on the CDN. Build frames it with sandbox="allow-scripts" as well.
  - A film's index.html gets Spliced's small player (preview.js) first in its <head>, and copies of its
    hand-written sub-compositions, so the page can be seeked without fetching anything.

The app's server (toolbox.py) starts it beside itself and writes its port into .cache/server.json ("preview").
Hosted (hosted.py), it binds SPLICED_PREVIEW_HOST on SPLICED_PREVIEW_PORT, the page reaches it at SPLICED_PREVIEW_URL
(another origin than the app's), only the app at SPLICED_PUBLIC_URL may frame it, and the Host check is replaced by
the plug-in's verifier (plugins.verify, told the request is the preview's). Without both addresses it doesn't start.
Standard library only.
"""
import http.server, json, os, re, secrets, socketserver, sys, threading
from urllib.parse import unquote, urlsplit

import paths
import handoff
import hosted
import plugins

PLAYER = os.path.join(os.path.dirname(os.path.abspath(__file__)), "preview.js")
PLAYER_URL = "__spliced/player.js"   # under the token, like everything served
NAMES = ("127.0.0.1", "localhost")
TYPES = {".html": "text/html; charset=utf-8", ".htm": "text/html; charset=utf-8", ".css": "text/css; charset=utf-8",
         ".js": "text/javascript; charset=utf-8", ".mjs": "text/javascript; charset=utf-8", ".svg": "image/svg+xml",
         ".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".webp": "image/webp", ".avif": "image/avif",
         ".gif": "image/gif", ".mp4": "video/mp4", ".m4v": "video/mp4", ".mov": "video/quicktime", ".webm": "video/webm",
         ".mp3": "audio/mpeg", ".wav": "audio/wav", ".m4a": "audio/mp4", ".aac": "audio/aac", ".ogg": "audio/ogg",
         ".woff": "font/woff", ".woff2": "font/woff2", ".ttf": "font/ttf", ".otf": "font/otf", ".vtt": "text/vtt; charset=utf-8",
         ".glb": "model/gltf-binary"}
CDN_SCRIPTS = "https://cdn.jsdelivr.net/npm/gsap@3.14.2/"   # GSAP at the version the compiler pins (hf.GSAP), and its plugins
CDN_THREE = "https://cdn.jsdelivr.net/npm/three@0.187.0/"   # three.js for 3D scenes, the version the compiler pins (hf.THREE_CDN)
# What a film's page reads with fetch, a CORS <img> or a module import: a 3D scene's model, an SVG made solid, a picture
# on a screen, and the film kit's modules (kit/3d.js). The page has no origin of its own, so its own files are
# cross-origin to it; these are answered to it (Origin: null), behind the secret.
READ_3D = (".glb", ".svg", ".png", ".jpg", ".jpeg", ".webp", ".js", ".mjs")
FONT_CSS, FONT_FILES = "https://fonts.googleapis.com", "https://fonts.gstatic.com"   # a profile's Google Fonts


def policy(app_port):
    """The Content-Security-Policy every answer carries."""
    app = " ".join(f"http://{n}:{app_port}" for n in NAMES) if app_port else "'none'"
    if hosted.on():   # only the app's public page may frame a film (hosted.public_url)
        app = hosted.origin(hosted.public_url()) or "'none'"
    return "; ".join([
        "sandbox allow-scripts", "default-src 'none'", f"script-src 'self' 'unsafe-inline' {CDN_SCRIPTS} {CDN_THREE}",
        f"style-src 'self' 'unsafe-inline' {FONT_CSS}", f"font-src 'self' data: {FONT_FILES}", "img-src 'self' data: blob:",
        # connect: only this preview server (a 3D scene's model and pictures) and blob: (textures inside a model): never
        # the app (another port), never off this machine
        "media-src 'self' data: blob:", "connect-src 'self' blob:", "frame-src 'none'", "worker-src 'none'", "object-src 'none'",
        "base-uri 'none'", "form-action 'none'", f"frame-ancestors {app}"])


SRC_ATTR = re.compile(r"""data-composition-src\s*=\s*["']([^"']+)["']""")


def page(path, token):
    """A film's page as the preview serves it: the player first in <head>, and a copy of each sub-composition it
    names (and those name, a few levels down), held to the same file rule, so the page never has to fetch."""
    path = os.path.realpath(path)
    if not path.startswith(os.path.realpath(paths.ROOT) + os.sep):
        raise FileNotFoundError(path)
    with open(path, encoding="utf-8", errors="replace") as f:
        html = f.read()
    film = paths.film_dir_of(path)
    copies, todo, seen = {}, [html], set()
    for _ in range(5):
        found = [s for text in todo for s in SRC_ATTR.findall(text) if s not in seen]
        todo = []
        for src in found:
            seen.add(src)
            p = paths.preview_file(paths.rel(os.path.join(film, src))) if film and not src.startswith(("/", "http:", "https:", "//")) else None
            p = os.path.realpath(p) if p else None
            if p and p.startswith(os.path.realpath(paths.ROOT) + os.sep) and p.endswith((".html", ".htm")) and paths.film_dir_of(p) == film:
                with open(p, encoding="utf-8", errors="replace") as f:
                    copies[src] = f.read()
                todo.append(copies[src])
    tag = f'<script src="/{token}/{PLAYER_URL}"></script>'
    m = re.search(r"<head\b[^>]*>", html, re.I)
    html = html[:m.end()] + tag + html[m.end():] if m else tag + html
    if copies:   # a JavaScript value the player reads, never page text: "<" written as \u003c so nothing can close the script
        blob = json.dumps(copies, ensure_ascii=True).replace("<", "\\u003c")
        tail = f'<script>window.__splicedCompositions = {blob};</script>'
        i = html.lower().rfind("</body>")
        html = html[:i] + tail + html[i:] if i >= 0 else html + tail
    return html.encode("utf-8")


class Handler(handoff.Handler, http.server.BaseHTTPRequestHandler):
    server_version = "SplicedPreview"
    sys_version = ""

    def log_message(self, fmt, *args):  # quiet, except errors
        if args and str(args[1])[:1] in "5":
            super().log_message(fmt, *args)

    def _allowed(self):
        """Host must be this port on this machine (so a domain pointed at 127.0.0.1 gets nothing). Hosted, the
        plug-in's verifier decides instead (plugins.verify), told the request is the preview's."""
        if hosted.on():
            return bool(plugins.verify(hosted.request("preview", self)))
        return (self.headers.get("Host") or "").strip().lower() in {f"{n}:{self.server.server_port}" for n in NAMES}

    def _refuse(self, code, why):
        body = why.encode()
        self.send_response(code)
        self._headers("text/plain; charset=utf-8", len(body))
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def _headers(self, kind, length):
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(length))
        self.send_header("Content-Security-Policy", policy(self.server.app_port))
        # The sandboxed page has no origin of its own, so its own files are cross-origin to it: same-site would block
        # them. The secret in the address is what keeps another site from loading them.
        self.send_header("Cross-Origin-Resource-Policy", "cross-origin")
        self.send_header("Cross-Origin-Opener-Policy", "same-origin")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")   # the address holds the secret: never sent on to the CDN
        self.send_header("Cache-Control", "no-store")

    def do_GET(self):
        if not self._allowed():
            return self._refuse(403, "The film preview only answers Spliced's own page")
        token, _, path = unquote(urlsplit(self.path).path).lstrip("/").partition("/")
        if not secrets.compare_digest(token.encode(), self.server.token.encode()):
            return self._refuse(404, "Not a file of a film")
        if path == PLAYER_URL:
            with open(PLAYER, "rb") as f:
                body = f.read()
            kind = TYPES[".js"]
        else:
            f = paths.preview_file(path)
            f = os.path.realpath(f) if f else None
            if not f or not f.startswith(os.path.realpath(paths.ROOT) + os.sep):
                return self._refuse(404, "Not a file of a film")
            ext = os.path.splitext(f)[1].lower()
            kind = TYPES.get(ext, "application/octet-stream")
            if ext in (".html", ".htm"):
                body = page(f, self.server.token)
            else:
                return self._file(f, kind)
        self.send_response(200)
        self._headers(kind, len(body))
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    do_HEAD = do_GET

    def _file(self, f, kind):
        """A picture, clip, sound, font, style or script: with byte ranges, so a <video> can seek."""
        f = os.path.realpath(f)
        if not f.startswith(os.path.realpath(paths.ROOT) + os.sep):
            return self._refuse(404, "Not a file of a film")
        size = os.path.getsize(f)
        a, b, code = 0, size - 1, 200
        m = re.fullmatch(r"bytes=(\d*)-(\d*)", (self.headers.get("Range") or "").strip())
        if m and size and (m.group(1) or m.group(2)):
            a, b = (int(m.group(1)), min(int(m.group(2) or size - 1), size - 1)) if m.group(1) else (max(0, size - int(m.group(2))), size - 1)
            if a > b:
                self.send_response(416); self.send_header("Content-Range", f"bytes */{size}"); self.send_header("Content-Length", "0"); self.end_headers()
                return
            code = 206
        self.send_response(code)
        self._headers(kind, b - a + 1)
        self.send_header("Accept-Ranges", "bytes")
        if f.lower().endswith(READ_3D) and self.headers.get("Origin") == "null":   # the film's own sandboxed page reading it
            self.send_header("Access-Control-Allow-Origin", "null")
            self.send_header("Vary", "Origin")
        if code == 206:
            self.send_header("Content-Range", f"bytes {a}-{b}/{size}")
        self.end_headers()
        if self.command == "HEAD":
            return
        with open(f, "rb") as fh:
            fh.seek(a)
            left = b - a + 1
            while left > 0:
                chunk = fh.read(min(1 << 16, left))
                if not chunk:
                    break
                try:
                    self.wfile.write(chunk)
                except (BrokenPipeError, ConnectionResetError):
                    return
                left -= len(chunk)

    def _no(self):
        self._refuse(405, "The film preview is read-only")

    do_POST = do_PUT = do_PATCH = do_DELETE = do_OPTIONS = _no


class Server(handoff.Server, socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True
    allow_reuse_address = True
    request_queue_size = 64


def start(app_port, port=0, token=None):
    """Serve the preview beside the app on 127.0.0.1 (port 0: any free one) under a new secret token (or the one a
    restart kept). Returns the server: server.url is where films are, http://127.0.0.1:<port>/<token>/. None if it
    can't bind (the app works on, without live previews)."""
    public = hosted.preview_url()
    if hosted.on() and not (public and hosted.public_url()):
        print("Spliced: hosted, the film preview needs SPLICED_PUBLIC_URL and SPLICED_PREVIEW_URL (another origin than the app's): "
              "live previews are off.", file=sys.stderr, flush=True)
        return None
    # (hosted: only the port asked for, the one the host forwards to SPLICED_PREVIEW_URL)
    for p in dict.fromkeys([port] if hosted.on() and port else [port, 0]):
        try:
            srv = handoff.adopt(Server, (hosted.preview_host(), p), Handler, "SPLICED_PREVIEW_FD")   # (after a restart: the same socket)
            break
        except OSError:
            continue
    else:
        return None
    srv.app_port = app_port
    srv.token = token if token and re.fullmatch(r"[A-Za-z0-9_-]{16,64}", token) else secrets.token_urlsafe(18)
    srv.url = f"{public}{srv.token}/" if hosted.on() else f"http://127.0.0.1:{srv.server_port}/{srv.token}/"
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv
