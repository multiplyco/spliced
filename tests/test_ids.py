"""Ids are held to their shape where a project's files are read (paths.is_id): the files may be anybody's, so an entry whose id
isn't one is left out, said in the log, and the rest still load."""
import json, os, shutil, subprocess, sys, tempfile, unittest
import support

ODD = "s09<b>x</b>"
READ = """
import json, sys
sys.path.insert(0, sys.argv[1])
import paths, film, toolbox_state, uploads, skillstore, importer, remove_reference, build_library
print(json.dumps({"library": sorted(film.library()), "known": sorted(toolbox_state.known_scenes()), "uploads": [x["id"] for x in uploads.items()],
    "skills": [x["name"] for x in skillstore.listing(paths.ROOT) if not x["builtin"]], "row": importer.row_for("odd.mp4"), "row2": importer.row_for("good.mp4"),
    "films": remove_reference.films(), "motions": sorted(paths.PROFILES), "index": [b["slug"] for b in build_library.read_films()]}))
"""


class Ids(unittest.TestCase):
    def setUp(self):
        self.tmp = os.path.realpath(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        self.root = os.path.join(self.tmp, "p")
        shutil.copytree(support.FIXTURE, self.root)

    def path(self, *p):
        return os.path.join(self.root, *p)

    def change(self, fn, *p):
        with open(self.path(*p)) as f:
            d = json.load(f)
        fn(d)
        with open(self.path(*p), "w") as f:
            json.dump(d, f)

    def run_in(self, code):
        env = {k: v for k, v in os.environ.items() if not k.startswith(("SPLICED_", "CUTTING_ROOM_"))}
        r = subprocess.run([sys.executable, "-c", code, support.TOOLS], capture_output=True, text=True, timeout=60,
                           env={**env, "SPLICED_PROJECT": self.root, "XDG_CONFIG_HOME": self.path("config")})
        self.assertEqual(r.returncode, 0, r.stderr[-1500:])
        return r

    def test_an_index_from_before_ids_were_looked_at_is_made_again(self):
        code = "import sys; sys.path.insert(0, sys.argv[1]); import toolbox; print(toolbox.library_is_stale())"
        os.makedirs(self.path(".cache"), exist_ok=True)
        for sid, stale in (("s01", "False"), (ODD, "True")):
            with open(self.path(".cache", "library.json"), "w") as f:
                json.dump({"films": [{"slug": "demo-one", "scenes": [{"id": sid}]}]}, f)
            self.assertEqual(self.run_in(code).stdout.split()[-1], stale)

    def test_what_is_no_id_is_left_out_wherever_it_is_read(self):
        def scene(d):
            d.pop("signature_moves", None)
            d["scenes"][1]["id"] = ODD
        shutil.copytree(self.path("library", "references", "demo-two"), self.path("library", "references", "demo-two<b>"))
        self.change(scene, "library", "references", "demo-one", "breakdown.json")
        self.change(lambda d: d["items"].append({**d["items"][0], "id": ODD}), "library", "uploads", "uploads.json")
        self.change(lambda d: d.update(profiles={"mine": "Ours", ODD: "Not a name"}), "spliced.json")
        with open(self.path("library", "references.tsv"), "a") as f:
            f.write(f"{ODD}\todd.mp4\t\ngood\tgood.mp4\t\n")
        for n in ("mine", "x<b>"):
            os.makedirs(self.path(".claude", "skills", n))
            with open(self.path(".claude", "skills", n, "SKILL.md"), "w") as f:
                f.write("---\nname: mine\ndescription: Ours\n---\n")
        r = self.run_in(READ)
        got = json.loads(r.stdout.splitlines()[-1])
        self.assertNotIn("<", r.stdout)
        scenes = ["demo-one/s01", "demo-two/s01", "demo-two/s02", "demo-two/s03"]
        self.assertEqual([k for k in got["library"] if not k.startswith("uploads/")], scenes)
        self.assertEqual([k for k in got["known"] if not k.startswith("uploads/")], scenes)
        self.assertEqual(got["uploads"], ["f1x7u0"])
        self.assertEqual(got["skills"], ["mine"])
        self.assertIsNone(got["row"])
        self.assertEqual(got["row2"][0], "good")
        self.assertIn("demo-one", got["films"])
        self.assertIn("mine", got["motions"])
        self.assertEqual(got["index"], ["demo-two"], "a film with a scene that has no id is left out whole, as with any other problem")
        for where in ("spliced.json, profiles", "library/references:", "library/references/demo-one/breakdown.json", "library/references.tsv", "library/uploads/uploads.json", ".claude/skills"):
            self.assertIn(f"Spliced: {where}", r.stderr)

    def test_a_breakdown_whose_times_are_no_numbers_is_left_out_and_said(self):
        for change in (lambda d: d["scenes"][0].update(end="2.5"), lambda d: d["scenes"][0].update(start=None), lambda d: d.update(duration="long")):
            shutil.copy(os.path.join(support.FIXTURE, "library", "references", "demo-one", "breakdown.json"), self.path("library", "references", "demo-one"))
            self.change(change, "library", "references", "demo-one", "breakdown.json")
            r = self.run_in("import sys; sys.path.insert(0, sys.argv[1]); import build_library as b; print([x['slug'] for x in b.read_films()])")
            self.assertEqual(r.stdout.splitlines()[-1], "['demo-two']")

    def test_a_film_s_beats_and_notes_and_the_boards(self):
        def plan(d):
            d["beats"].append({"id": ODD, "title": "Odd"})
            d["pins"] = [{"id": "n1", "t": 1, "note": "Ours"}, {"id": ODD, "t": 1, "note": "Not a name"}]
        sb = ("remotion", "src", "films", "demo", "storyboard.json")
        with open(self.path(*sb)) as f:
            beats = [b["id"] for b in json.load(f)["beats"]]
        self.change(plan, *sb)

        def state(d):
            d["moments"] = [{"uid": "m1", "key": "demo-one/s01", "t": 1.5}, {"uid": "m2", "key": f"demo-one/{ODD}", "t": 1}, {"uid": "m3", "key": "demo-one/s01", "t": ODD}, {"uid": ODD, "key": "demo-one/s01", "t": 1}]
            d["collections"] = {"Ours": {"items": [{"uid": "c1", "key": "@demo/b1"}, {"uid": "c2", "key": ODD}]}}
            d["boards"] = {"Plan": {"items": [{"uid": "i1", "id": "demo-one/s01", "beat": "a"}, {"uid": "i2", "id": ODD, "beat": "b"}, {"uid": "i3", "id": None, "beat": "c"}]}}
            d["reviews"] = {"demo-one/s01": {"fav": True}, ODD: {"fav": True}}
        self.change(state, "library", "state.json")
        r = self.run_in("""import json, sys
sys.path.insert(0, sys.argv[1])
import film, toolbox_state as ts
p = film.remotion_film("demo"); st = ts.load(); s = ts.shown(st)
print(json.dumps({"beats": [b["id"] for b in p["beats"]], "notes": [x["id"] for x in film.served_pins(p, film.pins("demo", p))], "moments": [m["uid"] for m in s["moments"]],
    "coll": [x["key"] for x in s["collections"]["Ours"]["items"]], "board": [(i["id"], i["beat"]) for i in s["boards"]["Plan"]["items"]], "reviews": list(s["reviews"]),
    "kept": len(st["moments"]) + len(st["boards"]["Plan"]["items"]) + len(st["reviews"])}))""")
        got = json.loads(r.stdout.splitlines()[-1])
        self.assertEqual(got, {"beats": beats, "notes": ["n1"], "moments": ["m1"], "coll": ["@demo/b1"], "board": [["demo-one/s01", "a"], ["", "b"], [None, "c"]],
                               "reviews": ["demo-one/s01"], "kept": 9})


if __name__ == "__main__":
    unittest.main()
