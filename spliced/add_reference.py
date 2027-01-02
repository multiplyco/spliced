# /// script
# requires-python = ">=3.12"
# dependencies = []
# ///
"""Bring reference videos into the library: download, register, machine pass. Steps 1-3 of
HOW-TO-BREAK-DOWN.md in one command. The breakdown itself (step 4) is written by a person or agent.

usage:
  spliced reference add <url-or-file> [--slug <slug>] [--source "<where it is from>"] [--no-analyze]
  spliced reference rename <old-slug> <new-slug>    # e.g. once the brand of an unknown file is known
  spliced reference status                          # every film: analysed? broken down?
  spliced reference remove <slug> [--yes] [--dry-run]   # take a film out of the library, with all its scenes
  spliced reference restore <slug>                  # put a removed film back (from the project's trash)
  spliced reference cookies [<browser>|off]         # links that need a sign-in: use a browser's (off by default)

add:
  - URL (YouTube, X, Vimeo, LinkedIn, ...): downloaded with yt-dlp to reference/ as "<title> [<id>].mp4",
    H.264 + AAC up to 1080p (4K kept when the source only offers it as one stream). Already downloaded = reused.
  - Local file: used where it is (copy it into reference/ first if it lives elsewhere).
  - --slug: kebab-case "brand-what" (acme-launch-2025). Without it a slug is suggested from uploader + title;
    pass --slug to choose your own. Slugs are permanent IDs once scenes are referenced, so pick a good one.

remove:
  - Says what goes (the film's file in reference/, its scenes, stills and notes, its row, its imports) and where its
    scenes are still used (boards, films in production, moments, profiles), then asks. Those are left as they are and
    show the scenes as missing. Everything removed goes to the project's trash: restore puts it back.

cookies:
  - Off by default. Some sites only show a video to a signed-in account; with a browser chosen, such a link is tried
    again with that browser's sign-in (yt-dlp --cookies-from-browser), read on this machine. See signin.py.
  - No argument: says whether it is on. <browser>: turns it on, asked at your own keyboard. off: turns it off.
"""
import json, os, re, shutil, subprocess, sys, tempfile, unicodedata

import hosted
import paths, person, reads, starts
import signin
import webget

ROOT = paths.ROOT
REF = paths.REFERENCE
LIB = paths.LIB
TSV = paths.REFS_TSV
FORMAT = "bv*[height<=1080][vcodec^=avc1]+ba[ext=m4a]/bv*[height<=1080]+ba/b[height<=1080]/bv*+ba/b"


def read_tsv():
    """references.tsv, to add to it or change it: one that can't be understood is refused, and stays as it is."""
    try:
        with open(TSV, encoding="utf-8-sig") as f:   # (-sig: as a spreadsheet saves it)
            rows = [l.split("\t") for l in f.read().splitlines() if l.strip()]
    except (OSError, UnicodeDecodeError):
        rows = []
    if not rows or rows[0][0] != "slug":
        sys.exit(f"Spliced: {paths.Unreadable(TSV)}")
    return rows[0], rows[1:]


def write_tsv(head, rows):
    with paths.writing(TSV) as f:
        f.write("\n".join("\t".join(r) for r in [head] + rows) + "\n")


def kebab(s, words=5):
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()
    w = [x for x in re.split(r"[^a-z0-9]+", s) if x and x not in {"the", "a", "an", "and", "of", "for", "with", "is", "your", "now", "here", "introducing"}]
    return "-".join(w[:words]) or "ref"


SIGNED_IN = r"authenticat|log ?in|sign ?in|cookies|private|members[- ]only|age[- ]restricted|confirm your age"
CANT_READ = r"cookies? database|keychain|safe storage|operation not permitted|failed to decrypt|could not copy|cannot (?:open|read)"


def last_error(stderr):
    """yt-dlp's last ERROR line, without the label (or its last line of any kind)."""
    err = [l for l in stderr.splitlines() if l.startswith("ERROR")]
    return re.sub(r"^ERROR:\s*", "", err[-1] if err else (stderr.strip().splitlines() or ["no output"])[-1])


def why(url, stderr, used=None):
    """What went wrong with a link, in a sentence, and what to do instead. yt-dlp's own last error line follows.
    used: the browser whose sign-in was tried (signin.py), if any."""
    said = last_error(stderr)
    low = said.lower()
    site = re.sub(r"^www\.", "", re.sub(r"^https?://", "", url).split("/")[0])
    instead = (f"Save the video to a folder yourself and bring it in with Add a folder in the Add references sheet "
               f"({paths.CLI} import <folder> --go).")
    if used and re.search(CANT_READ, low):
        head = (f"Spliced couldn't read {signin.name(used)}'s sign-in. Your Mac may have said no: Safari needs Full Disk "
                f"Access for the app that runs Spliced, and Chrome and the like ask to read their saved logins. Or: {instead}")
    elif re.search(SIGNED_IN, low):
        if used:
            head = (f"{site} still wants a sign-in, even with {signin.name(used)}'s. Sign in to {site} in "
                    f"{signin.name(used)} and try again, or: {instead}")
        else:
            head = (f"{site} only shows this video to a signed-in account, so Spliced can't download it. {instead} "
                    f"Or let Spliced use your browser's sign-in for links like this: Settings, Links, in the app "
                    f"({paths.CLI} reference cookies).")
    elif re.search(r"unsupported url|no video formats|no video could be found|there'?s no video", low):
        head = f"There is no video Spliced can download at this link. If the post links to a video elsewhere, add that link, or: {instead}"
    elif re.search(r"\b(403|429)\b|forbidden|too many requests|blocked", low):
        head = f"{site} turned the download away. Try again later, or: {instead}"
    else:
        head = (f"Spliced couldn't download this link. If the site changed, a newer yt-dlp may help "
                f"(uv tool upgrade yt-dlp). Or: {instead}")
    return f"{head}\nyt-dlp said: {said[:400]}"


FROM_A_LINK = "Adding a film from a link"


def ytdlp(*args):
    """yt-dlp, run. A machine without it (or without the ffmpeg it joins picture and sound with) is told so in one
    sentence, with the command that gets it here, before anything is asked of the link. It is started apart from the
    project (starts.apart), so a settings file for yt-dlp in the project isn't read: the person's own are."""
    with starts.apart(ROOT) as how:
        path = how["env"]["PATH"]
        if paths.TOOL_BIN in os.environ.get("PATH", "").split(os.pathsep):   # (the ffmpeg Spliced links in is in the project's .cache)
            how["env"]["PATH"] = path + os.pathsep + paths.TOOL_BIN
        for program, where in (("yt-dlp", path), ("ffmpeg", how["env"]["PATH"]), ("ffprobe", how["env"]["PATH"])):
            said = paths.missing(program, FROM_A_LINK, path=where)
            if said:
                sys.exit(said)
        try:
            return subprocess.run([shutil.which("yt-dlp", path=path), *args], capture_output=True, text=True, **how)
        except OSError as e:   # there, but it won't start (made for another machine, not executable)
            sys.exit(f"{FROM_A_LINK} needs yt-dlp, and the one on this machine won't start ({e.strerror or e}). "
                     f"{paths.how_to_get('yt-dlp')}, then Retry.")


def download(url):
    if hosted.on():
        try:
            webget.check(url)
        except (OSError, ValueError) as e:
            sys.exit(f"Spliced can't open this link: {e}")
    # A link is asked for without a sign-in first. Only when the site says it needs one, and the person has turned
    # a browser's sign-in on (signin.py), is it asked again with that browser's cookies.
    extra, used = [], None
    m = ytdlp("-j", "--no-playlist", url)
    b = signin.browser()
    if m.returncode and b and re.search(SIGNED_IN, last_error(m.stderr).lower()):
        print(f"{url.split('?')[0]} needs a sign-in: using {signin.name(b)}'s (turn this off in Settings, Links)", flush=True)
        extra, used = ["--cookies-from-browser", b], b
        m = ytdlp("-j", "--no-playlist", *extra, url)
    if m.returncode:
        sys.exit(why(url, m.stderr, used))
    meta = json.loads(m.stdout)
    os.makedirs(REF, exist_ok=True)
    named = os.path.splitext(os.path.basename(str(meta.get("filename") or meta.get("_filename") or "")))[0]
    if named and os.path.isfile(os.path.join(REF, named + ".mp4")):   # downloaded before
        paths.check(os.path.join(REF, named + ".mp4"))
        return os.path.join(REF, named + ".mp4"), meta
    # into a new folder of its own, outside the project: a download goes by names made from the link. Then the film comes in.
    with tempfile.TemporaryDirectory(prefix="spliced-link-") as td:
        r = ytdlp("--no-playlist", *extra, "-f", FORMAT, "--merge-output-format", "mp4", "--remux-video", "mp4",
                  "-o", os.path.join(td.replace("%", "%%"), "%(title)s [%(id)s].%(ext)s"), "--no-progress", url)
        if r.returncode:
            sys.exit(why(url, r.stderr, used))
        got = sorted(f for f in os.listdir(td) if f.endswith(".mp4"))
        if not got:
            sys.exit(f"downloaded {url} but there is no .mp4 of it")
        import folder
        folder.copy(os.path.join(td, got[0]), os.path.join(REF, got[0]))
    return os.path.join(REF, got[0]), meta


def links_only(srcs):
    """Hosted, a reference is a web link: anything else ends here, in a sentence. On a person's own computer a file is fine."""
    no = hosted.links_refusal(srcs)
    if no:
        sys.exit(f"Spliced: {no[1]['error']}.")


def local(src, real_path=None):
    """A film on this machine, looked at before anything is written down or started, whoever asks and however (a command, the tool, a job
    that waited): it has to hold a film, a link by what it leads to. A film outside the project may be named by its own path, whoever
    asks. A link in the project that leads out is followed for the person at their own terminal, or when it still leads to `real_path`, which a
    job queued in the app carries beside the link that was picked. (The folder films are kept in may itself be a linked one.)"""
    path = os.path.abspath(src)
    if not os.path.exists(path):
        sys.exit(f"no such file: {src}")
    real, within = os.path.realpath(path), lambda p, *tops: any(p.startswith(os.path.join(os.path.realpath(t), "")) for t in tops)
    # real_path is what a job says, not proof of who asked: enough while a film outside may be named directly. If that is ever narrowed, tie it
    # to the person's click in the same change (person.clicked, kept where only the app writes).
    if (path.startswith(os.path.join(ROOT, "")) or within(os.path.join(os.path.realpath(os.path.dirname(path)), "x"), ROOT)) and not within(real, ROOT, REF) and real != real_path and not person.at_keyboard():
        if real_path:
            sys.exit(f"{os.path.basename(src)} is a link that leads somewhere else since you picked it, so nothing was added. Pick the film again.")
        sys.exit(f"{os.path.basename(src)} is a link to something outside this project, so nothing was added. Ask the person to add that film themselves, or to put it in the project.")
    if reads.holds(real) != "film":
        sys.exit(f"{os.path.basename(src)} isn't a film Spliced can read, so nothing was added. Save it as an MP4 first, or give it another video file.")
    return path


def add(src, slug=None, analyze=True, said_source=None, real_path=None):
    links_only([src])
    if re.match(r"https?://", src.strip()):
        src = src.strip()
        path, meta = download(src)
        source = meta.get("webpage_url", src).replace("https://", "").replace("www.", "")
        guess = kebab(f"{meta.get('uploader') or ''} {meta.get('title') or ''}")
    else:
        path = local(src, real_path)
        name = os.path.splitext(os.path.basename(path))[0]
        guess = kebab(re.sub(r"\[[^\]]*\]$", "", name))
        m = re.search(r"\[([^\]]+)\]$", name)  # yt-dlp names files "<title> [<id>]"
        if m and re.fullmatch(r"\d{15,}", m.group(1)):
            source = f"x.com status {m.group(1)}"
        elif m and re.fullmatch(r"[A-Za-z0-9_-]{11}", m.group(1)):
            source = f"youtube.com/watch?v={m.group(1)}"
        else:
            source = "unknown"
    rel = os.path.relpath(path, ROOT)
    source = re.sub(r"\s+", " ", said_source).strip() if said_source else source   # where the caller says it came from (a folder import)
    head, rows = read_tsv()
    for r in rows:
        if r[1] == rel:
            print(f"already registered: {r[0]}  ({rel})")
            slug = r[0]; break
    else:
        slug = slug or guess
        if any(r[0] == slug for r in rows):
            sys.exit(f"slug '{slug}' is taken by another file; pass --slug")
        if not re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", slug):
            sys.exit(f"slug '{slug}' must be kebab-case")
        rows.append([slug, rel, source]); write_tsv(head, rows)
        print(f"registered: {slug}  ({rel})")
    done = os.path.exists(os.path.join(LIB, "references", slug, "analysis.json"))
    if analyze and not done:
        subprocess.run(**starts.uv(paths.tool("analyze_reference"), "analyze", path, slug, root=paths.ROOT), check=True)
    elif done:
        print(f"analysis exists: library/references/{slug}/")
    return slug


def rename(old, new):
    if not re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", new):
        sys.exit("new slug must be kebab-case")
    head, rows = read_tsv()
    if not any(r[0] == old for r in rows): sys.exit(f"unknown slug {old}")
    if any(r[0] == new for r in rows): sys.exit(f"slug {new} already exists")
    rows = [[new] + r[1:] if r[0] == old else r for r in rows]; write_tsv(head, rows)
    d_old, d_new = os.path.join(LIB, "references", old), os.path.join(LIB, "references", new)
    if os.path.isdir(d_old):
        os.rename(d_old, d_new)
        a = os.path.join(d_new, "analysis.json")
        if os.path.exists(a):
            try:
                j = paths.to_change(a)
                if j is not None:
                    j["slug"] = new
                    with paths.writing(a, keep=True) as f:
                        json.dump(j, f, indent=1)
            except paths.Unreadable as e:
                print(f"! {e}")
    hits = [p for p in ["STYLES.md", "README.md"] if old in open(os.path.join(LIB, p)).read()]
    print(f"renamed {old} -> {new}" + (f". Update references in: {', '.join(hits)}" if hits else ""))


def set_browser(b):
    try:
        return signin.set_browser(b)
    except ValueError as e:   # (the settings are held by something else)
        sys.exit(f"Spliced: {e}")


def cookies(a):
    """spliced reference cookies [<browser>|off]: a person's choice, so turning it on asks at their keyboard."""
    if not a:
        b = signin.browser()
        print(f"On: links that need a sign-in use {signin.name(b)}'s. Turn it off with {paths.CLI} reference cookies off."
              if b else f"Off: Spliced never uses a browser's sign-in. Turn it on with {paths.CLI} reference cookies <browser>"
              f" ({', '.join(signin.BROWSERS)}), or in the app: Settings, Links.")
        return
    if a[0] == "off":
        set_browser(None)
        return print("Off: Spliced won't use a browser's sign-in for links.")
    if a[0].lower() not in signin.BROWSERS:
        sys.exit(f"Spliced: one of {', '.join(signin.BROWSERS)}, or off")
    if not sys.stdin.isatty():
        sys.exit("Spliced: using your browser's sign-in is your choice to make, not your AI's. Run this in your own "
                 "terminal, or turn it on in the app: Settings, Links.")
    print(signin.NOTICE + "\n")
    if input(f"Use {signin.BROWSERS[a[0].lower()]}'s sign-in for links that need one? [y/N] ").strip().lower() not in ("y", "yes"):
        return print("Left off.")
    b = set_browser(a[0])
    print(f"On: links that need a sign-in use {signin.name(b)}'s. Turn it off with {paths.CLI} reference cookies off, "
          f"or Off in Settings, Links.")


def status():
    _, rows = read_tsv(); pending = []
    for slug, rel, *_ in rows:
        d = os.path.join(LIB, "references", slug)
        a = os.path.exists(os.path.join(d, "analysis.json")); b = os.path.exists(os.path.join(d, "breakdown.json"))
        dur = json.load(open(os.path.join(d, "analysis.json")))["duration"] if a else 0
        print(f"{slug:32} {dur:6.1f}s  analysed {'yes' if a else 'NO '}  breakdown {'yes' if b else 'NO'}")
        if not b: pending.append(slug)
    print(f"\n{len(rows)} films, {len(pending)} without a breakdown" + (f": {' '.join(pending)}" if pending else ""))


if __name__ == "__main__":
    a = sys.argv[1:]
    if not a or a[0] not in ("add", "rename", "status", "cookies", "remove", "restore"):
        sys.exit(__doc__)
    if a[0] in ("remove", "restore"):
        import remove_reference
        remove_reference.main(a)
    elif a[0] == "cookies":
        cookies(a[1:])
    elif a[0] == "status":
        status()
    elif a[0] == "rename":
        rename(a[1], a[2])
    else:
        slug = a[a.index("--slug") + 1] if "--slug" in a else None
        said = a[a.index("--source") + 1] if "--source" in a else None
        real = a[a.index("--real") + 1] if "--real" in a else None   # (from a job: where the link the person picked led)
        srcs = [x for i, x in enumerate(a[1:], 1) if not x.startswith("--") and a[i - 1] not in ("--slug", "--source", "--real")]
        if (slug or said or real) and len(srcs) > 1:
            sys.exit("--slug and --source work with one source at a time")
        links_only(srcs)   # (all of them, before the first is brought in)
        for s in srcs:
            add(s, slug, "--no-analyze" not in a, said, real)
