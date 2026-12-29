"""spliced/blender/render.py in Blender itself: what it renders, what it doesn't, and that nothing is saved where it shouldn't be.

  python3 tests/real_blender.py <Blender's program>

For GitHub's Linux machine only (.github/workflows/blender.yml). Each scene is made by tests/real_blender_scenes.py in a folder of its own
and rendered on the processor, with the arguments `film render` gives (spliced/cut.py, held by tests/test_cut.py). A scene that does
otherwise than it should makes the run red. A finding is something to know: it is written down, and never does."""
import hashlib, json, os, shutil, signal, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.realpath(__file__))
TOOLS = os.path.join(os.path.dirname(HERE), "spliced")
MOST = 90   # seconds, for making a scene and for rendering one
FRAMES = ["0001.png", "0002.png", "0003.png"]
NODE, CACHE = "saves pictures outside this scene's take", "outside the project"


class Trouble(Exception):
    """A scene couldn't be tried, or did otherwise than it should."""


class Scene:
    def __init__(self, exe, which, where):
        self.exe, self.root = exe, os.path.realpath(tempfile.mkdtemp(prefix="scene-"))
        self.project, self.outside = os.path.join(self.root, "project"), os.path.join(self.root, "outside")
        self.take, self.blend = os.path.join(self.project, "film", "takes", "hall", "t1"), os.path.join(self.project, "assets", "hall.blend")
        self.own = os.path.join(self.root, "blenders-own")   # (its settings and its temporary files)
        for p in (self.take, self.outside, os.path.dirname(self.blend), self.own):
            os.makedirs(p)
        folder = {"take": self.take, "project": os.path.join(self.project, "caches"), "outside": self.outside}[where]
        out = self.blender("--python-exit-code", "1", "--python", os.path.join(HERE, "real_blender_scenes.py"), "--", which, self.blend, folder)
        if "MADE " not in out:
            raise Trouble("the scene couldn't be made\n" + self.end_of(out))
        self.made = self.files()

    def blender(self, *args):
        """Blender with these arguments, in a group of its own that is ended when its time is up. What it said."""
        env = {"PATH": os.environ["PATH"], "LANG": "C.UTF-8", "HOME": self.own, "TMPDIR": self.own, "BLENDER_USER_RESOURCES": os.path.join(self.own, "user")}
        os.makedirs(env["BLENDER_USER_RESOURCES"], exist_ok=True)
        p = subprocess.Popen([self.exe, "-b", "--factory-startup", "--disable-autoexec", *args], cwd=os.path.dirname(self.blend), env=env, text=True,
                             errors="replace", stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, start_new_session=True)
        try:
            out, _ = p.communicate(timeout=MOST)
        except subprocess.TimeoutExpired:
            os.killpg(p.pid, signal.SIGKILL)
            out, _ = p.communicate()
            raise Trouble(f"Blender was ended after {MOST} s\n" + self.end_of(out))
        self.code = p.returncode
        return out

    def end_of(self, out):
        return "\n".join("    | " + line for line in out.replace(self.root, "").splitlines()[-25:])

    def files(self):
        """Every file and folder of the scene but Blender's own, a file by what it holds and when it was written."""
        found = {}
        for d, dirs, names in os.walk(self.root):
            dirs[:] = [n for n in dirs if os.path.join(d, n) != self.own]
            found.update({os.path.relpath(os.path.join(d, n), self.root) + "/": "a folder" for n in dirs})
            for n in names:
                p = os.path.join(d, n)
                with open(p, "rb") as f:
                    found[os.path.relpath(p, self.root)] = (hashlib.sha256(f.read()).hexdigest(), os.stat(p).st_mtime_ns)
        return found

    def changed(self):
        now = self.files()
        return sorted(p for p in now.keys() | self.made.keys() if now.get(p) != self.made.get(p))

    def render(self):
        """render.py on the scene. Why it wasn't rendered (None: it was), and the files that are new, changed or gone."""
        notes = os.path.join(self.take, ".deps.json")
        out = self.blender(self.blend, "--python-exit-code", "1", "--python", os.path.join(TOOLS, "blender", "render.py"), "--", "--out", self.take,
                           "--deps", notes, "--tools", TOOLS, "--project", self.project)
        try:
            with open(notes) as f:
                why = json.load(f).get("refused")
        except (OSError, ValueError):
            raise Trouble("render.py didn't get to the end of its check\n" + self.end_of(out))
        if bool(why) == (self.code == 0):
            raise Trouble(f"Blender ended with {self.code}, and render.py said: {why}\n" + self.end_of(out))
        return why, self.changed()

    def close(self):
        shutil.rmtree(self.root, ignore_errors=True)


def renders(s, may=("project/film/takes/hall/t1/",), more=None):
    why, changed = s.render()
    if why:
        raise Trouble(f"it wasn't rendered: {why}")
    have = sorted(os.listdir(s.take))
    if [n for n in FRAMES if n not in have]:
        raise Trouble(f"frames are missing: {have}")
    if more and not [n for n in have if n.startswith(more)]:
        raise Trouble(f"the node saved nothing: {have}")
    elsewhere = [p for p in changed if not p.startswith(may)]
    if elsewhere:
        raise Trouble(f"files were saved somewhere else: {elsewhere}")


def refused(s, words):
    """What was saved all the same, beside render.py's own notes."""
    why, changed = s.render()
    if words not in (why or ""):
        raise Trouble(f"it should have been refused, and render.py said: {why}")
    if [n for n in os.listdir(s.take) if n != ".deps.json"]:
        raise Trouble("frames were rendered")
    return [p for p in changed if p != "project/film/takes/hall/t1/.deps.json"]


def refused_and_nothing_saved(s, words):
    saved = refused(s, words)
    if saved:
        raise Trouble(f"something was saved: {saved}")


IN_PROJECT = ("project/film/takes/hall/t1/", "project/assets/blendcache_hall/", "project/caches/")
CHECKS = [
    ("an ordinary scene is rendered", "plain", "take", renders),
    ("a scene whose output node saves in the take is rendered", "node", "take", lambda s: renders(s, more="node_")),
    ("a scene whose output node saves outside the take is refused", "node", "outside", lambda s: refused_and_nothing_saved(s, NODE)),
    ("a scene with a cloth cache beside the .blend is rendered", "cloth", "project", lambda s: renders(s, IN_PROJECT)),
    ("a scene with a fluid cache in the project is rendered", "fluid", "project", lambda s: renders(s, IN_PROJECT)),
    ("a scene with a fluid cache outside the project is refused", "fluid", "outside", lambda s: refused(s, CACHE)),
]


def only_read(s):
    renders(s, IN_PROJECT)
    return "no" if [p for p in s.changed() if not p.startswith("project/film/")] else "yes"


def opened(s):
    s.blender(s.blend)
    return "no" if s.changed() else "yes"


FINDINGS = [
    ("a scene that is refused leaves its cache's folder as it was", "fluid", "outside", lambda s: "no" if refused(s, CACHE) else "yes"),
    ("a baked cloth cache is only read", "cloth-baked", "project", only_read),
    ("a baked fluid cache is only read", "fluid-baked", "project", only_read),
    ("opening a scene with a cloth cache leaves its files as they were", "cloth", "project", opened),
    ("opening a scene with a fluid cache leaves its files as they were", "fluid", "project", opened),
]


def tried(exe, which, where, what):
    s = None
    try:
        s = Scene(exe, which, where)
        return what(s)
    finally:
        if s:
            s.close()


def main():
    if len(sys.argv) != 2 or sys.platform != "linux" or os.environ.get("GITHUB_ACTIONS") != "true":
        sys.exit("This runs on GitHub's Linux machine (the label run-blender): .github/workflows/blender.yml")
    exe, red = sys.argv[1], 0
    for name, which, where, what in CHECKS:
        try:
            tried(exe, which, where, what)
            print(f"ok      {name}", flush=True)
        except Trouble as e:
            red += 1
            print(f"FAILED  {name}: {e}", flush=True)
    for name, which, where, what in FINDINGS:
        try:
            said = tried(exe, which, where, what)
        except Trouble as e:
            said = f"couldn't be told: {e}"
        print(f"finding {name}: {said}", flush=True)
    print(f"{len(CHECKS) - red} of {len(CHECKS)} scenes did as they should", flush=True)
    sys.exit(1 if red else 0)


if __name__ == "__main__":
    main()
