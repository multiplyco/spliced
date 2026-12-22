"""No browser the repo starts, for a test, a picture or a website read, may ask for the person's keychain.

It reads the source, so it isn't complete. It sees `chromium.launch` and an argument list or shell command with
--headless in it. It does not see:
  - Playwright reached through a variable (`b = p.chromium`, then `b.launch()`)
  - Chrome run as a command without --headless
A new way of starting a browser needs its own line here."""
import ast, os, re, subprocess, tempfile, unittest, warnings

import support
from own_browser import own_browser

FLAGS = {"--use-mock-keychain", "--password-store=basic"}
LAUNCHES = ("launch", "launch_persistent_context")


def _strings(node, lists):
    """The strings in a list literal, or in the list a name was given somewhere in the same file."""
    if isinstance(node, ast.Name):
        node = lists.get(node.id)
    return {x.value for x in ast.walk(node) if isinstance(x, ast.Constant) and isinstance(x.value, str)} if node else set()


def python_launches(src):
    """[(line, the flags it is started with)] for each Playwright launch, and each argument list with --headless in it."""
    with warnings.catch_warnings():   # (a page's script in a string may hold a \\s: not this test's business)
        warnings.simplefilter("ignore")
        tree = ast.parse(src)
    lists = {t.id: n.value for n in ast.walk(tree) if isinstance(n, ast.Assign) for t in n.targets if isinstance(t, ast.Name) and isinstance(n.value, ast.List)}
    out = []
    for n in ast.walk(tree):
        if (isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr in LAUNCHES
                and isinstance(n.func.value, ast.Attribute) and n.func.value.attr == "chromium"):
            out.append((n.lineno, _strings(next((k.value for k in n.keywords if k.arg == "args"), None), lists)))
        elif isinstance(n, ast.List) and any(isinstance(e, ast.Constant) and str(e.value).startswith("--headless") for e in n.elts):
            out.append((n.lineno, _strings(n, lists)))
    return out


def shell_launches(src):
    """The same for a shell script: each command (its continued lines together) with --headless in it."""
    out, at = [], 1
    for cmd in re.split(r"(?<!\\)\n", src):
        if "--headless" in cmd and not cmd.lstrip().startswith("#"):
            out.append((at, set(cmd.split())))
        at += cmd.count("\n") + 1
    return out


def js_launches(src):
    """The same for JavaScript and TypeScript, read as text: the flags must be written in the call or the list itself."""
    src = re.sub(r"^[ \t]*(?://|/?\*).*$", "", src, flags=re.M)   # (a comment's words aren't a launch; its line stays)
    starts = [m.end() - 1 for m in re.finditer(r"\bchromium\s*\.\s*(?:launch|launchPersistentContext)\s*\(", src)]
    for m in re.finditer(r"""["'`]--headless""", src):   # the bracket it stands in
        i, depth = m.start(), 0
        while i > 0 and depth <= 0:
            i -= 1
            depth += (src[i] in "([{") - (src[i] in ")]}")
        starts.append(i)
    out = []
    for i in sorted(set(starts)):
        depth, end = 0, len(src)
        for j in range(i, len(src)):
            depth += (src[j] in "([{") - (src[j] in ")]}")
            if depth <= 0 and src[j] in ")]}":
                end = j
                break
        out.append((src.count("\n", 0, i) + 1, set(re.findall(r"""["'`](--[^"'`]*)["'`]""", src[i:end]))))
    return out


READ = {".py": python_launches, ".sh": shell_launches, ".js": js_launches, ".mjs": js_launches, ".ts": js_launches}


def launches():
    names = subprocess.run(["git", "-C", support.REPO, "ls-files", *("*" + ext for ext in READ)], capture_output=True, text=True, timeout=30).stdout.split("\n")
    found = {}
    for rel in filter(None, names):
        p = os.path.join(support.REPO, rel)
        if os.path.isfile(p):
            with open(p, encoding="utf-8") as f:
                found[rel] = READ[os.path.splitext(rel)[1]](f.read())
    return {rel: v for rel, v in found.items() if v}


class BrowserFlags(unittest.TestCase):
    @unittest.skipUnless(os.path.exists(os.path.join(support.REPO, ".git")), "needs the git checkout")
    def test_every_launch_stays_off_the_keychain(self):
        found = launches()
        for rel in ("tests/own_browser.py", "scripts/readme_shots.py", "starter/films/splice-explainer/src/demo_frames.py", "mac/scripts/make-icon.sh", "spliced/website.py"):
            self.assertIn(rel, found, "a launch this test no longer sees: was it moved, or is it written another way?")
        missing = [f"{rel}:{line} lacks {' '.join(sorted(FLAGS - said))}" for rel, v in found.items() for line, said in v if not FLAGS <= said]
        self.assertEqual(missing, [], "a browser started without the flags that keep it off the person's keychain")

    def test_a_launch_without_them_is_seen(self):
        one = '"--use-mock-keychain"'
        for src, short in (("p.chromium.launch()", 2), ("p.chromium.launch_persistent_context('d')", 2), (f"p.chromium.launch(args=[{one}])", 1),
                           (f"a = [{one}, '--password-store=basic']\np.chromium.launch(args=a)", 0), ("run(['chrome', '--headless=new'])", 2)):
            self.assertEqual([len(FLAGS - said) for _, said in python_launches(src)], [short], src)
        sh = '# --headless in a comment\n"$c" --headless=new \\\n  --use-mock-keychain{} "$f"\nls\n'
        self.assertEqual([(line, len(FLAGS - said)) for line, said in shell_launches(sh.format(""))], [(2, 1)])
        self.assertEqual([len(FLAGS - said) for _, said in shell_launches(sh.format(" --password-store=basic"))], [0])

    def test_a_launch_in_javascript_is_seen(self):
        both = "'--use-mock-keychain', \"--password-store=basic\""
        for src, want in (("await chromium.launch()", [(1, 2)]), ("\nconst b = await pw.chromium.launch({ headless: true, args: ['--use-mock-keychain'] })", [(2, 1)]),
                          ("chromium.launchPersistentContext(dir(), {\n  args: [" + both + "],\n})", [(1, 0)]), ("spawn(chrome, ['--headless=new', url(1)])", [(1, 2)]),
                          ("spawn(chrome, [url[0], '--headless', " + both + "])", [(1, 0)]), ("// chromium.launch()\n * '--headless'\napp.launch()", [])):
            self.assertEqual([(line, len(FLAGS - said)) for line, said in js_launches(src)], want, src)

    def test_the_example_films_frames_take_the_installed_chrome_only_as_a_fallback(self):
        with open(os.path.join(support.REPO, "starter", "films", "splice-explainer", "src", "demo_frames.py"), encoding="utf-8") as f:
            tree = ast.parse(f.read())
        calls = lambda node: [n for n in ast.walk(node) if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr == "launch"]
        late = {id(c) for h in ast.walk(tree) if isinstance(h, ast.ExceptHandler) for c in calls(h)}
        installed = [c for c in calls(tree) if {k.arg for k in c.keywords} & {"channel", "executable_path"}]
        self.assertTrue([c for c in calls(tree) if id(c) not in late], "Playwright's own Chromium is tried first")
        self.assertEqual([c.lineno for c in installed if id(c) not in late], [], "the installed Chrome is tried before Playwright's own Chromium")

    @unittest.skipUnless(os.name == "posix", "a shell script")
    def test_the_icon_script_never_reaches_for_the_installed_chrome(self):
        script = os.path.join(support.REPO, "mac", "scripts", "make-icon.sh")
        with open(script, encoding="utf-8") as f:   # (looked for first: below, it is run)
            self.assertNotRegex(f.read(), r"/Applications|Google Chrome", "the installed Chrome is only for a person to name, in CHROME")
        with tempfile.TemporaryDirectory() as tmp:
            svg, out, ran = (os.path.join(tmp, n) for n in ("a.svg", "a.icns", "ran"))
            open(svg, "w").close()
            env = {**{k: v for k, v in os.environ.items() if k != "CHROME"}, "PLAYWRIGHT_BROWSERS_PATH": os.path.join(tmp, "none")}
            go = lambda **more: subprocess.run(["sh", script, svg, out], env={**env, **more}, capture_output=True, text=True, timeout=30)
            r = go()
            self.assertEqual((r.returncode, len(r.stderr.strip().splitlines())), (1, 1), r.stderr)
            self.assertIn("playwright install chromium", r.stderr)

            def stand(*at):   # says which one ran, and draws nothing: the script stops there
                p = os.path.join(tmp, *at)
                os.makedirs(os.path.dirname(p), exist_ok=True)
                with open(p, "w") as f:
                    f.write(f'#!/bin/sh\necho "$0" "$@" > "{ran}"\nexit 1\n')
                os.chmod(p, 0o755)
                return p

            def which():
                with open(ran) as f:
                    return f.read().split()
            for n in ("999", "1260"):
                stand("pw", f"chromium_headless_shell-{n}", "shell", "chrome-headless-shell")
            pw = os.path.join(tmp, "pw")
            go(PLAYWRIGHT_BROWSERS_PATH=pw)
            self.assertEqual(which()[0], os.path.join(pw, "chromium_headless_shell-1260", "shell", "chrome-headless-shell"))
            self.assertLessEqual(FLAGS, set(which()))
            own = stand("mine")
            go(PLAYWRIGHT_BROWSERS_PATH=pw, CHROME=own)
            self.assertEqual(which()[0], own)

    def test_the_tests_browser_is_started_with_them(self):
        got = {}

        class Stand:   # what own_browser needs of Playwright
            chromium = property(lambda self: self)
            new_context = new_page = None

            def launch(self, **kw):
                got.update(kw)
                return self
        own_browser(Stand())
        self.assertLessEqual(FLAGS, set(got["args"]))
        self.assertTrue(got["headless"])
        self.assertNotIn("channel", got)


if __name__ == "__main__":
    unittest.main()
