"""Finishing a film from a plan (spliced/film_finish.py): the page built fresh, one render a version, how far it is, and the file. A stand-in
plays HyperFrames: it writes down what it was given, says percentages and makes a small video with ffmpeg."""
import json, os, signal, subprocess, sys, time, unittest

import support
import test_look
import test_plan

STAND_IN = r"""#!/usr/bin/env python3
import json, os, subprocess, sys, time
here, args = os.path.dirname(os.path.abspath(__file__)), sys.argv[1:]
flag = lambda n: os.path.exists(os.path.join(here, n))
page = open("index.html").read()
with open(os.path.join(here, "asked.jsonl"), "a") as f:
    f.write(json.dumps({"args": args, "page": page, "files": sorted(os.path.relpath(os.path.join(d, n)) for d, _, ns in os.walk(".") for n in ns), "cwd": os.getcwd(),
                        "node": os.environ.get("NODE_OPTIONS", ""), "alone": os.environ.get("HYPERFRAMES_NO_WARM_CHECK"), "pid": os.getpid()}) + "\n")
print("Rendering /secret/place\n@hf-progress {\"code\":\"capture\",\"done\":81,\"total\":180,\"pct\":45}", flush=True)
if flag("child"):
    subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)", here])
until = time.time() + 60
while flag("slow") and time.time() < until:
    time.sleep(0.05)
if flag("broken") or (flag("once") and sum(1 for _ in open(os.path.join(here, "asked.jsonl"))) == 1):
    print("Error: /secret/place/index.html"); sys.exit(1)
size, seconds = "64x36" if flag("wrong") else "1920x1080", 0.5 if flag("short") else 11.5
subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"color=black:s={size}:r=2", "-t", str(seconds), "-preset", "ultrafast", args[args.index("-o") + 1]], check=True)
"""


class Finish(test_look.Standing):
    def setUp(self):
        super().setUp()
        with open(self.cli, "w") as f:
            f.write(STAND_IN)

    def finish(self, call, **env):
        got = self.ask("finish", call, **env)
        until = time.monotonic() + 60
        while got.get("state") == "running" and time.monotonic() < until:
            got = self.ask("finish", {"render": got["render"]}, **env)
        return got

    def begun(self, **more):
        return {"film": "acme-launch", "version": self.start(**more)["version"]}

    def inside(self, rid):
        with open(os.path.join(self.root, ".cache", "finishes", rid, "finish.json")) as f:
            return json.load(f)

    def until(self, what):
        end = time.monotonic() + 20
        while not what():
            self.assertLess(time.monotonic(), end)
            time.sleep(0.05)

    def renders(self):
        d = self.file("acme-launch", "renders")
        return sorted(os.listdir(d)) if os.path.isdir(d) else []

    # ---- the answer
    def test_a_film_is_rendered_and_the_answer_is_data(self):
        call = self.begun()
        self.flag("slow")
        first = self.ask("finish", call)
        self.assertEqual((first["ok"], first["state"], first["film"], first["version"], first["current"]), (True, "running", "acme-launch", call["version"], True), first)
        self.until(lambda: self.inside(first["render"])["progress"] == 0.45)
        self.assertEqual(self.ask("finish", call)["progress"], 0.45)
        self.assertTrue(self.python("import film; print(film.rendering('acme-launch'))").stdout.strip().endswith("True"), "the app says that it renders")
        self.flag("slow", False)
        got = self.finish({"render": first["render"]})
        name = self.file("acme-launch", "renders", "acme-launch-v1.mp4")
        self.assertEqual({k: got.get(k) for k in ("ok", "state", "film", "progress", "file", "seconds", "bytes", "width", "height")},
                         {"ok": True, "state": "done", "film": "acme-launch", "progress": 1, "file": "acme-launch-v1.mp4", "seconds": 11.5, "bytes": os.path.getsize(name), "width": 1920, "height": 1080}, got)
        for private in ("secret", self.root, "why"):
            self.assertNotIn(private, json.dumps([first, got]))
        beside = json.loads(self.text("acme-launch", "renders", "acme-launch-v1.json"))
        self.assertEqual((beside["version"], beside["engine"], beside["span"], beside["beats"]["fast"]), (1, "hyperframes", [0.0, 11.5], [3.0, 5.5]))
        self.assertTrue(self.python("import film; p = film.hf_film('acme-launch')['renders'][0]; print(film.rendering('acme-launch'), p['version'], p['code_newer'])").stdout.strip().endswith("False 1 False"))

    def test_the_same_version_is_the_same_render(self):
        call = self.begun()
        self.flag("slow")
        both = [subprocess.Popen([sys.executable, os.path.join(support.TOOLS, "cli.py"), "--project", self.root, "plan", "finish"], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, env=self.env) for _ in range(3)]
        for p in both:
            p.stdin.write(json.dumps(call).encode())
            p.stdin.close()
        said = []
        for p in both:
            said.append(json.loads(p.stdout.read()))
            p.stdout.close()
            p.wait()
        self.assertEqual({x.get("render") for x in said}, {said[0]["render"]}, said)
        self.flag("slow", False)
        got = self.finish(call)
        self.assertEqual((got["state"], got["render"]), ("done", said[0]["render"]))
        self.assertEqual(self.ask("finish", call), got, "a finished one is given again at once")
        self.assertEqual((len(self.asked()), self.renders()), (1, ["acme-launch-v1.json", "acme-launch-v1.mp4"]))
        new = self.ask("write", {**call, "edits": [{"op": "set", "scene": "open", "set": {"title": "New"}}]})["version"]
        self.assertFalse(self.ask("finish", {"render": got["render"]})["current"])
        self.no(self.ask("finish", call), "moved_on")
        again = self.finish({**call, "version": new})
        self.assertNotEqual(again["render"], got["render"])
        self.assertEqual(again["file"], "acme-launch-v2.mp4")
        os.remove(self.file("acme-launch", "renders", "acme-launch-v2.mp4"))
        gone = self.ask("finish", {"render": again["render"]})
        self.assertEqual((gone["state"], gone["code"]), ("failed", "render_gone"))
        self.assertEqual(self.finish({**call, "version": new})["state"], "done", "and it can be made again")

    def test_one_render_at_a_time(self):
        call = self.begun()
        other = self.ask("start", {"title": "Other", "scenes": test_plan.SCENES[:1]})["version"]
        self.flag("slow")
        first = self.ask("finish", call)
        self.no(self.ask("finish", {"film": "other", "version": other}), "busy")
        new = self.ask("write", {**call, "edits": [{"op": "retime", "scene": "open", "dur": 4}]})["version"]
        self.no(self.ask("finish", {**call, "version": new}), "busy")
        self.until(lambda: os.path.exists(os.path.join(self.bin, "asked.jsonl")))
        self.flag("slow", False)
        self.assertEqual(self.finish({"render": first["render"]})["state"], "done")
        self.assertTrue(self.python("import film; print(film.hf_film('acme-launch')['renders'][0]['code_newer'])").stdout.strip().endswith("True"), "a film changed while it rendered is newer than the video")
        os.makedirs(os.path.join(self.root, ".cache", "renders"), exist_ok=True)
        with open(os.path.join(self.root, ".cache", "renders", "other.now"), "w") as f:
            f.write(str(os.getpid()))
        self.no(self.ask("finish", {"film": "other", "version": other}), "busy")

    def test_what_is_refused(self):
        call = self.begun()
        for bad in ({}, {"film": "acme-launch"}, {"render": "0" * 16, "film": "acme-launch"}, {**call, "quality": "draft"}, {**call, "out": "/tmp/x.mp4"}, {**call, "owner": "x"}):
            self.no(self.ask("finish", bad), "bad_call")
        for rid in ("0" * 16, "../../x", "", 7, ["a"], "0" * 16 + "\n"):
            self.no(self.ask("finish", {"render": rid}), "no_render")
        self.no(self.ask("finish", {**call, "film": "none"}), "no_film")
        self.no(self.ask("finish", {**call, "version": "0" * 16}), "moved_on")
        self.no(self.ask("finish", call, SPLICED_FILM_OWNER="ann"), "not_yours")
        os.remove(self.file("acme-launch", "assets", "library", "f1x7u0.png"))
        got = self.ask("finish", call)
        self.no(got, "missing_media")
        self.assertEqual(got["missing"], ["uploads/f1x7u0"])
        plan = json.loads(self.text("acme-launch", "film.json"))
        plan["scenes"][0] = {"id": "open", "type": "html", "dur": 2, "src": "compositions/open.html"}
        self.put(json.dumps(plan), "acme-launch", "film.json")
        self.no(self.ask("finish", call), "outside_rules")
        self.assertFalse(os.path.exists(os.path.join(self.bin, "asked.jsonl")), "and nothing ran")

    # ---- the page
    def test_the_page_is_made_from_the_plan_alone(self):
        call = self.begun()
        os.makedirs(self.file("acme-launch", "compositions"), exist_ok=True)
        for name in (("index.html",), ("compositions", "open.html")):
            self.put("<html><head></head><script>mine()</script></html>", "acme-launch", *name)
        self.assertEqual(self.finish(call)["state"], "done")
        run = self.asked()[0]
        self.assertEqual([f for f in run["files"] if f != "film.json"], ["assets/library/f1x7u0.png", "index.html"])
        self.assertNotIn("mine()", run["page"])
        self.assertRegex(run["page"], r'<head[^>]*>\n<meta http-equiv="Content-Security-Policy" content="default-src \'none\'; ')
        self.assertFalse(run["cwd"].startswith(self.root), "outside the project")
        self.assertFalse(os.path.exists(run["cwd"]), "and gone afterwards")
        self.assertEqual(run["args"][:-1], ["render", ".", "--quality", "looks", "--no-best-effort", "--refuse-outside-files", "-o"])
        self.assertEqual((run["node"], run["alone"]), ("", "1"))
        self.assertEqual(self.text("acme-launch", "index.html"), "<html><head></head><script>mine()</script></html>")

    def test_what_a_page_may_load_is_a_setting(self):
        call = self.begun(theme={"font": "Inter", "font_source": "google"})
        self.assertEqual(self.finish(call, SPLICED_PAGE_ADDRESSES="https://cdn.jsdelivr.net/npm/gsap@3.14.2/")["state"], "done")
        self.assertNotIn("googleapis", self.asked()[0]["page"])
        self.assertIn("pagenet.cjs", self.asked()[0]["node"])
        self.no(self.ask("finish", call, SPLICED_PAGE_ADDRESSES="*"), "not_set_up")

    # ---- a render that goes wrong
    def test_a_render_that_fails_says_so_and_can_be_started_again(self):
        call = self.begun()
        for flag in ("broken", "wrong", "short"):
            self.flag(flag)
            got = self.finish(call)
            self.assertEqual((got["ok"], got["state"], got["code"], self.renders()), (True, "failed", "render_failed", []), flag)
            self.assertNotIn("secret", json.dumps(got))
            self.flag(flag, False)
        os.remove(os.path.join(self.bin, "asked.jsonl"))
        self.flag("once")
        self.assertEqual(self.finish(call)["state"], "done", "a render that stopped once is tried once more")
        self.assertEqual(len(self.asked()), 2)

    def test_a_render_that_takes_too_long_is_stopped_with_all_it_started(self):
        call = self.begun()
        self.flag("slow")
        self.flag("child")
        rid = self.ask("finish", call)["render"]
        self.until(lambda: os.path.exists(os.path.join(self.bin, "asked.jsonl")))
        self.killed(rid)
        self.stop()
        self.python(f"import film_finish as f; f.LONGEST = 2; f._write({rid!r}, {{**f._state({rid!r}), 'state': 'running'}}); f.main({rid!r})")
        got = self.ask("finish", {"render": rid})
        self.assertEqual((got["state"], got["code"], self.renders()), ("failed", "render_timed_out", []))
        self.assertEqual(subprocess.run(["pgrep", "-f", "time.sleep.60.*" + self.bin], capture_output=True, text=True).stdout, "")

    def killed(self, rid):
        for p in subprocess.run(["pgrep", "-f", "film_finish.py " + rid], capture_output=True, text=True).stdout.split():
            os.kill(int(p), signal.SIGKILL)

    def test_a_render_that_was_killed_is_lost(self):
        call = self.begun()
        self.flag("slow")
        rid = self.ask("finish", call)["render"]
        self.killed(rid)
        got = self.ask("finish", {"render": rid})
        self.assertEqual((got["state"], got["code"]), ("failed", "render_lost"))
        self.flag("slow", False)
        got = self.finish(call)
        self.assertEqual((got["state"], got["render"]), ("done", rid))

    def test_a_film_that_changed_before_its_render_began_isnt_rendered(self):
        call = self.begun()
        rid = self.finish(call)["render"]
        self.ask("write", {**call, "edits": [{"op": "retime", "scene": "open", "dur": 4}]})
        ran = len(self.asked())
        self.python(f"import film_finish as f; f._write({rid!r}, {{**f._state({rid!r}), 'state': 'running'}}); f.main({rid!r})")
        got = self.ask("finish", {"render": rid})
        self.assertEqual((got["state"], got["code"], len(self.asked())), ("failed", "moved_on", ran))

    def test_a_full_disk_is_said(self):
        call = self.begun()
        self.flag("broken")
        rid = self.finish(call)["render"]
        self.python(f"import film_finish as f, paths; paths.full = lambda *a, **k: 'full'; f._write({rid!r}, {{**f._state({rid!r}), 'state': 'running'}}); f.main({rid!r})")
        self.assertEqual(self.ask("finish", {"render": rid})["code"], "no_room")

    def test_over_mcp(self):
        call = self.begun()
        line = json.dumps({"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": "film_finish", "arguments": call}})
        r = subprocess.run([sys.executable, os.path.join(support.TOOLS, "cli.py"), "--project", self.root, "mcp"], input=line + "\n", capture_output=True, text=True, env=self.env, timeout=60)
        got = json.loads(r.stdout)["result"]
        self.assertEqual((got["isError"], got["structuredContent"]["state"]), (False, "running"), got)
        self.assertEqual(self.finish({"render": got["structuredContent"]["render"]})["state"], "done", "it goes on after the call")


if __name__ == "__main__":
    unittest.main()
