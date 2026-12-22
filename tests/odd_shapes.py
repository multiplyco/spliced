"""A library in which every film has one thing wrong with it: each field of a breakdown, holding each kind of thing it shouldn't.
The files may be anybody's, so the rest of the Library shows whatever one of them holds (build_library.shape). For test_ids.py,
which reads them as the server does, and smoke.py, which opens every view on them."""
import copy, json, os

GONE = object()
VALUES = {"none": None, "a table": {}, "a table of tables": {"a": {"b": 1}}, "a list": [], "a list of none": [None], "a list of lists": [["x"], {}, 7], "text": "x", "empty text": "",
          "a number": 7, "a long number": 10 ** 400, "less than nothing": -1, "no end": float("inf"), "no number": float("nan"), "yes": True, "left out": GONE}


def paths_in(d, at=()):
    """Every field, and the first of every list."""
    for k in (d if isinstance(d, dict) else range(min(1, len(d))) if isinstance(d, list) else ()):
        yield at + (k,)
        yield from paths_in(d[k], at + (k,))


def text(d):
    return json.dumps(d).replace("-Infinity", "-1e999").replace("Infinity", "1e999")   # (as a file that anybody wrote may hold it)


def cases(d):
    """(what is wrong, the whole with that wrong)"""
    for at in paths_in(d):
        for name, v in VALUES.items():
            odd = copy.deepcopy(d)
            into = odd
            for k in at[:-1]:
                into = into[k]
            if v is GONE:
                if isinstance(at[-1], int):
                    continue
                del into[at[-1]]
            else:
                into[at[-1]] = v
            yield ".".join(map(str, at)), name, odd


def films(root, of="demo-one", part=(0, 1)):
    """Write them into the project: {folder: (field, what it holds)}."""
    refs = os.path.join(root, "library", "references")
    with open(os.path.join(refs, of, "breakdown.json")) as f:
        good = json.load(f)
    made = {}
    for i, (field, name, d) in enumerate(cases(good)):
        if i % part[1] == part[0]:
            slug = f"odd-{i:04d}"
            os.makedirs(os.path.join(refs, slug))
            with open(os.path.join(refs, slug, "breakdown.json"), "w") as f:
                f.write(text(d))
            made[slug] = (field, name)
    return made


def uploads(root):
    p = os.path.join(root, "library", "uploads", "uploads.json")
    with open(p) as f:
        d = json.load(f)
    one, made = {**d["items"][0], "tags": ["a"], "source": "https://example.com"}, {}
    for i, (field, name, x) in enumerate(cases(one)):
        if field != "id":
            x["id"] = f"odd{i:04d}"
            d["items"].append(x)
            made[x["id"]] = (field, name)
    with open(p, "w") as f:
        f.write(text(d))
    return made


GOOD_PROFILE = {"name": "Acme", "about": "Ours", "palette": [{"hex": "#0E3B43", "name": "teal"}], "font": "Inter", "font_source": "google",
                "text_font": "Inter", "text_font_source": "local", "type": "Big", "default": True, "from_film": "demo-one", "drafted": "2026-12-01",
                "created": "2026-12-01T10:00:00", "updated": "2026-12-02T10:00:00", "scenes": ["demo-one/s01"], "rules": [{"text": "Never red", "kind": "never"}],
                "motion": {"base": "soft", "from": "soft", "pace": 1.2, "bounce": 0.1, "stagger": 0.05, "idle": 0.5, "transition": ["cut"], "text": ["sharpen"]}}


def profiles(root):
    """A good profile ("acme", the default) and, beside it, one for each field of it holding each kind of thing it shouldn't:
    {folder: (field, what it holds)}."""
    store, made = os.path.join(root, "profiles"), {}
    for i, (field, name, d) in enumerate(cases(GOOD_PROFILE)):
        slug = f"odd-{i:04d}"
        os.makedirs(os.path.join(store, slug))
        with open(os.path.join(store, slug, "profile.json"), "w") as f:
            f.write(text({**d, **({} if field == "default" else {"default": False}), **({} if field == "name" else {"name": f"Odd {i}"})}))   # (a name of its own)
        made[slug] = (field, name)
    os.makedirs(os.path.join(store, "acme"))
    with open(os.path.join(store, "acme", "profile.json"), "w") as f:
        json.dump(GOOD_PROFILE, f)
    return made
