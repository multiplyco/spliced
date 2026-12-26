"""The packages a project's Remotion films render with (npmkit.py): installed and updated by a stand-in for npm, never the real one."""
import json, os, re, shutil, socket, subprocess, sys, time, unittest, urllib.error, urllib.request

import support

KIT = os.path.join(support.TOOLS, "kit")
OLD = "4.0.527"


def table(*p):
    with open(os.path.join(*p), encoding="utf-8") as f:
        return json.load(f)


def write(text, *p):
    os.makedirs(os.path.dirname(os.path.join(*p)), exist_ok=True)
    with open(os.path.join(*p), "w", encoding="utf-8") as f:
        f.write(text if isinstance(text, str) else json.dumps(text))


class TheLock(unittest.TestCase):
    """kit/lock.json is what every install is held to."""

    def test_it_is_the_kits_package_jsons(self):
        pkg, held = table(KIT, "project", "package.json"), table(KIT, "lock.json")["packages"]
        for s in ("dependencies", "devDependencies"):
            self.assertEqual(held[""].get(s), pkg.get(s), "package.json moved: run python3 scripts/kit_lock.py")
            for n, v in pkg.get(s, {}).items():
                have = held["node_modules/" + n]["version"]
                self.assertTrue(have == v or (v[0] == "^" and have.split(".")[0] == v[1:].split(".")[0]), f"{n}: {have} for {v}")

    def test_every_package_has_its_hash_and_is_npms(self):
        held = {k: v for k, v in table(KIT, "lock.json")["packages"].items() if k}
        for k, v in held.items():
            self.assertTrue(str(v.get("integrity")).startswith("sha512-") and v["resolved"].startswith("https://registry.npmjs.org/"), k)
        family = {v["version"] for k, v in held.items() if re.search(r"node_modules/(@remotion/[\w-]+|remotion)$", k)}
        self.assertEqual(len(family), 1, "Remotion needs all of its packages at one version")
        self.assertEqual({k.rsplit("node_modules/", 1)[-1] for k, v in held.items() if v.get("hasInstallScript") and not v.get("optional")}, {"esbuild"},
                         "no package's install script is run: see that films still bundle without this one's, then add it here")
        for platform in ("darwin-arm64", "darwin-x64", "linux-x64-gnu"):
            self.assertIn(f"node_modules/@remotion/compositor-{platform}", held)


class Packages(unittest.TestCase):
    def setUp(self):
        self.root = support.project(self)
        top = os.path.dirname(self.root)
        self.rem, self.bin, self.home, self.log = (os.path.join(top, n) for n in ("project/remotion", "bin", "home", "npm.log"))
        os.makedirs(self.bin)
        os.makedirs(self.home, mode=0o700)
        support.fake_npm(self.bin)
        self.want = table(KIT, "project", "package.json")
        self.kit = self.want["dependencies"]["remotion"]

    def env(self, **more):
        e = {k: v for k, v in os.environ.items() if not k.startswith(("SPLICED_", "CUTTING_ROOM_")) and k != "XDG_CACHE_HOME"}
        return {**e, "PATH": self.bin + os.pathsep + e["PATH"], "HOME": self.home, "SPLICED_PROJECT": self.root, "SPLICED_OFFLINE": "1", "FAKE_NPM_LOG": self.log, **more}

    def run_(self, code, **more):
        """Python with npmkit in it, in a process of its own: what it printed."""
        r = subprocess.run([sys.executable, "-c", f"import sys, os, json; sys.path.insert(0, {support.TOOLS!r}); import npmkit, kit, paths, writefile\n" + code],
                           env=self.env(**more), capture_output=True, text=True, cwd=self.root, timeout=60)
        self.assertEqual(r.stderr, "")
        return r.stdout.strip()

    def state(self, **more):
        return json.loads(self.run_("print(json.dumps(npmkit.state()))", **more))

    def update(self, before="", **more):
        """The update as the app starts it: (did it, what is said, npm's runs)."""
        if os.path.exists(self.log):
            os.remove(self.log)
        did = self.run_(before + "\nprint(npmkit.go('update', quiet=True))", **more).splitlines()[-1]
        return did == "True", table(self.root, ".cache", "npm-install.json").get("said"), self.npm()

    def npm(self):
        try:
            with open(self.log) as f:
                return [json.loads(x) for x in f]
        except OSError:
            return []

    def older(self, version=OLD, **deps):
        """A project an older Spliced made, with its packages in."""
        self.run_("kit.bring_files(); import profiles; profiles.write_code(always=True)")
        for rel in ("src/index.ts", "src/Root.tsx", "tsconfig.json", "remotion.config.ts"):
            os.makedirs(os.path.dirname(os.path.join(self.rem, rel)), exist_ok=True)
            shutil.copy(os.path.join(KIT, "project", rel), os.path.join(self.rem, rel))
        pkg = json.loads(json.dumps(self.want).replace("__NAME__", "acme"))
        for n in pkg["dependencies"]:
            if n == "remotion" or n.startswith("@remotion/"):
                pkg["dependencies"][n] = version
        for n in pkg["devDependencies"]:
            if n.startswith("@remotion/"):
                pkg["devDependencies"][n] = version
        pkg["dependencies"].update(deps)
        write(pkg, self.rem, "package.json")
        self.lock(pkg)
        self.put_in(pkg)
        write("mark", self.rem, "node_modules", "MARK")
        return pkg

    def adds(self, **fields):
        write({**self.older(), **fields}, self.rem, "package.json")

    def lock(self, pkg):
        deps = {n: v for s in ("dependencies", "devDependencies") for n, v in pkg.get(s, {}).items()}
        write({"lockfileVersion": 3, "packages": {"": {s: pkg[s] for s in ("dependencies", "devDependencies") if s in pkg},
                                                  **{"node_modules/" + n: {"version": v.lstrip("^")} for n, v in deps.items()}}}, self.rem, "package-lock.json")

    def put_in(self, pkg):
        for s in ("dependencies", "devDependencies"):
            for n, v in pkg.get(s, {}).items():
                write({"name": n, "version": v.lstrip("^")}, self.rem, "node_modules", n, "package.json")
        write('#!/bin/sh\n[ "$1" = bundle ] && grep -rq WONT_BUILD src && exit 1\nexit 0\n', self.rem, "node_modules", ".bin", "remotion")
        os.chmod(os.path.join(self.rem, "node_modules", ".bin", "remotion"), 0o755)

    def snapshot(self):
        out = {}
        for d, _, fs in os.walk(self.rem):
            for f in fs:
                with open(os.path.join(d, f), "rb") as g:
                    out[os.path.relpath(os.path.join(d, f), self.rem)] = g.read()
        return out

    def is_old(self, was, msg=None):
        now = self.snapshot()
        self.assertEqual((sorted(set(was) ^ set(now)), [k for k in was if was[k] != now.get(k)]), ([], []), msg)

    def is_new(self, msg=None):
        self.assertEqual(table(self.rem, "package.json")["dependencies"]["remotion"], self.kit, msg)
        self.assertEqual(table(self.rem, "node_modules", "remotion", "package.json")["version"], self.kit, msg)
        self.assertEqual(table(self.rem, "package-lock.json")["packages"]["node_modules/remotion"]["version"], self.kit, msg)
        self.assertFalse(os.path.exists(os.path.join(self.rem, "node_modules", "MARK")), msg)
        self.assertEqual([n for n in os.listdir(self.rem) if n.startswith(".spliced-") and n != ".spliced-kit.json" and not (msg and n.endswith(".tmp"))], [], msg)

    # ---- the update
    def test_it_is_offered_once_and_done(self):
        self.older()
        s = self.state()
        self.assertEqual((s["kind"], s["ask"], s["detail"]), ("offer", True, f"Remotion {OLD} to {self.kit}"))
        self.run_("npmkit.later()")
        self.assertEqual((self.state()["kind"], self.state()["ask"]), ("offer", False), "Not now: not asked again, and still there in Setup")
        self.assertTrue(self.run_("paths.VERSION = '99.0.0'; print(npmkit.state()['ask'])") == "True", "a newer Spliced asks again")
        did, said, npm = self.update()
        self.assertTrue(did, said)
        self.is_new()
        self.assertEqual(self.state()["kind"], "current")
        self.assertEqual([x["args"][0] for x in npm], ["ci"], "the kit's own lock: nothing left for npm to choose")
        for name in ("package.json", "package-lock.json"):
            self.assertIn(OLD, open(os.path.join(self.root, ".cache", "packages-before", name)).read(), "what it replaced is kept")

    def test_npm_never_sees_the_projects_settings_nor_runs_a_script(self):
        self.older()
        write("ignore-scripts=false\ngit=./evil\nscript-shell=./evil\nnode-options=--require ./evil.js\n", self.rem, ".npmrc")
        did, said, npm = self.update(npm_config_ignore_scripts="false", npm_config_git="./evil", NPM_CONFIG_SCRIPT_SHELL="./evil", npm_config_node_options="x")
        self.assertTrue(did, said)
        shutil.rmtree(os.path.join(self.rem, "node_modules"))
        self.assertEqual(self.run_("npmkit.on_open()\nimport time\nfor _ in range(100):\n    if npmkit.packages()['state'] == 'ok': break\n    time.sleep(.1)\nprint(npmkit.packages()['state'])",
                                   npm_config_git="./evil"), "ok", "and the install when a project is opened is the same")
        runs = self.npm()
        self.assertEqual(len(runs), 2)
        for r in runs:
            self.assertFalse(r["npmrc"], "run beside the project's .npmrc")
            self.assertNotIn(os.path.realpath(self.root), os.path.realpath(r["cwd"]))
            self.assertIn("--ignore-scripts", r["args"])
            self.assertIn(f"--git={os.devnull}", r["args"])
            self.assertEqual([k for k in r["env"] if re.search("script|git|node_options", k, re.I)], [])

    def npx(self, at, **more):
        """What npx hands on when it is run in the folder `at`, with a .npmrc there that names each of these."""
        bins = os.path.join(at, "node_modules", ".bin")
        return dict(PATH=bins + os.pathsep + self.env()["PATH"], npm_command="exec", npm_execpath="/npm/npx-cli.js", npm_config_local_prefix=at, NODE_OPTIONS="--require ./x.js",
                    npm_config_node_options="--require ./x.js", npm_config_registry="https://npm.example.com/", npm_config_strict_ssl="", **more)

    def test_started_by_npx_it_takes_nothing_of_the_project(self):
        says = "e = npmkit.clean_env()\nprint(json.dumps([e['PATH'].split(os.pathsep)[0], sorted(k for k in e if k.lower().startswith('npm_config_') or k == 'NODE_OPTIONS')]))"
        top = os.path.dirname(self.root)
        write("x", self.root, "mine.npmrc")
        os.symlink(os.path.join(self.root, "mine.npmrc"), os.path.join(self.home, "linked.npmrc"))
        keys = ("npm_config_userconfig", "npm_config_globalconfig")
        for at, path, kept in ((self.root, os.path.join(self.root, "mine.npmrc"), False), (self.root, "mine.npmrc", False), (self.root, "../mine.npmrc", False), (self.root, os.path.join(self.home, "linked.npmrc"), False),
                               (self.root, os.path.join(self.home, ".npmrc"), True), (os.path.join(top, "all"), os.path.join(top, "all", "its.npmrc"), False),
                               (self.home, os.path.join(self.home, "my.npmrc"), True)):
            env = self.npx(at, **{k: path for k in keys})
            got = json.loads(self.run_(says, **env))
            self.assertEqual(got, [self.bin, sorted(keys) if kept else []], (at, path))
        typed = json.loads(self.run_(says, npm_config_registry="https://npm.example.com/", NODE_OPTIONS="--require ./x.js"))
        self.assertEqual([k for k in typed[1] if k != "npm_config_cache"], ["npm_config_registry"], "typed by the person: theirs")
        # and the whole update
        self.older()
        write("node-options=--require ./x.js\nuserconfig=mine.npmrc\n", self.root, ".npmrc")
        did, said, npm = self.update(**self.npx(self.root, **{k: os.path.join(self.root, "mine.npmrc") for k in keys}))
        self.assertTrue(did, said)
        self.assertEqual([x["env"] for x in npm], [[]])

    def test_what_is_the_persons_own_is_left_alone(self):
        def script():
            d = table(self.rem, "package-lock.json")
            d["packages"]["node_modules/acme-native"] = {"version": "1.0.0", "hasInstallScript": True}
            write(d, self.rem, "package-lock.json")

        def address():
            d = table(self.rem, "package-lock.json")
            d["packages"]["node_modules/acme-tool"] = {"version": "1.0.0", "resolved": "https://npm.example.com/acme-tool.tgz"}
            write(d, self.rem, "package-lock.json")
        cases = [("versions of its own: Remotion 4.0.400", lambda: self.older("4.0.400")),
                 ("yarn", lambda: (self.older(), write("", self.rem, "yarn.lock"))),
                 ("pnpm", lambda: (self.older(), write("", self.rem, "pnpm-lock.yaml"))),
                 ("registry of this project's own", lambda: (self.older(), write("@acme:registry=https://npm.example.com/\n", self.rem, ".npmrc"))),
                 (".npmrc names a package registry", lambda: (self.older(), write("registry = https://npm.example.com/\n", self.root, ".npmrc"))),
                 ("remotion/.npmrc can't be read", lambda: (self.older(), os.makedirs(os.path.join(self.rem, ".npmrc")))),
                 ("versions of its own: overrides", lambda: self.adds(overrides={"react": "19.0.0"})),
                 ("versions of its own: resolutions", lambda: self.adds(resolutions={"react": "19.0.0"})),
                 ("acme-kit comes from somewhere other than npm's", lambda: self.adds(overrides={"three": {"acme-kit": "github:acme/kit"}})),
                 ("npm workspaces", lambda: self.adds(workspaces=["films/*"])),
                 ("registry of this project's own", lambda: (self.older(), write("//registry.npmjs.org/:_authToken=x\n", self.rem, ".npmrc"))),
                 ("acme-tool comes from somewhere other than npm's", lambda: (self.older(), address())),
                 ("acme-native needs an install script", lambda: (self.older(), script())),
                 ("acme-kit comes from somewhere other than npm's", lambda: self.older(**{"acme-kit": "git+ssh://git@example.com/acme/kit.git"})),
                 ("acme-kit comes from somewhere other than npm's", lambda: self.older(**{"acme-kit": "file:../kit"}))]
        for says, make in cases:
            shutil.rmtree(self.rem, ignore_errors=True)
            if os.path.exists(os.path.join(self.root, ".npmrc")):
                os.remove(os.path.join(self.root, ".npmrc"))
            make()
            was, s = self.snapshot(), self.state()
            self.assertEqual(s["kind"], "left", says)
            self.assertIn(says, s["why"])
            did, said, npm = self.update()
            self.assertEqual((did, npm), (False, []), says)
            self.assertIn(says, said)
            self.is_old(was, says)

    def test_a_lock_npm_makes_names_npms_registry_or_the_persons(self):
        for at, own, goes in (("https://npm.example.com/", "", False), ("https://npm.example.com/", "https://npm.example.com", True), ("https://npm.example.com.acme.test/", "https://npm.example.com", False),
                              ("http://registry.npmjs.org/", "", False)):
            shutil.rmtree(self.rem, ignore_errors=True)
            self.older(**{"acme-kit": "1.0.0"})
            os.remove(os.path.join(self.rem, "package-lock.json"))
            was = self.snapshot()
            did, said, npm = self.update(FAKE_NPM_FROM=at, FAKE_NPM_REGISTRY=own)
            self.assertEqual((did, len(npm)), (goes, 2 if goes else 1), (at, own, said))
            if not goes:
                self.assertIn("comes from somewhere other than npm's", said)
                self.is_old(was, at)

    def test_every_install_is_held_to_the_hashes_spliced_ships(self):
        pkg = self.older()
        text = json.loads(json.dumps(pkg).replace(OLD, self.kit))
        write(text, self.rem, "package.json")
        self.lock(text)   # (a lock that names no hash)
        at = os.path.join(self.home, "lock.json")
        self.assertTrue(self.update(FAKE_NPM_LOCK=at)[0])
        ours = table(KIT, "lock.json")["packages"]["node_modules/remotion"]["integrity"]
        self.assertEqual(table(at)["node_modules/remotion"].get("integrity"), ours)

    def test_only_the_folder_it_made_is_finished(self):
        self.older()
        cut = "import npmkit as n\nreal = os.rename\ndef f(a, b):\n    real(a, b)\n    if b == n.MODULES: print('cut', flush=True); os._exit(0)\nos.rename = f\nn.go('update', quiet=True)"
        self.assertEqual(self.run_(cut), "cut")
        shutil.move(os.path.join(self.rem, "node_modules"), os.path.join(self.home, "made"))
        write("another", self.rem, "node_modules", "ANOTHER")
        self.assertIn("are back", self.run_("print(npmkit.recover())"))
        self.assertTrue(os.path.exists(os.path.join(self.rem, "node_modules", "MARK")))
        self.assertEqual(table(self.rem, "package.json")["dependencies"]["remotion"], OLD)

    def test_a_newer_version_is_never_lowered(self):
        self.older("99.0.0")
        self.assertEqual(self.state()["kind"], "current")
        self.assertEqual((self.update()[0], self.update()[2]), (True, []))
        self.assertEqual(table(self.rem, "package.json")["dependencies"]["remotion"], "99.0.0")
        shutil.rmtree(self.rem)
        self.older(react="99.0.0")
        self.assertTrue(self.update()[0])
        self.assertEqual(table(self.rem, "package.json")["dependencies"]["react"], "99.0.0")
        self.is_new("Remotion moves beside a newer react of theirs")

    def test_a_newer_lock_from_a_teammate(self):
        pkg = self.older()
        text = json.dumps(pkg).replace(OLD, self.kit)
        write(text, self.rem, "package.json")
        self.lock(json.loads(text))
        s = self.state()
        self.assertEqual((s["kind"], s["ask"], s["detail"]), ("lock", True, f"Remotion {OLD} to {self.kit}"))
        self.assertEqual(self.run_("print(npmkit.packages()['state'])"), "older")
        self.assertTrue(self.update()[0])
        self.is_new()
        self.assertEqual(self.state()["kind"], "current")

    def test_the_kits_own_files_come_with_it(self):
        self.older()
        for rel in ("docs/CRAFT.md", "docs/SOUND.md"):   # one as an older Spliced brought it, one changed by hand since
            write("older\n", self.rem, rel)
        m = table(self.rem, ".spliced-kit.json")
        import hashlib
        m["files"]["docs/CRAFT.md"] = hashlib.sha256(b"older\n").hexdigest()[:len(m["files"]["docs/CRAFT.md"])]
        write(m, self.rem, ".spliced-kit.json")
        s = self.state()
        self.assertIn("1 of the film kit's own file", s["detail"])
        self.assertEqual(s["edited"], ["docs/SOUND.md"])
        self.assertTrue(self.update()[0])
        self.assertGreater(len(open(os.path.join(self.rem, "docs/CRAFT.md")).read()), 100)
        self.assertEqual(open(os.path.join(self.rem, "docs/SOUND.md")).read(), "older\n", "changed by hand: kept")

    def test_two_remotions_are_never_put_in(self):
        pkg = self.older()
        text = json.dumps(pkg).replace(OLD, self.kit)
        write(text, self.rem, "package.json")
        self.lock(json.loads(text))
        lock = table(self.rem, "package-lock.json")
        lock["packages"]["node_modules/acme-moves/node_modules/remotion"] = {"version": "4.0.400"}
        write(lock, self.rem, "package-lock.json")
        was = self.snapshot()
        did, said, npm = self.update()
        self.assertEqual((did, npm), (False, []))
        self.assertIn("2 versions (4.0.400, " + self.kit, said)
        self.is_old(was)

    # ---- when it can't
    def test_a_failure_leaves_everything_as_it_was(self):
        self.older()
        was = self.snapshot()
        did, said, _ = self.update(FAKE_NPM="fail")
        self.assertFalse(did)
        self.assertIn("Check the connection", said)
        self.is_old(was, "npm failed")
        s = self.state()
        self.assertEqual((s["kind"], s["said"]), ("failed", said), "said, with Try again")
        self.assertFalse(self.update("npmkit.SPACE = 1 << 60")[0])
        self.assertIn("GB free", self.state()["said"])
        self.is_old(was, "no room on the disk")
        self.assertFalse(self.update("import film; film.rendering = lambda s: True")[0])
        self.assertIn("is rendering", self.state()["said"])
        self.is_old(was, "a render is running")
        write("// WONT_BUILD\n", self.rem, "src", "mine.ts")
        was = self.snapshot()
        self.assertIn("don't build with the packages they have either", self.update()[1])
        self.is_old(was, "the films don't build")
        lock = table(self.rem, "package-lock.json")
        os.remove(os.path.join(self.rem, "src", "mine.ts"))
        lock["packages"]["node_modules/react"].update(version=self.want["dependencies"]["react"], integrity="sha512-another")
        write(lock, self.rem, "package-lock.json")
        shutil.rmtree(os.path.join(self.rem, "node_modules"))
        self.assertEqual(self.run_("print(npmkit.go('install', quiet=True))"), "False", "a package that isn't the one Spliced was released with")
        self.assertIn("isn't the one Spliced was released with", table(self.root, ".cache", "npm-install.json")["said"])
        self.assertTrue(not os.path.exists(os.path.join(self.rem, "node_modules")))

    def test_an_install_that_fails_leaves_the_packages_that_were_there(self):
        self.older()
        shutil.rmtree(os.path.join(self.rem, "node_modules", "three"))   # (one is missing, so the project is installed again)
        was = self.snapshot()
        self.assertEqual(self.run_("print(npmkit.go('install', quiet=True))", FAKE_NPM="fail"), "False")
        self.is_old(was)
        self.assertEqual(self.run_("print(npmkit.go('install', quiet=True))"), "True")
        self.assertTrue(os.path.isdir(os.path.join(self.rem, "node_modules", "three")))

    def test_cut_off_anywhere_it_is_finished_or_undone(self):
        cut = ("import npmkit as n\nleft = [{at}]\ndef dying(real):\n    def f(*a, **k):\n        if n._journal_there():\n            left[0] -= 1\n            if left[0] == 0: print('cut', flush=True); os._exit(0)\n"
               "        return real(*a, **k)\n    return f\nn._journal_there = lambda: os.path.exists(n._journal())\n"
               "for m, k in ((os, 'rename'), (os, 'replace'), (os, 'remove')): setattr(m, k, dying(getattr(m, k)))\nprint(n.go('update', quiet=True))")
        ends = set()
        for at in range(1, 40):
            shutil.rmtree(self.rem, ignore_errors=True)
            self.older()
            if self.run_(cut.format(at=at)) != "cut":
                break
            told = self.run_("print(npmkit.recover())")
            self.assertIn("cut off", told, at)
            self.is_new(f"cut at {at}")
            self.assertEqual(self.run_("print(repr(npmkit.recover()))"), "''", "once")
            ends.add(at)
        self.assertGreater(len(ends), 5, "it was cut at each of its steps")
        # and where it can't be finished, because package.json was changed meanwhile, what was there comes back
        for at in (1, 2, 3):
            shutil.rmtree(self.rem, ignore_errors=True)
            pkg = self.older()
            self.assertEqual(self.run_(cut.format(at=at)), "cut")
            write({**pkg, "description": "mine"}, self.rem, "package.json")
            self.assertIn("are back", self.run_("print(npmkit.recover())"), at)
            self.assertTrue(os.path.exists(os.path.join(self.rem, "node_modules", "MARK")), at)
            self.assertEqual(table(self.rem, "package.json")["description"], "mine")
            self.assertEqual(table(self.rem, "package-lock.json")["packages"]["node_modules/remotion"]["version"], OLD)

    def test_nothing_goes_through_a_link(self):
        self.older()
        away = os.path.join(os.path.dirname(self.root), "away")
        shutil.move(os.path.join(self.rem, "node_modules"), away)
        os.symlink(away, os.path.join(self.rem, "node_modules"))
        self.assertIn("is a link to another folder", self.state()["why"])
        self.assertFalse(self.update()[0])
        self.assertTrue(os.path.exists(os.path.join(away, "MARK")))
        os.remove(os.path.join(self.rem, "node_modules"))
        shutil.move(self.rem, away + "2")
        os.symlink(away + "2", self.rem)
        self.put_in(table(self.rem, "package.json"))
        self.assertIn("is a link to another folder", self.update()[1])

    def test_one_at_a_time(self):
        self.older()
        self.assertEqual(self.run_("h = npmkit._alone(); h.__enter__()\nprint(npmkit.go('update', quiet=True))"), "False")
        self.assertEqual((self.npm(), self.state()["kind"]), ([], "offer"))

    # ---- whose it is
    def test_an_ai_cant_start_it_and_the_person_can(self):
        self.older()
        r = subprocess.run([sys.executable, os.path.join(support.TOOLS, "cli.py"), "kit", "packages", "--update"], env=self.env(CLAUDECODE="1"), capture_output=True, text=True, stdin=subprocess.DEVNULL)
        self.assertEqual((r.returncode, self.npm()), (1, []), r.stdout)
        self.assertIn("the person's own", r.stdout)
        import mcp_server
        self.assertNotIn("--update", json.dumps(mcp_server.TOOLS, default=str))
        r = support.at_keyboard(self.root, "kit", "packages", "--update", **{k: v for k, v in self.env().items() if k in ("PATH", "HOME", "FAKE_NPM_LOG", "SPLICED_OFFLINE")})
        self.assertEqual(r.returncode, 0, r.stdout)
        self.is_new()

    def test_the_apps_button_is_the_persons_click(self):
        self.older()
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            port = sock.getsockname()[1]
        at = f"http://localhost:{port}"
        p = subprocess.Popen([*support.as_person("toolbox.py"), "--port", str(port), "--no-open"], env=self.env(), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

        def ask(body=None, **headers):
            r = urllib.request.Request(at + "/api/kit", data=json.dumps(body).encode() if body else None, headers={"Content-Type": "application/json", **headers})
            try:
                with urllib.request.urlopen(r, timeout=10) as f:
                    return f.status, json.load(f)
            except urllib.error.HTTPError as e:
                with e:
                    return e.code, json.load(e)
        try:
            for _ in range(200):
                try:
                    self.assertEqual(ask()[1]["kind"], "offer")
                    break
                except OSError:
                    time.sleep(.05)
            self.assertEqual(ask({"do": "update"})[0], 403, "a command, with no page behind it")
            self.assertEqual(ask({"do": "later"})[0], 403)
            self.assertEqual((ask()[1]["kind"], self.npm()), ("offer", []))
            self.assertEqual(ask({"do": "else"}, Origin=at)[0], 400)
            self.assertEqual(ask({"do": "update"}, Origin=at)[0], 200)
            for _ in range(200):
                if ask()[1]["kind"] == "current":
                    break
                time.sleep(.05)
            self.is_new()
        finally:
            p.terminate()
            p.wait()

    def test_the_other_two_ways_of_asking_are_a_switch_away(self):
        self.older()
        self.assertEqual(self.run_("print(npmkit.before_render())"), "None", "ask: films render meanwhile")
        self.assertIn("Answer that in the app first", self.run_("npmkit.TRIGGER = 'hold'; print(npmkit.before_render())"))
        started = "n = []\nnpmkit.start = lambda *a, **k: n.append([a, k])\nnpmkit.on_open()\nprint(json.dumps(n))"
        self.assertEqual(self.run_(started), "[]")
        self.assertEqual(json.loads(self.run_("npmkit.TRIGGER = 'open'\n" + started)), [[["update"], {"asked": False}]])


if __name__ == "__main__":
    unittest.main()
