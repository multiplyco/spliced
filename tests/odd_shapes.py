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
