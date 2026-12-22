"""A file of the project that can't be understood (cut short, or not what it should be) is never written over: a change to it is
refused in a sentence, and every byte stays (paths.to_change). Showing the project carries on without it."""
import json, os, shutil, subprocess, sys, tempfile, unittest
import support

RUN = """
import json, os, shutil, sys
sys.path.insert(0, sys.argv[1])
import paths, uploads, folders, profiles, kit, add_reference, remove_reference, skillstore
try:
    import trash
except ImportError:   # (a version from before the trash: nothing of it to put back from)
    trash = None
path, bads = sys.argv[2], json.loads(sys.argv[3])
pic = os.path.join(paths.ROOT, "pic.png"); open(pic, "wb").write(b"x")
os.makedirs(paths.UPLOADS, exist_ok=True)
gone = uploads.remove(uploads.add_path(pic)["id"]).get("trash") if "uploads" in path else None
took = remove_reference.remove("demo-two").get("trash") if path.endswith(".tsv") else None
acts = {
    "uploads.json": {"add": lambda: uploads.add_path(pic), "several": lambda: uploads.add_paths([(pic, "")]), "edit": lambda: uploads.update("f1x7u0", {"title": "New"}), "delete": lambda: uploads.remove("f1x7u0"),
                     "restore": lambda: trash.put_right(gone, None, None), "clear": lambda: uploads.clear_analysis("f1x7u0")},
    "spliced.json": {"add": lambda: folders.add("fresh"), "engine": lambda: kit.set_engine("hyperframes"), "motion": lambda: profiles._register("acme", "A")},
    "references.tsv": {"add": lambda: add_reference.add(pic, "fresh", analyze=False), "rename": lambda: add_reference.rename("demo-one", "demo-uno"),
                       "remove": lambda: remove_reference.remove("demo-one"), "restore": lambda: trash.put_right(took, None, None)},
    "motions.json": {"save": lambda: profiles.save_motion("acme", "Mine"), "remove": lambda: profiles.remove_motion("kept")}}[os.path.basename(path)]
if not trash:
    acts.pop("restore", None)
if "motions" in path:
    profiles.create("Acme")
whole = open(path, "rb").read()
out = []
for name, act in acts.items():
    for bad in bads:
        raw = bad.encode("latin-1") if bad is not None else whole[:len(whole) * 2 // 3]
        with open(path, "wb") as f:
            f.write(raw)
        shown = [len(uploads.items()), len(remove_reference.films()), len(profiles.motions()), len(paths.reload_folders())]
        was = sorted(os.listdir(paths.ROOT) + os.listdir(paths.UPLOADS))
        try:
            r = act()
            said = json.dumps(r) if name == "several" else "NOT REFUSED"
        except (ValueError, KeyError, SystemExit) as e:
            said = str(e)
        out.append([name, bad, said, open(path, "rb").read() == raw, sorted(os.listdir(paths.ROOT) + os.listdir(paths.UPLOADS)) == was])
with open(path, "wb") as f:
    f.write(whole)
print(json.dumps(out))
"""


class Damaged(unittest.TestCase):
    def setUp(self):
        self.tmp = os.path.realpath(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        self.root = os.path.join(self.tmp, "p")
        shutil.copytree(support.FIXTURE, self.root)

    def at(self, *p):
        return os.path.join(self.root, *p)

    def run_in(self, code, *args):
        env = {k: v for k, v in os.environ.items() if not k.startswith(("SPLICED_", "CUTTING_ROOM_"))}
        r = subprocess.run([sys.executable, "-c", code, support.TOOLS, *args], capture_output=True, text=True, timeout=120,
                           env={**env, "SPLICED_PROJECT": self.root, "XDG_CONFIG_HOME": self.at("config")})
        self.assertEqual(r.returncode, 0, r.stderr[-1500:])
        return json.loads(r.stdout.splitlines()[-1])

    def refused(self, bads, acts, *p):
        got = self.run_in(RUN, self.at(*p), json.dumps(bads))
        if "restore" not in {g[0] for g in got} and p[-1] in ("uploads.json", "references.tsv"):
            self.assertFalse(os.path.exists(os.path.join(support.TOOLS, "trash.py")))
            acts -= 1
        self.assertEqual(len(got), acts * len(bads))
        for name, bad, said, same, nothing in got:
            with self.subTest(act=name, file=bad):
                self.assertIn("can't be understood", said)
                self.assertTrue(same, "every byte of the file stays")
                self.assertTrue(nothing, "and nothing is left behind")

    # (None: the file as it was, cut short)
    def test_the_list_of_uploads(self):
        self.refused([None, "[]", "null", '"x"', "{}", '{"items": {"a": {"id": "a"}}}', '{"items": null}', "\xff\xfe\x00"], 6, "library", "uploads", "uploads.json")

    def test_the_project_s_settings(self):
        self.refused([None, "[]", "null", "\xff\xfe\x00", '{"folders": {"a": 1}, "profiles": 7}', '{"folders": "launches", "profiles": ["a"]}'], 3, "spliced.json")

    def test_the_list_of_reference_films(self):
        self.refused(["\xff\xfe\x00", '{"a": 1}', "demo-one\treference/demo-one.mp4\tx\n"], 4, "library", "references.tsv")

    def test_the_list_of_reference_films_as_a_spreadsheet_saves_it_or_empty(self):
        """Saved by a spreadsheet, it starts with a byte-order mark; emptied, it has no films, and one can be put back into it."""
        tsv = self.at("library", "references.tsv")
        with open(tsv, encoding="utf-8") as f:
            whole = f.read()
        with open(tsv, "w", encoding="utf-8-sig") as f:
            f.write(whole)
        got = self.run_in("""import json, os, sys
sys.path.insert(0, sys.argv[1])
import paths, add_reference, remove_reference
try:
    import trash
except ImportError:
    trash = None
pic = os.path.join(paths.ROOT, "pic.mp4"); open(pic, "wb").write(b"x")
add_reference.add(pic, "fresh", analyze=False)
took = remove_reference.remove("demo-two").get("trash")
listed = sorted(remove_reference.films())
open(paths.REFS_TSV, "w").write("")
trash.put_right(took, None, None) if trash else remove_reference.restore("demo-two")
print(json.dumps([listed, [l.split("\\t")[0] for l in open(paths.REFS_TSV).read().splitlines()]]))""")
        self.assertIn("fresh", got[0])
        self.assertNotIn("demo-two", got[0])
        self.assertEqual(got[1], ["slug", "demo-two"])

    def test_the_saved_motions(self):
        os.makedirs(self.at("profiles"))
        with open(self.at("profiles", "motions.json"), "w") as f:
            json.dump({"kept": {"name": "Kept", "base": "soft"}}, f)
        self.refused([None, "[]", "null", "\xff\xfe\x00"], 2, "profiles", "motions.json")

    def test_a_blank_file_is_no_file(self):
        os.makedirs(self.at("profiles"))
        for blank in ("", " \n"):
            for p in (("library", "uploads", "uploads.json"), ("profiles", "motions.json")):
                with open(self.at(*p), "w") as f:
                    f.write(blank)
            got = self.run_in("""import json, os, sys
sys.path.insert(0, sys.argv[1])
import paths, uploads, profiles, add_reference
pic = os.path.join(paths.ROOT, "pic.png"); open(pic, "wb").write(b"x")
old, new = ("demo-one", "demo-uno") if os.path.isdir(os.path.join(paths.LIB, "references", "demo-one")) else ("demo-uno", "demo-one")
open(os.path.join(paths.LIB, "references", old, "analysis.json"), "w").write(sys.argv[2])
up = uploads.add_path(pic)["id"]; profiles.get("acme") if sys.argv[2] else profiles.create("Acme"); profiles.save_motion("acme", "Mine")
add_reference.rename(old, new)
print(json.dumps([[x["id"] for x in uploads.items()] == [up], "mine" in json.load(open(profiles.motions_file())),
    open(os.path.join(paths.LIB, "references", new, "analysis.json")).read() == sys.argv[2]]))""", blank)
            self.assertEqual(got, [True, True, True], repr(blank))

    def test_an_odd_entry_in_the_list_of_uploads_never_stops_removing_one(self):
        with open(self.at("library", "uploads", "uploads.json")) as f:
            ups = json.load(f)
        ups["items"] = [7, None, "x", {"title": "no id"}] + ups["items"]
        with open(self.at("library", "uploads", "uploads.json"), "w") as f:
            json.dump(ups, f)
        got = self.run_in("""import json, sys
sys.path.insert(0, sys.argv[1])
import uploads
uploads.remove("f1x7u0")
print(json.dumps(json.load(open(uploads.INDEX))["items"]))""")
        self.assertEqual(got, [7, None, "x", {"title": "no id"}])

    def test_an_odd_entry_in_the_list_of_uploads_never_stops_putting_one_back(self):
        got = self.run_in("""import json, sys
sys.path.insert(0, sys.argv[1])
import trash, uploads
uploads.remove("f1x7u0")
d = json.load(open(uploads.INDEX)); d["items"] = [7, None, "x", {"title": "no id"}, {"id": 12}] + d["items"]
json.dump(d, open(uploads.INDEX, "w"))
trash.restore(next(e for e in trash.entries("upload"))["id"], {})
print(json.dumps([x.get("id") if isinstance(x, dict) else x for x in json.load(open(uploads.INDEX))["items"]]))""")
        self.assertEqual(got[0], "f1x7u0")   # (back in its old place, the odd ones after it as they were)
        self.assertEqual(got[1:6], [7, None, "x", None, 12])

    def test_what_is_odd_in_a_file_that_can_be_understood_stays_in_it(self):
        with open(self.at("spliced.json")) as f:
            cfg = {**json.load(f), "brand": ["not", "a", "brand"], "layout": 7}
        with open(self.at("library", "uploads", "uploads.json")) as f:
            ups = json.load(f)
        ups["items"] = [None, 7, {"id": "<b>", "title": ["x"]}] + ups["items"]
        motions = {"Not A Name": 7, "kept": {"name": "Kept", "base": "gone", "more": 1}}
        os.makedirs(self.at("profiles"))
        for d, p in ((cfg, ("spliced.json",)), (ups, ("library", "uploads", "uploads.json")), (motions, ("profiles", "motions.json"))):
            with open(self.at(*p), "w") as f:
                json.dump(d, f)
        got = self.run_in("""import json, sys
sys.path.insert(0, sys.argv[1])
import paths, uploads, folders, profiles
folders.add("fresh"); uploads.update("f1x7u0", {"title": "New"}); profiles.create("Acme"); profiles.save_motion("acme", "Mine")
print(json.dumps([json.load(open(p)) for p in (paths.ROOT + "/spliced.json", paths.UPLOADS_INDEX, profiles.motions_file())]))""")
        self.assertEqual(got[0], {**cfg, "folders": ["fresh"]})
        self.assertEqual(got[1]["items"][:3], ups["items"][:3])
        self.assertEqual(got[1]["items"][3]["title"], "New")
        self.assertEqual({k: v for k, v in got[2].items() if k != "mine"}, motions)
        self.assertIn("mine", got[2])

    def test_a_film_s_own_files(self):
        os.makedirs(self.at("videos", "teaser"))
        with open(self.at("videos", "teaser", "index.html"), "w") as f:
            f.write('<div data-composition-id="main" data-width="320" data-height="180" data-duration="2">'
                    '<div data-composition-id="a" data-composition-src="a.html" data-start="0" data-duration="2"></div></div>')
        got = self.run_in("""import json, os, sys
sys.path.insert(0, sys.argv[1])
import paths, film
src, hf = os.path.join(paths.REMOTION, "src", "films", "demo"), os.path.join(paths.ROOT, "videos", "teaser")
take = os.path.join(paths.REMOTION, "public", "films", "demo", "a.mp3"); open(take, "wb").write(b"x")
json.dump({"tracks": [{"id": "vo", "file": "x.mp3"}]}, open(os.path.join(src, "sound.json"), "w"))
t = film.add_take("demo", "vo", paths.rel(take))["id"]
beat = film.production("teaser")["beats"][0]["id"]
film.update_beat("teaser", beat, {"review": "Slower"}); pin = film.add_pin("teaser", 1, "Here")
pid = (pin.get("id") if isinstance(pin, dict) else pin[0]["id"])
acts = [(os.path.join(hf, "review.json"), {
    "beat": lambda: film.update_beat("teaser", beat, {"review": "New"}), "pin": lambda: film.add_pin("teaser", 1, "New"),
    "pin change": lambda: film.update_pin("teaser", pid, {"note": "New"}), "sent": lambda: film.mark_sent("teaser", [pid]),
    "words": lambda: film.words_edited("teaser", beat), "close": lambda: film.close_notes("teaser", [pid], "Done"),
    "mode": lambda: film.set_notes_mode("teaser", "manual"), "sound": lambda: film.update_sound_note("teaser", "m1", {"note": "New"}),
    "title": lambda: film.rename_film("teaser", "New")}),
  (os.path.join(src, "takes.json"), {"add": lambda: film.add_take("demo", "vo", paths.rel(take), name="b"), "use": lambda: film.use_take("demo", "vo", t)}),
  (os.path.join(src, "sound.json"), {"use": lambda: film.use_take("demo", "vo", t)})]
out = []
for path, does in acts:
    whole = open(path, "rb").read()
    for name, act in does.items():
        for raw in (whole[:len(whole) * 2 // 3], b"[]"):
            open(path, "wb").write(raw)
            try:
                act(); said = "NOT REFUSED"
            except Exception as e:
                said = f"{type(e).__name__}: {e}"
            out.append([os.path.basename(path), name, said, open(path, "rb").read() == raw])
    open(path, "wb").write(whole)
film.use_take("demo", "vo", t)
print(json.dumps(out))""")
        self.assertEqual(len(got), 24)
        for file, name, said, same in got:
            with self.subTest(file=file, act=name):
                self.assertIn("Unreadable: ", said)
                self.assertTrue(same, "every byte of the file stays")


if __name__ == "__main__":
    unittest.main()
