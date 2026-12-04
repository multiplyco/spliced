"""spliced model: what a 3D model holds (parts, clips, size), read without a 3D program, and what would stop it rendering."""
import json, os, shutil, struct, subprocess, sys, unittest

import support

DEVICE = os.path.join(support.TOOLS, "kit", "managed", "public", "3d", "kit", "device.glb")


def glb(path, gltf, binary=b""):
    """Write a .glb from its JSON and binary chunk."""
    js = json.dumps(gltf).encode()
    js += b" " * (-len(js) % 4)
    binary += b"\0" * (-len(binary) % 4)
    with open(path, "wb") as f:
        f.write(struct.pack("<III", 0x46546C67, 2, 28 + len(js) + len(binary)))
        f.write(struct.pack("<II", len(js), 0x4E4F534A) + js + struct.pack("<II", len(binary), 0x004E4942) + binary)


class Model(unittest.TestCase):
    def setUp(self):
        self.root = support.project(self)
        self.models = os.path.join(self.root, "remotion", "public", "films", "demo", "models")
        os.makedirs(self.models)
        shutil.copy(DEVICE, os.path.join(self.models, "device.glb"))

    def cli(self, *args):
        env = {k: v for k, v in os.environ.items() if not k.startswith(("SPLICED_", "CUTTING_ROOM_"))}
        r = subprocess.run([sys.executable, os.path.join(support.TOOLS, "cli.py"), "--project", self.root, "model", *args],
                           env={**env, "SPLICED_OFFLINE": "1"}, capture_output=True, text=True, cwd=self.root)
        self.assertNotIn("Traceback", r.stderr)
        return r.returncode, r.stdout + r.stderr

    def test_a_model_says_its_parts_clips_and_size(self):
        code, out = self.cli("films/demo/models/device.glb")   # as a film's <Model src> names it
        self.assertEqual(code, 0, out)
        self.assertIn('<Model src="films/demo/models/device.glb" />', out)
        self.assertIn("Screen: 44 tris", out)
        self.assertIn("Body: 176 tris, no UVs", out, "a part with no UVs can't hold a picture, and says so")
        self.assertIn("Turn: 4 s, moves Device", out)
        self.assertIn("Lift: 2 s", out)
        self.assertIn("size: 1 x 2.05 x 0.092", out)
        self.assertIn("✓ loads in the film kit", out)
        code, out = self.cli("remotion/public/films/demo/models/device.glb", "--json")
        info = json.loads(out)
        self.assertEqual([(a["name"], a["seconds"]) for a in info["animations"]], [("Turn", 4.0), ("Lift", 2.0)])
        self.assertEqual([p["name"] for p in info["parts"]], ["Body", "Screen"])
        self.assertEqual(info["problems"], [])

    def test_what_wont_load_or_will_be_slow_is_said_with_the_fix(self):
        with open(DEVICE, "rb") as f:
            data = f.read()
        n = struct.unpack("<I", data[12:16])[0]
        gltf = json.loads(data[20:20 + n])
        binary = data[20 + n + 8:]
        gltf["extensionsUsed"] = gltf["extensionsRequired"] = ["KHR_draco_mesh_compression"]
        gltf["extensionsUsed"] += ["KHR_lights_punctual"]
        gltf["cameras"] = [{"type": "perspective", "perspective": {"yfov": 0.6, "znear": 0.1}}]
        gltf["images"] = [{"uri": "huge.png"}]
        with open(os.path.join(self.models, "huge.png"), "wb") as f:   # just its header: 8192 x 8192
            f.write(b"\x89PNG\r\n\x1a\n" + struct.pack(">I", 13) + b"IHDR" + struct.pack(">II", 8192, 8192) + b"\x08\x06\0\0\0")
        glb(os.path.join(self.models, "draco.glb"), gltf, binary)
        code, out = self.cli("films/demo/models/draco.glb")
        self.assertEqual(code, 1, "a model that won't load fails the command")
        self.assertIn("won't load: it is Draco-compressed", out)
        self.assertIn("Compression off", out)
        self.assertIn("texture huge.png is 8192x8192", out)
        self.assertIn("Punctual Lights off", out)
        self.assertIn("carries a camera", out)
        self.assertNotIn("✓ loads", out)

    def test_the_projects_models_are_listed(self):
        code, out = self.cli()
        self.assertEqual(code, 0, out)
        self.assertIn("remotion/public/films/demo/models/device.glb: 220 triangles, 2 part(s), Turn 4s, Lift 2s", out)
        with open(os.path.join(self.models, "broken.glb"), "wb") as f:
            f.write(b"not a model")
        code, out = self.cli()
        self.assertIn("broken.glb: can't be read", out)

    def test_what_isnt_a_model_is_said_in_a_sentence(self):
        code, out = self.cli("spliced.json")
        self.assertEqual(code, 1)
        self.assertIn("isn't a 3D model", out)
        code, out = self.cli("nowhere.glb")
        self.assertEqual(code, 1)
        self.assertIn("no file 'nowhere.glb'", out)
        with open(os.path.join(self.models, "broken.glb"), "wb") as f:
            f.write(b"glTF\x01\0\0\0" + b"\0" * 20)
        code, out = self.cli("films/demo/models/broken.glb")
        self.assertEqual(code, 1)
        self.assertIn("can't be read as a glTF model", out)


if __name__ == "__main__":
    unittest.main()
