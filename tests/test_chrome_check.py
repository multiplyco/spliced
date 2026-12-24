"""scripts/chrome_check.py: the weekly check of the Chrome that renders films. Stand-in sources only: no network."""
import base64, datetime, hashlib, io, json, os, re, shutil, sys, tarfile, tempfile, unittest

import support

sys.path.insert(0, os.path.join(support.REPO, "scripts"))
import chrome_check as cc  # noqa: E402

UTC = datetime.timezone.utc
NOW = datetime.datetime(2026, 12, 19, 12, tzinfo=UTC)


def day(s):
    return datetime.datetime.fromisoformat(s).replace(tzinfo=UTC)


def ms(s):
    return int(day(s).timestamp() * 1000)


def tarball(files):
    """A gzipped npm tarball holding {name: text}, and its sha512 integrity as the registry writes it."""
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w:gz") as tar:
        for name, text in files.items():
            data = text.encode()
            info = tarfile.TarInfo(name)
            info.size = len(data)
            tar.addfile(info, io.BytesIO(data))
    data = buf.getvalue()
    return data, "sha512-" + base64.b64encode(hashlib.sha512(data).digest()).decode()


HISTORY = [("159.0.8154.112", day("2026-12-17")), ("159.0.8154.58", day("2026-12-08")),
           ("158.0.8127.107", day("2026-12-01")), ("158.0.8127.88", day("2026-11-23"))]


class TheRule(unittest.TestCase):
    def test_versions_are_ordered_by_number(self):
        self.assertLess(cc.version("158.0.8127.88"), cc.version("158.0.8127.107"))
        self.assertLess(cc.version("149.0.7790.0"), cc.version("158.0.8127.2"))
        with self.assertRaises(cc.SourceError):
            cc.version("latest")

    def test_the_stable_release_itself_is_current(self):
        a = cc.assess("159.0.8154.112", "159.0.8154.112", HISTORY, NOW)
        self.assertFalse(a["behind"])
        self.assertEqual(a["majors"], 0)

    def test_a_major_version_behind_is_behind_at_once(self):
        a = cc.assess("158.0.8127.107", "159.0.8154.112", HISTORY, day("2026-12-09"))
        self.assertTrue(a["behind"])
        self.assertEqual((a["majors"], a["since"], a["days"]), (1, "2026-12-08", 1))
        self.assertIn("1 major version behind", a["why"])

    def test_a_newer_stable_release_counts_after_the_grace_days(self):
        history = [("159.0.8154.112", day("2026-12-17")), ("159.0.8154.58", day("2026-12-01"))]
        fresh = cc.assess("159.0.8154.58", "159.0.8154.112", history, day("2026-12-24"))
        self.assertFalse(fresh["behind"], "seven days: HyperFrames and Remotion still have time")
        self.assertIn("within 14", fresh["why"])
        old = cc.assess("159.0.8154.58", "159.0.8154.112", history, day("2027-01-01"))
        self.assertTrue(old["behind"], "fifteen days after a newer stable release")
        self.assertEqual(old["days"], 15)

    def test_a_pin_older_than_the_history_says_so(self):
        a = cc.assess("140.0.1.0", "159.0.8154.112", HISTORY, NOW)
        self.assertTrue(a["behind"] and a["at_least"])
        self.assertEqual(a["since"], "2026-11-23")

    def test_a_newer_stable_that_dash_doesnt_list_yet_is_not_behind(self):
        a = cc.assess("159.0.8154.112", "159.0.8154.120", HISTORY, NOW)
        self.assertFalse(a["behind"])
        self.assertIsNone(a["days"])


class RemotionsOwnRule(unittest.TestCase):
    """Remotion downloads an early build of each Chrome version, older than every stable release of it: it is held to
    what Remotion ships, and to stable within one major version."""

    def test_as_new_as_remotion_ships_and_one_major_behind_is_current(self):
        a = cc.assess_remotion("158.0.8127.2", "158.0.8127.2", "159.0.8154.112")
        self.assertFalse(a["behind"])
        self.assertEqual(a["why"], "as new as Remotion ships; 1 major version behind stable")
        self.assertFalse(cc.assess_remotion("159.0.8100.0", "159.0.8100.0", "159.0.8154.112")["behind"],
                         "an early build of stable's own major: current, though older than every stable 159")

    def test_a_newer_remotion_with_a_newer_chrome_major_is_behind(self):
        a = cc.assess_remotion("158.0.8127.2", "159.0.8100.0", "159.0.8154.112")
        self.assertTrue(a["behind"])
        self.assertEqual(a["why"], "a newer remotion brings Chrome 159")
        self.assertFalse(cc.assess_remotion("158.0.8127.2", "158.0.8127.50", "159.0.8154.112")["behind"],
                         "a newer build of the same major is not a reason")

    def test_more_than_one_major_behind_stable_is_behind(self):
        a = cc.assess_remotion("158.0.8127.2", "158.0.8127.2", "160.0.1.1")
        self.assertTrue(a["behind"])
        self.assertEqual(a["why"], "2 major versions behind stable")

    def test_today(self):
        a = cc.assess_remotion("149.0.7790.0", "158.0.8127.2", "159.0.8154.112")
        self.assertEqual((a["behind"], a["majors"]), (True, 10))
        self.assertEqual(a["why"], "a newer remotion brings Chrome 158; 10 major versions behind stable")


class OnlyItsOwnSources(unittest.TestCase):
    def test_only_https_on_the_hosts_it_means_to_read(self):
        for url in (cc.CFT, cc.DASH, cc.NPM + "hyperframes/latest", "https://registry.npmjs.org/hyperframes/-/hyperframes-0.10.52.tgz"):
            self.assertTrue(cc.allowed(url), url)
        for url in ("file:///etc/hosts", "http://registry.npmjs.org/x", "https://example.com/x.tgz", "ftp://registry.npmjs.org/x",
                    "https://user@registry.npmjs.org/x", "https://registry.npmjs.org:8443/x", "https://registry.npmjs.org.example.com/x",
                    "https://localhost/x", "", None):
            self.assertFalse(cc.allowed(url), url)
        self.assertFalse(cc.allowed("https://chromiumdash.appspot.com/x.tgz", cc.TARBALLS), "a tarball from the registry only")

    def test_fetch_refuses_a_file_before_opening_anything(self):
        for url in ("file:///etc/hosts", "https://example.com/"):
            with self.assertRaisesRegex(cc.SourceError, "not a source this check reads"):
                cc.fetch(url)

    def test_a_manifest_that_names_a_tarball_elsewhere_is_never_fetched(self):
        asked = []

        def get(url):
            asked.append(url)
            if url.endswith("/0.10.0"):
                return json.dumps({"dist": {"tarball": "file:///etc/hosts", "integrity": "sha512-x"}}).encode()
            raise AssertionError(f"fetched {url}")
        with self.assertRaisesRegex(cc.SourceError, "tarball is not on https://registry.npmjs.org/"):
            cc.package_chrome("hyperframes", "0.10.0", cc.HF_CHROME, get=get)
        self.assertEqual(asked, [cc.NPM + "hyperframes/0.10.0"])

    def test_a_redirect_elsewhere_is_refused(self):
        import urllib.request
        req = urllib.request.Request(cc.CFT)
        stay = cc._Stay()
        with self.assertRaises(cc.SourceError):
            stay.redirect_request(req, None, 302, "Found", {}, "file:///etc/hosts")
        with self.assertRaises(cc.SourceError):
            stay.redirect_request(req, None, 302, "Found", {}, "https://example.com/")
        self.assertIsNotNone(stay.redirect_request(req, None, 302, "Found", {}, "https://googlechromelabs.github.io/other.json"))
        with self.assertRaises(cc.SourceError):
            cc._GitHubOnly().redirect_request(urllib.request.Request("https://api.github.com/repos/a/b/issues"), None, 301, "Moved", {}, "https://example.com/")


class TheSources(unittest.TestCase):
    def test_the_pins_are_read_from_the_real_files(self):
        p = cc.read_pins()
        with open(os.path.join(support.REPO, "spliced", "kit", "project", "package.json")) as f:
            kit = json.load(f)
        import hfcli
        self.assertEqual(p, {"hyperframes": {"version": hfcli.VERSION, "chrome": hfcli.CHROME},
                             "remotion": {"version": kit["dependencies"]["remotion"]}})

    def test_pins_that_cant_be_read_are_said(self):
        with self.assertRaises(cc.SourceError):
            cc.pins('VERSION = "0.10.0"\n', '{"dependencies": {"remotion": "4.0.527"}}')
        with self.assertRaises(cc.SourceError):
            cc.pins('VERSION = "0.10.0"\nCHROME = "158.0.8127.88"\n', '{"dependencies": {}}')
        self.assertEqual(cc.pins('VERSION = "0.10.0"\nCHROME = "158.0.8127.88"\n', '{"dependencies": {"remotion": "^4.0.527"}}')["remotion"],
                         {"version": "4.0.527"})

    def test_chrome_for_testing_and_chromium_dash(self):
        self.assertEqual(cc.stable({"channels": {"Stable": {"version": "159.0.8154.112"}, "Beta": {"version": "161.0.8219.4"}}}), "159.0.8154.112")
        with self.assertRaises(cc.SourceError):
            cc.stable({"channels": {}})
        got = cc.releases([{"version": "159.0.8154.112", "time": ms("2026-12-17")}])
        self.assertEqual(got, [("159.0.8154.112", day("2026-12-17"))])
        for bad in ([], [{"version": "159.0.8154.112"}], {"error": "x"}):
            with self.assertRaises(cc.SourceError):
                cc.releases(bad)

    def test_the_chrome_a_package_names(self):
        data, _ = tarball({"package/dist/chunk-A.js": 'var CHROME_VERSION = "158.0.8127.88";\nvar MACOS_12_CHROME_VERSION = "150.0.7871.124";',
                           "package/dist/chunk-B.js": 'var CHROME_VERSION = "158.0.8127.88";', "package/README.md": 'CHROME_VERSION = "1.2.3.4"'})
        self.assertEqual(cc.chrome_in(data, cc.HF_CHROME), "158.0.8127.88")
        two, _ = tarball({"package/a.js": 'CHROME_VERSION = "158.0.8127.88"', "package/b.js": 'CHROME_VERSION = "159.0.1.2"'})
        with self.assertRaisesRegex(cc.SourceError, "more than one"):
            cc.chrome_in(two, cc.HF_CHROME)
        none, _ = tarball({"package/a.js": "nothing here"})
        with self.assertRaisesRegex(cc.SourceError, "no Chrome"):
            cc.chrome_in(none, cc.HF_CHROME)
        rm, _ = tarball({cc.REMOTION_FILE: "exports.TESTED_VERSION = '149.0.7790.0';", "package/dist/other.js": "TESTED_VERSION = '1.0.0.0'"})
        self.assertEqual(cc.chrome_in(rm, cc.REMOTION_CHROME, cc.REMOTION_FILE), "149.0.7790.0", "only the file that downloads it")

    def test_a_tarball_must_match_the_registry(self):
        data, integrity = tarball({"package/a.js": "x"})
        self.assertEqual(cc.verified(data, integrity), data)
        for bad in (None, "sha1-abc", integrity[:-4] + "AAA="):
            with self.assertRaises(cc.SourceError):
                cc.verified(data, bad)


def registry(hf_pinned="158.0.8127.88", hf_latest=("0.10.52", "158.0.8127.107"), rm_pinned="149.0.7790.0",
             rm_latest=("4.0.550", "158.0.8127.2"), stable="159.0.8154.112"):
    """A stand-in for every URL the check reads."""
    files = {}

    def pkg(name, ver, text, deps=None):
        data, integrity = tarball(text)
        url = f"https://registry.npmjs.org/{name}/-/{ver}.tgz"
        files[url] = data
        files[cc.NPM + name.replace("/", "%2F") + "/" + ver] = json.dumps({"version": ver, "dependencies": deps or {},
                                                                         "dist": {"tarball": url, "integrity": integrity}}).encode()

    pkg("hyperframes", "0.10.0", {"package/dist/c.js": f'var CHROME_VERSION = "{hf_pinned}";'})
    pkg("hyperframes", hf_latest[0], {"package/dist/c.js": f'var CHROME_VERSION = "{hf_latest[1]}";'})
    files[cc.NPM + "hyperframes/latest"] = json.dumps({"version": hf_latest[0]}).encode()
    for ver, chrome in (("4.0.527", rm_pinned), rm_latest):
        pkg("@remotion/cli", ver, {"package/x.js": ""}, {"@remotion/renderer": ver})
        pkg("@remotion/renderer", ver, {cc.REMOTION_FILE: f"exports.TESTED_VERSION = '{chrome}';"})
    files[cc.NPM + "remotion/latest"] = json.dumps({"version": rm_latest[0]}).encode()
    files[cc.CFT] = json.dumps({"channels": {"Stable": {"version": stable}}}).encode()
    files[cc.DASH] = json.dumps([{"version": v, "time": int(t.timestamp() * 1000)} for v, t in HISTORY]).encode()

    def get(url):
        if url not in files:
            raise cc.SourceError(f"not stood in: {url}")
        return files[url]
    return get


class TheReport(unittest.TestCase):
    def setUp(self):
        self.repo = tempfile.mkdtemp(prefix="chrome-check-")
        self.addCleanup(shutil.rmtree, self.repo, ignore_errors=True)
        os.makedirs(os.path.join(self.repo, "spliced", "kit", "project"))
        self.write('VERSION = "0.10.0"\nCHROME = "158.0.8127.88"\n', '{"dependencies": {"remotion": "4.0.527"}}')

    def write(self, hf, kit):
        with open(os.path.join(self.repo, "spliced", "hfcli.py"), "w") as f:
            f.write(hf)
        with open(os.path.join(self.repo, "spliced", "kit", "project", "package.json"), "w") as f:
            f.write(kit)

    def test_both_pins_behind(self):
        r = cc.gather(registry(), self.repo, NOW)
        self.assertTrue(r["behind"])
        hf, rm = r["pins"]
        self.assertEqual((hf["chrome"], hf["majors"], hf["latest"], hf["latest_chrome"], hf["bump_helps"]),
                         ("158.0.8127.88", 1, "0.10.52", "158.0.8127.107", True))
        self.assertEqual((rm["chrome"], rm["majors"], rm["latest_chrome"]), ("149.0.7790.0", 10, "158.0.8127.2"))
        b = cc.body(r, "https://example.com/run/1")
        self.assertTrue(b.startswith(cc.MARKER))
        self.assertEqual(rm["why"], "a newer remotion brings Chrome 158; 10 major versions behind stable")
        for words in (cc.REMOTION_NOTE, "| HyperFrames 0.10.0 (`spliced/hfcli.py`) | **Behind** |", "159.0.8154.112", "HyperFrames 0.10.0", "`spliced/hfcli.py`", "hyperframes 0.10.52 brings Chrome 158.0.8127.107",
                      "10 major versions behind", cc.NOTES, "+log/149.0.7790.0..159.0.8154.112", "[this run](https://example.com/run/1)",
                      "Keeping its Chrome current"):
            self.assertIn(words, b)
        self.assertIn("BEHIND", cc.text(r))

    def test_every_pin_current(self):
        self.write('VERSION = "0.10.0"\nCHROME = "159.0.8154.112"\n', '{"dependencies": {"remotion": "4.0.527"}}')
        get = registry(hf_pinned="159.0.8154.112", hf_latest=("0.10.0", "159.0.8154.112"), rm_pinned="159.0.8154.112",
                       rm_latest=("4.0.527", "159.0.8154.112"))
        r = cc.gather(get, self.repo, NOW)
        self.assertFalse(r["behind"])
        self.assertTrue(all("current" in l for l in cc.summary(r)))

    def test_a_chrome_pin_that_doesnt_match_its_hyperframes_is_a_problem(self):
        self.write('VERSION = "0.10.0"\nCHROME = "157.0.1.1"\n', '{"dependencies": {"remotion": "4.0.527"}}')
        r = cc.gather(registry(hf_pinned="159.0.8154.112", rm_pinned="159.0.8154.112"), self.repo, NOW)
        self.assertTrue(r["behind"])
        self.assertTrue(r["problems"] and "move together" in r["problems"][0])
        self.assertIn("Also:", cc.body(r))

    def test_each_pin_has_its_own_line_and_state(self):
        # after a bump: HyperFrames still a major behind stable, Remotion as new as it ships
        self.write('VERSION = "0.10.0"\nCHROME = "158.0.8127.88"\n', '{"dependencies": {"remotion": "4.0.527"}}')
        r = cc.gather(registry(hf_latest=("0.10.0", "158.0.8127.88"), rm_pinned="158.0.8127.2", rm_latest=("4.0.527", "158.0.8127.2")), self.repo, NOW)
        hf, rm = r["pins"]
        self.assertEqual((hf["behind"], rm["behind"], r["behind"]), (True, False, True))
        b = cc.body(r)
        self.assertIn("| HyperFrames 0.10.0 (`spliced/hfcli.py`) | **Behind** |", b)
        self.assertIn("| Remotion 4.0.527 (`spliced/kit/project/package.json`) | Current | 158.0.8127.2 | as new as Remotion ships; 1 major version behind stable |", b)
        self.assertIn(cc.REMOTION_NOTE, b, "nobody reads Remotion's current as patched")
        self.assertIn("- **Remotion** is behind when a newer remotion brings a newer Chrome major", b)
        self.assertNotIn("+log/158.0.8127.2..", b, "no Chromium log for a pin that is current")
        self.assertEqual(cc.summary(r)[1], "- Remotion 4.0.527: Chrome 158.0.8127.2, current; stable is 159.0.8154.112")

    def test_no_bump_yet_says_it_waits(self):
        r = cc.gather(registry(hf_latest=("0.10.0", "158.0.8127.88")), self.repo, NOW)
        self.assertIn("No newer hyperframes brings a newer Chrome yet", cc.body(r))

    def test_a_source_that_cant_be_read_decides_nothing(self):
        get = registry()
        broken = lambda url: b"<html>" if url == cc.CFT else get(url)
        with self.assertRaises(cc.SourceError):
            cc.gather(broken, self.repo, NOW)


class TheOneIssue(unittest.TestCase):
    def report(self, behind=True, stable="159.0.8154.112"):
        pin = {"name": "HyperFrames", "rule": "behind at a major version older than stable", "package": "hyperframes", "file": "spliced/hfcli.py", "version": "0.10.0", "latest": "0.10.52",
               "latest_chrome": "158.0.8127.107", "bump_helps": True, "chrome": "158.0.8127.88", "stable": stable, "majors": int(behind),
               "since": "2026-12-01", "days": 18, "at_least": False, "behind": behind, "why": "1 major version behind" if behind else "current"}
        return {"checked": "2026-12-19", "stable": stable, "grace_days": 14, "pins": [pin], "problems": [], "behind": behind}

    def fake(self, issues):
        calls = []

        def api(method, path, payload):
            calls.append((method, path, payload))
            return issues if method == "GET" else {}
        return api, calls

    def test_behind_with_none_open_opens_one(self):
        api, calls = self.fake([{"number": 3, "body": "someone else's issue"}])
        cc.issue(self.report(), api)
        self.assertEqual(calls[0][0], "GET")
        self.assertIn("creator=github-actions%5Bbot%5D", calls[0][1])
        self.assertEqual([(m, p) for m, p, _ in calls[1:]], [("POST", "issues")])
        self.assertEqual(calls[1][2]["title"], cc.TITLE)

    def test_behind_with_one_open_updates_it_never_a_second(self):
        old = cc.body(self.report(stable="159.0.8154.58"))
        steps = cc.plan(self.report(), [{"number": 9, "body": old}, {"number": 12, "body": old}])
        self.assertEqual([(m, p) for m, p, _ in steps], [("PATCH", "issues/9"), ("POST", "issues/9/comments")],
                         "the oldest open one, updated, and told what changed")
        self.assertIn("159.0.8154.112", steps[1][2]["body"])

    def test_the_same_finding_again_changes_only_the_dates(self):
        r = self.report()
        same = cc.body(r)
        self.assertEqual(cc.plan(r, [{"number": 9, "body": same}]), [], "nothing new: nothing touched")
        later = dict(r, checked="2026-12-26")
        self.assertEqual([(m, p) for m, p, _ in cc.plan(later, [{"number": 9, "body": same}])], [("PATCH", "issues/9")],
                         "a new date, no comment")

    def test_current_closes_the_open_one(self):
        r = self.report(behind=False, stable="158.0.8127.88")
        steps = cc.plan(r, [{"number": 9, "body": cc.body(self.report())}])
        self.assertEqual([(m, p) for m, p, _ in steps], [("POST", "issues/9/comments"), ("PATCH", "issues/9")])
        self.assertEqual(steps[1][2], {"state": "closed", "state_reason": "completed"})
        self.assertIn("Every pin is current", steps[0][2]["body"])
        self.assertIn(cc.REMOTION_NOTE, steps[0][2]["body"])

    def test_current_with_none_open_does_nothing(self):
        self.assertEqual(cc.plan(self.report(behind=False), [{"number": 4, "body": "x"}]), [])

    def test_a_pull_request_with_the_marker_is_not_the_issue(self):
        steps = cc.plan(self.report(), [{"number": 5, "body": cc.MARKER, "pull_request": {}}])
        self.assertEqual([(m, p) for m, p, _ in steps], [("POST", "issues")])


class TheWorkflow(unittest.TestCase):
    def test_it_reads_and_asks_for_no_more_than_it_needs(self):
        with open(os.path.join(support.REPO, ".github", "workflows", "chrome.yml")) as f:
            wf = f.read()
        perms = re.search(r"(?m)^permissions:\n((?:  .*\n)+)", wf).group(1)
        self.assertEqual(sorted(l.strip() for l in perms.splitlines()), ["contents: read", "issues: write"])
        self.assertIn("schedule:", wf)
        self.assertIn("workflow_dispatch:", wf)
        self.assertIn("python3 scripts/chrome_check.py --issue", wf)
        self.assertNotIn("secrets.", wf, "the default token only")
        known = set()
        for at in (("workflows", "ci.yml"), ("actions", "setup", "action.yml")):
            with open(os.path.join(support.REPO, ".github", *at)) as f:
                known |= set(re.findall(r"uses:\s*([\w./-]+)@", f.read()))
        self.assertLessEqual(set(re.findall(r"uses:\s*([\w./-]+)@", wf)), known, "only actions the repo already uses")


if __name__ == "__main__":
    unittest.main()
