"""The page of a film made from a plan, built fresh for looking at it or rendering it, and what it may load.

`build` writes it into an empty folder outside the project (writefile.room), from the plan and the media it names: nothing else of the
film's folder is read, so an index.html, a composition or a kit that is there is never used.

What the page may load is a short list (SPLICED_PAGE_ADDRESSES: https addresses, a folder's ending in "/"; empty for none; by default the
pinned GSAP and Google Fonts). It is held to in three places:
  - every address in the built page is on the list, or the page isn't used (`addresses`);
  - the page carries it as a Content-Security-Policy (`policy`), before anything else in it, so the browser refuses the rest;
  - with SPLICED_PAGE_ADDRESSES set, HyperFrames' own process, which a page's policy says nothing about, reaches only those hosts and this
    machine (pagenet.cjs). Left out, HyperFrames works as in every other command.
The policy is for what a page loads, not for a script somebody else wrote, and a plan can't hold one (film_plan.py). A program that runs
Spliced for people it doesn't know limits the network around it too.

SPLICED_PAGE_FILES is a folder of copies to use in place of addresses: files.json there is {"addresses": {address: file}, "files": {file:
sha256}}. A stylesheet's own files (its fonts) are named beside it. Each is checked against its hash as it is copied in."""
import hashlib, json, os, re

import hf
import hfcli
import paths
import readfile

ADDRESS = re.compile(r"https://[a-z0-9](?:[a-z0-9.-]*[a-z0-9])?(?::[0-9]{1,5})?/[A-Za-z0-9@._~/+-]*")
USUAL = (hf.GSAP.rsplit("dist/", 1)[0], "https://fonts.googleapis.com/", "https://fonts.gstatic.com/")
FILE = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,99}")
# (A name before :// is read back 32 letters at most, so a page of any size takes one pass.)
NAMED = re.compile(r"""[a-zA-Z0-9+.-]{1,32}://[^\s"'<>)\\]*|(?:(?:src|srcset|href|action|data|poster)\s*=\s*(?:["']\s*)?|url\(\s*["']?|@import\s+["'])(//[^\s"'<>)]+)""")
SPACES = ("http://www.w3.org/",)   # names of markup languages, which nothing loads
HERE = os.path.dirname(os.path.abspath(__file__))
COPIES = "page-files"
MOST_FILE = 20 * 1024 * 1024


class Cannot(Exception):
    """The page can't be made: "not_set_up" (a setting is wrong), "not_ready" (something it needs isn't here) or "failed"."""


def allowed():
    """What a page may load: (the addresses, whether somebody set them)."""
    v = os.environ.get("SPLICED_PAGE_ADDRESSES")
    if v is None:
        return USUAL, False
    found = tuple(v.split())
    if not all(ADDRESS.fullmatch(a) for a in found):
        raise Cannot("not_set_up")
    return found, True


def _on(address, may):
    """Is an address on the list? One that ends in "/" is everything under it; any other is itself. (".." is never under anything.)"""
    bare = address.split("?", 1)[0].split("#", 1)[0]
    return ".." not in bare and "%" not in bare and any(bare.startswith(a) if a.endswith("/") else bare == a for a in may)


def addresses(text):
    """Every address in a page's code, once."""
    return sorted({m.group(1) or m.group(0) for m in NAMED.finditer(text)} - {""})


def policy(may):
    more = "".join(" " + a for a in may)
    return "; ".join(["default-src 'none'", "script-src 'self' 'unsafe-inline'" + more, "style-src 'self' 'unsafe-inline'" + more, "font-src 'self' data:" + more,
                      "img-src 'self' data: blob:", "media-src 'self' data: blob:", "connect-src 'self' blob:", "frame-src 'none'", "worker-src 'none'",
                      "object-src 'none'", "base-uri 'none'", "form-action 'none'"])


class Copies:
    """The folder SPLICED_PAGE_FILES names: what is used in place of an address."""

    def __init__(self):
        self.top, self.by, self.files = os.environ.get("SPLICED_PAGE_FILES"), {}, {}
        if not self.top:
            return
        try:
            doc = readfile.read_json(os.path.join(self.top, "files.json"), 256 * 1024)
            self.by, self.files = dict(doc["addresses"]), dict(doc["files"])
        except (OSError, ValueError, KeyError, TypeError):
            raise Cannot("not_set_up") from None
        if not all(isinstance(f, str) and FILE.fullmatch(f) and isinstance(h, str) and re.fullmatch(r"[0-9a-f]{64}", h) for f, h in self.files.items()) \
                or not all(isinstance(f, str) and f in self.files for f in self.by.values()):
            raise Cannot("not_set_up")

    def bring(self, name, room):
        """One file into the page's folder: the bytes that were checked are the bytes that are used."""
        try:
            raw = readfile.read_bytes(os.path.join(self.top, name), MOST_FILE)
        except (OSError, ValueError):
            raise Cannot("not_set_up") from None
        if hashlib.sha256(raw).hexdigest() != self.files.get(name):
            raise Cannot("not_set_up")
        to = os.path.join(room, COPIES, name)
        if os.path.exists(to):
            return
        os.makedirs(os.path.dirname(to), exist_ok=True)
        with paths.writing(to, "wb") as f:
            f.write(raw)
        if name.endswith(".css"):
            for ref in re.findall(r"""url\(\s*["']?([^"')]+)["']?\s*\)""", raw.decode("utf-8", "replace")):
                if not ref.startswith("data:"):
                    if ref not in self.files:
                        raise Cannot("not_set_up")
                    self.bring(ref, room)


def build(d, spec, files, room):
    """Write the film's page into `room`, an empty folder. d: the film's folder; files: {path in the film: the file to copy}.
    Returns {"typefaces": the web fonts that may not be loaded here and have no copy}."""
    import film
    may, _ = allowed()
    copies = Copies()
    for path, src in files.items():
        to = paths.inside(room, *path.split("/"))
        os.makedirs(os.path.dirname(to), exist_ok=True)
        paths.copy(src, to)
    hf.write_spec(room, spec)
    hf.compile_film(room, film.film_profile(spec, room))
    index, without = os.path.join(room, "index.html"), []
    page = readfile.read_text(index)

    def styled(m):
        address = m.group(1).replace("&amp;", "&")
        if address in copies.by:
            copies.bring(copies.by[address], room)
            return f'<link rel="stylesheet" href="{COPIES}/{copies.by[address]}" />'
        if _on(address, may) and _on("https://fonts.gstatic.com/s/", may):   # (the stylesheet and the fonts it names)
            return m.group(0)
        without.extend(f.replace("+", " ") for f in re.findall(r"family=([^:&]+)", address))
        return ""
    page = re.sub(r'<link rel="stylesheet" href="(https://[^"]+)" />', styled, page)
    if hf.GSAP in copies.by:
        copies.bring(copies.by[hf.GSAP], room)
        page = page.replace(hf.GSAP, f"{COPIES}/{copies.by[hf.GSAP]}")
    elif not _on(hf.GSAP, may):
        raise Cannot("not_ready")
    if not all(a.startswith(SPACES) or _on(a, may) for a in addresses(page)):
        raise Cannot("failed")
    page, n = re.subn(r"<head[^>]*>", lambda m: m.group(0) + f'\n<meta http-equiv="Content-Security-Policy" content="{policy(may)}" />', page, count=1)
    if n != 1:
        raise Cannot("failed")
    with paths.writing(index) as f:
        f.write(page)
    return {"typefaces": sorted(set(without))}


def environment():
    """What HyperFrames runs in for such a page. With the addresses set, its own process is held to their hosts as well."""
    may, was_set = allowed()
    env = hfcli.env()
    env["HYPERFRAMES_NO_WARM_CHECK"] = "1"   # (its check would leave a browser running after it, for the next one)
    if was_set:
        if hfcli.argv()[0] == "npx":   # (npx would have to go online for HyperFrames itself)
            raise Cannot("not_ready")
        guard = os.path.join(HERE, "pagenet.cjs").replace("\\", "\\\\").replace('"', '\\"')
        env["NODE_OPTIONS"] = (env.get("NODE_OPTIONS", "") + f' --require "{guard}"').strip()
        env["SPLICED_PAGE_HOSTS"] = " ".join(sorted({a.split("/")[2].split(":")[0] for a in may}))
    return env
