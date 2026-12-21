"""Ids are held to their shape where a project's files are read (paths.is_id): the files may be anybody's, so an entry whose id
isn't one is left out, said in the log, and the rest still load."""
import json, os, shutil, subprocess, sys, tempfile, unicodedata, unittest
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

    def test_a_name_a_person_would_give_is_still_listed(self):
        """Spaces, capitals, dots and letters of any language, and an accented letter in either form (one character, or the
        letter and its accent, as a Mac may store it): only what could be markup or lead out of a folder is no id."""
        for form, other in (("NFC", "NFD"), ("NFD", "NFC")):
            with self.subTest(form=form):
                shutil.rmtree(self.root)
                shutil.copytree(support.FIXTURE, self.root)
                self.names(*(unicodedata.normalize(form, x) for x in ("Vår film 2.0 日本", "Öppning 1.a", "Skärm bild 1", "Min Färdighet v1.2", "Vårt läge")), other)
        for x in ("R&D", "Anna's look", "x');alert(1);('", "&lt;b&gt;", "&#39;);alert(1);(&#39;"):   # (each place shows them as text: tests/smoke.py)
            with self.subTest(name=x):
                shutil.rmtree(self.root)
                shutil.copytree(support.FIXTURE, self.root)
                self.names(x, x, x, x, x, "NFC", twice=False)

    def names(self, film, scene, up, skill, motion, other, twice=True):
        scene2, up2 = (unicodedata.normalize(other, scene), unicodedata.normalize(other, up)) if twice else (scene + "2", up + "2")   # the same names in the other form, beside them
        os.rename(self.path("library", "references", "demo-one"), self.path("library", "references", film))

        def named(d):
            d["scenes"][0]["id"], d["scenes"][1]["id"] = scene, scene2
            d["signature_moves"] = []
        self.change(named, "library", "references", film, "breakdown.json")
        self.change(lambda d: d["items"].extend([{**d["items"][0], "id": up}, {**d["items"][0], "id": up2}]), "library", "uploads", "uploads.json")
        self.change(lambda d: d.update(profiles={motion: "Ours"}), "spliced.json")
        with open(self.path("library", "references.tsv"), "a") as f:
            f.write(f"{film}\tgood.mp4\t\n")
        os.makedirs(self.path(".claude", "skills", skill))
        with open(self.path(".claude", "skills", skill, "SKILL.md"), "w") as f:
            f.write("---\nname: mine\ndescription: Ours\n---\n")
        r = self.run_in(READ)
        got = json.loads(r.stdout.splitlines()[-1])
        for x in (scene, scene2):
            self.assertIn(f"{film}/{x}", got["library"])
            self.assertIn(f"{film}/{x}", got["known"])
        for x in (up, up2):
            self.assertIn(f"uploads/{x}", got["library"])
            self.assertIn(x, got["uploads"])
        self.assertEqual(got["skills"], [skill], "exactly as the folder is named")
        self.assertIn(motion, got["motions"])
        self.assertEqual(got["row2"][0], film)
        self.assertIn(film, got["films"])
        self.assertIn(film, got["index"])
        self.assertNotIn("is no id", r.stderr)

    def test_a_name_is_an_id_in_both_its_forms_or_in_neither(self):
        """\u226e and \u226f are < and > with a stroke when their accent is stored by itself."""
        r = self.run_in("""import json, sys, unicodedata as u
sys.path.insert(0, sys.argv[1])
import paths
paths.odd = lambda *a: None
forms = lambda v: {v, u.normalize("NFC", v), u.normalize("NFD", v)}
one = [c for c in map(chr, range(32, 0x30000)) if not 0xd800 <= ord(c) < 0xe000 and len(forms(c)) > 1]
print(json.dumps([[c for c in one if len({paths.is_id("a" + f, "x") for f in forms(c)}) > 1], [c for c in one if not paths.is_id("a" + c, "x")], paths.is_id("\ud55c" * 200, "x") == paths.is_id(u.normalize("NFD", "\ud55c" * 200), "x")]))""")
        self.assertEqual(json.loads(r.stdout.splitlines()[-1]), [[], ["\u226e", "\u226f"], True])

    def test_a_file_that_is_broken_or_of_the_wrong_kind_never_stops_the_app_or_the_rest_of_the_library(self):
        """What the server reads when it starts and what the Library's first screen is made of, with one thing wrong at a time."""
        code = """import json, sys
sys.path.insert(0, sys.argv[1])
import paths, build_library as b, film, toolbox_state, trash, uploads
b.words("STYLES.md"); b.tag_definitions(); trash.notice("uploads", uploads.INDEX)
print(json.dumps({"films": [b.film_entry(x)["slug"] for x in b.read_films()], "scenes": len(film.library()), "known": len(toolbox_state.known_scenes()), "uploads": uploads.items(), "brand": paths.BRAND}))"""
        bd, an, up, cfg = (("library", "references", "demo-one", "breakdown.json"), ("library", "references", "demo-one", "analysis.json"),
                           ("library", "uploads", "uploads.json"), ("spliced.json",))
        whole = [b"", b'{"a": [1,', b"\xff\xfe\x00\xd8", b"null", b"7", b'"x"', b'["x"]', b"[" * 100000]
        cases = [(p, raw, None) for p in (bd, an, up, cfg) for raw in whole] + [(("library", f), raw, None) for f in ("TAXONOMY.md", "STYLES.md") for raw in (b"", b"\xff\xfe\x00\xd8")]
        for v in (None, 7, "x", True, ["x"], {"a": 1}):
            cases += [(bd, v, k) for k in ("scenes", "signature_moves", "category")] + [(up, v, k) for k in ("items",)] + [(cfg, v, k) for k in ("brand", "profiles", "folders", "default_profile")]
        for p, bad, key in cases:
            with self.subTest(file=p[-1], what=bad if key else bad[:12], key=key):
                shutil.rmtree(self.root)
                shutil.copytree(support.FIXTURE, self.root)
                if key:
                    self.change(lambda d: d.update({key: bad}), *p)
                else:
                    with open(self.path(*p), "wb") as f:
                        f.write(bad)
                got = json.loads(self.run_in(code).stdout.splitlines()[-1])
                self.assertIn("demo-two", got["films"], "the other film still loads")
                self.assertGreaterEqual(min(got["scenes"], got["known"]), 3)
                if p == an or p[-1].endswith(".md"):
                    self.assertIn("demo-one", got["films"], "nothing is left out for a file that only says more about a film")

    def test_an_upload_s_lists_are_lists(self):
        def odd(d):
            d["items"][0].update(tags=7, palette="x", analysis={"motion": True, "subject": {"a": 1}, "camera": ["locked"], "world": "stage"})
        self.change(odd, "library", "uploads", "uploads.json")
        r = self.run_in("import json, sys; sys.path.insert(0, sys.argv[1]); import uploads; print(json.dumps(uploads.items()[0]))")
        got = json.loads(r.stdout.splitlines()[-1])
        self.assertEqual((got["tags"], got["palette"], got["analysis"]), ([], [], {"motion": [], "subject": [], "camera": ["locked"], "world": "stage"}))


if __name__ == "__main__":
    unittest.main()
