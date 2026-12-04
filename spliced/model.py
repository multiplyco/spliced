"""3D models for films: what a .glb or .gltf holds, read without a 3D program, so an agent never opens the file.

A model made in Blender (File > Export > glTF 2.0, as .glb) goes under remotion/public/ and a film shows it with the film
kit's <Model> (remotion/docs/THREE.md). This says what the film code needs from it: its parts by name (a `screen` goes on
one), its animations and how long each runs (a `clip`, played at film time), its size, and anything that would fail to
load or render slowly, with the fix in Blender.

usage:
  spliced model                       the models in this project, with their size, parts and clips
  spliced model <file> [--json]       one model: parts, clips, size, materials, textures, and what to fix
A file is a path on this machine, in the project, or under remotion/public/ (as a film's <Model src> names it).
"""
import json, math, os, struct, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import paths

EXT = (".glb", ".gltf")
SKIP_DIRS = {"node_modules", ".git", ".cache", "library", "renders", "out", "__pycache__"}
COMPONENT = {5120: ("b", 1), 5121: ("B", 1), 5122: ("h", 2), 5123: ("H", 2), 5125: ("I", 4), 5126: ("f", 4)}
WIDTH = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4, "MAT2": 4, "MAT3": 9, "MAT4": 16}
# What the kit's loader can and can't open (src/lib/three/Model.tsx: GLTFLoader with the meshopt decoder).
WONT_LOAD = {
    "KHR_draco_mesh_compression": "it is Draco-compressed, which the film kit's loader doesn't decode: export again with Compression off",
    "KHR_texture_basisu": "its textures are KTX2 (Basis), which the film kit's loader doesn't decode: export with Images set to Automatic, PNG or JPEG",
}
BUDGET = {"triangles": 1_500_000, "texture": 4096, "bytes": 150 * 1024 * 1024}


def _mat(node):
    """A node's local transform as a 4x4 column-major list."""
    if "matrix" in node:
        return list(node["matrix"])
    tx, ty, tz = node.get("translation", (0, 0, 0))
    x, y, z, w = node.get("rotation", (0, 0, 0, 1))
    sx, sy, sz = node.get("scale", (1, 1, 1))
    r = [1 - 2 * (y * y + z * z), 2 * (x * y + z * w), 2 * (x * z - y * w),
         2 * (x * y - z * w), 1 - 2 * (x * x + z * z), 2 * (y * z + x * w),
         2 * (x * z + y * w), 2 * (y * z - x * w), 1 - 2 * (x * x + y * y)]
    return [r[0] * sx, r[1] * sx, r[2] * sx, 0, r[3] * sy, r[4] * sy, r[5] * sy, 0, r[6] * sz, r[7] * sz, r[8] * sz, 0, tx, ty, tz, 1]


def _mul(a, b):
    return [sum(a[k * 4 + r] * b[c * 4 + k] for k in range(4)) for c in range(4) for r in range(4)]


def _apply(m, p):
    return tuple(m[r] * p[0] + m[4 + r] * p[1] + m[8 + r] * p[2] + m[12 + r] for r in range(3))


def _image_size(data):
    """(width, height) of a PNG or JPEG from its first bytes, or None."""
    if data[:8] == b"\x89PNG\r\n\x1a\n" and len(data) >= 24:
        return struct.unpack(">II", data[16:24])
    if data[:2] == b"\xff\xd8":
        i = 2
        while i + 9 < len(data):
            if data[i] != 0xFF:
                i += 1
                continue
            marker, size = data[i + 1], struct.unpack(">H", data[i + 2:i + 4])[0]
            if 0xC0 <= marker <= 0xCF and marker not in (0xC4, 0xC8, 0xCC):
                h, w = struct.unpack(">HH", data[i + 5:i + 9])
                return w, h
            i += 2 + size
    return None


def read(path):
    """(gltf JSON, the binary chunk or None, folder for files it names). Raises ValueError for a file that isn't one."""
    with open(path, "rb") as f:
        data = f.read()
    if path.lower().endswith(".glb") or data[:4] == b"glTF":
        if len(data) < 20 or data[:4] != b"glTF":
            raise ValueError("not a .glb file (it doesn't start with glTF)")
        version, = struct.unpack("<I", data[4:8])
        if version != 2:
            raise ValueError(f"a glTF {version} file; the kit reads glTF 2.0 (export it again from Blender)")
        i, js, binary = 12, None, None
        while i + 8 <= len(data):
            n, kind = struct.unpack("<II", data[i:i + 8])
            chunk = data[i + 8:i + 8 + n]
            if kind == 0x4E4F534A:
                js = json.loads(chunk.decode("utf-8"))
            elif kind == 0x004E4942:
                binary = chunk
            i += 8 + n
        if js is None:
            raise ValueError("a .glb with no JSON chunk")
        return js, binary, os.path.dirname(path)
    try:
        return json.loads(data.decode("utf-8")), None, os.path.dirname(path)
    except ValueError as e:
        raise ValueError(f"not a glTF file: {e}")


def _buffer(gltf, binary, folder, i):
    b = (gltf.get("buffers") or [])[i]
    if "uri" not in b:
        return binary
    uri = b["uri"]
    if uri.startswith("data:"):
        import base64
        return base64.b64decode(uri.split(",", 1)[1])
    p = os.path.join(folder, uri)
    with open(p, "rb") as f:
        return f.read()


def inspect(path):
    """Everything a film needs to know about a model, as a dict (see `spliced model <file> --json`)."""
    gltf, binary, folder = read(path)
    nodes, meshes, accessors = gltf.get("nodes") or [], gltf.get("meshes") or [], gltf.get("accessors") or []
    problems, notes = [], []
    required = gltf.get("extensionsRequired") or []
    for ext in required:
        if ext in WONT_LOAD:
            problems.append(f"won't load: {WONT_LOAD[ext]}")
    used = gltf.get("extensionsUsed") or []

    # parts: every node with a mesh, its world size, triangles and whether it has UVs (a screen needs them)
    world, parent = {}, {}
    for i, n in enumerate(nodes):
        for c in n.get("children") or []:
            parent[c] = i

    def world_of(i):
        if i not in world:
            world[i] = _mul(world_of(parent[i]), _mat(nodes[i])) if i in parent else _mat(nodes[i])
        return world[i]

    lo, hi = [math.inf] * 3, [-math.inf] * 3
    parts, triangles, vertices = [], 0, 0
    tri_of_mesh = []
    for m in meshes:
        tris, verts, uv = 0, 0, True
        for prim in m.get("primitives") or []:
            pos = accessors[prim["attributes"]["POSITION"]] if "POSITION" in prim.get("attributes", {}) else {}
            n_idx = accessors[prim["indices"]]["count"] if "indices" in prim else pos.get("count", 0)
            mode = prim.get("mode", 4)
            tris += n_idx // 3 if mode == 4 else max(0, n_idx - 2) if mode in (5, 6) else 0
            verts += pos.get("count", 0)
            uv = uv and "TEXCOORD_0" in prim.get("attributes", {})
        tri_of_mesh.append((tris, verts, uv))
    for i, n in enumerate(nodes):
        if "mesh" not in n:
            continue
        m = meshes[n["mesh"]]
        tris, verts, uv = tri_of_mesh[n["mesh"]]
        triangles += tris
        vertices += verts
        for prim in m.get("primitives") or []:
            a = accessors[prim["attributes"]["POSITION"]] if "POSITION" in prim.get("attributes", {}) else None
            if a and "min" in a and "max" in a:
                mn, mx = a["min"], a["max"]
                for corner in ((x, y, z) for x in (mn[0], mx[0]) for y in (mn[1], mx[1]) for z in (mn[2], mx[2])):
                    p = _apply(world_of(i), corner)
                    lo, hi = [min(a_, b_) for a_, b_ in zip(lo, p)], [max(a_, b_) for a_, b_ in zip(hi, p)]
        parts.append({"name": n.get("name") or m.get("name") or "", "triangles": tris, "uv": uv,
                      **({"skinned": True} if "skin" in n else {}), **({"shapes": len(m.get("weights") or (m.get("primitives") or [{}])[0].get("targets") or [])} if (m.get("primitives") or [{}])[0].get("targets") else {})})
    size = [round(h - l, 3) for l, h in zip(lo, hi)] if lo[0] != math.inf else None
    unnamed = sum(1 for p in parts if not p["name"])

    # animations: their names and lengths (the longest keyframe time of their samplers)
    animations = []
    for k, a in enumerate(gltf.get("animations") or []):
        end = 0.0
        for s in a.get("samplers") or []:
            acc = accessors[s["input"]]
            end = max(end, float((acc.get("max") or [0])[0]))
        targets = sorted({nodes[c["target"]["node"]].get("name") or f"node {c['target']['node']}" for c in a.get("channels") or [] if "node" in c.get("target", {})})
        animations.append({"name": a.get("name") or f"animation {k}", "seconds": round(end, 3), "moves": targets})

    # textures: how big each picture is
    images = []
    for k, im in enumerate(gltf.get("images") or []):
        data, where = None, im.get("uri") or "embedded"
        try:
            if "bufferView" in im:
                v = gltf["bufferViews"][im["bufferView"]]
                buf = _buffer(gltf, binary, folder, v.get("buffer", 0)) or b""
                data = buf[v.get("byteOffset", 0):v.get("byteOffset", 0) + v["byteLength"]]
            elif im.get("uri", "").startswith("data:"):
                import base64
                data = base64.b64decode(im["uri"].split(",", 1)[1])
            elif im.get("uri"):
                p = os.path.join(folder, im["uri"])
                if not os.path.isfile(p):
                    problems.append(f"won't load: its texture {im['uri']} isn't beside it (export as .glb to carry textures inside)")
                else:
                    with open(p, "rb") as f:
                        data = f.read(65536)
        except (OSError, KeyError, IndexError, ValueError):
            data = None
        dims = _image_size(data) if data else None
        images.append({"name": im.get("name") or where, "mime": im.get("mimeType") or "", "size": list(dims) if dims else None,
                       "bytes": len(data) if data and "bufferView" in im else None})
    big = [i for i in images if i["size"] and max(i["size"]) > BUDGET["texture"]]
    for i in big:
        problems.append(f"slow: texture {i['name']} is {i['size'][0]}x{i['size'][1]}; 2048 is plenty for a film (Blender: scale the image, or bake at 2K)")
    if triangles > BUDGET["triangles"]:
        problems.append(f"slow: {triangles:,} triangles; keep a model under {BUDGET['triangles']:,} (Blender: a Decimate modifier, applied on export)")
    nbytes = os.path.getsize(path)
    if nbytes > BUDGET["bytes"]:
        problems.append(f"slow: {nbytes / 1048576:.0f} MB; textures are usually why (see above)")
    if "KHR_lights_punctual" in used:
        notes.append("it carries Blender's lights, which add to the stage's own; leave them out of the export (Include > Punctual Lights off) unless the shot needs them")
    if gltf.get("cameras"):
        notes.append("it carries a camera, which the stage doesn't use: the film's Camera and shots frame it")
    if unnamed:
        notes.append(f"{unnamed} part(s) have no name: name them in Blender to put a screen or a finish on one")
    if "EXT_meshopt_compression" in used:
        notes.append("meshopt-compressed: the kit's loader decodes it")
    if path.lower().endswith(".gltf") and any((b.get("uri") or "").endswith(".bin") for b in gltf.get("buffers") or []):
        notes.append("a .gltf with its data in separate files: .glb keeps it in one file, which is easier to move")
    return {"file": paths.rel(path) if path.startswith(paths.ROOT + os.sep) else path, "bytes": nbytes,
            "names": sorted({n["name"] for n in nodes if n.get("name")}),
            "generator": (gltf.get("asset") or {}).get("generator", ""), "size": size, "triangles": triangles, "vertices": vertices,
            "parts": parts, "animations": animations, "materials": [m.get("name") or f"material {k}" for k, m in enumerate(gltf.get("materials") or [])],
            "textures": images, "problems": problems, "notes": notes}


def public_src(path):
    """What a film's <Model src> says for a file under remotion/public/, or None."""
    pub = os.path.realpath(os.path.join(paths.REMOTION, "public")) + os.sep
    real = os.path.realpath(path)
    return real[len(pub):].replace(os.sep, "/") if real.startswith(pub) else None


def find(arg):
    """A model file from what someone typed: a path here, in the project, or under remotion/public/."""
    arg = os.path.expanduser(arg)
    for p in (arg, os.path.join(paths.ROOT, arg), os.path.join(paths.REMOTION, "public", arg)):
        if os.path.isfile(p):
            return os.path.abspath(p)
    return None


def models():
    """Every .glb and .gltf in the project (not in packages, renders or the library)."""
    out = []
    for d, dirs, names in os.walk(paths.ROOT):
        dirs[:] = sorted(x for x in dirs if x not in SKIP_DIRS and not x.startswith("."))
        out += [os.path.join(d, n) for n in sorted(names) if n.lower().endswith(EXT)]
    return out


def _size(s):
    return " x ".join(f"{v:g}" for v in s) + " (file units; Blender's are metres)" if s else "unknown"


def say(info, path):
    lines = [f"{info['file']}: {info['bytes'] / 1024:,.0f} KB" + (f", made by {info['generator']}" if info["generator"] else "")]
    src = public_src(path)
    lines.append(f"  in a film: <Model src=\"{src}\" />" if src else "  in a film: put it under remotion/public/films/<film>/models/ first, then <Model src=\"films/<film>/models/...\" />")
    lines.append(f"  size: {_size(info['size'])}; <Model> scales it to `size` (default 2) unless size={{null}}")
    lines.append(f"  {info['triangles']:,} triangles, {info['vertices']:,} vertices, {len(info['materials'])} material(s), {len(info['textures'])} texture(s)")
    if info["parts"]:
        lines.append("  parts (for screen={{mesh: ...}}):")
        for p in info["parts"][:30]:
            extra = [f"{p['triangles']:,} tris"] + ([] if p["uv"] else ["no UVs (can't hold a picture)"]) + (["skinned"] if p.get("skinned") else []) + ([f"{p['shapes']} shape keys"] if p.get("shapes") else [])
            lines.append(f"    {p['name'] or '(no name)'}: " + ", ".join(extra))
        if len(info["parts"]) > 30:
            lines.append(f"    ... and {len(info['parts']) - 30} more")
    if info["animations"]:
        lines.append("  clips (for clip=\"...\", played at t seconds; they loop):")
        for a in info["animations"]:
            lines.append(f"    {a['name']}: {a['seconds']:g} s" + (f", moves {', '.join(a['moves'][:6])}" if a["moves"] else ""))
    else:
        lines.append("  clips: none (move it from the film instead: position, rotation, a camera shot)")
    for t in info["textures"]:
        if t["size"]:
            lines.append(f"  texture {t['name']}: {t['size'][0]}x{t['size'][1]}" + (f", {t['bytes'] / 1024:,.0f} KB" if t["bytes"] else ""))
    for p in info["problems"]:
        lines.append(f"  ✗ {p}")
    for n in info["notes"]:
        lines.append(f"  · {n}")
    if not info["problems"]:
        lines.append("  ✓ loads in the film kit")
    return "\n".join(lines)


def main(argv):
    if argv and argv[0] in ("-h", "--help", "help"):
        print(__doc__)
        return 0
    as_json = "--json" in argv
    args = [a for a in argv if not a.startswith("--")]
    if not args:
        found = models()
        if not found:
            print("No 3D models in this project yet. Export one from Blender (File > Export > glTF 2.0, Format: glTF Binary .glb) "
                  "into remotion/public/films/<film>/models/, then `" + paths.CLI + " model <file>` says what it holds.")
            return 0
        out = []
        for p in found:
            try:
                info = inspect(p)
            except (OSError, ValueError, KeyError, IndexError, TypeError) as e:
                out.append({"file": paths.rel(p), "error": str(e)}) if as_json else print(f"{paths.rel(p)}: can't be read ({e})")
                continue
            if as_json:
                out.append(info)
            else:
                clips = ", ".join(f"{a['name']} {a['seconds']:g}s" for a in info["animations"]) or "no clips"
                flag = f"  ✗ {len(info['problems'])} problem(s)" if info["problems"] else ""
                print(f"{info['file']}: {info['triangles']:,} triangles, {len(info['parts'])} part(s), {clips}{flag}")
        if as_json:
            print(json.dumps(out, indent=1))
        else:
            print(f"\nOne in full: {paths.CLI} model <file>")
        return 0
    path = find(args[0])
    if not path:
        print(f"Spliced: no file {args[0]!r} here, in the project or under remotion/public/")
        return 1
    if not path.lower().endswith(EXT):
        print(f"Spliced: {args[0]} isn't a 3D model; the film kit reads .glb (and .gltf). From Blender: File > Export > glTF 2.0")
        return 1
    try:
        info = inspect(path)
    except (OSError, ValueError, KeyError, IndexError, TypeError) as e:
        print(f"Spliced: {args[0]} can't be read as a glTF model ({e}). Export it again from Blender: File > Export > glTF 2.0")
        return 1
    print(json.dumps(info, indent=1) if as_json else say(info, path))
    return 1 if any(p.startswith("won't load") for p in info["problems"]) else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
