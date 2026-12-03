"""A motion profile written as Remotion code, read as data (`spliced profile motion import`).

Before a profile's motion was data both engines read (profiles/<slug>/motion.json), a project tuned its own in
remotion/src/profiles.ts: `export const PROJECT_PROFILES = {house: {name, feel, roles: {enter: tw(...), ...}, ...}}`,
written with the kit's helpers. This reads that file without running it: a small parser for the plain object literal
the kit's profiles use (strings, numbers, arithmetic, objects, arrays, the file's own top-level consts) and the kit's
helpers (tw, sp, appleSpec, m3Spring, m3Seconds, fromDamping, fromStiffness, Easing.bezier, APPLE_SPRING), and says
exactly what it couldn't carry over: a function, a spread, a name it doesn't know, a field the data has no place for.

  read(text)                 {entry name: the raw parsed entry}, and the file's consts
  entry(text, name)          (data, what wasn't carried, what is missing): data in hfmotion's shape when nothing is missing
"""
import math, re

import hfmotion

ROLE_FIELDS = ("name", "feel", "roles", "stagger", "viewChange", "idle", "text")
APPLE_PRESETS = {"smooth": {"duration": 0.5, "bounce": 0}, "snappy": {"duration": 0.5, "bounce": 0.15}, "bouncy": {"duration": 0.5, "bounce": 0.3}}
M3_DURATION = {"short1": 50, "short2": 100, "short3": 150, "short4": 200, "medium1": 250, "medium2": 300, "medium3": 350, "medium4": 400,
               "long1": 450, "long2": 500, "long3": 550, "long4": 600, "extraLong1": 700, "extraLong2": 800, "extraLong3": 900, "extraLong4": 1000}


class Unknown:
    """A value the reader can't turn into data, and why."""
    def __init__(self, why):
        self.why = why


# ---------- tokens ----------
TOKEN = re.compile(r"""
    (?P<ws>\s+) | (?P<line>//[^\n]*) | (?P<block>/\*.*?\*/)
  | (?P<num>(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?)
  | (?P<str>'(?:\\.|[^'\\\n])*'|"(?:\\.|[^"\\\n])*"|`(?:\\.|[^`\\$])*`)
  | (?P<id>[A-Za-z_$][\w$]*)
  | (?P<op>\.\.\.|=>|[{}\[\]().,:;=*/+\-?<>|&!%])
""", re.S | re.X)


def tokens(text):
    out, i = [], 0
    while i < len(text):
        m = TOKEN.match(text, i)
        if not m:   # something this reader has no token for (a template with ${}, a regex): one opaque character
            out.append(("op", text[i], i))
            i += 1
            continue
        kind = m.lastgroup
        if kind not in ("ws", "line", "block"):
            out.append((kind, m.group(), i))
        i = m.end()
    out.append(("end", "", len(text)))
    return out


def _unquote(s):
    body = s[1:-1]
    return re.sub(r"\\(.)", lambda m: {"n": "\n", "t": "\t"}.get(m.group(1), m.group(1)), body)


class Parser:
    def __init__(self, text):
        self.text, self.t, self.i = text, tokens(text), 0

    def peek(self, k=0):
        return self.t[min(self.i + k, len(self.t) - 1)]

    def take(self, value=None):
        tok = self.peek()
        if value is not None and tok[1] != value:
            raise SyntaxError(f"expected {value!r} at {self.where(tok)}, found {tok[1]!r}")
        self.i += 1
        return tok

    def where(self, tok):
        return f"line {self.text.count(chr(10), 0, tok[2]) + 1}"

    def skip_to(self, stops):
        """Skip a type or an expression this reader doesn't need: to the first of stops at depth 0."""
        depth = 0
        while self.peek()[0] != "end":
            v = self.peek()[1]
            if depth == 0 and v in stops:
                return
            if v in "([{" or v == "<":
                depth += 1
            elif v in ")]}" or v == ">":
                depth = max(0, depth - 1)
            self.i += 1

    def source(self, a, b):
        return self.text[self.t[a][2]:self.t[b][2]].strip()

    def arrow_ahead(self):
        """Is this `(...) =>` or `x =>`: a function?"""
        if self.peek()[0] == "id" and self.peek(1)[1] == "=>":
            return True
        if self.peek()[1] != "(":
            return False
        depth, k = 0, 0
        while True:
            v = self.peek(k)[1]
            if self.peek(k)[0] == "end":
                return False
            depth += v == "("
            depth -= v == ")"
            k += 1
            if depth == 0:
                return self.peek(k)[1] in ("=>", ":") and self._arrow_after(k)

    def _arrow_after(self, k):
        if self.peek(k)[1] == "=>":
            return True
        while self.peek(k)[0] != "end" and self.peek(k)[1] not in ("=>", ",", "}", ")", ";"):   # a return type
            k += 1
        return self.peek(k)[1] == "=>"

    def function(self):
        start = self.i
        self.skip_to(("=>",))
        self.take("=>")
        if self.peek()[1] == "{":
            depth = 0
            while self.peek()[0] != "end":
                v = self.take()[1]
                depth += v == "{"
                depth -= v == "}"
                if depth == 0:
                    break
        else:
            self.skip_to((",", "}", ")", ";", "]"))
        return ("fn", self.source(start, self.i))

    def expr(self):
        node = self.additive()
        while self.peek()[1] in ("as", "satisfies"):
            self.take()
            self.skip_to((",", "}", ")", ";", "]"))
        return node

    def additive(self):
        node = self.multiplicative()
        while self.peek()[1] in ("+", "-"):
            op = self.take()[1]
            node = ("bin", op, node, self.multiplicative())
        return node

    def multiplicative(self):
        node = self.unary()
        while self.peek()[1] in ("*", "/"):
            op = self.take()[1]
            node = ("bin", op, node, self.unary())
        return node

    def unary(self):
        if self.peek()[1] == "-":
            self.take()
            return ("neg", self.unary())
        if self.peek()[1] == "+":
            self.take()
            return self.unary()
        return self.postfix(self.primary())

    def primary(self):
        if self.arrow_ahead():
            return self.function()
        kind, v, _ = tok = self.peek()
        if kind == "num":
            self.take()
            return ("num", float(v))
        if kind == "str":
            self.take()
            return ("str", _unquote(v))
        if v == "{":
            return self.obj()
        if v == "[":
            self.take()
            items = []
            while self.peek()[1] != "]":
                items.append(self.spread() if self.peek()[1] == "..." else self.expr())
                if self.peek()[1] == ",":
                    self.take()
                elif self.peek()[1] != "]":
                    raise SyntaxError(f"expected , or ] at {self.where(self.peek())}")
            self.take("]")
            return ("arr", items)
        if v == "(":
            self.take()
            node = self.expr()
            self.take(")")
            return node
        if kind == "id":
            self.take()
            if v in ("true", "false"):
                return ("bool", v == "true")
            if v in ("null", "undefined"):
                return ("null",)
            if v == "new":
                start = self.i - 1
                self.skip_to((",", "}", ")", ";", "]"))
                return ("fn", self.source(start, self.i))
            return ("id", v)
        raise SyntaxError(f"can't read {v!r} at {self.where(tok)}")

    def postfix(self, node):
        while True:
            v = self.peek()[1]
            if v == ".":
                self.take()
                node = ("member", node, self.take()[1])
            elif v == "(":
                self.take()
                args = []
                while self.peek()[1] != ")":
                    args.append(self.expr())
                    if self.peek()[1] == ",":
                        self.take()
                    elif self.peek()[1] != ")":
                        raise SyntaxError(f"expected , or ) at {self.where(self.peek())}")
                self.take(")")
                node = ("call", node, args)
            elif v == "[":
                self.take()
                k = self.expr()
                self.take("]")
                node = ("index", node, k)
            elif v == "!" and self.peek(1)[1] in (".", ",", ")", "}", "]"):
                self.take()
            else:
                return node

    def spread(self):
        start = self.i
        self.take("...")
        node = self.expr()
        return ("spread", node, self.source(start, self.i))

    def obj(self):
        self.take("{")
        items = []
        while self.peek()[1] != "}":
            if self.peek()[1] == "...":
                items.append(self.spread())
            else:
                kind, key, _ = self.take()
                if kind == "str":
                    key = _unquote(key)
                elif kind not in ("id", "num"):
                    raise SyntaxError(f"expected a key at {self.where(self.peek())}, found {key!r}")
                if self.peek()[1] == "(":   # a method: a function
                    start = self.i - 1
                    self.skip_to(("{",))
                    depth = 0
                    while self.peek()[0] != "end":
                        v = self.take()[1]
                        depth += v == "{"
                        depth -= v == "}"
                        if depth == 0:
                            break
                    items.append((key, ("fn", self.source(start, self.i))))
                elif self.peek()[1] in (",", "}"):   # shorthand {duration}
                    items.append((key, ("id", key)))
                else:
                    self.take(":")
                    items.append((key, self.expr()))
            if self.peek()[1] == ",":
                self.take()
            elif self.peek()[1] != "}":
                raise SyntaxError(f"expected , or }} at {self.where(self.peek())}, found {self.peek()[1]!r}")
        self.take("}")
        return ("obj", items)


def read(text):
    """(the PROJECT_PROFILES object node, the file's top-level consts {name: node}). Raises ValueError when the file
    has no PROJECT_PROFILES object this reader can parse."""
    p = Parser(text)
    consts, found = {}, None
    while p.peek()[0] != "end":
        kind, v, _ = p.peek()
        if v in ("const", "let", "var") and p.peek(1)[0] == "id":
            p.take()
            name = p.take()[1]
            if p.peek()[1] == ":":
                p.take()
                p.skip_to(("=", ";"))
            if p.peek()[1] != "=":
                continue
            p.take("=")
            at = p.i
            try:
                node = p.expr()
            except SyntaxError as e:
                if name == "PROJECT_PROFILES":
                    raise ValueError(f"couldn't read PROJECT_PROFILES: {e}")
                p.i = at
                p.skip_to((";",))
                continue
            if name == "PROJECT_PROFILES":
                found = node
            else:
                consts[name] = node
        else:
            p.take()
    if not found or found[0] != "obj":
        raise ValueError("no `PROJECT_PROFILES = {...}` object in it")
    return found, consts


def names(text):
    node, _ = read(text)
    return [k for k, *_ in node[1] if isinstance(k, str)]


# ---------- the values ----------
def _show(node):
    if node[0] == "id":
        return node[1]
    if node[0] == "member":
        return f"{_show(node[1])}.{node[2]}"
    if node[0] == "call":
        return f"{_show(node[1])}(...)"
    return node[0]


class Reader:
    """Evaluates parsed nodes into plain values, the kit's helpers into data, and notes what it can't."""
    def __init__(self, consts):
        self.consts, self.seen = consts, set()

    def val(self, node):
        k = node[0]
        if k in ("num", "str", "bool"):
            return node[1]
        if k == "null":
            return None
        if k == "neg":
            x = self.val(node[1])
            return -x if isinstance(x, (int, float)) else Unknown("a negative of something that isn't a number")
        if k == "bin":
            a, b = self.val(node[2]), self.val(node[3])
            if isinstance(a, str) and isinstance(b, str) and node[1] == "+":
                return a + b
            if not all(isinstance(x, (int, float)) and not isinstance(x, bool) for x in (a, b)):
                return a if isinstance(a, Unknown) else b if isinstance(b, Unknown) else Unknown("arithmetic on something that isn't a number")
            if node[1] == "/" and b == 0:
                return Unknown("a division by zero")
            return {"+": a + b, "-": a - b, "*": a * b, "/": a / b if b else 0}[node[1]]
        if k == "arr":
            return [self.val(x) if x[0] != "spread" else Unknown(f"a spread (`{x[2]}`)") for x in node[1]]
        if k == "obj":
            out = {}
            for item in node[1]:
                if item[0] == "spread":
                    out.setdefault("...", []).append(item[2])
                else:
                    out[item[0]] = self.val(item[1])
            return out
        if k == "fn":
            return Unknown(f"a function (`{_clip(node[1])}`)")
        if k == "id":
            name = node[1]
            if name in self.consts and name not in self.seen:
                self.seen.add(name)
                try:
                    return self.val(self.consts[name])
                finally:
                    self.seen.discard(name)
            return Unknown(f"`{name}`, which isn't in this file")
        if k == "member":
            base = node[1]
            if base == ("id", "Math") and node[2] in ("PI", "E"):
                return math.pi if node[2] == "PI" else math.e
            if base == ("id", "APPLE_SPRING") and node[2] in APPLE_PRESETS:
                return dict(APPLE_PRESETS[node[2]])
            if base == ("id", "M3_DURATION") and node[2] in M3_DURATION:
                return M3_DURATION[node[2]]
            obj = self.val(base)
            if isinstance(obj, dict) and node[2] in obj:
                return obj[node[2]]
            return obj if isinstance(obj, Unknown) else Unknown(f"`{_show(node)}`")
        if k == "index":
            obj, key = self.val(node[1]), self.val(node[2])
            if isinstance(obj, (dict, list)) and isinstance(key, (str, int, float)):
                try:
                    return obj[key if isinstance(obj, dict) else int(key)]
                except (KeyError, IndexError, ValueError):
                    pass
            return Unknown(f"`{_show(node[1])}[...]`")
        if k == "call":
            return self.call(node)
        return Unknown(f"a {k}")

    def call(self, node):
        callee, args = node[1], [self.val(a) for a in node[2]]
        name = _show(callee)
        nums = lambda xs: all(isinstance(x, (int, float)) and not isinstance(x, bool) for x in xs)
        if name == "tw":
            curve, secs = (args + [None, None])[:2]
            source = args[2] if len(args) > 2 and isinstance(args[2], str) else ""
            return {"$role": {"curve": curve, "seconds": secs, "source": source}}
        if name == "sp":
            spring = args[0] if args else Unknown("sp() with no spring")
            source = args[1] if len(args) > 1 and isinstance(args[1], str) else ""
            return {"$role": {"spring": spring, "source": source}}
        if name == "appleSpec" and args and isinstance(args[0], dict):
            a = args[0].get("$spring", args[0])
            if nums([a.get("duration"), a.get("bounce", 0)]):
                return {"$spring": {"duration": a["duration"], "bounce": a.get("bounce", 0)}}
        if name == "m3Spring":
            token = args[0] if args else "defaultSpatial"
            scheme = args[1] if len(args) > 1 else "expressive"
            if token in hfmotion.M3_SPRINGS["expressive"] and scheme in hfmotion.M3_SPRINGS:
                if len(args) > 2:   # a film slowing of its own: the spring it makes, as numbers
                    if not nums([args[2]]):
                        return Unknown("m3Spring's filmSlow isn't a number")
                    zeta, k = hfmotion.M3_SPRINGS[scheme][token]
                    return {"$spring": {"omega": math.sqrt(k * args[2] * args[2]), "zeta": zeta}}
                return {"$spring": {"m3": token, "scheme": scheme}}
        if name == "fromDamping" and len(args) >= 2 and nums(args[:3]):
            return {"$spring": {"stiffness": args[0], "damping": args[1], **({"mass": args[2]} if len(args) > 2 else {})}}
        if name == "fromStiffness" and len(args) == 2 and nums(args):
            return {"$spring": {"stiffness": args[0], "dampingRatio": args[1]}}
        if name in ("Easing.bezier", "bezier") and len(args) == 4 and nums(args):
            return list(args)
        if name == "m3Seconds" and args:
            d = M3_DURATION.get(args[0], args[0]) if isinstance(args[0], str) else args[0]
            film = args[1] if len(args) > 1 else hfmotion.FILM_STRETCH
            if nums([d, film]):
                return d / 1000 * film
        if name == "Math.sqrt" and len(args) == 1 and nums(args):
            return math.sqrt(args[0])
        if name in ("Math.min", "Math.max") and args and nums(args):
            return (min if name == "Math.min" else max)(args)
        if name == "Math.pow" and len(args) == 2 and nums(args):
            return math.pow(*args)
        return Unknown(f"`{name}` with these arguments, which isn't one of the kit's helpers this reader knows")


def _clip(s, n=60):
    s = " ".join(s.split())
    return s if len(s) <= n else s[:n - 3] + "..."


def _spring(v, where, lost):
    """A spring value as data: the form it was tuned in, or None (and why, in lost)."""
    if isinstance(v, Unknown):
        lost.append(f"{where}: {v.why}")
        return None
    if isinstance(v, dict) and "$spring" in v:
        return v["$spring"]
    if isinstance(v, dict) and set(v) <= {"omega", "zeta"} and all(isinstance(v.get(k), (int, float)) for k in ("omega", "zeta")):
        return {"omega": v["omega"], "zeta": v["zeta"]}
    lost.append(f"{where}: a spring this reader can't read")
    return None


def _role(v, where, lost):
    """One role as data (a tween or a spring), or None (and why, in lost)."""
    if isinstance(v, Unknown):
        lost.append(f"{where}: {v.why}")
        return None
    if not isinstance(v, dict):
        lost.append(f"{where}: not a tween or a spring")
        return None
    r = v.get("$role")
    if r is None:   # written out: {kind: 'tween', curve, seconds, source} or {kind: 'spring', spring, source}
        if v.get("kind") == "tween":
            r = {"curve": v.get("curve"), "seconds": v.get("seconds"), "source": v.get("source") or ""}
        elif v.get("kind") == "spring":
            r = {"spring": v.get("spring"), "source": v.get("source") or ""}
        else:
            lost.append(f"{where}: not a tween or a spring")
            return None
        extra = set(v) - {"kind", "curve", "seconds", "spring", "source"}
        if extra:
            lost.append(f"{where}: {', '.join(sorted(extra))} (a role has no place for it)")
    source = r.get("source") if isinstance(r.get("source"), str) else ""
    if "spring" in r:
        s = _spring(r["spring"], where, lost)
        return {"spring": s, **({"source": source} if source else {})} if s else None
    curve, secs = r.get("curve"), r.get("seconds")
    if isinstance(curve, Unknown) or isinstance(secs, Unknown):
        lost.append(f"{where}: {(curve if isinstance(curve, Unknown) else secs).why}")
        return None
    if not (isinstance(curve, str) and curve in hfmotion.CURVE_NAMES
            or isinstance(curve, list) and len(curve) == 4 and all(isinstance(x, (int, float)) for x in curve)):
        lost.append(f"{where}: the curve {curve!r}, which neither engine has")
        return None
    if not isinstance(secs, (int, float)) or isinstance(secs, bool):
        lost.append(f"{where}: its seconds aren't a number")
        return None
    return {"curve": [_tidy(x) for x in curve] if isinstance(curve, list) else curve, "seconds": _tidy(secs), **({"source": source} if source else {})}


def _tidy(x):
    """A number as data: 0.7 stays 0.7 (not 0.7000000000000001), a whole number stays whole."""
    x = float(x)
    return int(x) if x.is_integer() else float(f"{x:.12g}")


def _tidy_spring(s):
    return {k: (_tidy(v) if isinstance(v, (int, float)) and not isinstance(v, bool) else v) for k, v in s.items()}


def entry(text, name, slug=None):
    """The entry `name` of the file's PROJECT_PROFILES as motion data: (data or None, lost, missing). `lost` is what
    wasn't carried over, each a sentence; `missing` is what the data needs and couldn't get (then data is None)."""
    node, consts = read(text)
    items = {k: v for k, v in (i for i in node[1] if i[0] != "spread")}
    if name not in items:
        raise KeyError(f"remotion/src/profiles.ts has no motion profile called {name!r}" + (f" (it has {', '.join(items)})" if items else " (it has none)"))
    raw = Reader(consts).val(items[name])
    lost, missing = [], []
    if isinstance(raw, Unknown):
        raise ValueError(f"{name!r} isn't an object this reader can read: {raw.why}")
    if not isinstance(raw, dict):
        raise ValueError(f"{name!r} isn't an object")
    for x in raw.pop("...", []):
        lost.append(f"a spread (`{_clip(x)}`): its fields aren't in the data; write them out in the entry to bring them")
    for k in sorted(set(raw) - set(ROLE_FIELDS)):
        v = raw[k]
        lost.append(f"{k}: " + (v.why if isinstance(v, Unknown) else "a field a motion profile as data has no place for"))
    data = {"name": slug or name}
    feel = raw.get("feel")
    if isinstance(feel, str):
        data["feel"] = feel
    elif feel is not None:
        lost.append("feel: " + (feel.why if isinstance(feel, Unknown) else "not text"))
    roles = raw.get("roles")
    if isinstance(roles, Unknown) or not isinstance(roles, dict):
        missing.append("roles: " + (roles.why if isinstance(roles, Unknown) else "not there"))
        roles = {}
    for x in roles.pop("...", []):
        lost.append(f"roles: a spread (`{_clip(x)}`): write those roles out to bring them")
    data["roles"] = {}
    for r in hfmotion.ROLES:
        if r not in roles:
            missing.append(f"roles.{r}: not there")
            continue
        got = _role(roles[r], f"roles.{r}", lost)
        if got is None:
            missing.append(f"roles.{r}: see above")
        else:
            if "spring" in got:
                got["spring"] = _tidy_spring(got["spring"])
            data["roles"][r] = got
    for r in sorted(set(roles) - set(hfmotion.ROLES)):
        lost.append(f"roles.{r}: not a role the kit has ({', '.join(hfmotion.ROLES)})")
    for k in ("stagger", "idle"):
        v = raw.get(k)
        if isinstance(v, (int, float)) and not isinstance(v, bool):
            data[k] = _tidy(v)
        else:
            missing.append(f"{k}: " + (v.why if isinstance(v, Unknown) else "not a number" if v is not None else "not there"))
    vc = raw.get("viewChange")
    if isinstance(vc, dict) and vc.get("kind") in hfmotion.VIEW_CHANGES and isinstance(vc.get("seconds"), (int, float)):
        data["viewChange"] = {"kind": vc["kind"], "seconds": _tidy(vc["seconds"])}
        for k in sorted(set(vc) - {"kind", "seconds"}):
            lost.append(f"viewChange.{k}: a view change has only a kind and seconds")
    else:
        missing.append("viewChange: " + (vc.why if isinstance(vc, Unknown) else f"{{kind, seconds}} with kind one of {', '.join(hfmotion.VIEW_CHANGES)}"))
    t = raw.get("text")
    if t is not None:
        if isinstance(t, dict) and t.get("style") in ("sharpen", "greyToInk"):
            data["text"] = {"style": t["style"]}
            if isinstance(t.get("grey"), str) and re.fullmatch(r"#[0-9a-fA-F]{6}", t["grey"]):
                data["text"]["grey"] = t["grey"].upper()
            elif t.get("grey") is not None:
                lost.append("text.grey: not a #rrggbb colour")
            for k in sorted(set(t) - {"style", "grey"}):
                lost.append(f"text.{k}: words have only a style and a grey")
        else:
            lost.append("text: " + (t.why if isinstance(t, Unknown) else "a word style neither engine draws (sharpen or greyToInk)"))
    if missing:
        return None, lost, missing
    bad = hfmotion.check(data)
    if bad:
        return None, lost, bad
    return data, lost, []
