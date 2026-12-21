"""A reference film taken out of the library, with all its scenes, and put back if that was a slip.

  spliced reference remove <film> [--yes] [--dry-run]
  spliced reference restore <film>

remove says what goes and where the film is still used, asks (unless --yes), then takes it out:
  - the film's file, when it is in reference/ (a file kept anywhere else in the project stays where it is)
  - its breakdown: library/references/<film>/ (the scene stills, the breakdown and its notes, the machine pass)
  - its row in library/references.tsv, and the finished imports that brought it in (.cache/imports)
  - then library/INDEX.md and the app's index are rebuilt without it, so the Library no longer shows its scenes
Nothing that uses it is changed: boards keep their beats, films in production their references, moments, reviews and
profiles what they hold. They show its scenes as missing, and come back whole if the film is put back.

Nothing is deleted for good. Everything removed is moved to .cache/removed/<film>-<time>/, beside removed.json (what
was there, and where). restore puts the newest of those back where it was. Delete the folder to free the space.

--dry-run only says what would go. Without --yes, remove asks at the keyboard (an agent passes --yes once the person
agreed; the MCP tool reference_remove needs confirm: true for that).
"""
import datetime, json, os, re, shutil, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import paths  # noqa: E402

ROOT = paths.ROOT
REMOVED = os.path.join(paths.CACHE, "removed")
SLUG = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
PLAN_FILES = ("storyboard.json", "film.json", "STORYBOARD.md", "review.json", "BRIEF.md")   # where a film in production names its references


class Refused(ValueError):
    """The removal or the restore can't go ahead: said in a sentence."""


def _tsv(show=False):
    """references.tsv as (its first line, its rows), to change it: one that can't be understood is refused. show: only to show, so
    then it has no rows."""
    try:
        with open(paths.REFS_TSV, encoding="utf-8-sig") as f:   # (-sig: as a spreadsheet saves it)
            rows = [l.split("\t") for l in f.read().splitlines() if l.strip()]
        if not show and rows and rows[0][0] != "slug":   # (an empty one: no films)
            raise Refused(str(paths.Unreadable(paths.REFS_TSV)))
    except FileNotFoundError:
        rows = []
    except (OSError, UnicodeDecodeError):
        if not show:
            raise Refused(str(paths.Unreadable(paths.REFS_TSV))) from None
        rows = []
    return (rows[0], rows[1:]) if rows else (["slug", "file", "source"], [])


def _write_tsv(head, rows):
    tmp = paths.REFS_TSV + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        f.write("\n".join("\t".join(r) for r in [head] + rows) + "\n")
    os.replace(tmp, paths.REFS_TSV)


def _load(p, default=None):
    try:
        with open(p, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return default


def films():
    """The films in the library: every slug with a row in references.tsv or a folder in library/references/."""
    _, rows = _tsv(show=True)
    have = {r[0] for r in rows if r and paths.is_id(r[0], "library/references.tsv")}
    if os.path.isdir(paths.REFS):
        have |= {d for d in os.listdir(paths.REFS) if SLUG.match(d) and os.path.isdir(os.path.join(paths.REFS, d))}
    return sorted(have)


def _check(slug):
    slug = str(slug or "").strip()
    if not SLUG.match(slug):
        raise Refused(f"{slug!r} isn't a film's name: a film is named in kebab-case, like acme-launch")
    return slug


def _size(p):
    try:
        return os.path.getsize(p)
    except OSError:
        return 0


def _mb(n):
    return f"{n / 1e6:.1f} MB" if n >= 1e5 else f"{max(1, round(n / 1e3))} KB"


def _jobs(slug):
    """The film's imports (.cache/imports): the ones that brought it in, and any still running."""
    import importer
    return [j for j in importer.jobs() if j.get("type") in (None, "film") and slug in (j.get("film"), j.get("slug"))]


def _uses(slug, ids):
    """Where the film's scenes are still used, as [{kind, name, what, where?}]: boards, films in production, moments,
    reviews, profiles, and the library's hand-written pages."""
    import toolbox_state
    key = re.compile(rf"(?<![\w@/-]){re.escape(slug)}/([\w-]+)")
    mine = lambda k: isinstance(k, str) and k.startswith(slug + "/") and (not ids or k[len(slug) + 1:] in ids)
    out = []
    st = toolbox_state.load()
    for name, b in st["boards"].items():
        beats = [(i + 1, it["id"]) for i, it in enumerate(b.get("items") or []) if mine(it.get("id"))]
        if beats:
            out.append({"kind": "board", "name": name, "scenes": sorted({k for _, k in beats}),
                        "what": ("beat " if len(beats) == 1 else "beats ") + ", ".join(f"{n} ({k})" for n, k in beats)})
    moments = [m for m in st["moments"] if mine(m.get("key"))]
    if moments:
        out.append({"kind": "moments", "name": f"{len(moments)} moment{'s' if len(moments) != 1 else ''}", "scenes": sorted({m['key'] for m in moments}),
                    "what": ", ".join(f"{m['key']} @ {int(m['t'] // 60)}:{m['t'] % 60:05.2f}" for m in moments[:4]) + (" ..." if len(moments) > 4 else "")})
    reviews = [k for k in st["reviews"] if mine(k)]
    if reviews:
        out.append({"kind": "reviews", "name": f"{len(reviews)} scene{'s' if len(reviews) != 1 else ''} with a favourite, verdict or note",
                    "scenes": sorted(reviews), "what": ", ".join(sorted(reviews)[:4]) + (" ..." if len(reviews) > 4 else "")})
    out += _films_using(slug, key)
    try:
        import profiles
        for p in profiles.every():
            if p.get("away"):
                continue
            pinned = [k for k in p.get("scenes") or [] if mine(k)]
            bits = (["started from it"] if p.get("from_film") == slug else []) + ([f"pins {', '.join(pinned)}"] if pinned else [])
            if bits:
                out.append({"kind": "profile", "name": p["name"], "scenes": pinned, "what": ", ".join(bits)})
    except Exception:   # (a profile that can't be read is the profiles' business, not a reason not to remove)
        pass
    word = re.compile(rf"(?<![\w-]){re.escape(slug)}(?![\w-])")
    for doc in ("STYLES.md", "README.md"):
        try:
            text = open(os.path.join(paths.LIB, doc), encoding="utf-8").read()
        except OSError:
            continue
        n = len(word.findall(text))
        if n:
            out.append({"kind": "doc", "name": f"library/{doc}", "scenes": [],
                        "what": f"names it {n} time{'s' if n != 1 else ''}: edit it by hand ({paths.CLI} library --links finds what is left)"})
    return out


def _films_using(slug, key):
    """Films in production whose plan borrows the film's scenes: their beats, by the plan's own words."""
    import film
    dirs = {}
    if os.path.isdir(paths.FILMS):
        for s in sorted(os.listdir(paths.FILMS)):
            if os.path.isfile(os.path.join(paths.FILMS, s, "storyboard.json")):
                dirs[s] = os.path.join(paths.FILMS, s)
    for s, d in film.hf_dirs().items():
        dirs.setdefault(s, d)
    out = []
    for s, d in dirs.items():
        scenes, beats = set(), []
        for name in PLAN_FILES:
            p = os.path.join(d, name)
            try:
                text = open(p, encoding="utf-8").read()
            except OSError:
                continue
            found = {f"{slug}/{m}" for m in key.findall(text)}
            if not found:
                continue
            scenes |= found
            doc = _load(p) if name.endswith(".json") else None
            for b in (doc.get("beats") if isinstance(doc, dict) else None) or []:
                if isinstance(b, dict) and any(k in found for k in (b.get("refs") or [])) and b.get("id") not in beats:
                    beats.append(b.get("id"))
            if isinstance(doc, dict) and isinstance(doc.get("beats"), dict):   # review.json: {beats: {<id>: {refs}}}
                beats += [bid for bid, v in doc["beats"].items() if isinstance(v, dict) and any(k in found for k in (v.get("refs") or [])) and bid not in beats]
        if scenes:
            sb = _load(os.path.join(d, "storyboard.json")) or _load(os.path.join(d, "film.json")) or {}
            out.append({"kind": "film", "name": s, "title": str(sb.get("title") or s) if isinstance(sb, dict) else s, "where": paths.rel(d),
                        "scenes": sorted(scenes), "what": (("beat " if len(beats) == 1 else "beats ") + ", ".join(map(str, beats)) + " (" + ", ".join(sorted(scenes)) + ")") if beats else ", ".join(sorted(scenes))})
    return out


def plan(slug):
    """What removing the film takes out, and where it is still used. Changes nothing."""
    asked, have = _check(slug), films()
    slug = next((x for x in have if x == asked), None)   # (the library's own name for it, never the one asked with, is a path)
    if slug is None:
        raise Refused(f"no film called {asked} in the library" + (f" (films: {', '.join(have[:12])}{' ...' if len(have) > 12 else ''})" if have else ""))
    head, rows = _tsv(show=True)
    row = next((r for r in rows if r and r[0] == slug), None)
    d = os.path.join(paths.REFS, slug)
    b = _load(os.path.join(d, "breakdown.json"), {}) or {}
    a = _load(os.path.join(d, "analysis.json"), {}) or {}
    scenes = [s for s in b.get("scenes") or [] if isinstance(s, dict) and s.get("id")]
    ids = {s["id"] for s in scenes}
    files = []
    for dp, dn, fn in os.walk(d):
        dn.sort()
        files += [os.path.join(dp, f) for f in sorted(fn)]
    stills = [f for f in files if f.lower().endswith((".jpg", ".jpeg", ".png", ".webp"))]
    notes = [paths.rel(f) for f in files if f.lower().endswith((".md", ".txt"))]
    # the film's own file: taken only from reference/, and only when no other film is made of the same file
    rel = (row[1] if row and len(row) > 1 else "") or str(b.get("file") or "")
    video, keep = None, ""
    if rel:
        try:
            p = paths.resolve(rel)
        except ValueError:
            p, keep = None, f"{rel} is outside the project, so it stays where it is"
        if p:
            ref = os.path.realpath(paths.REFERENCE)
            others = [r[0] for r in rows if r and r[0] != slug and len(r) > 1 and r[1] == rel]
            if not os.path.isfile(p):
                keep = f"{rel} isn't there any more"
            elif not p.startswith(ref + os.sep):
                keep = f"{rel} isn't in {os.path.basename(paths.REFERENCE)}/, so it stays where it is"
            elif others:
                keep = f"{rel} stays: {', '.join(others)} is made of the same file"
            else:
                video = p
    jobs = _jobs(slug)
    busy = [j for j in jobs if j.get("status") in ("queued", "running", "waiting")]
    return {
        "slug": slug, "title": str(b.get("title") or slug), "brand": str(b.get("brand") or ""),
        "duration": b.get("duration") or a.get("duration") or 0,
        "file": paths.rel(video) if video else "", "file_size": _size(video) if video else 0, "file_kept": keep,
        "scenes": len(scenes), "stills": len(stills), "notes": notes, "breakdown": paths.rel(d) if os.path.isdir(d) else "",
        "breakdown_files": len(files), "breakdown_size": sum(_size(f) for f in files),
        "row": bool(row), "jobs": [j["id"] for j in jobs if j not in busy], "busy": [j["id"] for j in busy],
        "index": [x for x in ("library/INDEX.md" if os.path.exists(paths.INDEX_MD) else "",
                              "the app's index" if os.path.exists(paths.LIBRARY_JSON) else "") if x],
        "used": _uses(slug, ids),
    }


def _move(src, home):
    """Move a project file or folder into a removal's folder, under the same project-relative path."""
    dst = os.path.join(home, "files", paths.rel(src))
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    shutil.move(src, dst)
    return paths.rel(src)


def remove(slug, by="someone"):
    """Take the film out of the library (see the module's help). Returns the plan, with `kept` (where it all went) and
    `restore` (the command that puts it back)."""
    p = plan(slug)
    slug = p["slug"]
    if p["busy"]:
        raise Refused(f"{slug} is still being imported (import {', '.join(p['busy'])}): cancel it first "
                      f"({paths.CLI} imports cancel {p['busy'][0]}), then remove it")
    stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
    home = os.path.join(REMOVED, f"{slug}-{stamp}")
    n = 1
    while os.path.exists(home):
        n += 1
        home = os.path.join(REMOVED, f"{slug}-{stamp}-{n}")
    os.makedirs(home)
    head, rows = _tsv()
    row = next((r for r in rows if r and r[0] == slug), None)
    moved = []
    note = {"slug": slug, "title": p["title"], "at": datetime.datetime.now().isoformat(timespec="seconds"), "by": by,
            "row": row, "row_at": rows.index(row) if row else None, "moved": moved, "scenes": p["scenes"],
            "indexed": slug in {f.get("slug") for f in (_load(paths.LIBRARY_JSON, {}) or {}).get("films", []) if isinstance(f, dict)}}
    import importer
    try:
        if p["breakdown"]:
            moved.append(_move(os.path.join(paths.REFS, slug), home))
        if p["file"]:
            moved.append(_move(paths.resolve(p["file"]), home))
        for jid in p["jobs"]:
            if os.path.exists(importer.path(jid)):
                moved.append(_move(importer.path(jid), home))
    finally:   # what was moved is written down even if a move failed half way, so restore can put it back
        with open(os.path.join(home, "removed.json"), "w") as f:
            json.dump(note, f, indent=1, ensure_ascii=False)
    if row:
        _write_tsv(head, [r for r in rows if r is not row])
    import build_library
    build_library.write_indexes()
    return {**p, "kept": paths.rel(home), "restore": f"{paths.CLI} reference restore {slug}"}


def removals(slug=None):
    """What was removed and can be put back, newest first: [{slug, title, at, scenes, kept}]."""
    out = []
    for name in sorted(os.listdir(REMOVED)) if os.path.isdir(REMOVED) else []:
        note = _load(os.path.join(REMOVED, name, "removed.json"))
        if isinstance(note, dict) and SLUG.match(str(note.get("slug") or "")) and (slug is None or note["slug"] == slug):
            out.append({"slug": note["slug"], "title": note.get("title") or note["slug"], "at": note.get("at") or "",
                        "scenes": note.get("scenes") or 0, "kept": paths.rel(os.path.join(REMOVED, name)), "home": os.path.join(REMOVED, name)})
    return sorted(out, key=lambda x: (x["at"], x["kept"]), reverse=True)


def restore(slug):
    """Put the newest removal of the film back where it was. Refused when the library has a film of that name again,
    or something new is where one of its files was."""
    slug = _check(slug)
    gone = removals(slug)
    if not gone:
        raise Refused(f"nothing removed called {slug} to put back (.cache/removed/ has "
                      + (", ".join(sorted({x['slug'] for x in removals()})) or "nothing") + ")")
    home, slug = gone[0]["home"], gone[0]["slug"]   # (the name it was kept under: what is put back is what was taken)
    note = _load(os.path.join(home, "removed.json"), {})
    head, rows = _tsv()
    if any(r and r[0] == slug for r in rows) or os.path.isdir(os.path.join(paths.REFS, slug)):
        raise Refused(f"the library has a film called {slug} again: rename it first ({paths.CLI} reference rename {slug} <new-name>), then restore")
    back = []
    for relp in note.get("moved") or []:
        src = os.path.join(home, "files", relp)
        if not os.path.exists(src):
            continue
        dst = paths.resolve(relp)
        if os.path.exists(dst):
            raise Refused(f"{relp} is there again, so the removed one can't go back: move it aside first")
        back.append((src, dst))
    for src, dst in back:
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        shutil.move(src, dst)
    if note.get("row"):   # back in its old place in the list
        at = note.get("row_at")
        rows.insert(at if isinstance(at, int) and 0 <= at <= len(rows) else len(rows), [str(x) for x in note["row"]])
        _write_tsv(head, rows)
    shutil.rmtree(home, ignore_errors=True)
    import build_library
    build_library.write_indexes()
    return {"slug": slug, "title": note.get("title") or slug, "scenes": note.get("scenes") or 0, "restored": [paths.rel(d) for _, d in back]}


# ---------- the command ----------
def say_plan(p):
    L = [f"Remove {p['title']} ({p['slug']}) from the library:"]
    if p["file"]:
        L.append(f"  the film        {p['file']} ({_mb(p['file_size'])})")
    if p["breakdown"]:
        L.append(f"  {p['scenes']} scene{'s' if p['scenes'] != 1 else ''}".ljust(18) + f"their {p['stills']} still{'s' if p['stills'] != 1 else ''}, the breakdown"
                 + (" and its notes" if p["notes"] else "") + f" ({p['breakdown']}/, {p['breakdown_files']} files, {_mb(p['breakdown_size'])})")
    if p["row"]:
        L.append("  its row         " + paths.rel(paths.REFS_TSV))
    if p["jobs"]:
        L.append(f"  {len(p['jobs'])} import{'s' if len(p['jobs']) != 1 else ''}".ljust(18) + "the finished imports that brought it in (.cache/imports)")
    if p["index"]:
        L.append("  rebuilt         " + " and ".join(p["index"]) + ", without it")
    if p["file_kept"]:
        L.append(f"  (the film's file: {p['file_kept']})")
    if p["busy"]:
        L.append(f"\nIt is still being imported ({', '.join(p['busy'])}): cancel that first with {paths.CLI} imports cancel {p['busy'][0]}.")
    if p["used"]:
        L.append("\nStill used. These are left as they are, and show its scenes as missing until it is put back:")
        for u in p["used"]:
            label = {"board": f"board \"{u['name']}\"", "film": f"film \"{u.get('title') or u['name']}\"", "profile": f"profile \"{u['name']}\""}.get(u["kind"], u["name"])
            L.append(f"  {label}: {u['what']}" + (f" ({u['where']})" if u.get("where") else ""))
    else:
        L.append("\nNo board, film, moment or profile uses its scenes.")
    return "\n".join(L)


def main(a):
    if not a or a[0] in ("-h", "--help", "help") or {"-h", "--help"} & set(a):
        return print(__doc__.strip())
    cmd, rest = a[0], [x for x in a[1:] if not x.startswith("--")]
    flags = {x for x in a[1:] if x.startswith("--")}
    bad = flags - {"--yes", "--dry-run", "-y"}
    if bad:
        sys.exit(f"Spliced: no option called {sorted(bad)[0]} (see {paths.CLI} reference remove --help)")
    if len(rest) != 1:
        sys.exit(f"Spliced: name one film: {paths.CLI} reference {cmd} <film>" + (f" (films: {', '.join(films()[:12])})" if cmd == "remove" and films() else ""))
    try:
        if cmd == "restore":
            r = restore(rest[0])
            return print(f"Put back {r['title']} ({r['slug']}): its {r['scenes']} scene{'s are' if r['scenes'] != 1 else ' is'} in the library again, "
                         "and boards, films and moments that use them find them.")
        p = plan(rest[0])
        print(say_plan(p))
        if "--dry-run" in flags:
            return print(f"\nNothing was removed (--dry-run). Remove it with: {paths.CLI} reference remove {p['slug']}")
        if p["busy"]:
            sys.exit(1)
        if not ({"--yes", "-y"} & flags):
            if not sys.stdin.isatty():
                sys.exit(f"\nNothing was removed. Removing a film is the person's call: run it at your own keyboard, or pass --yes "
                         f"once they have agreed ({paths.CLI} reference remove {p['slug']} --yes).")
            if input(f"\nRemove {p['slug']}? It is kept in .cache/removed/ until you delete it there. [y/N] ").strip().lower() not in ("y", "yes"):
                return print("Left as it is.")
        r = remove(p["slug"], by=paths.env("BY", "command line"))
    except Refused as e:
        sys.exit(f"Spliced: {e}")
    print(f"\nRemoved {r['slug']}: its {r['scenes']} scene{'s are' if r['scenes'] != 1 else ' is'} out of the library.\n"
          f"Kept in {r['kept']}/ until you delete it there. Put it back with: {r['restore']}")


if __name__ == "__main__":
    main(sys.argv[1:])
