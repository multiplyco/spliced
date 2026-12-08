# /// script
# requires-python = ">=3.10"
# ///
"""Compose the explainer clips from the footage, with HyperFrames, and encode them where they ship.

  uv run media/explainers/clips.py                # every clip in clips.json
  uv run media/explainers/clips.py scenes notes   # only these
  uv run media/explainers/clips.py --preview scenes   # write build/scenes/ and open it in the HyperFrames preview instead

For each clip, build/<clip>/ is a HyperFrames project written from its take (footage/<take>.mp4 and .json) and its entry
in clips.json: the footage, cut where the entry says, inside a camera that eases to each part of the screen the take
marked (`focus`), a cursor that follows the pointer the take moved, a ring on each click, and the captions. HyperFrames
renders it; ffmpeg encodes it small (H.264, silent, 1280x720) to the entry's `out`.
"""
import html, json, os, shutil, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
FOOTAGE = os.path.join(HERE, "footage")
BUILD = os.path.join(HERE, "build")
OW, OH = 1280, 720
sys.path.insert(0, os.path.join(REPO, "spliced"))
import hfcli  # noqa: E402  (the HyperFrames command line Spliced pins)


def hf(*args, cwd):
    subprocess.run(hfcli.argv(*args), cwd=cwd, env=hfcli.env(), check=True)


def keep_map(cuts, dur):
    """Footage time -> clip time, given the spans of footage kept (None keeps all)."""
    spans = cuts or [[0, dur]]
    out, acc = [], 0.0
    for a, b in spans:
        b = min(b, dur)
        out.append((a, b, acc))
        acc += b - a

    def f(t, clamp=True):
        for a, b, at in out:
            if a - 1e-6 <= t <= b + 1e-6:
                return at + (t - a)
        if not clamp:
            return None
        prev = [at + (b - a) for a, b, at in out if b < t]   # in a cut: the cut's point
        return prev[-1] if prev else 0.0
    return f, acc, out


def cursor_moves(events, f):
    """The pointer's glides as tweens: runs of moves less than 60 ms apart, from where they started to where they ended."""
    moves = [e for e in events if e["type"] == "move"]
    segs, cur = [], []
    for e in moves:
        if cur and e["t"] - cur[-1]["t"] > 0.06:
            segs.append(cur)
            cur = []
        cur.append(e)
    if cur:
        segs.append(cur)
    out = []
    last = None
    for s in segs:
        a, b = s[0], s[-1]
        start = last if last else (a["x"], a["y"])
        ta, tb = f(a["t"] - 1 / 60, False), f(b["t"], False)
        if ta is None or tb is None:
            last = (b["x"], b["y"])
            out.append({"t": f(b["t"]), "d": 0, "x": b["x"], "y": b["y"]})   # a jump inside a cut
            continue
        out.append({"t": round(ta, 3), "d": round(max(0.05, tb - ta), 3), "x0": start[0], "y0": start[1], "x": b["x"], "y": b["y"]})
        last = (b["x"], b["y"])
    return out


def camera(marks, f, size, out=(None, None), t0=0.0):
    """The camera's keyframes: for each focus mark, the scale and offset that frame its rect in an out-sized window."""
    W, H = size
    OW, OH = out[0] or globals()["OW"], out[1] or globals()["OH"]
    before = [m for m in marks if m["type"] == "focus" and m["t"] <= t0]
    cams = [{"t": 0.0, "rect": before[-1]["rect"] if before else [0, 0, W, H]}]
    for m in marks:
        if m["type"] == "focus" and m["t"] > t0:
            t = round(f(m["t"]), 3)   # a focus inside a cut takes hold where the cut lands
            if cams and cams[-1]["t"] == t and len(cams) > 1:
                cams[-1] = {"t": t, "rect": m["rect"]}
            else:
                cams.append({"t": t, "rect": m["rect"]})
    out = []
    for c in cams:
        x, y, w, h = c["rect"]
        s = min(OW / w, OH / h, 2.4)
        s = max(s, OW / W)
        cx, cy = x + w / 2, y + h / 2
        tx = min(0, max(OW - W * s, OW / 2 - cx * s))
        ty = min(0, max(OH - H * s, OH / 2 - cy * s))
        out.append({"t": c["t"], "s": round(s, 4), "x": round(tx, 1), "y": round(ty, 1)})
    return out


PAGE = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>{title}</title>
<script src="https://cdn.jsdelivr.net/npm/gsap@3.14.2/dist/gsap.min.js"></script>
<style>
  html, body {{ margin: 0; background: #0B0B0C; }}
  #root {{ position: relative; width: {OW}px; height: {OH}px; overflow: hidden; background: #0B0B0C; font-family: Inter, sans-serif; }}
  #world {{ position: absolute; left: 0; top: 0; width: {W}px; height: {H}px; transform-origin: 0 0; }}
  #world video {{ position: absolute; left: 0; top: 0; width: {W}px; height: {H}px; }}
  #cursor {{ position: absolute; left: 0; top: 0; width: 26px; height: 26px; margin: -2px 0 0 -3px; filter: drop-shadow(0 2px 4px rgba(0,0,0,0.45)); }}
  #cursor svg {{ display: block; width: 26px; height: 26px; transform-origin: 3px 2px; }}
  .ring {{ position: absolute; left: 0; top: 0; width: 44px; height: 44px; margin: -22px 0 0 -22px; border-radius: 50%; border: 3px solid #DFFF1A; opacity: 0; }}
  #say {{ position: absolute; left: 0; right: 0; bottom: 34px; display: flex; justify-content: center; pointer-events: none; }}
  .cap {{ position: absolute; bottom: 0; padding: 14px 26px 15px; border-radius: 16px; background: rgba(14,14,16,0.88); border: 1px solid rgba(255,255,255,0.12);
          color: #fff; font-size: 34px; font-weight: 600; letter-spacing: -0.01em; white-space: nowrap; opacity: 0; box-shadow: 0 10px 30px rgba(0,0,0,0.35); }}
  #fade {{ position: absolute; inset: 0; background: #0B0B0C; opacity: 1; pointer-events: none; }}
</style>
</head>
<body>
<div id="root" data-composition-id="main" data-start="0" data-width="{OW}" data-height="{OH}" data-duration="{dur}">
  <div id="world">
{videos}
    <div id="cursor"><svg viewBox="0 0 24 24"><path d="M3.5 2.2 L3.5 19.6 L8.2 15.3 L11.1 21.8 L14.2 20.4 L11.4 14.1 L17.8 13.6 Z" fill="#fff" stroke="#111" stroke-width="1.4" stroke-linejoin="round"/></svg></div>
{rings}
  </div>
  <div id="say">
{caps}
  </div>
  <div id="fade"></div>
</div>
<script>
  const CAM = {cam};
  const MOVES = {moves};
  const CLICKS = {clicks};
  const SAYS = {says};
  const DUR = {dur};
  const tl = gsap.timeline({{ paused: true }});
  // the camera: each focus eases in over 0.8 s
  tl.set("#world", {{ x: CAM[0].x, y: CAM[0].y, scale: CAM[0].s }}, 0);
  CAM.slice(1).forEach((c) => tl.to("#world", {{ x: c.x, y: c.y, scale: c.s, duration: 0.8, ease: "power3.inOut" }}, Math.max(0, c.t - 0.15)));
  // the pointer, glide by glide
  const first = MOVES.find((m) => m.x0 != null) || {{ x0: {W} / 2, y0: {H} + 40 }};
  tl.set("#cursor", {{ x: first.x0, y: first.y0 }}, 0);
  MOVES.forEach((m) => m.d ? tl.fromTo("#cursor", {{ x: m.x0, y: m.y0 }}, {{ x: m.x, y: m.y, duration: m.d, ease: "power2.inOut", immediateRender: false }}, m.t)
                          : tl.set("#cursor", {{ x: m.x, y: m.y }}, m.t));
  // a click: the pointer dips and a ring opens where it pressed
  CLICKS.forEach((c, i) => {{
    tl.fromTo("#cursor svg", {{ scale: 1 }}, {{ scale: 0.82, duration: 0.08, ease: "power1.out", immediateRender: false }}, c.t);
    tl.to("#cursor svg", {{ scale: 1, duration: 0.18, ease: "power2.out" }}, c.t + 0.1);
    tl.fromTo("#ring" + i, {{ x: c.x, y: c.y, scale: 0.4, opacity: 0.9 }}, {{ scale: 1.5, opacity: 0, duration: 0.55, ease: "power2.out", immediateRender: false }}, c.t);
  }});
  // captions: each rises in and stays until the next
  SAYS.forEach((s, i) => {{
    tl.fromTo("#cap" + i, {{ y: 14, opacity: 0 }}, {{ y: 0, opacity: 1, duration: 0.45, ease: "power3.out", immediateRender: false }}, s.t);
    const end = i + 1 < SAYS.length ? SAYS[i + 1].t - 0.05 : DUR - 0.45;
    tl.to("#cap" + i, {{ opacity: 0, y: -6, duration: 0.25, ease: "power2.in" }}, Math.max(s.t + 0.6, end - 0.25));
  }});
  // in from dark and back to it, so the loop joins
  tl.fromTo("#fade", {{ opacity: 1 }}, {{ opacity: 0, duration: 0.35, ease: "none" }}, 0);
  tl.fromTo("#fade", {{ opacity: 0 }}, {{ opacity: 1, duration: 0.4, ease: "none", immediateRender: false }}, DUR - 0.42);
  window.__timelines = window.__timelines || {{}};
  window.__timelines["main"] = tl;
</script>
</body>
</html>
"""


def page(name, spec):
    take = spec.get("take", name)
    meta = json.load(open(os.path.join(FOOTAGE, take + ".json")))
    W, H = meta["size"]
    if "focus" in spec:   # the clip frames the take its own way: [{"t": seconds into the take, "rect": [x, y, w, h]}]
        meta["marks"] = [m for m in meta["marks"] if m["type"] != "focus"] + [{"type": "focus", **m} for m in spec["focus"]]
    f, dur, spans = keep_map(spec.get("cuts"), meta["duration"])
    dur = round(dur, 3)
    videos = "\n".join(f'    <video id="take{i}" class="clip" muted playsinline src="assets/take.mp4" data-start="{at:.3f}" data-duration="{b - a:.3f}" '
                       f'data-media-start="{a:.3f}" data-track-index="0"></video>' for i, (a, b, at) in enumerate(spans))
    clicks = [{"t": round(f(e["t"]), 3), "x": e["x"], "y": e["y"]} for e in meta["events"] if e["type"] == "down" and f(e["t"], False) is not None]
    says = spec.get("say") or [{"t": m["t"], "text": m["text"]} for m in meta["marks"] if m["type"] == "say"]
    says = [{"t": round(max(0.25, f(s["t"]) if "t" in s else 0), 3), "text": s["text"]} for s in says]
    rings = "\n".join(f'    <div class="ring" id="ring{i}"></div>' for i in range(len(clicks)))
    caps = "\n".join(f'    <div class="cap" id="cap{i}">{html.escape(s["text"])}</div>' for i, s in enumerate(says))
    return PAGE.format(title=html.escape(spec.get("title", name)), OW=OW, OH=OH, W=W, H=H, dur=dur, videos=videos, rings=rings, caps=caps,
                       cam=json.dumps(camera(meta["marks"], f, (W, H))), moves=json.dumps(cursor_moves(meta["events"], f)),
                       clicks=json.dumps(clicks), says=json.dumps(says)), dur


def build(name, spec):
    d = os.path.join(BUILD, name)
    os.makedirs(os.path.join(d, "assets"), exist_ok=True)
    src = os.path.join(FOOTAGE, spec.get("take", name) + ".mp4")
    dst = os.path.join(d, "assets", "take.mp4")
    if os.path.exists(dst):
        os.remove(dst)
    os.link(src, dst)
    html_, dur = page(name, spec)
    open(os.path.join(d, "index.html"), "w").write(html_)
    return d, dur


def render(name, spec):
    d, dur = build(name, spec)
    raw = os.path.join(d, "render.mp4")
    hf("render", "--output", raw, cwd=d)
    out = os.path.join(REPO, spec["out"])
    os.makedirs(os.path.dirname(out), exist_ok=True)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", raw, "-an", "-c:v", "libx264", "-preset", "veryslow", "-crf", str(spec.get("crf", 27)),
                    "-pix_fmt", "yuv420p", "-r", "30", "-movflags", "+faststart", out], check=True)
    print(f"  {spec['out']}  {dur:.1f}s  {os.path.getsize(out) // 1024} KB")


def main():
    clips = json.load(open(os.path.join(HERE, "clips.json")))
    names = [a for a in sys.argv[1:] if not a.startswith("--")] or list(clips)
    for n in names:
        if n not in clips:
            sys.exit(f"no clip named {n} in clips.json")
        if "--preview" in sys.argv:
            d, _ = build(n, clips[n])
            hf("preview", cwd=d)
        else:
            render(n, clips[n])


if __name__ == "__main__":
    main()
