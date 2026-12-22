"""No browser the repo starts, for a test, a picture or a website read, may ask for the person's keychain."""
import ast, os, re, subprocess, unittest, warnings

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


def launches():
    names = subprocess.run(["git", "-C", support.REPO, "ls-files", "*.py", "*.sh"], capture_output=True, text=True, timeout=30).stdout.split("\n")
    found = {}
    for rel in filter(None, names):
        p = os.path.join(support.REPO, rel)
        if os.path.isfile(p):
            with open(p, encoding="utf-8") as f:
                found[rel] = (python_launches if rel.endswith(".py") else shell_launches)(f.read())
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
