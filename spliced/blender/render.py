"""Run inside Blender by `spliced film render` for a scene made in Blender (cut.py):

  blender -b --factory-startup --disable-autoexec scene.blend --python-exit-code 1 --python render.py -- --out <folder> --deps <json>
          --tools <Spliced's folder> --project <the project> [--closed] [--first N --last M] [--test]

It picks the GPU for this process only (Metal on a Mac, else OptiX, CUDA, HIP or oneAPI; the person's saved
preferences are left as they are), writes numbered PNGs into --out, and keeps the frames already there, so a render
that was stopped goes on where it stopped. --deps gets the files the .blend links (caches, textures, motion), how many
frames there are, the device, and the seconds a frame took. --test renders only the first, middle and last frame.

Before anything is rendered it looks at where the .blend would save files of its own (`saves`): its File Output nodes, its
simulation caches and its OSL scripts; and at Freestyle's settings. A node that saves outside --out, a cache outside
--project, or something this check can't read, and nothing is rendered: --deps gets why, in a sentence, as "refused".

--closed: Blender runs in a lock that keeps it to the project (blenderlock.py). A file the .blend uses and can't be read there would
be missing from the picture, so it is named the same way instead.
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


OUT, DEPS, PROJECT = arg("--out"), arg("--deps"), arg("--project")
sys.path.append(arg("--tools"))   # (Spliced's own modules)
import writefile  # noqa: E402

TEST = "--test" in argv
sc = bpy.context.scene
r = sc.render
if arg("--first") is not None:
    sc.frame_start, sc.frame_end = int(arg("--first")), int(arg("--last"))


WRITTEN_FOR = "4.2 to 5.3"   # the Blender versions whose field names `saves` was written from


class Refused(Exception):
    """Why nothing is rendered, in a sentence."""


def unknown(what):
    return Refused(f"Spliced checks where a .blend saves files before it renders, and couldn't read {what}. The check was written for "
                   f"Blender {WRITTEN_FOR}, and this is Blender {bpy.app.version_string}")


def of(thing, field, what):
    """A field the check needs. One that isn't there means this Blender isn't the one the check knows."""
    try:
        return getattr(thing, field)
    except AttributeError:
        raise unknown(f"{what} ({field})")


def named(thing):
    """A thing's name as a sentence can hold it."""
    return '"' + " ".join(str(getattr(thing, "name", "")).split())[:60] + '"'


def place(path, owner=None, blend=None):
    """Where Blender would save at `path`; `blend` is the file a path that starts with // goes by, when it is known. None when it
    can't be told: a name filled in as it is saved, or a path beside a library's own file."""
    path = str(path)
    if os.sep == "\\":
        path = path.replace("\\", "/")
    if any(c in path for c in "{\\\0") or path.startswith("///") or len(path) > 900:
        return None
    if path.startswith("//"):
        blend = blend or ("" if getattr(owner, "library", None) else bpy.data.filepath)
        if not blend:
            return None
        path = os.path.join(os.path.dirname(blend), path[2:])
    return path


def within(path, folder, owner=None, blend=None):
    """Is what would be saved at `path` in `folder`? Not when it can't be told where that is."""
    path = place(path, owner, blend)
    if path is None:
        return False
    out = os.path.realpath(folder)
    ways = {os.path.realpath(path), os.path.realpath(os.path.normpath(path))}
    return all(p.startswith(out + os.sep) or (p == out and path.endswith("/")) for p in ways)


def links_out(path, folder):
    """Does a link in the folder at `path` lead out of `folder`?"""
    if not os.path.isdir(path):
        return False
    with os.scandir(path) as entries:
        return any(e.is_symlink() and not within(e.path, folder) for e in entries)


def node_files(node):
    """What a File Output node saves: the folder, then the name each picture's own begins with."""
    what = f"the File Output node {named(node)}"
    if hasattr(node, "file_output_items"):   # (Blender 5)
        start = str(of(node, "directory", what)) + "/" + str(of(node, "file_name", what))
        return [start] + [start + str(of(i, "name", what)) for i in node.file_output_items]
    base = str(of(node, "base_path", what))
    slots = [base + "/" + str(of(s, "path", what)) for s in of(node, "file_slots", what)]
    return slots + [base if of(of(node, "format", what), "file_format", what) == "OPEN_EXR_MULTILAYER" else base + "/"]


def look_at_nodes():
    """Every compositor in the file: each scene's, the groups, and the groups in those."""
    todo, seen = [], []
    for s in bpy.data.scenes:
        fields = [f for f in ("compositing_node_group", "node_tree") if hasattr(s, f)]   # (Blender 5, and before)
        if not fields:
            raise unknown(f"the compositor of the scene {named(s)}")
        todo += [getattr(s, f) for f in fields]
    todo += [g for g in bpy.data.node_groups if of(g, "bl_idname", f"the node group {named(g)}") == "CompositorNodeTree"]
    while todo:
        tree = todo.pop()
        if tree is None or tree in seen:
            continue
        seen.append(tree)
        for node in of(tree, "nodes", f"the compositor {named(tree)}"):
            kind = of(node, "bl_idname", f"the node {named(node)}")
            if kind == "CompositorNodeOutputFile":
                if not all(within(p, OUT, tree) for p in node_files(node)):
                    raise Refused(f"the File Output node {named(node)} saves pictures outside this scene's take. Remove the node in Blender and "
                                  "save the file: Spliced saves the frames itself")
            elif kind == "CompositorNodeGroup":
                todo.append(of(node, "node_tree", f"the node group {named(node)}"))
            elif any(hasattr(node, f) for f in ("base_path", "file_slots", "file_output_items")):
                raise unknown(f"the node {named(node)}, which saves files")
            else:
                todo.append(getattr(node, "node_tree", None))   # (an add-on's own kind of group)


def kept(folder, owner, blend=None):
    """Is a simulation's folder in the project? None named: Blender's own place for it, beside the .blend."""
    beside = "//blendcache_" + os.path.splitext(os.path.basename(blend or bpy.data.filepath))[0]
    folder = str(folder or beside) + "/"
    return bool(PROJECT) and within(folder, PROJECT, owner, blend) and not links_out(place(folder, owner, blend), PROJECT)


def look_at_cache(cache, what, owner):
    if cache is not None:
        for one in (cache, *of(cache, "point_caches", what)):   # (each in its list, not only the one in use)
            look_at_one_cache(one, what, owner)


def look_at_one_cache(cache, what, owner):
    if any(c in str(of(cache, "name", what)) for c in "/\\"):
        raise Refused(f"{what} has a cache with a slash in its name. Give the cache a plain name in Blender and save")
    external, path = (of(cache, f, what) for f in ("use_external", "filepath"))
    of(cache, "use_disk_cache", what)
    fix = "give it a folder in the project, bake it again and save"
    blends, library = [bpy.data.filepath], getattr(owner, "library", None)
    if library is not None:   # (linked: its cache can be beside its own .blend, or beside this one)
        blends.append(place(of(library, "filepath", what)))
        fix = "bring the .blend it is linked from into the project, link it from there and save"
    if (external and not path) or not all(b and kept(f, owner, b) for b in blends for f in {"", str(path)}):
        raise Refused(f"{what} keeps its cache outside the project, or in a place that can't be told. In Blender, {fix}")


FLUID = {"config", "data", "guiding", "mesh", "noise", "particles", "script"}   # what a fluid's cache is made of


def fluids_own(folder, owner):
    """Is this folder a fluid's cache and nothing else? A cache gets a folder of its own."""
    folder = os.path.realpath(place(folder, owner))
    if folder in (os.path.realpath(PROJECT), os.path.realpath(os.path.dirname(bpy.data.filepath))):
        return False
    return not os.path.exists(folder) or set(os.listdir(folder)) <= FLUID | {".DS_Store"}   # (the Finder's own note)


def look_at_bakes(m, what, owner):
    """A geometry nodes modifier's simulations and bakes: in the .blend, or in a folder."""
    for bake in of(m, "bakes", what):
        target = of(bake, "bake_target", what)
        if target == "INHERIT":
            target = of(m, "bake_target", what)
        if target == "PACKED":
            continue
        if target != "DISK":
            raise unknown(f"{what} (bake_target)")
        folder = of(bake, "directory", what) if of(bake, "use_custom_path", what) else of(m, "bake_directory", what)
        if not kept(folder, owner):
            raise Refused(f"{what} keeps its bake outside the project, or in a place that can't be told. In Blender, give it a folder in the "
                          "project, bake it again and save")


def look_at_caches():
    for s in bpy.data.scenes:
        world = of(s, "rigidbody_world", f"the scene {named(s)}")
        if world is not None:
            what = f"the rigid body world of the scene {named(s)}"
            look_at_cache(of(world, "point_cache", what), what, s)
    for o in bpy.data.objects:
        for m in of(o, "modifiers", f"the object {named(o)}"):
            what = f"the modifier {named(m)} of the object {named(o)}"
            kind = of(m, "type", what)
            if kind in ("CLOTH", "SOFT_BODY") or hasattr(m, "point_cache"):
                look_at_cache(of(m, "point_cache", what), what, o)
            elif kind == "DYNAMIC_PAINT":
                canvas = of(m, "canvas_settings", what)
                for surface in of(canvas, "canvas_surfaces", what) if canvas is not None else ():
                    look_at_cache(of(surface, "point_cache", what), what, o)
            elif kind == "FLUID" and of(m, "fluid_type", what) == "DOMAIN":
                folder = of(of(m, "domain_settings", what), "cache_directory", what)
                if not folder or not kept(folder, o):
                    raise Refused(f"{what} keeps its fluid cache outside the project, or in a place that can't be told. In Blender, give it a "
                                  "Cache Directory in the project, bake it again and save")
                if not fluids_own(folder, o):
                    raise Refused(f"{what} keeps its fluid cache in a folder that holds other things. In Blender, give it a Cache Directory of "
                                  "its own in the project, bake it again and save")
            elif kind == "NODES":
                look_at_bakes(m, what, o)
        for p in of(o, "particle_systems", f"the object {named(o)}"):
            what = f"the particles {named(p)} of the object {named(o)}"
            look_at_cache(of(p, "point_cache", what), what, o)
            cloth = of(p, "cloth", what)   # (hair that moves)
            if cloth is not None:
                look_at_cache(of(cloth, "point_cache", what), what, o)


def look_at_osl():
    """OSL scripts kept in files, in every shader and in a camera's own lens: the script and what is made of it stay in the project."""
    trees = [(g, g) for g in bpy.data.node_groups if of(g, "bl_idname", f"the node group {named(g)}") == "ShaderNodeTree"]
    for kind in ("materials", "worlds", "lights", "linestyles"):
        trees += [(of(x, "node_tree", f"the shader {named(x)}"), x) for x in of(bpy.data, kind, "this file's shaders")]
    files = []
    for tree, owner in trees:
        for node in of(tree, "nodes", f"the shader {named(owner)}") if tree is not None else ():
            what = f"the Script node {named(node)} of {named(owner)}"
            if of(node, "bl_idname", what) == "ShaderNodeScript":
                files.append((of(node, "filepath", what), what, owner))
    for camera in of(bpy.data, "cameras", "this file's cameras"):
        what = f"the camera {named(camera)}"
        if hasattr(camera, "custom_filepath"):   # (since Blender 4.5)
            files.append((camera.custom_filepath, what, camera))
    for path, what, owner in files:
        made = os.path.splitext(str(path))[0] + ".oso"
        if path and not (PROJECT and within(path, PROJECT, owner) and within(made, PROJECT, owner)):
            raise Refused(f"{what} uses an OSL script outside the project, or in a place that can't be told. Bring the script into the project, "
                          "choose it there and save")


def look_at_freestyle():
    """Freestyle is rendered from its Parameter Editor only, with no style module. Names with a backslash aren't rendered while Freestyle is on."""
    for s in bpy.data.scenes:
        if not of(of(s, "render", f"the scene {named(s)}"), "use_freestyle", f"the scene {named(s)}"):
            continue
        for layer in of(s, "view_layers", f"the scene {named(s)}"):
            what = f"the view layer {named(layer)}"
            settings = of(layer, "freestyle_settings", what)
            if of(settings, "mode", what) != "EDITOR":
                raise Refused(f"Freestyle's Python scripting mode isn't rendered; use the Parameter Editor. It is on in {what}")
            if any(of(m, "script", what) is not None for m in of(settings, "modules", what)):
                raise Refused(f"Freestyle's Python scripting mode isn't rendered; use the Parameter Editor. {what[0].upper() + what[1:]} has a style "
                              "module: remove it in Blender and save")
            if any("\\" in str(of(x, "name", what)) for x in (layer, *of(settings, "linesets", what))):
                raise Refused(f"{what}, or a line set in it, has a backslash in its name, and Freestyle is on. Give it a plain name in Blender and save")


def saves():
    """Why this .blend isn't rendered, or None: its pictures go into this take's folder, and its caches are in the project."""
    try:
        if links_out(OUT, OUT):
            raise Refused("this take's folder holds a link that leads out of it. Take the link out of the folder")
        look_at_nodes()
        look_at_caches()
        look_at_osl()
        look_at_freestyle()
    except Refused as e:
        return str(e)
    except Exception as e:   # (whatever went wrong, it wasn't looked at to the end)
        return str(unknown(f"this file ({type(e).__name__})"))


def used():
    """Every file the .blend uses, by the names it has for them."""
    out = set()
    try:
        out.update(p for p in bpy.utils.blend_paths(absolute=True) if p)
    except Exception:
        pass
    for o in sc.objects:
        for m in o.modifiers:
            if m.type == "MESH_CACHE" and m.filepath:
                out.add(bpy.path.abspath(m.filepath))
    return out


def shut(p):
    """Is this file, folder or numbered set of pictures (<UDIM>) there, and closed to Blender?"""
    try:
        if os.path.isdir(p):
            os.listdir(p)
        elif "<" in os.path.basename(p):
            os.listdir(os.path.dirname(p))
        else:
            open(p, "rb").close()
    except PermissionError:
        return True
    except (OSError, ValueError):
        return False
    return False


def missed():
    """Why a scene that uses files from outside the project isn't rendered, or None."""
    out = sorted({os.path.normpath(p) for p in used() if shut(p)}) if "--closed" in argv else []
    if not out:
        return None
    n = len(out)
    return (f"it uses {'a file' if n == 1 else f'{n} files'} Blender can't read here, from outside the project: {', '.join(out[:3])}{f' and {n - 3} more' if n > 3 else ''}. "
            f"Put {'it' if n == 1 else 'them'} in the project, or pack {'it' if n == 1 else 'them'} into the .blend in Blender (File, External Data, Pack Resources), then render again")


why = saves() or missed()
if why:
    print(f"Spliced: not rendered: {why}", flush=True)
    if DEPS:
        with writefile.writing(DEPS) as f:
            json.dump({"refused": why}, f)
    sys.exit(1)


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

deps = sorted(os.path.normpath(p) for p in used() if os.path.isfile(p))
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
