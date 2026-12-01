"""Film templates (spliced/film_templates.py, `film new --template`): an approved film becomes how a kind of film is
made. On a throwaway copy of the fixture with two made-up HyperFrames films of one kind, through the `spliced` command."""
import json, os, subprocess, sys, unittest

import support

CLI = os.path.join(support.TOOLS, "cli.py")
PAGE = """<!DOCTYPE html>
<html lang="en">
  <head>
    <style>#root {{ background: linear-gradient(135deg, #eef 0%, #fff 100%); }}</style>
  </head>
  <body>
    <div id="root" data-composition-id="main" data-start="0" data-duration="{dur}" data-width="1920" data-height="1080">
      <div id="el-01" class="scene" data-composition-id="01-title" data-composition-src="compositions/frames/01-title.html" data-start="0" data-duration="3" data-track-index="1"></div>
      <div id="el-02" class="scene" data-composition-id="02-ask" data-composition-src="compositions/frames/02-ask.html" data-start="3" data-duration="{rest}" data-track-index="1"></div>
      <br>
      <audio id="el-bgm" src="assets/music/bed.wav" data-start="0" data-duration="{dur}" data-track-index="11"></audio>
    </div>
    <script>
      window.__timelines = window.__timelines || {{}};
      window.__timelines["main"] = gsap.timeline({{ paused: true }});
    </script>
  </body>
</html>
"""
BRIEF = """---
workflow: product-launch-video
message: "{message}"
audience: Acme's customers
length: {length}
angle: feature-explainer
---

## Intent

Film #{n} of the feature series. {intent}

## Notes

- Fictional cast only: Globex (client), Jamie Doe (user).
- {note}
"""
STORYBOARD = "---\nformat: 1920x1080\n---\n\n## Frame 1: Title\n\n- src: compositions/frames/01-title.html\n\n## Frame 2: Ask\n\n- src: compositions/frames/02-ask.html\n"


class Templates(unittest.TestCase):
    def setUp(self):
        self.root = support.project(self)
        self.film("acme-search", 1, "Search, faster.", "40s", "Acme search shown step by step.", "Search runs offline.", b"BED-ONE")
        self.film("acme-billing", 2, "Billing, done.", "42s", "Acme billing shown step by step.", "Invoices are made up.", b"BED-TWO")
        os.makedirs(os.path.join(self.root, "tools"))
        self.write("tools/cut_bed.py", "# cuts a bed to the bar\n")
        with open(os.path.join(self.root, "videos", "acme-billing", "STORYBOARD.md"), "a") as f:
            f.write("\nMusic: cut by tools/cut_bed.py from assets/music/plan.json\n")

    def write(self, rel, text, mode="w"):
        p = os.path.join(self.root, rel)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, mode) as f:
            f.write(text)

    def film(self, slug, n, message, length, intent, note, bed, base="videos"):
        d = f"{base}/{slug}"
        self.write(f"{d}/index.html", PAGE.format(dur=10, rest=7))
        self.write(f"{d}/BRIEF.md", BRIEF.format(message=message, length=length, n=n, intent=intent, note=note))
        self.write(f"{d}/STORYBOARD.md", STORYBOARD)
        self.write(f"{d}/frame.md", "# The look\nA pale stage, one accent.\n")
        self.write(f"{d}/hyperframes.json", '{"paths": {"assets": "assets"}}\n')
        self.write(f"{d}/package.json", json.dumps({"name": slug, "private": True}) + "\n")
        self.write(f"{d}/meta.json", json.dumps({"id": slug}) + "\n")
        self.write(f"{d}/compositions/frames/01-title.html", f"<p>{message}</p>\n")
        self.write(f"{d}/compositions/frames/02-ask.html", f"<p>{intent}</p>\n")
        self.write(f"{d}/assets/brand/logo.svg", "<svg>acme</svg>\n")       # the same in both films: shared
        self.write(f"{d}/assets/ui/kit.css", ".window { border-radius: 28px; }\n")
        self.write(f"{d}/assets/shared/cursor.svg", f"<svg>{slug}</svg>\n")   # assets/shared: shared even when it differs
        self.write(f"{d}/assets/music/bed.wav", bed, "wb")                    # each film's own bed
        self.write(f"{d}/assets/music/plan.json", json.dumps({"from": slug}) + "\n")
        self.write(f"{d}/renders/{slug}-v1.mp4", "not a video\n")

    def cli(self, *args, ok=True, cwd=None):
        e = {k: v for k, v in os.environ.items() if not k.startswith(("SPLICED_", "CUTTING_ROOM_"))}
        r = subprocess.run([sys.executable, CLI, "--project", self.root, *args], capture_output=True, text=True, cwd=cwd or self.root, env=e, timeout=120)
        if ok:
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        return r

    def store(self):
        with open(os.path.join(self.root, "library", "templates.json")) as f:
            return json.load(f)

    def test_a_template_points_at_its_films_and_never_copies_them(self):
        self.assertIn("No templates yet", self.cli("template").stdout)
        self.cli("template", "add", "acme-search", "--as", "Feature video", "--note", "One feature, step by step")
        self.cli("template", "add", "acme-billing", "--as", "feature video")
        self.cli("template", "add", "acme-search", "--as", "FEATURE VIDEO")   # again: no second entry
        t = self.store()["templates"]["feature-video"]
        self.assertEqual((t["name"], t["films"], t["note"]), ("Feature video", ["acme-search", "acme-billing"], "One feature, step by step"))
        self.assertFalse(os.path.exists(os.path.join(self.root, "library", "templates")), "nothing of the films is copied into the store")
        self.cli("template", "add", "acme-billing", "--as", "feature video", "--first")
        self.assertEqual(self.store()["templates"]["feature-video"]["films"], ["acme-billing", "acme-search"])
        self.assertIn("Feature video: acme-billing, acme-search", self.cli("templates", "list").stdout)
        r = self.cli("template", "add", "no-such-film", "--as", "feature video", ok=False)
        self.assertIn("no HyperFrames film called 'no-such-film'", r.stderr)
        r = self.cli("template", "show", "customer story", ok=False)
        self.assertIn('the project has "Feature video"', r.stderr)
        self.cli("template", "remove", "feature video", "acme-billing")
        self.assertEqual(self.store()["templates"]["feature-video"]["films"], ["acme-search"])
        self.cli("template", "remove", "feature video")
        self.assertEqual(self.store()["templates"], {})
        self.assertTrue(os.path.isdir(os.path.join(self.root, "videos", "acme-billing")), "forgetting a template leaves its films")

    def test_show_is_a_short_brief_of_the_grammar(self):
        self.cli("template", "add", "acme-search", "--as", "Feature video")
        self.cli("template", "add", "acme-billing", "--as", "Feature video")
        out = self.cli("template", "show", "feature video").stdout
        self.assertIn("acme-search  (the pilot: read it first)  videos/acme-search/  10s, 2 frames", out)
        for line in ("brief        BRIEF.md", "storyboard   STORYBOARD.md (2 frames)", "design spec  frame.md",
                     "frames       compositions/ (2 files)", "sound        assets/music/: bed.wav, plan.json"):
            self.assertIn(line, out)
        self.assertIn("  audience: Acme's customers", out, "what every brief says the same way")
        self.assertIn("each film's own: message, length", out)
        self.assertIn("Shared files (film new copies them from acme-search): assets/brand/ (1 file), assets/shared/ (1 file), assets/ui/ (1 file), frame.md, hyperframes.json", out)
        self.assertIn("Named in their notes, outside the films: tools/cut_bed.py", out)
        self.assertIn("film new <slug> --template \"Feature video\"", out)
        self.assertLess(len(out), 4000, "a brief, not a dump")

    def test_a_new_film_of_a_kind_starts_from_the_template_and_not_from_the_pilot_s_content(self):
        self.cli("template", "add", "acme-search", "--as", "Feature video")
        self.cli("template", "add", "acme-billing", "--as", "Feature video", "--shared", "assets/music/plan.json")
        out = self.cli("film", "new", "acme-export", "--template", "feature video").stdout
        self.assertIn("Started videos/acme-export/: a Feature video, made the way acme-search was.", out)
        d = os.path.join(self.root, "videos", "acme-export")
        have = sorted(os.path.relpath(os.path.join(dp, f), d) for dp, _, fs in os.walk(d) for f in fs)
        self.assertEqual(have, ["BRIEF.md", "assets/brand/logo.svg", "assets/music/plan.json", "assets/shared/cursor.svg", "assets/ui/kit.css",
                                "frame.md", "hyperframes.json", "index.html", "meta.json", "package.json"])
        with open(os.path.join(d, "BRIEF.md")) as f:
            brief = f.read()
        self.assertIn("workflow: product-launch-video\nmessage: <fill in>\naudience: Acme's customers\nlength: <fill in>\nangle: feature-explainer\ntemplate: Feature video\n---", brief)
        self.assertIn("## Intent\n\n<fill in>\n\n## Notes\n\n<fill in>\n- Fictional cast only: Globex (client), Jamie Doe (user).\n", brief)
        for theirs in ("Search, faster", "Billing", "Search runs offline", "Film #1"):
            self.assertNotIn(theirs, brief, "a film's own words stay in that film")
        with open(os.path.join(d, "index.html")) as f:
            page = f.read()
        self.assertIn("linear-gradient(135deg, #eef 0%, #fff 100%)", page, "the pilot's stage")
        self.assertIn('data-composition-id="main"', page)
        self.assertNotIn("data-composition-src", page, "no frames of the pilot")
        self.assertNotIn("bed.wav", page, "no music of the pilot")
        self.assertIn('window.__timelines["main"]', page)
        with open(os.path.join(d, "package.json")) as f:
            self.assertEqual(json.load(f)["name"], "acme-export")
        status = self.cli("film", "status", "acme-export").stdout
        self.assertIn('Template: Feature video  (made the way its films are: ', status)
        self.assertIn("no frames yet: build them from BRIEF.md", status)
        self.assertIn("acme-export", self.cli("film", "list").stdout)
        self.assertIn("Template: Feature video", self.cli("film", "context", "acme-export").stdout)
        r = self.cli("film", "new", "acme-export", "--template", "feature video", ok=False)
        self.assertIn("already a film called acme-export", r.stderr)
        r = self.cli("film", "new", "../out", "--template", "feature video", ok=False)
        self.assertIn("can't be a film's name", r.stderr)
        r = self.cli("film", "new", "acme-x", ok=False)
        self.assertIn("--board", r.stderr)
        r = self.cli("film", "new", "acme-x", "--template", "customer story", ok=False)
        self.assertIn("no template called 'customer story'", r.stderr)

    def test_with_one_film_only_its_design_files_are_shared_and_its_content_keys_are_blanked(self):
        self.cli("template", "add", "acme-search", "--as", "Feature video")
        self.cli("film", "new", "acme-export", "--template", "Feature video")
        d = os.path.join(self.root, "videos", "acme-export")
        self.assertFalse(os.path.exists(os.path.join(d, "assets", "brand")), "one film can't say which of its pictures every film shares")
        self.assertTrue(os.path.isfile(os.path.join(d, "assets", "shared", "cursor.svg")))
        with open(os.path.join(d, "BRIEF.md")) as f:
            brief = f.read()
        self.assertIn("message: <fill in>", brief)
        self.assertIn("audience: Acme's customers", brief)
        self.assertTrue(brief.endswith("## Notes\n\n<fill in>\n"), brief)

    def test_a_film_of_a_kind_goes_beside_its_pilot_in_a_folder(self):
        self.cli("folders", "add", "explainers")
        self.film("globex-intro", 1, "Hello.", "30s", "Globex.", "None.", b"BED", base="explainers")
        self.cli("template", "add", "globex-intro", "--as", "Intro")
        self.cli("film", "new", "globex-outro", "--template", "intro")
        self.assertTrue(os.path.isfile(os.path.join(self.root, "explainers", "globex-outro", "BRIEF.md")))
        self.assertIn("explainers", self.cli("film", "list").stdout)


if __name__ == "__main__":
    unittest.main()
