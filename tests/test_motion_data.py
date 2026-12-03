"""A motion profile as data both engines read (hfmotion.py, the kit's data.ts), the conformance of their curves and
springs, and bringing a profile written as Remotion code across (`spliced profile motion import`, tsprofile.py)."""
import json, math, os, re, shutil, subprocess, sys, tempfile, unittest

import support
import hfmotion
import tsprofile

MOTION = os.path.join(support.TOOLS, "kit", "managed", "src", "lib", "motion")

# A made-up house profile in every form the data takes: a bezier of its own, a legacy curve, the M3 path, Remotion's
# spring config, an M3 token as published and one slowed for film, an overdamped spring, grey-to-ink words.
ACME = {
    "name": "acme", "feel": "Calm, with a firm spring on UI.",
    "roles": {
        "enter": {"curve": [0.2, 0.8, 0.2, 1], "seconds": 0.6, "source": "a bezier of its own"},
        "exit": {"curve": "legacyAccelerate", "seconds": 0.3},
        "move": {"curve": "emphasized", "seconds": 0.9},
        "ui": {"spring": {"stiffness": 200, "damping": 20, "mass": 1}, "source": "Remotion's spring config"},
        "emphasis": {"spring": {"stiffness": 380, "dampingRatio": 0.8}},
        "camera": {"spring": {"m3": "slowSpatial", "scheme": "standard"}},
        "textReveal": {"spring": {"omega": 9, "zeta": 1.3}},
    },
    "stagger": 0.09, "viewChange": {"kind": "fadeThrough", "seconds": 0.6}, "idle": 0.2,
    "text": {"style": "greyToInk", "grey": "#C9C9CE"},
}
# What a Spliced profile changes on top of a base: both engines derive the same from it (derive.ts, hfmotion.derive)
CHANGES = {"pace": 1.3, "bounce": 0.2, "stagger": 0.12, "transition": ["blur"], "text": ["grey-to-ink"], "idle": 0.5}

# Remotion's Easing.bezier, for a machine without Remotion: the same algorithm it uses (React Native's bezier.js, MIT:
# an 11-sample Float32 table, 4 Newton steps above slope 0.001, else up to 10 halvings to 1e-7). With
# SPLICED_KIT_NODE_MODULES set to a remotion/node_modules, the test runs on the real one.
REMOTION_STANDIN = """
const A = (a1, a2) => 1 - 3 * a2 + 3 * a1, B = (a1, a2) => 3 * a2 - 6 * a1, C = (a1) => 3 * a1;
const calc = (t, a1, a2) => ((A(a1, a2) * t + B(a1, a2)) * t + C(a1)) * t;
const slope = (t, a1, a2) => 3 * A(a1, a2) * t * t + 2 * B(a1, a2) * t + C(a1);
const bezier = (x1, y1, x2, y2) => {
  const n = 11, step = 1 / (n - 1), table = new Float32Array(n);
  if (x1 !== y1 || x2 !== y2) for (let i = 0; i < n; i++) table[i] = calc(i * step, x1, x2);
  const tFor = (x) => {
    let start = 0, i = 1;
    for (; i !== n - 1 && table[i] <= x; i++) start += step;
    i--;
    const guess = start + ((x - table[i]) / (table[i + 1] - table[i])) * step, s = slope(guess, x1, x2);
    if (s >= 0.001) { let t = guess; for (let k = 0; k < 4; k++) { const d = slope(t, x1, x2); if (d === 0) return t; t -= (calc(t, x1, x2) - x) / d; } return t; }
    if (s === 0) return guess;
    let a = start, b = start + step, t, cx, k = 0;
    do { t = a + (b - a) / 2; cx = calc(t, x1, x2) - x; if (cx > 0) b = t; else a = t; } while (Math.abs(cx) > 1e-7 && ++k < 10);
    return t;
  };
  return (x) => { const c = Math.min(1, Math.max(0, x)); if (x1 === y1 && x2 === y2) return c; if (c === 0) return 0; if (c === 1) return 1; return calc(tFor(c), y1, y2); };
};
export const Easing = {bezier};
"""

CHECK = """
import fs from 'node:fs';
import {profileFromData, evalSpec} from './data.ts';
import {deriveProfile} from './derive.ts';
import {springStep} from './spring.ts';
const cases = JSON.parse(fs.readFileSync('cases.json', 'utf8'));
const RUNTIME = fs.readFileSync('runtime.js', 'utf8');
const E = new Function(RUNTIME + '; return E;')();
const out = {};
for (const c of cases) {
  let p = profileFromData(c.data, c.id);
  if (c.changes) p = deriveProfile(p, {base: c.id, ...c.changes}, c.id);
  out[c.id] = {};
  for (const [role, hf] of Object.entries(c.hf)) {
    const spec = p.roles[role];
    const ease = new Function('E', 'return ' + hf.expr)(E);
    out[c.id][role] = {
      spec,
      kit: c.xs.map((x) => evalSpec(spec, x * hf.seconds, 0)),
      hf: c.xs.map((x) => ease(x)),
      step: spec.kind === 'spring' ? c.xs.map((x) => springStep(x * hf.seconds, spec.spring)) : null,
    };
  }
  out[c.id].$ = {stagger: p.stagger, viewChange: p.viewChange, idle: p.idle, text: p.text ?? null};
}
console.log(JSON.stringify(out));
"""


def kit_data():
    with open(os.path.join(MOTION, "kit-profiles.json"), encoding="utf-8") as f:
        return json.load(f)


def cases(xs):
    """Every profile both engines are held to: the kit's four, the made-up one, and both with a Spliced profile's
    changes on top. Each with HyperFrames' ease for every role (the expression and seconds hf.py writes)."""
    data = {**kit_data(), "acme": ACME}
    out = []
    for k, d in data.items():
        for changes in (None, CHANGES):
            base = hfmotion.from_data(d, k)
            p = hfmotion.derive({"base": k, **(changes or {})}, known={k: base}) if changes else base
            hf = {}
            for r in hfmotion.ROLES:
                expr, secs = hfmotion.ease(p["roles"][r])
                hf[r] = {"expr": expr, "seconds": secs, "spec": p["roles"][r]}
            out.append({"id": k + ("+changes" if changes else ""), "data": d, "changes": changes, "xs": xs, "hf": hf, "py": p})
    return out


class Data(unittest.TestCase):
    def test_the_kits_profiles_are_data_and_read_the_same_as_before(self):
        data = kit_data()
        self.assertEqual(list(data), ["soft", "material", "apple", "splice"])
        for k, d in data.items():
            self.assertEqual(hfmotion.check(d), [], k)
        self.assertEqual(hfmotion.BASES["soft"]["roles"]["enter"], {"kind": "tween", "curve": "land", "seconds": 0.6, "source": "kit land (arrive 20%/frame)"})
        w, z = hfmotion.BASES["apple"]["roles"]["emphasis"]["omega"], hfmotion.BASES["apple"]["roles"]["emphasis"]["zeta"]
        self.assertAlmostEqual(w, 2 * math.pi / 0.6, 12)
        self.assertAlmostEqual(z, 0.7, 12)
        self.assertAlmostEqual(hfmotion.BASES["material"]["roles"]["ui"]["omega"], math.sqrt(380 / 4), 12, "M3 tokens slowed for film")

    def test_every_spring_form_is_one_spring(self):
        self.assertEqual(hfmotion.spring_of({"omega": 9, "zeta": 1.3}), (9, 1.3))
        w, z = hfmotion.spring_of({"stiffness": 200, "damping": 20})
        self.assertAlmostEqual(w, math.sqrt(200), 12)
        self.assertAlmostEqual(z, 20 / (2 * math.sqrt(200)), 12)
        self.assertEqual(hfmotion.spring_of({"stiffness": 400, "damping": 20, "mass": 4})[0], 10)
        self.assertEqual(hfmotion.spring_of({"stiffness": 400, "dampingRatio": 0.5}), (20, 0.5))
        self.assertEqual(hfmotion.spring_of({"duration": 0.5, "bounce": 0.3}), hfmotion.apple(0.5, 0.3))
        self.assertEqual(hfmotion.spring_of({"m3": "fastSpatial"}), hfmotion.m3("fastSpatial"))

    def test_what_is_wrong_with_data_is_said(self):
        self.assertEqual(hfmotion.check(ACME), [])
        bad = json.loads(json.dumps(ACME))
        del bad["roles"]["camera"]
        bad["roles"]["ui"] = {"curve": "wobble", "seconds": 0.4}
        bad["roles"]["enter"]["spring"] = {"duration": 1}
        bad["roles"]["exit"] = {"spring": {"stiffness": 100}}
        bad["viewChange"] = {"kind": "whip", "seconds": 0.5}
        bad["text"] = {"style": "typewriter"}
        bad["extra"] = 1
        said = "\n".join(hfmotion.check(bad))
        for part in ("roles.camera is missing", "roles.ui.curve is one of", "roles.enter is a tween", "roles.exit.spring is one of",
                     "viewChange is {kind, seconds}", "text is {style", "not extra"):
            self.assertIn(part, said)
        with self.assertRaises(ValueError):
            hfmotion.from_data(bad)

    def test_the_docs_schema_is_the_shape_check_holds_data_to(self):
        with open(os.path.join(support.REPO, "docs", "profiles.md"), encoding="utf-8") as f:
            page = f.read().split("## Motion as data", 1)[1].split("\n## ", 1)[0]
        blocks = [json.loads(b) for b in re.findall(r"```json\n(.*?)\n```", page, re.S)]
        example, schema = blocks[0], next(b for b in blocks if "$schema" in b)
        self.assertEqual(hfmotion.check(example), [], "the example on the page is good data")
        self.assertEqual(schema["properties"]["roles"]["required"], list(hfmotion.ROLES))
        self.assertEqual(set(schema["$defs"]["tween"]["properties"]["curve"]["oneOf"][0]["enum"]), set(hfmotion.CURVE_NAMES))
        self.assertEqual(schema["properties"]["viewChange"]["properties"]["kind"]["enum"], list(hfmotion.VIEW_CHANGES))
        forms = [set(f["properties"]) for f in schema["$defs"]["spring"]["properties"]["spring"]["oneOf"]]
        self.assertEqual(sorted(map(sorted, forms)), sorted(sorted(f) for f in hfmotion.SPRING_FORMS if f not in ({"duration"}, {"stiffness", "damping"}, {"m3"})))
        self.assertEqual(set(schema["properties"]), {"name", "feel", "roles", "stagger", "viewChange", "idle", "text", "imported"})

    def test_a_custom_bezier_becomes_a_hyperframes_ease(self):
        p = hfmotion.from_data(ACME, "acme")
        self.assertEqual(hfmotion.ease(p["roles"]["enter"]), ("E.bz(0.2,0.8,0.2,1)", 0.6))
        self.assertTrue(hfmotion.ease(p["roles"]["ui"])[0].startswith("E.sp(14.142135623"), "full precision, not rounded to 4 places")
        self.assertEqual((p["text"], p["grey"]), ("greyToInk", "#C9C9CE"))


@unittest.skipUnless(shutil.which("node"), "needs node")
class Conformance(unittest.TestCase):
    """Both engines' implementations sampled at every curve and spring of every profile: the Remotion kit's own code
    (data.ts, derive.ts, spring.ts, material3.ts, apple.ts, run by Node) against the eases a HyperFrames film plays
    (hfmotion.ease over RUNTIME_JS)."""
    XS = [i / 200 for i in range(201)]
    TWEEN = 1e-6      # the curves: the same to well under a thousandth of a pixel
    SPRING = 0.0025   # a spring: HyperFrames lands its tween on the target where the kit's is still about 0.2% short

    @classmethod
    def setUpClass(cls):
        d = cls.dir = tempfile.mkdtemp(prefix="spliced-motion-")
        for f in ("spring.ts", "apple.ts", "material3.ts", "spec.ts", "data.ts", "derive.ts"):
            with open(os.path.join(MOTION, f), encoding="utf-8") as src:
                text = re.sub(r"from '\./([\w.-]+)'", lambda m: f"from './{m.group(1)}.ts'", src.read())
            with open(os.path.join(d, f), "w", encoding="utf-8") as out:
                out.write(text)
        nm = os.environ.get("SPLICED_KIT_NODE_MODULES", "")
        cls.real = os.path.isfile(os.path.join(nm, "remotion", "package.json"))
        if cls.real:
            os.symlink(nm, os.path.join(d, "node_modules"))
        else:
            os.makedirs(os.path.join(d, "node_modules", "remotion"))
            with open(os.path.join(d, "node_modules", "remotion", "package.json"), "w") as f:
                json.dump({"name": "remotion", "type": "module", "main": "index.js"}, f)
            with open(os.path.join(d, "node_modules", "remotion", "index.js"), "w") as f:
                f.write(REMOTION_STANDIN)
        cls.cases = cases(cls.XS)
        with open(os.path.join(d, "cases.json"), "w") as f:
            json.dump([{k: v for k, v in c.items() if k != "py"} | {"hf": {r: {"expr": h["expr"], "seconds": h["seconds"]} for r, h in c["hf"].items()}}
                       for c in cls.cases], f)
        with open(os.path.join(d, "runtime.js"), "w") as f:
            f.write(hfmotion.RUNTIME_JS)
        with open(os.path.join(d, "check.mjs"), "w") as f:
            f.write(CHECK)
        r = subprocess.run(["node", "--experimental-strip-types", "--no-warnings", "check.mjs"], cwd=d, capture_output=True, text=True, timeout=120)
        cls.err = r.stderr if r.returncode else ""
        cls.out = json.loads(r.stdout) if not r.returncode else {}

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.dir, ignore_errors=True)

    def setUp(self):
        if "strip-types" in self.err or "Unknown file extension" in self.err:
            self.skipTest("this Node can't run TypeScript")
        self.assertEqual(self.err, "")

    def test_both_engines_read_the_same_profile_from_the_data(self):
        for c in self.cases:
            got = self.out[c["id"]]
            for r in hfmotion.ROLES:
                ts, py = got[r]["spec"], c["py"]["roles"][r]
                self.assertEqual(ts["kind"], py["kind"], (c["id"], r))
                if py["kind"] == "spring":
                    self.assertAlmostEqual(ts["spring"]["omega"], py["omega"], 12, (c["id"], r))
                    self.assertAlmostEqual(ts["spring"]["zeta"], py["zeta"], 12, (c["id"], r))
                else:
                    self.assertEqual((ts["curve"], ts["seconds"]), (py["curve"], py["seconds"]), (c["id"], r))
            self.assertEqual((got["$"]["stagger"], got["$"]["idle"]), (c["py"]["stagger"], c["py"]["idle"]), c["id"])
            self.assertEqual(got["$"]["viewChange"], c["py"]["viewChange"], c["id"])
            self.assertEqual((got["$"]["text"] or {}).get("style", "sharpen"), c["py"]["text"], c["id"])

    def test_every_curve_and_spring_agrees_and_springs_end_on_target(self):
        worst = {}
        for c in self.cases:
            for r in hfmotion.ROLES:
                o, spec = self.out[c["id"]][r], c["py"]["roles"][r]
                diff = max(abs(a - b) for a, b in zip(o["kit"], o["hf"]))
                worst[(c["id"], r)] = diff
                if spec["kind"] == "tween":
                    self.assertLess(diff, self.TWEEN, (c["id"], r, spec["curve"]))
                    self.assertEqual((o["hf"][0], o["hf"][-1], o["kit"][0], o["kit"][-1]), (0, 1, 0, 1), (c["id"], r))
                else:
                    self.assertLess(diff, self.SPRING, (c["id"], r))
                    self.assertEqual(o["hf"][-1], 1, ("a spring's tween ends on its target", c["id"], r))
                    self.assertLess(abs(1 - o["kit"][-1]), 0.0021, ("and the kit's spring is settled by then", c["id"], r))
                    py = [hfmotion.spring_step(x * c["hf"][r]["seconds"], spec["omega"], spec["zeta"]) for x in self.XS]
                    self.assertLess(max(abs(a - b) for a, b in zip(o["step"], py)), 1e-12, ("one spring formula", c["id"], r))
        self.assertEqual(len(worst), 10 * len(hfmotion.ROLES))
        if os.environ.get("SPLICED_MOTION_REPORT"):
            for (k, r), v in worst.items():
                print(f"{k:18} {r:11} {v:.2e}", file=sys.stderr)


TS = """// This project's own motion profiles (made up for the test).
import {appleSpec, APPLE_SPRING} from './lib/motion/apple';
import {m3Spring, m3Seconds} from './lib/motion/material3';
import {fromDamping} from './lib/motion/spring';
import {Easing} from 'remotion';
import {sp, tw, type Profile} from './lib/motion/spec';

const calm = appleSpec({duration: 0.55, bounce: 0});
const BASE_SECONDS = 0.35;

export const PROJECT_PROFILES = {
  /** Calm, with grey-to-ink words. */
  acme: {
    name: 'acme', feel: 'Calm: blur-ins, slow pushes, no bounce.',
    roles: {
      enter: tw('emphasizedDecelerate', BASE_SECONDS * 2, "M3 emphasized decelerate 0.7s"),
      exit: tw(Easing.bezier(0.4, 0, 1, 1), m3Seconds('short4'), 'out'),   // a bezier of its own
      move: {kind: 'tween', curve: 'emphasized', seconds: 0.9, source: 'written out'},
      ui: sp(calm, 'Apple smooth 0.55s'),
      emphasis: sp(appleSpec(APPLE_SPRING.snappy), 'Apple snappy'),
      camera: sp(m3Spring('slowSpatial', 'expressive', 0.5), 'M3, film-slowed by hand'),
      textReveal: sp(fromDamping(200, 20), `Remotion's config`),
    },
    stagger: 0.11, viewChange: {kind: 'blurThrough', seconds: 0.7}, idle: 0.4,
    text: {style: 'greyToInk', grey: '#c9c9ce'},
  },
  globex: {
    ...BASE,
    name: 'globex', feel: 'Quick.',
    roles: {
      enter: tw('land', 0.5, 'land'),
      exit: tw('standardAccelerate', 0.3, ''),
      move: {kind: 'tween', curve: (x: number) => x * x, seconds: 0.8, source: 'a function'},
      ui: tw('spliceUi', 0.4, ''),
      emphasis: tw('spliceSink', 0.9, ''),
      camera: tw('glide', 1, ''),
      textReveal: tw('spliceOut', 0.5, ''),
    },
    stagger: 0.07, viewChange: {kind: 'cut', seconds: 0}, idle: 0, wobble: () => 1,
  },
} satisfies Record<string, Profile>;
"""


class Reading(unittest.TestCase):
    def test_a_profile_written_as_remotion_code_becomes_data(self):
        self.assertEqual(tsprofile.names(TS), ["acme", "globex"])
        d, lost, missing = tsprofile.entry(TS, "acme", "acme")
        self.assertEqual(missing, [])
        self.assertEqual(hfmotion.check(d), [])
        r = d["roles"]
        self.assertEqual(r["enter"], {"curve": "emphasizedDecelerate", "seconds": 0.7, "source": "M3 emphasized decelerate 0.7s"}, "arithmetic on a const")
        self.assertEqual(r["exit"], {"curve": [0.4, 0, 1, 1], "seconds": 0.4, "source": "out"}, "Easing.bezier and an M3 duration token")
        self.assertEqual(r["move"], {"curve": "emphasized", "seconds": 0.9, "source": "written out"})
        self.assertEqual(r["ui"]["spring"], {"duration": 0.55, "bounce": 0}, "a const holding a spring")
        self.assertEqual(r["camera"]["spring"]["zeta"], 0.8)
        self.assertAlmostEqual(r["camera"]["spring"]["omega"], math.sqrt(200 * 0.25), 9, "a film slowing of its own, as the spring it makes")
        self.assertEqual(r["textReveal"]["spring"], {"stiffness": 200, "damping": 20})
        self.assertEqual(d["text"], {"style": "greyToInk", "grey": "#C9C9CE"})
        self.assertEqual(r["emphasis"]["spring"], {"duration": 0.5, "bounce": 0.15}, "one of Apple's presets")

    def test_what_it_cant_carry_is_said_and_nothing_half_made(self):
        d, lost, missing = tsprofile.entry(TS, "globex", "globex")
        self.assertIsNone(d)
        said = "\n".join(lost + missing)
        self.assertIn("roles.move: a function (`(x: number) => x * x`)", said)
        self.assertIn("a spread (`...BASE`)", said)
        self.assertIn("wobble: a function", said)
        self.assertIn("roles.move: see above", "\n".join(missing))
        with self.assertRaises(KeyError):
            tsprofile.entry(TS, "initech")
        with self.assertRaises(ValueError):
            tsprofile.read("export const OTHER = {};")

    def test_the_kits_own_template_reads(self):
        with open(os.path.join(support.TOOLS, "kit", "project", "src", "profiles.ts"), encoding="utf-8") as f:
            self.assertEqual(tsprofile.names(f.read()), [], "the commented-out example is not an entry")


class Import(unittest.TestCase):
    def setUp(self):
        self.root = support.project(self)
        os.makedirs(os.path.join(self.root, "remotion", "src"), exist_ok=True)
        with open(os.path.join(self.root, "remotion", "src", "profiles.ts"), "w") as f:
            f.write(TS)
        self.gen = os.path.join(self.root, "remotion", "src", "profiles.generated.ts")

    def cli(self, *args):
        env = {k: v for k, v in os.environ.items() if not k.startswith(("SPLICED_", "CUTTING_ROOM_"))}
        r = subprocess.run([sys.executable, os.path.join(support.TOOLS, "cli.py"), "--project", self.root, *args],
                           env={**env, "SPLICED_OFFLINE": "1"}, capture_output=True, text=True, timeout=120)
        return r.returncode, r.stdout + r.stderr

    def motion_json(self, slug="acme"):
        with open(os.path.join(self.root, "profiles", slug, "motion.json"), encoding="utf-8") as f:
            return json.load(f)

    def test_import_once_and_both_engines_move_on_it(self):
        self.cli("profile", "new", "Acme", "--default")
        code, out = self.cli("profile", "motion", "import", "acme", "--dry-run")
        self.assertEqual(code, 0, out)
        self.assertIn("nothing written: --dry-run", out)
        self.assertFalse(os.path.exists(os.path.join(self.root, "profiles", "acme", "motion.json")))
        code, out = self.cli("profile", "motion", "import", "acme")
        self.assertEqual(code, 0, out)
        self.assertIn("into profiles/acme/motion.json", out)
        self.assertIn("Couldn't carry over: nothing", out)
        self.assertIn("still has 'acme': the data wins over it now", out)
        d = self.motion_json()
        self.assertEqual((d["imported"]["entry"], d["imported"]["from"]), ("acme", "remotion/src/profiles.ts"))
        with open(os.path.join(self.root, "spliced.json")) as f:
            self.assertIn("acme", json.load(f)["profiles"], "named, so boards and the app offer it")
        with open(os.path.join(self.root, "profiles", "acme", "profile.json")) as f:
            self.assertEqual(json.load(f)["motion"]["base"], "acme", "the profile moves on its own motion now")
        # the Remotion side: the data, in the generated file
        with open(self.gen, encoding="utf-8") as f:
            gen = f.read()
        self.assertIn("export const GENERATED_MOTION = {", gen)
        self.assertIn('"exit": {"curve": [0.4, 0, 1, 1], "seconds": 0.4, "source": "out"},', gen)
        self.assertNotIn("imported", gen.split("GENERATED_MOTION")[1])
        # the HyperFrames side: a film made in the profile plays its eases, and says nothing is missing
        code, out = self.cli("profile", "show", "acme")
        self.assertIn("this profile's own motion, as data (profiles/acme/motion.json)", out)
        self.assertIn("moves exactly as its motion.json says, and so does a HyperFrames film made in it", out)
        # never written over without --force
        code, out = self.cli("profile", "motion", "import", "acme")
        self.assertNotEqual(code, 0)
        self.assertIn("--force replaces it", out)
        code, out = self.cli("profile", "motion", "import", "acme", "--force")
        self.assertEqual(code, 0, out)
        # it is a base other profiles can name
        self.cli("profile", "new", "Initech")
        code, out = self.cli("profile", "motion", "initech", "--base", "acme", "--pace", "1.2")
        self.assertEqual(code, 0, out)
        self.assertIn("Base: `acme`, the profile's own motion", out)

    def test_a_profile_it_cant_carry_writes_nothing_and_says_what(self):
        self.cli("profile", "new", "Globex")
        code, out = self.cli("profile", "motion", "import", "globex")
        self.assertNotEqual(code, 0)
        self.assertIn("nothing was written", out)
        self.assertIn("roles.move: a function", out)
        self.assertFalse(os.path.exists(os.path.join(self.root, "profiles", "globex", "motion.json")))
        code, out = self.cli("profile", "motion", "import", "globex", "--entry", "nope")
        self.assertIn("no motion profile called 'nope' (it has acme, globex)", out)
        code, out = self.cli("profile", "motion", "import", "globex", "--from", "../elsewhere.ts")
        self.assertNotEqual(code, 0)
        self.assertIn("outside the project", out)

    def test_another_entry_into_a_profile_of_its_own_name(self):
        self.cli("profile", "new", "Initech")
        code, out = self.cli("profile", "motion", "import", "initech", "--entry", "acme")
        self.assertEqual(code, 0, out)
        self.assertEqual(self.motion_json("initech")["name"], "initech")
        self.assertIn("'acme' is still Remotion code", out)

    def test_a_hyperframes_film_in_the_profile_moves_on_its_data(self):
        self.cli("profile", "new", "Acme", "--default")
        self.cli("profile", "motion", "import", "acme")
        env = {k: v for k, v in os.environ.items()}
        r = subprocess.run([sys.executable, "-c", "import hfmotion, json; p = hfmotion.derive({'base': 'acme'}); "
                            "print(json.dumps([p['name'], p.get('unknown_base'), hfmotion.ease(p['roles']['exit'])[0], p['text']]))"],
                           cwd=support.TOOLS, env={**env, "SPLICED_PROJECT": self.root}, capture_output=True, text=True, timeout=60)
        self.assertEqual(json.loads(r.stdout), ["acme", None, "E.bz(0.4,0,1,1)", "greyToInk"], r.stderr)
        r = subprocess.run([sys.executable, "-c", "import profiles, json; print(json.dumps(profiles.motion_rows()['acme']))"],
                           cwd=support.TOOLS, env={**env, "SPLICED_PROJECT": self.root}, capture_output=True, text=True, timeout=60)
        self.assertEqual(json.loads(r.stdout), {"pace": 1, "bounce": 0.0, "stagger": 0.11, "transition": ["blur"], "text": ["grey-to-ink"],
                                                "idle": 0.4, "curve": [0.05, 0.7, 0.1, 1], "enter": 0.7}, "the app previews it as it moves")
        r = subprocess.run([sys.executable, "-c", "import hfmotion; print(hfmotion.unknown_note(hfmotion.derive({'base': 'globex'})))"],
                           cwd=support.TOOLS, env={**env, "SPLICED_PROJECT": self.root}, capture_output=True, text=True, timeout=60)
        self.assertIn("profile motion import <profile>", r.stdout, r.stderr)


if __name__ == "__main__":
    unittest.main()
