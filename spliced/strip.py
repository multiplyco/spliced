# /// script
# requires-python = ">=3.12"
# dependencies = ["pillow"]
# ///
"""Motion strips: how a stretch of film moves, as one picture and a sentence (film.py's `film strip` and `film sheet --beat`).

An AI can't watch a film. A strip is what it gets instead: 12 to 16 frames spread over a scene, in order, each with its
time from the scene's start and large enough to read, and when things move and when they stand still, measured from the
video. A reference scene and our own render of it are made the same way, so two strips can be put in one picture.

Still: under STILL_SHARE of the picture's pixels change (by more than NOISE) from one look to the next, FPS looks a second.
"""
import math, os, subprocess

import reads
import writefile

FPS = 12
SIZE = (320, 180)        # what the measuring looks at: small, so film grain and compression average out
NOISE = 6                # of 255
STILL_SHARE = 0.002
SHORTEST = 0.25          # seconds: a shorter pause or move isn't told as one of its own
SAME_SIZE, SAME = (96, 54), 16   # two renders of a scene are the same while no pixel of a picture this small differs by more: re-encoding moves
                         # one by about 10 of 255, a dot 14 pixels wide by 70
EDGE = 0.05              # kept off a scene's two ends, so a neighbour's frame across a cut never counts
GAP, MARGIN = 8, 12
BG, INK, DIM, AMBER = (20, 19, 17), (236, 229, 217), (160, 152, 140), (255, 176, 0)
FONTS = ("/System/Library/Fonts/SFNS.ttf", "/System/Library/Fonts/Helvetica.ttc", "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf")


def font(size):
    from PIL import ImageFont
    for f in FONTS:
        try:
            return ImageFont.truetype(f, size)
        except OSError:
            pass
    return ImageFont.load_default(size=size)


def count(dur):
    """How many frames show a scene this long: 12, up to 16 for a long one."""
    return max(12, min(16, math.ceil(dur * 2)))


def times(start, end, n):
    """n moments spread evenly over a scene, its first and last frames among them."""
    edge = min(EDGE, (end - start) / 4)
    a, b = start + edge, end - edge
    return [a + (b - a) * i / (n - 1) for i in range(n)]


def _looks(path, start, end, size, pixels):
    """The raw pictures of a stretch of video, FPS a second, `size` large: [bytes]. Raises when ffmpeg can't be run."""
    edge = min(EDGE, (end - start) / 4)
    raw = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{start + edge:.3f}", "-t", f"{end - start - 2 * edge:.3f}", *reads.only(path, reads.FILM), "-i", path, "-an",
                          "-vf", f"fps={FPS},scale={size[0]}:{size[1]}:flags=area,format={pixels}", "-f", "rawvideo", "-"], capture_output=True, timeout=120).stdout
    n = size[0] * size[1] * (3 if pixels == "rgb24" else 1)
    return [raw[i:i + n] for i in range(0, len(raw) - n + 1, n)]


def same(one, other):
    """Does a scene look and move the same in two renders? Each is (path, start, end). False when either can't be read."""
    from PIL import Image, ImageChops
    if abs((one[2] - one[1]) - (other[2] - other[1])) > 0.02:
        return False
    try:
        a, b = (_looks(*x, SAME_SIZE, "rgb24") for x in (one, other))
    except (OSError, subprocess.SubprocessError):
        return False
    if not a or not b or abs(len(a) - len(b)) > 1:
        return False
    im = lambda raw: Image.frombytes("RGB", SAME_SIZE, raw)
    return all(max(hi for _, hi in ImageChops.difference(im(x), im(y)).getextrema()) <= SAME for x, y in zip(a, b))


def motion(path, start, end):
    """{"dur", "still" (a share, 0 to 1), "moves": [[from, to]], "stills": [[from, to]]} in seconds from the scene's
    start, or None when the video can't be read there."""
    from PIL import Image, ImageChops
    w, h = SIZE
    try:
        looks = [Image.frombytes("L", SIZE, raw) for raw in _looks(path, start, end, SIZE, "gray")]
    except (OSError, subprocess.SubprocessError):
        return None
    if len(looks) < 2:
        return None
    still = [sum(ImageChops.difference(a, b).histogram()[NOISE + 1:]) < STILL_SHARE * w * h for a, b in zip(looks, looks[1:])]
    dur, runs = end - start, []
    step = dur / len(still)
    for i, s in enumerate(still):
        if runs and runs[-1][0] == s:
            runs[-1][2] = (i + 1) * step
        else:
            runs.append([s, i * step, (i + 1) * step])
    while len(runs) > 1:   # the shortest run that is too short to tell joins its neighbours
        k = min(range(len(runs)), key=lambda i: runs[i][2] - runs[i][1])
        if runs[k][2] - runs[k][1] >= SHORTEST:
            break
        a, b = max(0, k - 1), min(len(runs), k + 2)
        runs[a:b] = [[not runs[k][0], runs[a][1], runs[b - 1][2]]]
    return {"dur": round(dur, 2), "still": round(sum(still) / len(still), 3),
            "moves": [[round(a, 1), round(b, 1)] for s, a, b in runs if not s], "stills": [[round(a, 1), round(b, 1)] for s, a, b in runs if s]}


def words(m):
    """The measured motion in plain words."""
    if not m:
        return "how it moves couldn't be measured"
    say = lambda spans: ", ".join(f"{a:.1f}-{b:.1f}" for a, b in spans) + " s"
    return (f"{m['dur']:.1f} s, still {m['still'] * 100:.0f}% of it. "
            + (f"Moves {say(m['moves'])}. " if m["moves"] else "Nothing moves. ")
            + (f"Stands still {say(m['stills'])}." if m["stills"] else "Never stands still."))


def sheet(frames, labels, few=False):
    """The frames in order, left to right and down, each with its label: a wide film four across, others six. `few`: three across, larger."""
    from PIL import Image, ImageDraw
    wide = frames[0].width > frames[0].height * 1.2
    fw, cols = ((640, 3) if wide else (420, 3)) if few else (480, 4) if wide else (316, 6)
    fh = round(fw * frames[0].height / frames[0].width)
    cols, f = min(cols, len(frames)), font(20)
    rows = math.ceil(len(frames) / cols)
    img = Image.new("RGB", (cols * (fw + GAP) - GAP, rows * (fh + 28 + GAP) - GAP), BG)   # the time goes under its frame, never over the picture
    d = ImageDraw.Draw(img)
    for i, (im, said) in enumerate(zip(frames, labels)):
        x, y = (i % cols) * (fw + GAP), (i // cols) * (fh + 28 + GAP)
        img.paste(im.convert("RGB").resize((fw, fh)), (x, y))
        d.text((x + 2, y + fh + 2), said, fill=DIM, font=f)
    return img


def _wrap(d, text, f, width):
    lines, cur = [], ""
    for w in str(text or "").replace("—", "-").replace("–", "-").split():
        if cur and d.textlength(f"{cur} {w}", font=f) > width:
            lines.append(cur)
            cur = w
        else:
            cur = f"{cur} {w}".strip()
    return lines + ([cur] if cur else [])


def picture(parts, out, head=""):
    """One picture of up to three strips, the references above ours: parts is [(title, sentence, sheet)]."""
    from PIL import Image, ImageDraw
    W = max([p[2].width for p in parts] + [1200])
    probe, big, small = ImageDraw.Draw(Image.new("RGB", (8, 8))), font(28), font(22)
    top = _wrap(probe, head, small, W)[:4]
    said = [_wrap(probe, p[1], small, W)[:3] for p in parts]
    H = MARGIN + len(top) * 30 + sum(p[2].height + 40 + 30 * len(s) + 24 for p, s in zip(parts, said))
    img = Image.new("RGB", (W + 2 * MARGIN, H), BG)
    d, y = ImageDraw.Draw(img), MARGIN
    for line in top:
        d.text((MARGIN, y), line, fill=INK, font=small)
        y += 30
    for (title, _, sh), lines in zip(parts, said):
        d.text((MARGIN, y), title, fill=AMBER, font=big)
        y += 40
        for line in lines:
            d.text((MARGIN, y), line, fill=INK, font=small)
            y += 30
        img.paste(sh, (MARGIN, y))
        y += sh.height + 24
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    img.save(writefile.check(out), quality=85)
