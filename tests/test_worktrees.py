"""A project in git with a second worktree (what a Conductor workspace is): where renders made in the worktree go,
how they are named and served, and the main checkout seeing the films being made there."""
import json, os, shutil, subprocess, sys, unittest

import support

CLI = os.path.join(support.TOOLS, "cli.py")


def git(cwd, *a):
    subprocess.run(["git", *a], cwd=cwd, check=True, capture_output=True, text=True)


class WorktreeCase(unittest.TestCase):
    def setUp(self):
        if not shutil.which("git"):
            self.skipTest("no git")
        self.main = support.project(self)
        git(self.main, "init", "-q", "-b", "main")
        git(self.main, "-c", "user.email=t@example.com", "-c", "user.name=t", "add", "-A")
        git(self.main, "-c", "user.email=t@example.com", "-c", "user.name=t", "commit", "-q", "-m", "fixture")
        self.wt = os.path.join(os.path.dirname(self.main), "lisbon")
        git(self.main, "worktree", "add", "-q", "-b", "new-film", self.wt)

    def env(self):
        return {k: v for k, v in os.environ.items() if not k.startswith(("SPLICED_", "CUTTING_ROOM_"))}

    def cli(self, root, *args):
        r = subprocess.run([sys.executable, CLI, "--project", root, *args], capture_output=True, text=True, cwd=root, env=self.env(), timeout=120)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        return r.stdout

    def py(self, root, code):
        r = subprocess.run([sys.executable, "-c", f"import sys, json; sys.path.insert(0, {support.TOOLS!r}); {code}"],
                           capture_output=True, text=True, env={**self.env(), "SPLICED_PROJECT": root}, cwd=root, timeout=120)
        self.assertEqual(r.returncode, 0, r.stderr)
        return json.loads(r.stdout)



class Worktrees(WorktreeCase):
    def render_in_main(self, name):
        """What `spliced film render` run in the worktree leaves: the render in the main checkout's remotion/out."""
        out = os.path.join(self.main, "remotion", "out")
        shutil.copy(os.path.join(out, "demo-v1.mp4"), os.path.join(out, name))

    def test_a_render_made_in_a_worktree_goes_to_the_main_checkout(self):
        here = self.py(self.wt, "import paths, film; print(json.dumps([paths.render_home(), film.production('demo')['renders_dir']]))")
        self.assertEqual(here, [os.path.realpath(self.main), "@main/remotion/out"])
        self.cli(self.wt, "film", "new", "second", "--board", "Fixture board")
        self.render_in_main("second-v1.mp4")
        files = self.py(self.wt, "import film; print(json.dumps([r['file'] for r in film.production('second')['renders']]))")
        self.assertEqual(files, ["@main/remotion/out/second-v1.mp4"])

    def test_the_worktree_serves_a_render_from_the_main_checkout_and_nothing_else_there(self):
        self.render_in_main("demo-v9.mp4")
        with open(os.path.join(self.main, ".env"), "w") as f:
            f.write("KEY=x\n")
        got = self.py(self.wt, "import paths; print(json.dumps([bool(paths.media(p)) for p in ("
                               "'@main/remotion/out/demo-v9.mp4', '@main/.env', '@main/spliced.json', '@main/../x.mp4', '@main//etc/x.mp4')]))")
        self.assertEqual(got, [True, False, False, False, False])
        # and in a project that is no worktree, @main means nothing
        self.assertEqual(self.py(self.main, "import paths; print(json.dumps(bool(paths.media('@main/remotion/out/demo-v9.mp4'))))"), False)

    def test_the_main_checkout_lists_films_being_made_in_its_worktrees(self):
        self.cli(self.wt, "film", "new", "second", "--board", "Fixture board")
        self.render_in_main("second-v1.mp4")
        films = self.py(self.main, "import film; print(json.dumps([(p['slug'], p.get('workspace', {}).get('branch'), p.get('workspace', {}).get('name'), (p['latest'] or {}).get('file')) for p in film.summaries()]))")
        self.assertIn(["demo", None, None, "remotion/out/demo-v1.mp4"], films)
        self.assertIn(["second", "new-film", "lisbon", "remotion/out/second-v1.mp4"], films)
        # the worktree itself lists its own films, not other worktrees'
        self.assertEqual([f[0] for f in self.py(self.wt, "import film; print(json.dumps([(p['slug'],) for p in film.summaries()]))")], ["demo", "second"])

    def test_a_worktree_lists_a_film_the_main_checkout_has_and_it_doesnt(self):
        self.cli(self.main, "film", "new", "third", "--board", "Fixture board")   # made in main, not yet on this branch
        films = self.py(self.wt, "import film; print(json.dumps([(p['slug'], p['dir'], p['updated'] > 0) for p in film.summaries()]))")
        self.assertIn(["third", "@main/remotion/src/films/third", True], films)
        self.assertIn("third", self.cli(self.wt, "film", "list"))

    def test_a_project_can_keep_renders_with_the_branch(self):
        p = os.path.join(self.wt, "spliced.json")
        with open(p) as f:
            c = json.load(f)
        c["worktree_renders"] = "worktree"
        with open(p, "w") as f:
            json.dump(c, f)
        here = self.py(self.wt, "import paths, film; print(json.dumps([paths.render_home(), film.production('demo')['renders_dir']]))")
        self.assertEqual(here, [os.path.realpath(self.wt), "remotion/out"])


class TrashOfAWorktree(WorktreeCase):
    """What a worktree deletes is kept with the main checkout, so it outlives the worktree."""
    def deleted(self):
        self.cli(self.wt, "film", "new", "second", "--board", "Fixture board")
        self.render = os.path.join(self.main, "remotion", "out", "second-v1.mp4")
        shutil.copy(os.path.join(self.main, "remotion", "out", "demo-v1.mp4"), self.render)
        self.assertEqual(support.at_keyboard(self.wt, "film", "delete", "second").returncode, 0)
        self.assertFalse(os.path.exists(self.render))
        self.assertFalse(os.path.exists(os.path.join(self.wt, ".trash")))

    def test_it_comes_back_in_its_worktree(self):
        self.deleted()
        self.assertIn("second", self.cli(self.wt, "trash"))
        self.assertIn("The trash is empty.", self.cli(self.main, "trash"), "each workspace lists its own")
        tid = next(n for n in os.listdir(os.path.join(self.main, ".trash")) if "-film-" in n)
        r = subprocess.run([sys.executable, CLI, "--project", self.main, "trash", "restore", tid], capture_output=True, text=True, cwd=self.main, env=self.env(), timeout=120)
        self.assertIn("was deleted in lisbon", r.stderr)
        self.cli(self.wt, "trash", "restore", "second")
        self.assertTrue(os.path.isfile(self.render))
        self.assertTrue(os.path.isfile(os.path.join(self.wt, "remotion", "src", "films", "second", "storyboard.json")))

    def test_it_outlives_the_worktree(self):
        self.deleted()
        git(self.main, "worktree", "remove", "--force", self.wt)
        self.assertIn("in lisbon", self.cli(self.main, "trash"))
        self.cli(self.main, "trash", "restore", "second")
        self.assertTrue(os.path.isfile(self.render))
        self.assertTrue(os.path.isfile(os.path.join(self.main, "remotion", "src", "films", "second", "storyboard.json")))

    def test_a_project_the_main_checkout_gets_later(self):
        """A project started in a worktree: what it deleted is listed throughout, and is with the main checkout once that has the project."""
        marker = os.path.join(self.main, "spliced.json")
        os.rename(marker, marker + ".away")   # (as before the branch is merged)
        self.cli(self.wt, "film", "new", "second", "--board", "Fixture board")
        self.assertEqual(support.at_keyboard(self.wt, "film", "delete", "second").returncode, 0)
        self.assertTrue(os.path.isdir(os.path.join(self.wt, ".trash")))
        self.assertIn("second", self.cli(self.wt, "trash"))
        os.rename(marker + ".away", marker)
        self.assertIn("second", self.cli(self.wt, "trash"))
        self.assertTrue(any("-film-second-" in n for n in os.listdir(os.path.join(self.main, ".trash"))), "it outlives the worktree now")
        self.assertIn("The trash is empty.", self.cli(self.main, "trash"), "and is still the worktree's")
        # and the other way: the main checkout is on a branch without the project for a while
        os.rename(marker, marker + ".away")
        self.assertIn("second", self.cli(self.wt, "trash"))
        self.cli(self.wt, "trash", "restore", "second")
        self.assertTrue(os.path.isfile(os.path.join(self.wt, "remotion", "src", "films", "second", "storyboard.json")))
        os.rename(marker + ".away", marker)

    def test_what_the_main_checkout_deletes_is_its_own(self):
        self.assertEqual(support.at_keyboard(self.main, "film", "delete", "demo").returncode, 0)
        self.assertIn("The trash is empty.", self.cli(self.wt, "trash"))
        self.cli(self.main, "trash", "restore", "demo")


class ProfileStoreInMain(WorktreeCase):
    """"worktree_profiles": "main": one profile store per project, a worktree reads and writes the main checkout's profiles/."""
    def setUp(self):
        super().setUp()
        p = os.path.join(self.wt, "spliced.json")
        with open(p) as f:
            c = json.load(f)
        c["worktree_profiles"] = "main"
        with open(p, "w") as f:
            json.dump(c, f)

    def run_cli(self, root, *args):
        return subprocess.run([sys.executable, CLI, "--project", root, *args], capture_output=True, text=True, cwd=root,
                              env={**self.env(), "SPLICED_OFFLINE": "1"}, timeout=120)

    def local_profile(self, slug, name):
        d = os.path.join(self.wt, "profiles", slug)
        os.makedirs(d)
        with open(os.path.join(d, "profile.json"), "w") as f:
            json.dump({"name": name, "motion": {"base": "soft"}}, f)
        with open(os.path.join(d, "PROFILE.md"), "w") as f:
            f.write("made in the worktree\n")
        return d

    def test_a_removed_profile_stays_with_the_main_checkout_and_comes_back(self):
        self.cli(self.wt, "profile", "new", "Acme house")
        self.assertEqual(support.at_keyboard(self.wt, "profile", "remove", "acme-house").returncode, 0)
        self.assertFalse(os.path.exists(os.path.join(self.main, "profiles", "acme-house")))
        self.assertTrue(os.path.isdir(os.path.join(self.main, ".trash")), "removing the worktree doesn't lose it")
        self.assertIn("Acme house", self.cli(self.wt, "trash"))
        self.cli(self.wt, "trash", "restore", "acme-house")
        self.assertTrue(os.path.isfile(os.path.join(self.main, "profiles", "acme-house", "profile.json")))

    def test_a_profile_made_in_a_worktree_is_the_main_checkouts(self):
        self.cli(self.wt, "profile", "new", "Acme house", "--motion", "material")
        self.assertTrue(os.path.isfile(os.path.join(self.main, "profiles", "acme-house", "profile.json")))
        self.assertFalse(os.path.exists(os.path.join(self.wt, "profiles")), "nothing is written in the worktree")
        self.assertIn("acme-house", self.cli(self.main, "profile"))
        self.cli(self.main, "profile", "learn", "acme-house", "never bounce the logo")
        out = self.cli(self.wt, "profile", "show", "acme-house")
        self.assertIn("never bounce the logo", out, "an edit in the main checkout is seen at once")
        self.assertIn(os.path.join(os.path.realpath(self.main), "profiles", "acme-house"), out, "an agent is told where it really is")
        self.assertIn("Profiles live in the main checkout", self.cli(self.wt, "profile"))
        got = self.py(self.wt, "import paths, profiles; print(json.dumps([paths.profile_home(), profiles.where('acme-house'), profiles.every()[0]['local']]))")
        self.assertEqual(got, [os.path.realpath(self.main), os.path.join(os.path.realpath(self.main), "profiles", "acme-house"), False])

    def test_a_profile_a_worktree_kept_itself_is_listed_local_and_moves_home(self):
        self.local_profile("globex", "Globex")
        self.cli(self.main, "profile", "new", "Acme")
        out = self.cli(self.wt, "profile")
        self.assertIn("globex", out)
        self.assertIn("(local: this worktree only)", out)
        self.assertIn("move-home", self.cli(self.wt, "profile", "show", "globex"))
        self.cli(self.wt, "profile", "learn", "globex", "always left-aligned")   # edits stay where it is
        self.assertFalse(os.path.exists(os.path.join(self.main, "profiles", "globex")))
        self.assertIn("globex                   Globex                       motion soft      1 rules  0 scenes  in lisbon · new-film", self.cli(self.main, "profile"),
                      "the main checkout lists a worktree's own, marked with where it is")
        self.cli(self.wt, "profile", "move-home", "globex")
        self.assertFalse(os.path.exists(os.path.join(self.wt, "profiles", "globex")))
        with open(os.path.join(self.main, "profiles", "globex", "profile.json")) as f:
            p = json.load(f)
        self.assertEqual(p["rules"][0]["text"], "always left-aligned")
        self.assertFalse(p["default"], "the main checkout's default stays the default")
        self.assertIn("globex", self.cli(self.main, "profile"))
        self.assertNotIn("local", self.cli(self.wt, "profile"))

    def test_moving_home_never_writes_over_a_profile_of_the_same_name(self):
        self.cli(self.main, "profile", "new", "Acme", "--about", "the main checkout's")
        mine = self.local_profile("acme", "Acme (worktree)")
        r = self.run_cli(self.wt, "profile", "move-home", "acme")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("already has a profile called 'acme'", r.stdout + r.stderr)
        self.assertTrue(os.path.isfile(os.path.join(mine, "profile.json")), "the worktree's copy is kept")
        with open(os.path.join(self.main, "profiles", "acme", "profile.json")) as f:
            self.assertEqual(json.load(f)["about"], "the main checkout's")
        out = self.cli(self.wt, "profile")
        self.assertIn("profiles/acme is not used", out)
        self.assertIn("the main checkout's", self.cli(self.wt, "profile", "show", "acme"))
        self.assertNotEqual(self.run_cli(self.main, "profile", "move-home", "acme").returncode, 0, "the main checkout has nowhere to move to")

    def test_a_profile_job_in_a_worktree_writes_to_the_main_checkout(self):
        self.cli(self.wt, "profile", "new", "Acme")
        self.cli(self.wt, "profile", "ask", "acme", "make it warmer")
        import time
        for _ in range(100):   # the worker parks the job for an agent in a moment
            out = self.cli(self.wt, "imports", "next")
            if "is waiting for you" in out:
                break
            time.sleep(0.1)
        self.assertIn(os.path.join(os.path.realpath(self.main), "profiles", "acme", "PROFILE.md"), out)
        argv = self.py(self.wt, "import os; os.environ['SPLICED_RUNNER'] = 'claude'; import runners; print(json.dumps(runners.argv('x')))")
        self.assertIn(os.path.join(os.path.realpath(self.main), "profiles"), argv, "a headless agent may write there")


class Family(WorktreeCase):
    """Each checkout keeps what it makes (its branch carries it home) and sees what the others made, marked with where:
    boards, profiles and films. A change to something another checkout keeps brings a copy here first."""
    def setUp(self):
        super().setUp()
        self.wt2 = os.path.join(os.path.dirname(self.main), "oslo")
        git(self.main, "worktree", "add", "-q", "-b", "other-film", self.wt2)

    def run_cli(self, root, *args):
        return subprocess.run([sys.executable, CLI, "--project", root, *args], capture_output=True, text=True, cwd=root,
                              env={**self.env(), "SPLICED_OFFLINE": "1"}, timeout=120)

    def ok(self, root, *args):
        r = self.run_cli(root, *args)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        return r.stdout + r.stderr

    def board(self, root, name):
        with open(os.path.join(root, "library", "state.json")) as f:
            return json.load(f)["boards"].get(name)

    # ---------- the family ----------
    def test_every_checkout_knows_the_others(self):
        got = self.py(self.wt, "import paths; print(json.dumps([(c['name'], c['branch'], c['main']) for c in paths.checkouts()]))")
        self.assertEqual(got, [[os.path.basename(self.main), "main", True], ["oslo", "other-film", False]])
        got = self.py(self.main, "import paths; print(json.dumps([c['name'] for c in paths.checkouts()]))")
        self.assertEqual(got, ["lisbon", "oslo"])

    # ---------- boards ----------
    def test_a_board_made_in_one_workspace_is_listed_in_the_others(self):
        self.ok(self.wt, "board", "new", "Launch", "--news", "the launch")
        self.ok(self.wt, "board", "add", "Launch", "demo-one/s01", "--copy", "Hello")
        self.assertIsNone(self.board(self.main, "Launch"), "nothing is written in another checkout")
        for root in (self.main, self.wt2):
            out = self.ok(root, "board", "boards")
            self.assertIn("In other workspaces", out)
            self.assertIn("Launch", out)
            self.assertIn("lisbon · new-film", out)
            self.assertNotIn("Fixture board  ", out.split("In other workspaces")[1], "a board every checkout has is shown once")
        out = self.ok(self.main, "board", "show", "Launch")
        self.assertIn("In lisbon · new-film", out)
        self.assertIn("Hello", out)

    def test_changing_another_workspaces_board_brings_a_copy_here_first(self):
        self.ok(self.wt, "board", "new", "Launch")
        self.ok(self.wt, "board", "add", "Launch", "demo-one/s01", "--copy", "Theirs")
        out = self.ok(self.main, "board", "add", "Launch", "demo-two/s02", "--copy", "Mine")
        self.assertIn("kept in lisbon · new-film: brought into this workspace first", out)
        self.assertEqual([it["copy"] for it in self.board(self.main, "Launch")["items"]], ["Theirs", "Mine"])
        self.assertEqual([it["copy"] for it in self.board(self.wt, "Launch")["items"]], ["Theirs"], "theirs stays as it is")
        self.assertNotIn("In other workspaces", self.ok(self.main, "board", "boards"), "once here, it is this workspace's")

    def test_a_board_another_workspace_changed_since_is_marked_and_can_be_taken(self):
        self.ok(self.wt, "board", "brief", "Fixture board", "--news", "changed in lisbon")
        out = self.ok(self.main, "board", "boards")
        self.assertIn("'Fixture board' is newer in lisbon · new-film", out)
        bring = ("board", "bring", "Fixture board", "--from", "lisbon", "--replace")
        self.assertNotEqual(self.run_cli(self.main, *bring).returncode, 0, "it deletes this workspace's own, which is the person's to do")
        self.assertNotEqual((self.board(self.main, "Fixture board").get("brief") or {}).get("news"), "changed in lisbon")
        self.assertEqual(support.at_keyboard(self.main, *bring, SPLICED_OFFLINE="1").returncode, 0)
        self.assertEqual(self.board(self.main, "Fixture board")["brief"]["news"], "changed in lisbon")
        self.assertNotIn("newer in", self.ok(self.main, "board", "boards"))
        r = self.run_cli(self.main, "board", "bring", "Fixture board")
        self.assertNotEqual(r.returncode, 0, "never over this workspace's own without --replace")

    def test_a_board_brings_its_scenes_as_they_are(self):
        # a scene only that workspace's library has: kept, since it arrives with that branch's library
        st = os.path.join(self.wt, "library", "state.json")
        with open(st) as f:
            s = json.load(f)
        s["boards"]["Away"] = {"items": [{"uid": "a1", "id": "demo-nine/s04", "copy": "x"}], "brief": {}, "profile": "soft", "updated": "2099-01-01T00:00:00"}
        with open(st, "w") as f:
            json.dump(s, f)
        self.ok(self.main, "board", "bring", "Away")
        self.assertEqual(self.board(self.main, "Away")["items"][0]["id"], "demo-nine/s04")

    def test_a_film_started_from_another_workspaces_board_brings_the_board(self):
        self.ok(self.wt, "board", "new", "Launch")
        self.ok(self.wt, "board", "add", "Launch", "demo-one/s01", "--seconds", "2")
        out = self.ok(self.main, "film", "new", "launch-film", "--board", "Launch")
        self.assertIn("brought into this workspace beside the film", out)
        self.assertIsNotNone(self.board(self.main, "Launch"))
        self.assertTrue(os.path.isfile(os.path.join(self.main, "remotion", "src", "films", "launch-film", "storyboard.json")))

    def test_any_checkout_lists_the_films_of_the_others(self):
        self.ok(self.wt, "film", "new", "second", "--board", "Fixture board")
        films = self.py(self.wt2, "import film; print(json.dumps([(p['slug'], (p.get('workspace') or {}).get('name')) for p in film.summaries()]))")
        self.assertIn(["second", "lisbon"], films)

    # ---------- profiles ----------
    def test_each_workspace_keeps_its_own_profiles_and_sees_the_others(self):
        self.ok(self.wt, "profile", "new", "Acme", "--motion", "material")
        self.assertTrue(os.path.isfile(os.path.join(self.wt, "profiles", "acme", "profile.json")), "kept where it was made")
        self.assertFalse(os.path.exists(os.path.join(self.main, "profiles", "acme")))
        out = self.ok(self.main, "profile")
        self.assertIn("In other workspaces of this project", out)
        self.assertIn("in lisbon · new-film", out)
        self.assertIn("acme", self.ok(self.wt2, "profile"))
        got = self.py(self.main, "import profiles; p = profiles.get('acme'); print(json.dumps([p['away']['name'], p['motion']['base'], profiles.default()]))")
        self.assertEqual(got, ["lisbon", "material", "acme"], "while this workspace keeps none of its own, the others' default is its default")

    def test_changing_another_workspaces_profile_brings_a_copy_here_first(self):
        self.ok(self.wt, "profile", "new", "Acme")
        out = self.ok(self.main, "profile", "learn", "acme", "never bounce the logo")
        self.assertIn("kept in lisbon · new-film: brought into this workspace first", out)
        with open(os.path.join(self.main, "profiles", "acme", "profile.json")) as f:
            self.assertEqual(json.load(f)["rules"][0]["text"], "never bounce the logo")
        with open(os.path.join(self.wt, "profiles", "acme", "profile.json")) as f:
            self.assertEqual(json.load(f).get("rules"), [], "theirs stays as it is")
        self.assertNotIn("in lisbon", self.ok(self.main, "profile"))

    def test_a_profile_another_workspace_changed_since_is_marked_and_can_be_taken(self):
        self.ok(self.wt, "profile", "new", "Acme")
        self.ok(self.main, "profile", "bring", "acme")
        import time; time.sleep(1.1)   # (updated is to the second)
        self.ok(self.wt, "profile", "learn", "acme", "warmer")
        self.assertIn("newer in lisbon · new-film", self.ok(self.main, "profile"))
        bring = ("profile", "bring", "acme", "--from", "lisbon", "--replace")
        self.assertNotEqual(self.run_cli(self.main, *bring).returncode, 0, "it deletes this workspace's own, which is the person's to do")
        self.assertNotIn("warmer", self.ok(self.main, "profile", "show", "acme"))
        self.assertEqual(support.at_keyboard(self.main, *bring, SPLICED_OFFLINE="1").returncode, 0)
        self.assertIn("warmer", self.ok(self.main, "profile", "show", "acme"))
        r = support.at_keyboard(self.main, "profile", "remove", "nope")
        self.assertNotEqual(r.returncode, 0)

    def test_another_workspaces_profile_cant_be_removed_from_here(self):
        self.ok(self.wt, "profile", "new", "Acme")
        r = support.at_keyboard(self.main, "profile", "remove", "acme")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("remove it there", r.stdout + r.stderr)
        self.assertTrue(os.path.isfile(os.path.join(self.wt, "profiles", "acme", "profile.json")))

    def test_making_this_workspaces_default_never_writes_into_another(self):
        self.ok(self.wt, "profile", "new", "Acme", "--default")
        self.ok(self.main, "profile", "new", "Globex")
        self.assertEqual(self.py(self.main, "import profiles; print(json.dumps(profiles.default()))"), "globex", "this workspace's default wins")
        with open(os.path.join(self.wt, "profiles", "acme", "profile.json")) as f:
            self.assertTrue(json.load(f)["default"], "the other workspace's own default is untouched")

    def test_the_generated_code_holds_another_workspaces_profile_only_when_used_here(self):
        self.ok(self.wt, "profile", "new", "Acme")
        self.ok(self.main, "profile", "new", "Globex")
        os.makedirs(os.path.join(self.main, "remotion", "src"), exist_ok=True)
        code = lambda: self.py(self.main, "import profiles; print(json.dumps(profiles.code_text()))")
        self.assertNotIn('"acme"', code())
        self.ok(self.main, "board", "brief", "Fixture board", "--style", "acme")
        self.assertIn('"acme"', code())
        self.assertIn('"globex"', code())


class FamilyServer(WorktreeCase):
    """The app opened on one checkout lists what the others made (/api/elsewhere) and brings it here (board.bring, bring)."""
    def setUp(self):
        super().setUp()
        import socket, http.client
        self.http = http.client
        self.cli(self.main, "board", "new", "From main")
        self.cli(self.main, "profile", "new", "Acme")
        with socket.socket() as so:
            so.bind(("127.0.0.1", 0))
            self.port = so.getsockname()[1]
        self.proc = subprocess.Popen([sys.executable, os.path.join(support.TOOLS, "toolbox.py"), "--port", str(self.port), "--no-open"],
                                     env={**self.env(), "SPLICED_PROJECT": self.wt}, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        self.addCleanup(lambda: (self.proc.terminate(), self.proc.wait(timeout=5)))
        import time
        for _ in range(900):
            try:
                if self.req("GET", "/api/info")[0] == 200:
                    return
            except OSError:
                time.sleep(0.1)
        raise RuntimeError("the server didn't start")

    def req(self, method, path, body=None):
        c = self.http.HTTPConnection("127.0.0.1", self.port, timeout=20)
        c.request(method, path, body=json.dumps(body).encode() if body is not None else None, headers={"Host": f"localhost:{self.port}"})
        r = c.getresponse()
        out = (r.status, r.read())
        c.close()
        return out[0], json.loads(out[1] or b"null") if out[1][:1] in (b"{", b"[") else out[1]

    def test_the_app_lists_and_brings_what_another_checkout_made(self):
        code, j = self.req("GET", "/api/elsewhere")
        self.assertEqual(code, 200)
        self.assertEqual([c["name"] for c in j["checkouts"]], [os.path.basename(self.main)])
        self.assertEqual([[b["name"], b["workspace"]["main"]] for b in j["boards"]], [["From main", True]])
        code, j = self.req("POST", "/api/ops", {"by": "browser", "ops": [{"op": "board.bring", "name": "From main"}]})
        self.assertEqual(code, 200, j)
        self.assertIn("From main", self.req("GET", "/api/state")[1]["boards"])
        self.assertEqual(self.req("GET", "/api/elsewhere")[1]["boards"], [])
        code, j = self.req("GET", "/api/profiles")
        acme = next(p for p in j["profiles"] if p["slug"] == "acme")
        self.assertEqual(acme["away"]["main"], True)
        code, j = self.req("POST", "/api/profiles", {"op": "learn", "profile": "acme", "text": "never bounce"})
        self.assertEqual(code, 200, j)
        self.assertTrue(j["brought"] and "brought into this workspace first" in j["brought"][0])
        self.assertTrue(os.path.isfile(os.path.join(self.wt, "profiles", "acme", "profile.json")))

    def test_only_a_checkout_of_this_project_opens_from_here(self):
        code, j = self.req("POST", "/api/projects/open", {"root": "/tmp/not-a-checkout"})
        self.assertEqual(code, 404)


if __name__ == "__main__":
    unittest.main()
