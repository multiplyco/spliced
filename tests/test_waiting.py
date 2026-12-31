"""When a film's screen stops waiting (web/making.js): its times and what it says, on a clock and a page of the test's own.
Run in node, no browser and no real wait."""
import json, os, shutil, subprocess, unittest

import support

NODE = shutil.which("node")
PAGE = r"""
const fs = require("fs"), vm = require("vm"), code = fs.readFileSync(process.env.MAKING, "utf8");
let clock = 1e12, timers = [], full = false, net = "ok";   // net: how the list of films comes: ok, fails, hangs
const store = {}, films = [];
const film = (slug, changed = clock / 1000) => { const f = films.find((x) => x.slug === slug); if (f) f.changed = changed; else films.push({ slug, title: slug.toUpperCase(), changed }); };
let SP, Making, el;
function open(info) {   // a page of its own: opened, or loaded again
  const on = {}, els = [], S = {}; timers = [];
  const make = () => { const e = { dataset: {}, h: "", setAttribute() {}, closest: () => null, querySelector: () => null, set innerHTML(h) { this.h = h; }, get childNodes() { return [this.h]; }, replaceChildren(h) { this.h = h; } }; els.push(e); return e; };
  const shown = () => els.filter((e) => e.info);
  const document = { createElement: make, addEventListener: (k, f) => (on[k] ||= []).push(f), querySelector: () => shown()[0] || null, querySelectorAll: shown };
  SP = { ai: "your AI", Ai: "Your AI", film: { statusOf: (k) => S[k]?.text || "", statusEntry: (k) => S[k] || null,
    status(k, text) { k ||= ""; S[k] = { text, at: clock }; on["sp:film-status"].forEach((f) => f({ detail: { slug: k, text } })); } } };
  const window = {};
  vm.runInNewContext(code, { window, SP, document, console, queueMicrotask, AbortController, CSS: { escape: (x) => x }, Date: { now: () => clock }, clearTimeout() {}, setTimeout: () => 0, clearInterval: () => { timers = []; },
    setInterval: (f) => timers.push(f), localStorage: { getItem: (k) => store[k] ?? null, setItem: (k, v) => { if (full) throw new Error("full"); store[k] = v; } },
    fetch: async () => { if (net === "hangs") await new Promise(() => {}); if (net === "fails") throw new Error("no answer"); return { ok: true, json: async () => films.map((f) => ({ ...f })) }; } });
  Making = window.Making; el = Making.box(info);
}
const wait = async (seconds) => { for (let i = 0; i < seconds; i++) { clock += 1000; timers.forEach((f) => f()); await new Promise(setImmediate); } };
// what the stage says: [spins, the heading, the line under it, its buttons]
const says = () => [/mk-spin/.test(el.h), /<b>(.*?)<\/b>/.exec(el.h)[1], /<span>(.*?)<\/span>/.exec(el.h)[1], (el.h.match(/<button.*?<\/button>/g) || []).map((b) => b.replace(/<[^>]*>/g, ""))];
const info = (more) => ({ slug: "mine", title: "Mine", stage: "waiting", n: 0, m: 0, scenes: [], changed: 0, ...more });
// as a chat's plug-in does it: the line leaves one film and is on the next in the same breath
const go = async (from, to) => { if (from !== null) SP.film.status(from, ""); if (to !== null) SP.film.status(to, "At work"); await new Promise(setImmediate); };
const out = [], say = () => out.push(says());
const began = async (more) => { open(info(more)); await Making.begin("mine"); };
"""


@unittest.skipUnless(NODE, "needs node")
class Waiting(unittest.TestCase):
    def js(self, steps):
        code = f"{PAGE}\n(async () => {{ {steps}\nconsole.log(JSON.stringify(out)); }})().catch((e) => {{ console.error(e); process.exit(1); }});"
        r = subprocess.run([NODE, "-"], input=code, env={**os.environ, "MAKING": os.path.join(support.TOOLS, "web", "making.js")}, capture_output=True, text=True, timeout=30)
        self.assertEqual(r.returncode, 0, r.stderr)
        return json.loads(r.stdout)

    def test_at_work_on_a_film_that_was_there_is_never_stopped(self):
        got = self.js("""film("old", 5); await began(); await go(null, "mine"); await wait(5); await go("mine", "old");
            for (let i = 0; i < 60; i++) { await wait(10); SP.film.status("old", "At work"); say(); }""")
        self.assertEqual({json.dumps(x, ensure_ascii=False) for x in got}, {json.dumps([True, "Your AI is working on another film", "It is on “OLD” now. If something comes here, it shows.", ["Open OLD"]], ensure_ascii=False)})

    def test_then_it_ends(self):
        """Only read, the old film isn't offered; changed, it is, also after a reload."""
        for change, want in (("", [False, "Nothing has been made here", "Your AI has stopped. Ask it again, or start a new film. If something comes, it shows here.", ["New film", "Go to Studio"]]),
                             ('film("old");', [False, "Nothing was made under this name", "Your AI worked on “OLD” instead.", ["Open OLD"]])):
            with self.subTest(change=change):
                got = self.js(f"""film("old", 5); film("other", 6); await began(); await go(null, "mine"); await wait(5); await go("mine", "old"); await wait(5); {change}
                    await go("old", null); await wait(9); say(); open(info()); await wait(9); say();""")
                self.assertEqual(got, [want, want])

    def test_made_under_another_name_after_reading_an_old_one(self):
        got = self.js("""film("old", 5); await began(); await go(null, "mine"); await go("mine", "old"); await wait(5); await go("old", "new"); await wait(5); say();
            film("new"); await wait(5); say(); await go("new", null); await wait(9); say();""")
        self.assertEqual([x[:2] for x in got], [[True, "Your AI is at work"], [True, "Your AI is working on another film"], [False, "Nothing was made under this name"]])
        self.assertEqual(got[2][2:], ["Your AI made “NEW” instead.", ["Open NEW"]])

    def test_a_reload_in_the_middle_doesnt_say_it_stopped(self):
        got = self.js("""film("old", 5); await began(); await go(null, "mine"); await go("mine", "old"); await wait(5); open(info()); await wait(60); say();
            await go(null, "old"); await wait(1); say();""")
        self.assertEqual(got[0], [False, "Nothing has been made here", "Your AI went on to “OLD”. If something comes here, it shows.", ["Open OLD"]])
        self.assertEqual(got[1][:2], [True, "Your AI is working on another film"])

    def test_a_line_said_once_holds_while_the_film_comes_further(self):
        got = self.js("""await began({ stage: "planning" }); await go(null, "mine");
            for (let i = 1; i <= 10; i++) { await wait(100); Making.update(info({ stage: "planning", changed: clock / 1000 })); say(); }
            await wait(170); say(); await wait(20); say();""")
        self.assertEqual([x[0] for x in got], [True] * 11 + [False])
        self.assertEqual(got[-1][1], "Nothing has changed for a few minutes")

    def test_nobody_says_a_word(self):
        got = self.js("""await began(); await wait(19); say(); await wait(3); say();
            const then = clock / 1000; open(info({ stage: "planning", changed: then })); await wait(170); say(); await wait(20); say();""")
        self.assertEqual([x[:2] for x in got], [[True, "Waiting for your AI to start"], [False, "Nothing has been made here"], [True, "Planning the film"], [False, "Nothing has changed for a few minutes"]])

    def test_asked_again_it_is_a_new_wait(self):
        got = self.js("""await began(); await go(null, "mine"); film("before"); await go("mine", null); await wait(9); say(); await wait(5);
            await go(null, "mine"); say(); await wait(5); await go("mine", null); await wait(9); say();""")
        self.assertEqual([[x[0], x[1], x[3]] for x in got], [[False, "Nothing was made under this name", ["Open BEFORE"]], [True, "Your AI is making the film", []], [False, "Nothing has been made here", ["New film", "Go to Studio"]]])

    def test_the_end_is_said_once_and_rightly(self):
        """From the moment the AI ends there is one sentence, the right one: no other shows on the way, on this page or after a reload."""
        got = self.js("""film("old", 5); await began(); await go(null, "mine"); await wait(5); await go("mine", "new"); film("new"); await wait(9);
            const drawn = []; const watch = () => { const now = JSON.stringify(says()); if (drawn.at(-1) !== now) drawn.push(now); };
            const each = async (n) => { for (let i = 0; i < n; i++) { await wait(1); watch(); } };
            watch(); SP.film.status("new", ""); watch(); await new Promise(setImmediate); watch(); await each(9); out.push(drawn.splice(0).map(JSON.parse));
            open(info()); watch(); await new Promise(setImmediate); watch(); await each(9); out.push(drawn.splice(0).map(JSON.parse));""")
        made = [False, "Nothing was made under this name", "Your AI made “NEW” instead.", ["Open NEW"]]
        self.assertEqual([x[1:] for x in got], [[made], [made]])
        self.assertEqual([x[0][:2] for x in got], [[True, "Your AI is working on another film"], [True, "Looking for the film"]])

    def test_a_film_changed_in_the_last_second_is_in_what_is_said(self):
        got = self.js("""film("old", 5); await began(); await go(null, "mine"); await wait(5); await go("mine", "old"); await wait(5); film("old"); await go("old", null); say();""")
        self.assertEqual(got[0][1:3], ["Nothing was made under this name", "Your AI worked on “OLD” instead."])

    def test_without_the_list_of_films_it_still_ends(self):
        """A list that is only slow isn't read yet; one that failed couldn't be. Neither sentence changes while it is asked for again."""
        for net, why in (("fails", "couldn't be read just now"), ("hangs", "aren't read yet")):
            for reload in ("", "open(info());"):
                with self.subTest(net=net, reload=reload):
                    got = self.js(f"""await began(); await go(null, "mine"); await wait(5); await go("mine", "new"); await wait(9); net = "{net}"; await go("new", null); {reload}
                        await wait(5); say(); const first = JSON.stringify(says()); let other = 0; for (let i = 0; i < 600; i++) {{ clock += 1000; timers.forEach((f) => f()); other += JSON.stringify(says()) !== first; await new Promise(setImmediate); other += JSON.stringify(says()) !== first; }} out.push(other);
                        film("new"); net = "ok"; await wait(20); say();""")
                    self.assertEqual(got[0], [False, "Nothing has been made here", f"Your other films {why}. If your AI made it under another name, it is in Studio.", ["Go to Studio"]])
                    self.assertEqual(got[1:], [0, [False, "Nothing was made under this name", "Your AI made “NEW” instead.", ["Open NEW"]]])

    def test_the_film_waited_for_is_never_the_one_offered(self):
        got = self.js("""film("old", 5); await began(); await go(null, "mine"); await go("mine", "old"); film("mine"); await wait(5); say(); await go("old", null); await wait(9); say();
            film("new"); await wait(9); say(); await go(null, "mine"); await go("mine", "old"); await go("old", "mine"); await go("mine", null); await wait(9); say();""")
        self.assertEqual([x[3] for x in got], [["Open OLD"], ["New film", "Go to Studio"], ["Open NEW"], ["New film", "Go to Studio"]])
        self.assertEqual(got[2][2], "Your AI may have made this one instead:")

    def test_nothing_can_be_kept(self):
        got = self.js("""full = true; await began(); await go(null, "mine"); await wait(5); await go("mine", null); await wait(30); say();
            full = false; await Making.begin("mine"); full = true; Making.forget("mine"); say();""")
        self.assertEqual([x[1] for x in got], ["Nothing has been made here"] * 2)


if __name__ == "__main__":
    unittest.main()
