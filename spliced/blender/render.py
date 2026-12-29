"""Run inside Blender by `spliced film render` for a scene made in Blender (cut.py):

  blender -b --factory-startup --disable-autoexec scene.blend --python-exit-code 1 --python render.py -- --out <folder> --deps <json>
          --tools <Spliced's folder> [--first N --last M] [--test]

It picks the GPU for this process only (Metal on a Mac, else OptiX, CUDA, HIP or oneAPI; the person's saved
preferences are left as they are), writes numbered PNGs into --out, and keeps the frames already there, so a render
that was stopped goes on where it stopped. --deps gets the files the .blend links (caches, textures, motion), how many
frames there are, the device, and the seconds a frame took. --test renders only the first, middle and last frame.
"""
import sys

# Modules come from Blender's own Python and Spliced only, never from the folder Blender was started in (the .blend's). First of all:
sys.path[:] = [p for p in sys.path if p not in ("", ".")]
import os  # noqa: E402  (Python has loaded it by itself before any script runs)
sys.path[:] = [p for p in sys.path if os.path.isabs(p) and os.path.realpath(p) != os.path.realpath(os.getcwd())]

import json  # noqa: E402
import time  # noqa: E402

import bpy  # noqa: E402

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []


def arg(name, default=None):
    return argv[argv.index(name) + 1] if name in argv else default


OUT, DEPS = arg("--out"), arg("--deps")
sys.path.append(arg("--tools"))   # (Spliced's own modules)
import writefile  # noqa: E402

TEST = "--test" in argv
sc = bpy.context.scene
r = sc.render
if arg("--first") is not None:
    sc.frame_start, sc.frame_end = int(arg("--first")), int(arg("--last"))


def gpu():
    """The GPU for this render, or "CPU". Cycles only; Eevee uses the GPU on its own."""
    if r.engine != "CYCLES":
        return r.engine
    prefs = bpy.context.preferences.addons["cycles"].preferences
    order = ["METAL"] if sys.platform == "darwin" else ["OPTIX", "CUDA", "HIP", "ONEAPI"]
    for kind in order:
        try:
            prefs.compute_device_type = kind
        except TypeError:
            continue
        prefs.refresh_devices()
        found = [d for d in prefs.devices if d.type == kind]
        if found:
            for d in prefs.devices:
                d.use = d.type == kind
            sc.cycles.device = "GPU"
            return f"{kind}: " + ", ".join(d.name for d in found)
    sc.cycles.device = "CPU"
    return "CPU (no GPU found: a render started from a sandbox may not see it)"


device = gpu()
os.makedirs(OUT, exist_ok=True)
if r.image_settings.file_format not in ("PNG", "OPEN_EXR", "OPEN_EXR_MULTILAYER", "JPEG", "TIFF"):
    r.image_settings.file_format = "PNG"   # never a movie: frames are what a stopped render can go on from
r.filepath = os.path.join(OUT, "####")
r.use_file_extension = True
r.use_overwrite = False    # a frame that is there is kept
r.use_placeholder = False  # and one that isn't finished never looks as if it were

deps = set()
try:
    deps.update(p for p in bpy.utils.blend_paths(absolute=True) if p)
except Exception:
    pass
for o in sc.objects:
    for m in o.modifiers:
        if m.type == "MESH_CACHE" and m.filepath:
            deps.add(bpy.path.abspath(m.filepath))
deps = sorted(os.path.normpath(p) for p in deps if os.path.isfile(p))
total = sc.frame_end - sc.frame_start + 1
info = {"deps": deps, "total": 3 if TEST else total, "device": device, "frames": [sc.frame_start, sc.frame_end]}


def write():
    if DEPS:
        with writefile.writing(DEPS) as f:
            json.dump(info, f, indent=1)


write()
print(f"Spliced: {total} frames, {sc.frame_start}-{sc.frame_end}, on {device}, into {OUT}", flush=True)

times = []
if TEST:
    for k in sorted({sc.frame_start, (sc.frame_start + sc.frame_end) // 2, sc.frame_end}):
        t0 = time.monotonic()
        sc.frame_set(k)
        r.filepath = os.path.join(OUT, f"{k:04d}")
        bpy.ops.render.render(write_still=True)
        times.append(round(time.monotonic() - t0, 2))
        print(f"Spliced: frame {k} took {times[-1]} s", flush=True)
else:
    clock = {}
    bpy.app.handlers.render_pre.append(lambda *_: clock.__setitem__("t", time.monotonic()))
    bpy.app.handlers.render_post.append(lambda *_: times.append(round(time.monotonic() - clock.get("t", time.monotonic()), 2)))
    bpy.ops.render.render(animation=True)
if times:
    info["spf"] = round(sum(times) / len(times), 2)
    info["times"] = times[-50:]
write()
