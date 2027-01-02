"""A film saved as a GIF (the Export sheet's Format, `film render --format gif`): made from its finished video, in its own shape and in
each other one (reshape.py), so everything that finishes a render, a plug-in's too, is in it.

  renders/shapes/<film>-v<N>-<shape>-<size>.gif   the GIF, and a .gif.json beside it with what it was made from. Never among the film's
                                                  own renders, whose newest video is the film

A GIF has 256 colours, no sound, and no compression to speak of: size is what matters. So it has sizes of its own (480p unless asked),
15 frames a second (as smooth as most GIFs; 20 makes it a quarter larger), one palette for the whole film chosen for what moves,
and the dithering that keeps soft gradients free of bands (none is a quarter smaller, and shows them)."""
import datetime as dt
import os, subprocess, tempfile

import bounds
import hosted
import paths
import plugins
import reads
import writefile

SIDES = (360, 480, 720)
USUAL = 480
FPS = 15
LARGE = 15 * 1000 * 1000   # bytes: from here a person is told, before and after
RATE = 260 * 1000          # bytes a second at 854x480, for a film with no video to try it on (measured on Spliced's introduction film)
HIGH = 1.2                 # a guess leans high: a few seconds can miss what moves most (87 MB was said of one that came to 100)
LONGEST = 600              # seconds for each of the two passes, where Spliced is hosted
GROWS = 0.85               # a GIF of twice the pixels has 2 ** 0.85 times the bytes (measured from 360p to 720p)


def sizes(w, h):
    """[{id, label, width, height}]: the sizes a GIF of a w x h film comes in, by its shorter side, never larger than the film."""
    short = min(w, h)
    return [{"id": f"{s}p", "label": f"{s}p", "width": round(w * s / short), "height": round(h * s / short)} for s in ([s for s in SIDES if s <= short] or [short])]


def size_in(w, h, wanted=None):
    """The size `wanted` names (or the usual one), or the largest there is below it. ValueError when it isn't one."""
    have = sizes(w, h)
    got = next((s for s in have if s["id"] == (wanted or f"{USUAL}p")), None)
    if not got and wanted and wanted not in [f"{s}p" for s in SIDES]:
        raise ValueError(f"a GIF is {', '.join(s['id'] for s in have)}, not {wanted!r}")
    return got or have[-1]


class Refused(ValueError):
    """The render named for a GIF may not be used as it is: a plug-in's sentence (plugins.may_reuse)."""


def reusable(p, r, path, kind, shape=None):
    """None when this finished render (one of the film's, or of its shapes) may be used as it is for a `kind` ("gif", "mp4"), else why not."""
    side = os.path.splitext(r["file"])[0] + ".json"
    return plugins.may_reuse(os.path.abspath(path), {"slug": p["slug"], "engine": p.get("engine"), "version": r["version"], "file": r["file"], "sidecar": side if os.path.isfile(os.path.splitext(path)[0] + ".json") else None,
                                                     "project": paths.ROOT, "format": kind, **({"shape": shape} if shape else {})})


def source(p, side, name=None, current=False, tell=None):
    """The film's own video a GIF can be made from without rendering: {file, version, mtime, path, width, height}, or None. name: that
    render (its file's name or project path), whichever version it is (current: only when it is the film as it is now); else the newest,
    when it is the film as it is now. One a plug-in keeps from being used is none (tell(sentence) is called), and Refused when it was named."""
    import film
    whole = [r for r in p["renders"] if not r.get("beat")]
    r = next((r for r in whole if name in (r["name"], r["file"])), None) if name else whole[0] if whole else None
    path = r and paths.media(r["file"])
    if not path:
        return None
    side_file = film.load_json(os.path.splitext(path)[0] + ".json")
    side_file = side_file if isinstance(side_file, dict) else {}
    if (current or not name) and (r.get("code_newer") or r.get("stale") or side_file.get("variables") or side_file.get("quality") == "draft"):
        return None
    size = film.video_size(path)
    if not size or min(size) < side:
        return None
    said = reusable(p, r, path, "gif")
    if said and name and not current:
        raise Refused(said)
    if said:
        if tell:
            tell(f"{r['file']} isn't used as it is: {said}")
        return None
    return {"file": r["file"], "version": r["version"], "mtime": r["mtime"], "path": path, "width": size[0], "height": size[1]}


def _colours(fps, w, h):
    return f"fps={fps:g},scale={w}:{h}:flags=lanczos"


def _most():
    """The largest GIF this host lets a film have, in bytes (the limit it sets for a film's files), or None. Only where Spliced is hosted: on a
    person's own computer the room is theirs."""
    if not hosted.on():
        return None
    import film_plan
    try:   # (read as the plan's tools read it: one that is 0, or no number, is never taken for "no limit")
        return film_plan.limits().get("file_mb", 0) * 1000 * 1000 or None
    except film_plan.No:
        raise SystemExit("the GIF couldn't be made: how large a file may be isn't set up right here") from None


def make(p, video, shape, wanted, version, made_at):
    """The GIF of a finished video (its real path). What `film render` ends with: "<file>  (v3, tall, 480p GIF, 9.4 MB)"."""
    import film, reshape
    said = paths.missing("ffmpeg", "Making a GIF")
    if said:
        raise SystemExit(said)
    full = film.video_size(video)
    if not full:
        raise SystemExit("the GIF couldn't be made: its video can't be read")
    size, fps = size_in(*full, wanted), min(FPS, p.get("fps") or FPS)
    out_dir = os.path.join(os.path.dirname(video), "shapes")
    if os.path.basename(os.path.dirname(video)) == "shapes":
        out_dir = os.path.dirname(video)
    out = os.path.join(out_dir, f"{p['slug']}-v{version}-{shape}-{size['id']}.gif")
    if paths.links_held() and not any(bounds.within(os.path.realpath(out_dir), os.path.realpath(x)) for x in (paths.ROOT, paths.render_home())):
        raise writefile.LeadsOut(out_dir, paths.ROOT)
    most = _most()
    if most:
        guess, limit = _guess(_try(video), float(p.get("duration") or 0), size["width"], size["height"]), f"may be at most {in_mb(most)}: pick a smaller size, or MP4"
        if guess > most:
            raise SystemExit(f"this GIF would be about {in_mb(guess)}, and files here {limit}")
    os.makedirs(out_dir, exist_ok=True)
    side = out + ".json"
    for x in (out, side):
        writefile.check(x)
    print(f"$ (ffmpeg) making the GIF, {size['width']}x{size['height']}, {fps:g} frames a second", flush=True)
    look, longest = _colours(fps, size["width"], size["height"]), LONGEST if hosted.on() else None
    with paths.room(out) as new:
        palette, made = os.path.join(new, "palette.png"), os.path.join(new, os.path.basename(out))
        try:   # the two passes: the palette, then the GIF
            whole = (not subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-y", *reads.only(video, reads.FILM), "-i", video, "-vf", f"{look},palettegen=stats_mode=diff", "-frames:v", "1", "-update", "1", palette], timeout=longest).returncode
                     and not subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-y", *reads.only(video, reads.FILM), "-i", video, "-i", palette, "-lavfi", f"{look}[x];[x][1:v]paletteuse=dither=sierra2_4a:diff_mode=rectangle",
                                             "-loop", "0", "-fs", str(most or 2 ** 62), made], timeout=longest).returncode)
        except subprocess.TimeoutExpired:
            raise SystemExit("the GIF took too long to make: pick a smaller size, or MP4") from None
        if most and os.path.isfile(made) and os.path.getsize(made) >= most:   # (-fs stopped it there)
            raise SystemExit(f"this GIF is too large. Files here {limit}")
        before, there = paths.read_bytes(side) if os.path.isfile(side) else None, False
        try:   # (the GIF last: one whose details never came would be taken for the film as it is now)
            if whole and os.path.isfile(made):
                film.write_json(side, {"slug": p["slug"], "version": version, "shape": shape, "file": paths.rel(out), "created": dt.datetime.now().isoformat(timespec="seconds"),
                                       "from": made_at, "of": paths.rel(video), "size": [size["width"], size["height"]], "fps": fps})
                there = paths.settle(made, out)
            if not there:
                raise SystemExit("the GIF couldn't be made" + film._why_full(out_dir))
        finally:
            if not there:
                reshape._put_back(side, before)
    weighs = os.path.getsize(out)
    if weighs >= LARGE:
        print(f"This GIF is large, {in_mb(weighs)}: many places won't take one. A smaller --resolution, or the video, is far smaller.", flush=True)
    said = f"{paths.rel(out)}  (v{version}, {shape}, {size['id']} GIF, {in_mb(weighs)})"
    print("\n" + said)
    return said


def in_mb(n):
    return f"{n / 1e6:.1f} MB" if n < 9.95e6 else f"{n / 1e6:.0f} MB"


# ---------- how large it would be ----------
_tried = {}


def about(p, file=""):
    """{bytes: {size's id: about how many bytes}, tried}: from a few seconds of a video there is of the film (`file`, else its newest),
    made into a small GIF. tried False: there is none, and it is only what a film this long usually comes to."""
    import film
    w, h = film.film_size(p)
    have, seconds = sizes(w, h), float(p.get("duration") or 0)
    whole = [r for r in p["renders"] if not r.get("beat")]
    r = next((r for r in whole if r["file"] == file), None) or (whole[0] if whole else None)
    path = r and paths.media(r["file"])
    got = None
    if path and seconds:
        key = (path, r["mtime"], r["size"])
        if key not in _tried:
            _tried[key] = _try(path)
        got = _tried[key]
    return {"bytes": {s["id"]: _guess(got, seconds, s["width"], s["height"]) for s in have}, "tried": bool(got)}


def _guess(tried, seconds, w, h):
    """About how many bytes a w x h GIF of so many seconds comes to, rather too many than too few. tried: what `_try` gave."""
    a_second, pixels = tried or (RATE, 854 * 480)
    return round(HIGH * a_second * seconds * (w * h / pixels) ** GROWS)


def _try(path):
    """(bytes a second, how many pixels) of a small GIF made of up to six seconds, spread over the video, or None."""
    import film
    size = film.video_size(path)
    try:
        long = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", *reads.only(path, reads.FILM), path], capture_output=True, text=True, timeout=30).stdout)
        n = 6 if long > 8 else 0
        s = sizes(*size)[0]
        take = [x for i in range(n) for x in ("-ss", f"{(i + 0.5) * long / n - 0.5:.3f}", "-t", "1", *reads.only(path, reads.FILM), "-i", path)] or [*reads.only(path, reads.FILM), "-i", path]
        look = _colours(FPS, s["width"], s["height"])
        join = "".join(f"[{i}:v]{look},setpts=PTS-STARTPTS[v{i}];" for i in range(n)) + "".join(f"[v{i}]" for i in range(n)) + f"concat=n={n}[v]" if n else f"[0:v]{look}[v]"
        with tempfile.TemporaryDirectory() as d:
            to = os.path.join(d, "x.gif")
            r = subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-y", *take, "-filter_complex",
                                f"{join};[v]split[a][b];[a]palettegen=stats_mode=diff[p];[b][p]paletteuse=dither=sierra2_4a:diff_mode=rectangle", to], capture_output=True, timeout=60)
            return (os.path.getsize(to) / (n or long), s["width"] * s["height"]) if not r.returncode else None
    except (OSError, ValueError, TypeError, ZeroDivisionError, subprocess.SubprocessError):
        return None
