"""Files a person adds in Assets: into the project's own assets/uploads/, in no film (stock.add_file with no film), never over
one that is there, and listed with the films that use them (film.library_assets)."""
import json, os, subprocess, sys, unittest

import support

HEAD = '''
import json, os, shutil, sys, threading
sys.path.insert(0, sys.argv[1])
import film, paths, stock
at = lambda *p: os.path.join(paths.ROOT, *p)
def put(path, text):
    os.makedirs(os.path.dirname(at(path)), exist_ok=True)
    with open(at(path), "w") as f: f.write(text)
def read(path):
    with open(at(path), "rb") as f: return f.read().decode()
def listed():
    return {a["file"]: a for a in film.library_assets()["assets"]}
out = {}
'''


class ProjectAssets(unittest.TestCase):
    def setUp(self):
        self.root = support.project(self)

    def run_it(self, script):
        r = subprocess.run([sys.executable, "-c", HEAD + script + "\nprint(json.dumps(out))", support.TOOLS],
                           env={**os.environ, "SPLICED_PROJECT": self.root}, capture_output=True, text=True, timeout=120)
        self.assertEqual(r.returncode, 0, r.stderr)
        return json.loads(r.stdout)

    def test_a_file_goes_into_the_project_and_no_film(self):
        d = self.run_it('''
films = sorted(os.path.join(dp, f) for dp, _, fn in os.walk(at("remotion")) for f in fn)
out["files"] = [stock.add_file("", b"song", "Whoosh Theme.mp3", kind="music")["file"], stock.add_file("", b"hit", "door.wav", kind="effect")["file"],
                stock.add_file("", b"picture", "Shop Front.JPEG")["file"], stock.add_file("", b"stem", "vocals-raw.wav", kind="music")["file"]]
out["films_same"] = films == sorted(os.path.join(dp, f) for dp, _, fn in os.walk(at("remotion")) for f in fn)
l = listed()
out["listed"] = [[l[f][k] for k in ("role", "source", "film", "label", "raw")] for f in out["files"]]
try: stock.add_file("nobody", b"x", "a.png"); out["unknown"] = "taken"
except ValueError: out["unknown"] = "refused"
''')
        self.assertEqual(d["files"], ["assets/uploads/music/whoosh-theme.mp3", "assets/uploads/sfx/door.wav", "assets/uploads/shop-front.jpg", "assets/uploads/music/vocals-raw.wav"])
        self.assertTrue(d["films_same"], "no film is given anything")
        self.assertEqual(d["listed"], [["music", "upload", "", "Whoosh Theme", False], ["effect", "upload", "", "door", False],
                                       ["still", "upload", "", "Shop Front", False], ["music", "upload", "", "vocals raw", False]], "and none is taken for a draft")
        self.assertEqual(d["unknown"], "refused", "a film that isn't there is still no film")

    def test_the_same_name_again_replaces_nothing(self):
        d = self.run_it('''
out["files"] = [stock.add_file("", b, "Bed.mp3", kind="music")["file"] for b in (b"first", b"second", b"third")]
out["held"] = [read(f) for f in out["files"]]
out["labels"] = [listed()[f]["label"] for f in out["files"]]
got = []
ts = [threading.Thread(target=lambda i=i: got.append(stock.add_file("", b"%d" % i, "logo.png")["file"])) for i in range(8)]
[t.start() for t in ts]; [t.join() for t in ts]
out["together"] = [len(set(got)), sorted(read(f) for f in got), sum(k.startswith("uploads/logo") for k in json.loads(read("assets/assets.json")))]
''')
        self.assertEqual(d["files"], [f"assets/uploads/music/bed{n}.mp3" for n in ("", "-2", "-3")])
        self.assertEqual(d["held"], ["first", "second", "third"], "each keeps what it holds")
        self.assertEqual(d["labels"], ["Bed", "Bed 2", "Bed 3"], "and can be told apart in the list")
        self.assertEqual(d["together"], [8, [str(i) for i in range(8)], 8], "also when they arrive at the same moment")

    def test_a_register_that_cannot_be_read_is_left_as_it_is(self):
        d = self.run_it('''
put("assets/assets.json", "{ broken")
out["file"] = stock.add_file("", b"x", "a.png")["file"]
out["there"], out["register"] = out["file"] in listed(), read("assets/assets.json")
''')
        self.assertEqual((d["there"], d["register"]), (True, "{ broken"))

    def test_a_link_at_the_name_is_refused_without_saying_where_anything_is(self):
        d = self.run_it('''
os.makedirs(at("assets/uploads"))
os.symlink(os.path.join(os.path.dirname(paths.ROOT), "elsewhere.png"), at("assets/uploads/logo.png"))
try: stock.add_file("", b"x", "Logo.png"); out["said"] = "taken"
except ValueError as e: out["said"] = str(e)
out["written"] = os.path.exists(os.path.join(os.path.dirname(paths.ROOT), "elsewhere.png"))
''')
        self.assertEqual(d, {"said": "logo.png is a link that leads out of this folder, so nothing was added", "written": False})

    def test_a_folder_that_is_a_link_out_is_refused_without_saying_where_anything_is(self):
        d = self.run_it('''
away = os.path.join(os.path.dirname(paths.ROOT), "elsewhere")
os.makedirs(away)
def said(kind):
    try: return stock.add_file("", b"x", "bed.mp3", kind=kind)["file"]
    except ValueError as e: return str(e)
os.makedirs(at("assets/uploads"))
os.symlink(away, at("assets/uploads/music")); os.symlink(away, at("assets/uploads/sfx"))
out["said"] = [said("music"), said("effect")]
shutil.rmtree(at("assets/uploads")); os.symlink(away, at("assets/uploads"))
out["said"] += [said(""), said("music")]
out["written"] = os.listdir(away)
''')
        why = " leads out of the project's assets through a link, so nothing was added"
        self.assertEqual(d, {"said": [f"assets/uploads{x}{why}" for x in ("/music", "/sfx", "", "/music")], "written": []})

    def test_a_film_in_a_folder_counts_as_soon_as_it_uses_it(self):
        d = self.run_it('''
f = stock.add_file("", b"a song", "bed.mp3", kind="music")["file"]
def used():
    paths.reload_folders()   # (as /api/assets does before it answers)
    return listed()[f]["used_in"]
c = json.loads(read("spliced.json")); c["folders"] = ["ads"]; put("spliced.json", json.dumps(c))
put("ads/launch/index.html", "<div></div>"); out["before"] = used()
put("ads/launch/index.html", '<audio src="audio/bed.mp3">'); out["uses"] = used()
put("ads/launch/index.html", "<div></div>"); out["stopped"] = used()
''')
        self.assertEqual(d, {"before": [], "uses": ["launch"], "stopped": []})

    def test_which_films_use_it(self):
        d = self.run_it('''
f = stock.add_file("", b"a song", "bed.mp3", kind="music")["file"]
used = lambda: [listed()[f]["used"], listed()[f]["used_in"]]
out["none"] = used()
put("videos/quiet/index.html", "<div></div>")                                    # a film with no media folder of its own
put("videos/quiet/review.json", json.dumps({"pins": [{"note": "Use " + f}]}))    # a note that asks for it, not yet done
put("videos/quiet/notes.html", "my-bed.mp3 bed.mp3x")                            # other names it is a part of
out["asked"] = used()
put("videos/quiet/index.html", '<audio src="audio/bed.mp3">')
out["named"] = used()
put("remotion/public/films/demo/audio/bed.mp3", "a song")                        # a copy in another film, not in its code yet
out["copied"] = used()
put("remotion/src/films/demo/Bed.tsx", 'staticFile("films/demo/audio/bed.mp3")')
out["both"] = used()
put("remotion/public/films/demo/audio/bed.mp3", "another song of that name")
out["another"] = used()
''')
        self.assertEqual(d["none"], [False, []])
        self.assertEqual(d["asked"], [False, []], "a note, or a longer name, isn't use")
        self.assertEqual(d["named"], [True, ["quiet"]])
        self.assertEqual(d["copied"], [True, ["quiet"]])
        self.assertEqual([d["both"][0], sorted(d["both"][1])], [True, ["demo", "quiet"]])
        self.assertEqual(d["another"], [True, ["quiet"]], "a film's own file of the same name is another file")

    def test_a_project_nobody_added_to_is_listed_as_before(self):
        d = self.run_it('''
put("assets/made/music/bed.mp3", "made")          # what `spliced make` files with no film
put("videos/quiet/index.html", "bed.mp3")
a = listed()["assets/made/music/bed.mp3"]
out["made"], out["films"] = ["used_in" in a, a["used"]], [x["slug"] for x in film.library_assets()["films"]]
out["folder"] = os.path.exists(at("assets/uploads"))
''')
        self.assertEqual(d, {"made": [False, None], "films": ["demo"], "folder": False})


if __name__ == "__main__":
    unittest.main()
