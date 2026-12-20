"""Skills a person brings in (skillstore.py): staged first, never a path out of their folder, Spliced's own left alone,
and nothing lost on remove or replace. No test goes online: GitHub's zip is a stand-in."""
import io, json, os, shutil, stat, sys, tempfile, unittest, zipfile

import support

sys.path.insert(0, support.TOOLS)
import skillset  # noqa: E402
import skillstore  # noqa: E402
import trash  # noqa: E402

SKILL = "---\nname: {name}\ndescription: {desc}\n---\n\n# {name}\n\nDo it well.\n"


def zipped(files, links=()):
    """A zip of {path: text}; `links` are entries marked as symbolic links."""
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w") as z:
        for p, text in files.items():
            z.writestr(p, text)
        for p in links:
            info = zipfile.ZipInfo(p)
            info.external_attr = (stat.S_IFLNK | 0o777) << 16
            z.writestr(info, "/etc/passwd")
    return b.getvalue()


class Store(unittest.TestCase):
    def setUp(self):
        self.root = support.project(self)
        self.ours = os.path.join(os.path.dirname(self.root), "shipped")   # a stand-in for the skills Spliced ships
        os.makedirs(os.path.join(self.ours, "make-film"))
        with open(os.path.join(self.ours, "make-film", "SKILL.md"), "w") as f:
            f.write(SKILL.format(name="make-film", desc="Make a film."))
        self.real, skillset.SKILLS = skillset.SKILLS, self.ours
        self.addCleanup(setattr, skillset, "SKILLS", self.real)
        self.skills = os.path.join(self.root, ".claude", "skills")

    def names(self):
        return {x["name"]: x for x in skillstore.listing(self.root)}

    def test_a_file_is_staged_then_installed_and_says_where_it_came_from(self):
        data = zipped({"house-voice/SKILL.md": SKILL.format(name="house-voice", desc="Our voice."),
                       "house-voice/scripts/check.py": "print(1)\n", "__MACOSX/house-voice/._SKILL.md": "x"})
        st = skillstore.stage_file(self.root, data, "house-voice.skill")
        self.assertEqual([s["name"] for s in st["skills"]], ["house-voice"])
        self.assertEqual(st["skills"][0]["scripts"], ["scripts/check.py"])   # said before it goes in
        self.assertFalse(os.path.exists(os.path.join(self.skills, "house-voice")))   # staged only
        r = skillstore.install(self.root, st["token"], ["house-voice"])
        self.assertEqual(r["installed"], ["house-voice"])
        one = self.names()["house-voice"]
        self.assertEqual((one["source"]["kind"], one["source"]["label"], one["description"]), ("file", "house-voice.skill", "Our voice."))
        self.assertTrue(self.names()["make-film"]["builtin"])
        self.assertFalse(self.names()["make-film"]["installed"])

    def test_a_skill_md_alone_is_a_skill_named_by_it(self):
        st = skillstore.stage_file(self.root, SKILL.format(name="Launch Notes", desc="x").encode(), "SKILL.md")
        self.assertEqual(st["skills"][0]["name"], "launch-notes")

    def test_an_archive_never_writes_outside_its_folder_and_drops_links(self):
        with self.assertRaises(skillstore.Refused):
            skillstore.stage_file(self.root, zipped({"../../evil/SKILL.md": "x"}), "a.zip")
        st = skillstore.stage_file(self.root, zipped({"a/SKILL.md": SKILL.format(name="a", desc="x")}, links=["a/passwd"]), "a.zip")
        self.assertEqual(st["skills"][0]["files"], ["SKILL.md"])
        with self.assertRaises(skillstore.Refused):
            skillstore.stage_file(self.root, b"not a zip", "a.zip")
        with self.assertRaises(skillstore.Refused):
            skillstore.stage_file(self.root, b"x", "a.exe")

    def test_spliced_own_names_are_refused_and_never_removed(self):
        st = skillstore.stage_file(self.root, zipped({"make-film/SKILL.md": SKILL.format(name="make-film", desc="Mine.")}), "a.zip")
        self.assertIn("Spliced's own", st["skills"][0]["problem"])
        r = skillstore.install(self.root, st["token"], ["make-film"])
        self.assertEqual((r["installed"], r["skipped"][0]["name"]), ([], "make-film"))
        skillset.install(self.root)
        with self.assertRaises(skillstore.Refused):
            skillstore.remove(self.root, "make-film")

    def test_remove_and_replace_keep_a_copy(self):
        st = skillstore.stage_file(self.root, SKILL.format(name="voice", desc="One.").encode(), "SKILL.md")
        skillstore.install(self.root, st["token"], ["voice"])
        st = skillstore.stage_file(self.root, SKILL.format(name="voice", desc="Two.").encode(), "SKILL.md")
        self.assertTrue(st["skills"][0]["exists"])
        self.assertEqual(skillstore.install(self.root, st["token"], ["voice"])["installed"], [])   # not over it, unless asked
        skillstore.install(self.root, st["token"], ["voice"], replace=True)
        self.assertEqual(self.names()["voice"]["description"], "Two.")
        r = skillstore.remove(self.root, "voice")
        self.assertNotIn("voice", self.names())
        kept = [os.path.join(d, "SKILL.md") for d, _, f in os.walk(os.path.join(self.root, ".trash")) if "SKILL.md" in f]
        self.assertEqual(len(kept), 2)   # the one replaced, and the one removed
        e = trash.entry(r["trash"], self.root)
        self.assertEqual((e["kind"], e["name"]), ("skill", "voice"))
        skillstore.untrash(e, None)
        self.assertEqual(self.names()["voice"]["description"], "Two.", "and it comes back as it was")
        with self.assertRaises(trash.Refused):
            skillstore.untrash(e, None)   # never over the one that is there
        skillstore.remove(self.root, "voice")
        with self.assertRaises(KeyError):
            skillstore.remove(self.root, "voice")

    def test_an_old_token_or_a_made_up_one_installs_nothing(self):
        for t in ("", "../../x", "0123456789abcdef"):
            with self.assertRaises(skillstore.Refused):
                skillstore.install(self.root, t, ["x"])

    def test_github_links_are_read_the_ways_people_paste_them(self):
        p = skillstore.parse_github
        self.assertEqual(p("acme/skills"), ("acme", "skills", "", "", None))
        self.assertEqual(p("acme/skills/voices/house"), ("acme", "skills", "", "voices/house", None))
        self.assertEqual(p("https://github.com/acme/skills.git"), ("acme", "skills", "", "", None))
        self.assertEqual(p("https://github.com/acme/skills/tree/main/voices/house"), ("acme", "skills", "main", "voices/house", None))
        self.assertEqual(p("github.com/acme/skills/blob/main/voices/house/SKILL.md"), ("acme", "skills", "main", "voices/house", None))
        self.assertEqual(p("https://skills.sh/acme/skills/house-voice"), ("acme", "skills", "", "", "house-voice"))
        for bad in ("", "just words", "https://example.com/a/b", "/etc/passwd"):
            with self.assertRaises(skillstore.Refused):
                p(bad)

    def test_a_repository_lists_its_skills_and_skills_sh_picks_one(self):
        data = zipped({"skills-main/README.md": "hi", "skills-main/voices/house/SKILL.md": SKILL.format(name="house-voice", desc="Ours."),
                       "skills-main/voices/house/inner/SKILL.md": SKILL.format(name="inner", desc="Inside another."),
                       "skills-main/checks/launch/SKILL.md": SKILL.format(name="launch-check", desc="Before it ships.")})
        real = skillstore.fetch_zip
        skillstore.fetch_zip = lambda project, owner, repo, ref="": data
        self.addCleanup(setattr, skillstore, "fetch_zip", real)
        st = skillstore.stage_github(self.root, "acme/skills")
        self.assertEqual(sorted(s["name"] for s in st["skills"]), ["house-voice", "launch-check"])   # never one inside another
        st = skillstore.stage_github(self.root, "https://skills.sh/acme/skills/launch-check")
        self.assertEqual([s["name"] for s in st["skills"]], ["launch-check"])
        self.assertEqual(st["source"]["kind"], "skills.sh")
        skillstore.install(self.root, st["token"], ["launch-check"])
        self.assertEqual(self.names()["launch-check"]["source"]["url"], "https://github.com/acme/skills/tree/HEAD/checks/launch")
        with self.assertRaises(skillstore.Refused):
            skillstore.stage_github(self.root, "acme/skills/nowhere")

    def test_skills_on_this_computer_are_found_and_only_those_can_be_staged(self):
        home = tempfile.mkdtemp(prefix="spliced-home-")
        self.addCleanup(shutil.rmtree, home, ignore_errors=True)
        for folder, name in ((".claude/skills/house-voice", "house-voice"), (".agents/skills/house-voice", "house-voice"),
                             (".claude/plugins/cache/acme/films/1.0/skills/launch-check", "launch-check"),
                             (".claude/plugins/.trash/old/skills/gone", "gone"), (".codex/skills/make-film", "make-film")):
            os.makedirs(os.path.join(home, folder))
            with open(os.path.join(home, folder, "SKILL.md"), "w") as f:
                f.write(SKILL.format(name=name, desc="x"))
        other = os.path.join(home, "Spliced", "Globex")
        os.makedirs(os.path.join(other, ".claude", "skills", "globex-voice"))
        with open(os.path.join(other, ".claude", "skills", "globex-voice", "SKILL.md"), "w") as f:
            f.write(SKILL.format(name="globex-voice", desc="Theirs."))
        found = skillstore.find_local(self.root, home=home, others=[(other, "Globex")])
        where = {x["name"]: x["where"] for x in found}
        self.assertEqual(where, {"house-voice": "Claude Code", "launch-check": "Claude Code plug-ins", "globex-voice": "Workspace Globex"})
        st = skillstore.stage_folder(self.root, [x for x in found if x["name"] == "globex-voice"][0]["path"], home=home, others=[(other, "Globex")])
        self.assertEqual(st["source"], {"kind": "computer", "label": "Workspace Globex", "url": ""})
        with self.assertRaises(skillstore.Refused):   # a page can't name any folder at all
            skillstore.stage_folder(self.root, os.path.join(self.root, "library"), home=home, others=[])

    def test_front_matter_reads_folded_descriptions(self):
        meta = skillstore.front("---\nname: a-b\ndescription: >\n  First line,\n  second line.\n---\nbody")
        self.assertEqual(meta, {"name": "a-b", "description": "First line, second line."})
        self.assertEqual(skillstore.title("make-film-hf"), "Make Film HF")


if __name__ == "__main__":
    unittest.main()
