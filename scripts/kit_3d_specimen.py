"""Write the 3D specimen's own files into the film kit (spliced/kit/managed/public/3d/kit/), from code, so they are
ours and can be made again:

  device.glb    a made-up slab device: a rounded body ("Body"), a screen ("Screen") on its face, and two animations,
                "Turn" (4 s, it turns left and right) and "Lift" (2 s, it rises and settles), as Blender would export
  screen.png    a made-up interface for its screen: no words, no one's product
  mark.svg      a made-up mark to extrude: a rounded square with a round hole, and a dot of another colour

Standard library only:   python3 scripts/kit_3d_specimen.py
"""
import json, math, os, struct, zlib

OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "spliced", "kit", "managed", "public", "3d", "kit")


# ---------- the device: geometry ----------
def rounded_rect(w, h, r, seg=10):
    """The outline of a rounded rectangle, counter-clockwise from the right edge's top, with each point's outward normal."""
    pts = []
    for cx, cy, a0 in ((w / 2 - r, h / 2 - r, 0), (-w / 2 + r, h / 2 - r, 90), (-w / 2 + r, -h / 2 + r, 180), (w / 2 - r, -h / 2 + r, 270)):
        for i in range(seg + 1):
            a = math.radians(a0 + 90 * i / seg)
            pts.append(((cx + r * math.cos(a), cy + r * math.sin(a)), (math.cos(a), math.sin(a))))
    return pts


def slab(w, h, r, d):
    """A rounded slab, d deep, centred on the origin: faces, back and sides, as (positions, normals, indices)."""
    ring = rounded_rect(w, h, r)
    n = len(ring)
    P, N, I = [], [], []
    for z, nz in ((d / 2, 1), (-d / 2, -1)):   # the face and the back: a fan from the centre
        c = len(P)
        P.append((0, 0, z)); N.append((0, 0, nz))
        P += [(x, y, z) for (x, y), _ in ring]; N += [(0, 0, nz)] * n
        for i in range(n):
            a, b = c + 1 + i, c + 1 + (i + 1) % n
            I += [c, a, b] if nz > 0 else [c, b, a]
    f = len(P)   # the sides: the outline at the face and at the back, normals pointing out
    for (x, y), (nx, ny) in ring:
        P += [(x, y, d / 2), (x, y, -d / 2)]; N += [(nx, ny, 0), (nx, ny, 0)]
    for i in range(n):
        fi, bi, fj, bj = f + 2 * i, f + 2 * i + 1, f + 2 * ((i + 1) % n), f + 2 * ((i + 1) % n) + 1
        I += [fi, bi, bj, fi, bj, fj]
    return P, N, I


def screen(w, h, r, z):
    """The screen: a flat rounded rectangle facing the viewer, with UVs from its top left (glTF's convention)."""
    ring = rounded_rect(w, h, r)
    P = [(0, 0, z)] + [(x, y, z) for (x, y), _ in ring]
    N = [(0, 0, 1)] * len(P)
    UV = [((x + w / 2) / w, (h / 2 - y) / h) for x, y, _ in P]
    n = len(ring)
    I = []
    for i in range(n):
        I += [0, 1 + i, 1 + (i + 1) % n]
    return P, N, UV, I


def quat_y(deg):
    a = math.radians(deg) / 2
    return (0.0, math.sin(a), 0.0, math.cos(a))


# ---------- the device: a GLB ----------
class Glb:
    def __init__(self):
        self.bin, self.views, self.accessors = bytearray(), [], []

    def add(self, fmt, rows, kind, comp, target=None, minmax=False):
        while len(self.bin) % 4:
            self.bin.append(0)
        start = len(self.bin)
        for row in rows:
            self.bin += struct.pack("<" + fmt, *(row if isinstance(row, (tuple, list)) else (row,)))
        view = {"buffer": 0, "byteOffset": start, "byteLength": len(self.bin) - start}
        if target:
            view["target"] = target
        self.views.append(view)
        acc = {"bufferView": len(self.views) - 1, "componentType": comp, "count": len(rows), "type": kind}
        if minmax:
            cols = list(zip(*[r if isinstance(r, (tuple, list)) else (r,) for r in rows]))
            acc["min"], acc["max"] = [min(c) for c in cols], [max(c) for c in cols]
        self.accessors.append(acc)
        return len(self.accessors) - 1

    def write(self, path, gltf):
        gltf.update(bufferViews=self.views, accessors=self.accessors, buffers=[{"byteLength": len(self.bin)}])
        js = json.dumps(gltf, separators=(",", ":")).encode()
        js += b" " * (-len(js) % 4)
        data = bytes(self.bin) + b"\0" * (-len(self.bin) % 4)
        with open(path, "wb") as f:
            f.write(struct.pack("<III", 0x46546C67, 2, 12 + 8 + len(js) + 8 + len(data)))
            f.write(struct.pack("<II", len(js), 0x4E4F534A) + js)
            f.write(struct.pack("<II", len(data), 0x004E4942) + data)


FLOAT, USHORT, ARRAY, ELEMENTS = 5126, 5123, 34962, 34963


def device(path):
    g = Glb()
    W, H, R, D = 1.0, 2.05, 0.16, 0.09
    bp, bn, bi = slab(W, H, R, D)
    sp, sn, suv, si = screen(W - 0.08, H - 0.08, 0.12, D / 2 + 0.002)
    body = {"attributes": {"POSITION": g.add("fff", bp, "VEC3", FLOAT, ARRAY, True), "NORMAL": g.add("fff", bn, "VEC3", FLOAT, ARRAY)},
            "indices": g.add("H", bi, "SCALAR", USHORT, ELEMENTS), "material": 0}
    face = {"attributes": {"POSITION": g.add("fff", sp, "VEC3", FLOAT, ARRAY, True), "NORMAL": g.add("fff", sn, "VEC3", FLOAT, ARRAY),
                           "TEXCOORD_0": g.add("ff", suv, "VEC2", FLOAT, ARRAY)},
            "indices": g.add("H", si, "SCALAR", USHORT, ELEMENTS), "material": 1}
    turn_t = [0.0, 1.0, 2.0, 3.0, 4.0]
    turn = [quat_y(a) for a in (-35, 0, 35, 0, -35)]
    lift_t = [0.0, 0.8, 2.0]
    lift = [(0.0, 0.0, 0.0), (0.0, 0.35, 0.0), (0.0, 0.0, 0.0)]
    animations = [
        {"name": "Turn", "samplers": [{"input": g.add("f", turn_t, "SCALAR", FLOAT, minmax=True), "output": g.add("ffff", turn, "VEC4", FLOAT), "interpolation": "LINEAR"}],
         "channels": [{"sampler": 0, "target": {"node": 0, "path": "rotation"}}]},
        {"name": "Lift", "samplers": [{"input": g.add("f", lift_t, "SCALAR", FLOAT, minmax=True), "output": g.add("fff", lift, "VEC3", FLOAT), "interpolation": "LINEAR"}],
         "channels": [{"sampler": 0, "target": {"node": 0, "path": "translation"}}]},
    ]
    g.write(path, {
        "asset": {"version": "2.0", "generator": "Spliced kit_3d_specimen.py"},
        "scene": 0, "scenes": [{"name": "Specimen", "nodes": [0]}],
        "nodes": [{"name": "Device", "children": [1, 2]}, {"name": "Body", "mesh": 0}, {"name": "Screen", "mesh": 1}],
        "meshes": [{"name": "Body", "primitives": [body]}, {"name": "Screen", "primitives": [face]}],
        "materials": [{"name": "Body", "pbrMetallicRoughness": {"baseColorFactor": [0.05, 0.05, 0.06, 1], "metallicFactor": 0.6, "roughnessFactor": 0.3}},
                      {"name": "Screen", "pbrMetallicRoughness": {"baseColorFactor": [1, 1, 1, 1], "metallicFactor": 0, "roughnessFactor": 0.2}}],
        "animations": animations,
    })


# ---------- the screen: a PNG ----------
def png(path, w, h, pixel):
    rows = b"".join(b"\0" + bytes(c for x in range(w) for c in pixel(x, y)) for y in range(h))
    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)
    with open(path, "wb") as f:
        f.write(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
                + chunk(b"IDAT", zlib.compress(rows, 9)) + chunk(b"IEND", b""))


def inside(x, y, x0, y0, x1, y1, r):
    if not (x0 <= x < x1 and y0 <= y < y1):
        return False
    cx, cy = min(max(x, x0 + r), x1 - r), min(max(y, y0 + r), y1 - r)
    return (x - cx) ** 2 + (y - cy) ** 2 <= r * r


def screen_png(path):
    W, H = 460, 984
    accent, ink, card, line = (255, 122, 69), (16, 20, 30), (34, 40, 56), (78, 88, 112)
    shapes = [((28, 40, 200, 64, 12), line), ((W - 84, 32, W - 28, 88, 28), accent),     # a header, an avatar
              ((28, 120, W - 28, 420, 28), accent),                                      # the big card
              ((56, 300, 260, 330, 10), (255, 214, 196)), ((56, 350, 200, 372, 8), (255, 214, 196)),
              ((28, 452, W - 28, 560, 22), card), ((28, 580, W - 28, 688, 22), card), ((28, 708, W - 28, 816, 22), card),
              ((56, 488, 250, 510, 8), line), ((56, 616, 300, 638, 8), line), ((56, 744, 210, 766, 8), line),
              ((W - 120, 484, W - 56, 528, 22), (70, 200, 150)), ((W - 120, 612, W - 56, 656, 22), (70, 200, 150)),
              ((W / 2 - 60, H - 104, W / 2 + 60, H - 92, 6), line)]

    def pixel(x, y):
        for (x0, y0, x1, y1, r), c in shapes:
            if inside(x + 0.5, y + 0.5, x0, y0, x1, y1, r):
                return c
        k = y / H
        return tuple(round(a + (b - a) * k) for a, b in zip(ink, (26, 30, 46)))
    png(path, W, H, pixel)


MARK = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 200 200">
  <path fill="#2F6BFF" fill-rule="evenodd" d="M44 10H156A34 34 0 0 1 190 44V156A34 34 0 0 1 156 190H44A34 34 0 0 1 10 156V44A34 34 0 0 1 44 10ZM100 52A48 48 0 1 0 100 148A48 48 0 1 0 100 52Z"/>
  <circle cx="100" cy="100" r="20" fill="#FF7A45"/>
</svg>
"""

if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    device(os.path.join(OUT, "device.glb"))
    screen_png(os.path.join(OUT, "screen.png"))
    with open(os.path.join(OUT, "mark.svg"), "w") as f:
        f.write(MARK)
    for n in sorted(os.listdir(OUT)):
        print(f"{n}: {os.path.getsize(os.path.join(OUT, n)):,} bytes")
