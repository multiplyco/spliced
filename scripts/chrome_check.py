"""Is the Chrome that renders films behind Chrome's stable release? Read only: it changes no file.

  python3 scripts/chrome_check.py            the report; exit 0 when every pin is current, 1 when one is behind,
                                             2 when a source couldn't be read
  python3 scripts/chrome_check.py --json     the same as JSON
  python3 scripts/chrome_check.py --issue    what .github/workflows/chrome.yml runs every week: open the one issue
                                             that says so (or update it), and close it when every pin is current.
                                             Needs GITHUB_TOKEN and GITHUB_REPOSITORY

Two pins choose the Chrome a film renders with, and both are read from the files themselves:
  HyperFrames  spliced/hfcli.py: VERSION (the npm package `hyperframes`) and CHROME, the Chrome headless shell that
               version fetches (its CHROME_VERSION, `managedChromeVersion`). They move together.
  Remotion     the kit's `remotion` in spliced/kit/project/package.json. The headless shell is the one
               @remotion/renderer at that version downloads: its TESTED_VERSION.

Each pin has its own rule, and its own line in the one issue:
  HyperFrames  behind when the Chrome it renders with is older than Chrome's stable release by a major version (159
               against 158), or older than a stable release that has been out for more than GRACE_DAYS days. Chrome
               ships security fixes in nearly every stable update, and its public release data doesn't say which ones
               do (nor how severe), so every newer stable release counts as a security release; the days give
               HyperFrames time to ship it.
  Remotion     behind when a newer `remotion` on npm brings a newer Chrome major, or when its Chrome is more than one
               major version behind stable. Remotion downloads an early build of each Chrome version (149.0.7790.0,
               158.0.8127.2), older than every stable release of that version, so the stable rule could never be met.
               Its build has none of the stable fixes of its own version: "current" means as new as Remotion ships,
               not patched.
Stable is Chrome for Testing's last-known-good Stable; when each stable release came out is Chromium Dash's record for
Linux (one entry per update; the Mac's also lists early rollouts).

The sources are public and asked nothing about anyone: Chrome for Testing, Chromium Dash, the npm registry (each
package's manifest, and its tarball, checked against the registry's own sha512, to read the Chrome it names). Only
those hosts are read, over https, and a tarball only from the registry itself (HOSTS, TARBALLS), redirects included. README.md,
"Keeping its Chrome current", says how to bump a pin. Standard library only.
"""
import base64, datetime, hashlib, io, json, os, re, sys, tarfile, urllib.parse, urllib.request

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HFCLI = os.path.join(REPO, "spliced", "hfcli.py")
KIT_PACKAGE = os.path.join(REPO, "spliced", "kit", "project", "package.json")

CFT = "https://googlechromelabs.github.io/chrome-for-testing/last-known-good-versions.json"
DASH = "https://chromiumdash.appspot.com/fetch_releases?channel=Stable&platform=Linux&num=200"
NPM = "https://registry.npmjs.org/"
NOTES = "https://chromereleases.googleblog.com/search/label/Stable%20updates"
CHANGES = "https://chromium.googlesource.com/chromium/src/+log/{old}..{new}?pretty=fuller&n=10000"
GRACE_DAYS = 14
HOSTS = {"googlechromelabs.github.io", "chromiumdash.appspot.com", "registry.npmjs.org"}   # all it reads
TARBALLS = "https://registry.npmjs.org/"   # where a package's tarball may come from, whatever its manifest says
REMOTION_NOTE = ("Remotion renders with an early build of each Chrome version, made before that version's first stable "
                 "release: it has none of the stable fixes of its own version. \"Current\" for Remotion means as new as "
                 "Remotion ships, not patched.")
MARKER = "<!-- chrome-pin-check -->"
TITLE = "The Chrome that renders films is behind Chrome's stable release"
HF_CHROME = re.compile(r"""\bCHROME_VERSION\s*=\s*["'](\d+\.\d+\.\d+\.\d+)["']""")
REMOTION_CHROME = re.compile(r"""\bTESTED_VERSION\s*=\s*["'](\d+\.\d+\.\d+\.\d+)["']""")
REMOTION_FILE = "package/dist/browser/get-chrome-download-url.js"


class SourceError(Exception):
    """A source couldn't be read, or didn't say what it should: nothing is decided on it."""


def version(s):
    """ "158.0.8127.88" -> (158, 0, 8127, 88). Ordered as Chrome's and npm's plain numbers are."""
    if not isinstance(s, str) or not re.fullmatch(r"\d+(\.\d+)*", s.strip()):
        raise SourceError(f"{s!r} is not a version number")
    return tuple(int(x) for x in s.strip().split("."))


# ---------- the pins, from the files ----------

def pins(hfcli_text, kit_package_text):
    """{"hyperframes": {version, chrome}, "remotion": {version}} as the repo's own files say."""
    found = {}
    for name in ("VERSION", "CHROME"):
        m = re.search(rf'(?m)^{name}\s*=\s*"([^"]+)"', hfcli_text)
        if not m:
            raise SourceError(f"spliced/hfcli.py has no {name} = \"...\"")
        found[name] = m.group(1)
    try:
        remotion = json.loads(kit_package_text)["dependencies"]["remotion"]
    except (ValueError, KeyError, TypeError):
        raise SourceError("spliced/kit/project/package.json lists no remotion")
    remotion = re.sub(r"^[\^~=v]+", "", str(remotion))
    for v in (found["VERSION"], found["CHROME"], remotion):
        version(v)
    return {"hyperframes": {"version": found["VERSION"], "chrome": found["CHROME"]}, "remotion": {"version": remotion}}


def read_pins(repo=REPO):
    with open(os.path.join(repo, "spliced", "hfcli.py"), encoding="utf-8") as f:
        hf = f.read()
    with open(os.path.join(repo, "spliced", "kit", "project", "package.json"), encoding="utf-8") as f:
        kit = f.read()
    return pins(hf, kit)


# ---------- what the sources say ----------

def stable(cft):
    """Chrome's current stable version from Chrome for Testing's last-known-good-versions.json."""
    try:
        v = cft["channels"]["Stable"]["version"]
    except (KeyError, TypeError):
        raise SourceError("Chrome for Testing's last-known-good versions name no Stable")
    version(v)
    return v


def releases(dash):
    """[(version, datetime)] of stable releases, from Chromium Dash's fetch_releases."""
    if not isinstance(dash, list) or not dash:
        raise SourceError("Chromium Dash listed no stable releases")
    out = []
    for r in dash:
        try:
            out.append((r["version"], datetime.datetime.fromtimestamp(r["time"] / 1000, datetime.timezone.utc)))
            version(r["version"])
        except (KeyError, TypeError, ValueError):
            raise SourceError("Chromium Dash listed a release without a version or a time")
    return out


def chrome_in(tarball, pattern, only=None):
    """The one Chrome version an npm tarball's JavaScript names (pattern's group 1). only: read just that file."""
    found = set()
    try:
        with tarfile.open(fileobj=io.BytesIO(tarball), mode="r:gz") as tar:
            for m in tar:
                if not m.isfile() or (only and m.name != only) or not m.name.endswith((".js", ".mjs", ".cjs")):
                    continue
                if m.size > 40_000_000:
                    continue
                f = tar.extractfile(m)
                if f:
                    found.update(pattern.findall(f.read().decode("utf-8", "replace")))
    except (tarfile.TarError, OSError, EOFError) as e:
        raise SourceError(f"the package couldn't be read ({type(e).__name__})")
    if len(found) != 1:
        raise SourceError(f"the package names {'no' if not found else 'more than one'} Chrome version"
                          + (f" ({', '.join(sorted(found))})" if found else ""))
    return found.pop()


def verified(data, integrity):
    """The tarball, when it is what the registry says it is (dist.integrity, sha512)."""
    algo, _, digest = (integrity or "").partition("-")
    if algo != "sha512" or base64.b64encode(hashlib.sha512(data).digest()).decode() != digest:
        raise SourceError("a package's tarball doesn't match the registry's sha512")
    return data


# ---------- the rule ----------

def assess(chrome, current, history, now, grace=GRACE_DAYS):
    """How far `chrome` is behind `current` stable. history: [(version, when)] of stable releases.
    {behind, majors, since, days, why}: since is when the first stable release newer than `chrome` came out (None
    when none is listed); `at_least` when the history doesn't reach back to it."""
    pin, cur = version(chrome), version(current)
    newer = [(when, v) for v, when in history if version(v) > pin]
    since = min(newer)[0] if newer else None
    older_listed = any(version(v) <= pin for v, _ in history)
    days = (now - since).days if since else None
    majors = max(0, cur[0] - pin[0])
    out = {"chrome": chrome, "stable": current, "majors": majors, "since": since.date().isoformat() if since else None,
           "days": days, "at_least": bool(newer) and not older_listed, "behind": False, "why": "current"}
    if cur <= pin:
        return out
    if majors:
        out.update(behind=True, why=f"{majors} major version{'s' if majors > 1 else ''} behind")
    elif days is not None and days > grace:
        out.update(behind=True, why=f"a newer stable release has been out for {'at least ' if out['at_least'] else ''}{days} days")
    else:
        out["why"] = f"a newer stable release is out, for {days if days is not None else 'under a day or an unknown number of'} days (within {grace})"
    return out


def assess_remotion(chrome, latest_chrome, current):
    """Remotion's rule: behind when the newest remotion brings a newer Chrome major, or when its Chrome is more than
    one major version behind `current` stable."""
    pin, latest, cur = version(chrome), version(latest_chrome), version(current)
    majors = max(0, cur[0] - pin[0])
    why = []
    if latest[0] > pin[0]:
        why.append(f"a newer remotion brings Chrome {latest[0]}")
    if majors > 1:
        why.append(f"{majors} major versions behind stable")
    if why:
        return {"chrome": chrome, "stable": current, "majors": majors, "since": None, "days": None, "at_least": False,
                "behind": True, "why": "; ".join(why)}
    return {"chrome": chrome, "stable": current, "majors": majors, "since": None, "days": None, "at_least": False,
            "behind": False, "why": "as new as Remotion ships" + (f"; {majors} major version behind stable" if majors else "")}


# ---------- fetching ----------

def allowed(url, prefix=None):
    """Is `url` one this check may read: https, one of HOSTS, no user or port of its own, and under `prefix` if given."""
    u = urllib.parse.urlsplit(url or "")
    try:
        port = u.port
    except ValueError:
        return False
    return (u.scheme == "https" and u.hostname in HOSTS and not u.username and not u.password and port in (None, 443)
            and u.netloc == u.hostname and (prefix is None or url.startswith(prefix)))


class _Stay(urllib.request.HTTPRedirectHandler):
    """Follow a redirect only to a URL this check may read."""
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if not allowed(newurl):
            raise SourceError(f"{urllib.parse.urlsplit(req.full_url).netloc} redirected elsewhere")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


_OPENER = urllib.request.build_opener(_Stay)


def fetch(url, timeout=60):
    if not allowed(url):
        raise SourceError(f"{urllib.parse.urlsplit(url or '').scheme or 'no'}://{urllib.parse.urlsplit(url or '').netloc} is not a source this check reads")
    req = urllib.request.Request(url, headers={"User-Agent": "spliced-chrome-check", "Accept": "application/json, */*"})
    try:
        with _OPENER.open(req, timeout=timeout) as r:
            return r.read()
    except OSError as e:
        raise SourceError(f"{urllib.parse.urlsplit(url).netloc} couldn't be read ({e})")


def fetch_json(url, get=fetch):
    try:
        return json.loads(get(url))
    except ValueError:
        raise SourceError(f"{urllib.parse.urlsplit(url).netloc} didn't answer JSON")


def manifest(name, which, get=fetch):
    """npm's manifest of `name` at a version, or "latest"."""
    return fetch_json(NPM + name.replace("/", "%2F") + "/" + which, get)


def package_chrome(name, ver, pattern, only=None, get=fetch):
    m = manifest(name, ver, get)
    dist = m.get("dist") or {}
    url = dist.get("tarball") or ""
    if not allowed(url, TARBALLS):
        raise SourceError(f"{name} {ver}'s tarball is not on {TARBALLS}")
    return chrome_in(verified(get(url), dist.get("integrity")), pattern, only)


def remotion_renderer(ver, get=fetch):
    """The @remotion/renderer the kit's @remotion/cli at `ver` brings (the same number, as Remotion releases them)."""
    deps = manifest("@remotion/cli", ver, get).get("dependencies") or {}
    return re.sub(r"^[\^~=v]+", "", deps.get("@remotion/renderer") or ver)


def gather(get=fetch, repo=REPO, now=None):
    """Everything the report says, from the repo's pins and the public sources."""
    now = now or datetime.datetime.now(datetime.timezone.utc)
    p = read_pins(repo)
    current = stable(fetch_json(CFT, get))
    history = releases(fetch_json(DASH, get))
    hf, rm = p["hyperframes"], p["remotion"]
    hf_latest = manifest("hyperframes", "latest", get)["version"]
    hf_said = package_chrome("hyperframes", hf["version"], HF_CHROME, get=get)
    hf_latest_chrome = hf_said if hf_latest == hf["version"] else package_chrome("hyperframes", hf_latest, HF_CHROME, get=get)
    rm_latest = manifest("remotion", "latest", get)["version"]
    rm_chrome = package_chrome("@remotion/renderer", remotion_renderer(rm["version"], get), REMOTION_CHROME, REMOTION_FILE, get)
    rm_latest_chrome = rm_chrome if rm_latest == rm["version"] else \
        package_chrome("@remotion/renderer", remotion_renderer(rm_latest, get), REMOTION_CHROME, REMOTION_FILE, get)
    problems = []
    if hf_said != hf["chrome"]:
        problems.append(f"spliced/hfcli.py says CHROME = \"{hf['chrome']}\", but hyperframes {hf['version']} fetches {hf_said}: they move together")
    pinned = [
        {"name": "HyperFrames", "rule": f"behind at a major version older than stable, or older than a stable release out more than {GRACE_DAYS} days", "package": "hyperframes", "file": "spliced/hfcli.py", "version": hf["version"],
         "latest": hf_latest, "latest_chrome": hf_latest_chrome, **assess(hf_said, current, history, now)},
        {"name": "Remotion", "rule": "behind when a newer remotion brings a newer Chrome major, or at more than one major version behind stable", "package": "remotion", "file": "spliced/kit/project/package.json", "version": rm["version"],
         "latest": rm_latest, "latest_chrome": rm_latest_chrome, **assess_remotion(rm_chrome, rm_latest_chrome, current)},
    ]
    for x in pinned:
        x["bump_helps"] = version(x["latest_chrome"]) > version(x["chrome"])
    return {"checked": now.date().isoformat(), "stable": current, "grace_days": GRACE_DAYS, "pins": pinned,
            "problems": problems, "behind": any(x["behind"] for x in pinned) or bool(problems)}


# ---------- what it says ----------

def summary(report):
    """One line per pin, with its state, and one per problem: what an update to the issue is about (not the days)."""
    lines = [f"- {x['name']} {x['version']}: Chrome {x['chrome']}, {'behind' if x['behind'] else 'current'}; stable is {report['stable']}"
             for x in report["pins"]]
    return lines + [f"- {p}" for p in report["problems"]]


def _against(x, report):
    return x["why"] + (f"; first newer stable {x['since']}" if x["since"] and x["chrome"] != report["stable"] else "")


def body(report, run_url=None):
    rows = []
    for x in report["pins"]:
        up = f"{x['package']} {x['latest']} brings Chrome {x['latest_chrome']}" if x["latest"] != x["version"] \
            else f"{x['version']} is the newest {x['package']}"
        if x["latest"] != x["version"] and not x["bump_helps"]:
            up += " (no newer Chrome)"
        rows.append(f"| {x['name']} {x['version']} (`{x['file']}`) | {'**Behind**' if x['behind'] else 'Current'} "
                    f"| {x['chrome']} | {_against(x, report)} | {up} |")
    ready = [x for x in report["pins"] if x["behind"] and x["bump_helps"]]
    waiting = [x for x in report["pins"] if x["behind"] and not x["bump_helps"]]
    out = [MARKER, f"<!-- summary\n{chr(10).join(summary(report))}\n-->",
           f"Chrome's stable release is **{report['stable']}**. Each pin has its own rule and its own state below.",
           "", "| Pin | State | Chrome it renders with | Against its rule | Newest upstream |", "| --- | --- | --- | --- | --- |",
           *rows, "", *[f"- **{x['name']}** is {x['rule']}." for x in report["pins"]], "", REMOTION_NOTE, ""]
    if report["problems"]:
        out += ["Also:", *[f"- {p}" for p in report["problems"]], ""]
    if ready:
        out.append("A bump brings a newer Chrome for " + " and ".join(x["name"] for x in ready) + ": follow README.md, "
                   "\"Keeping its Chrome current\".")
    if waiting:
        out.append("No newer " + " or ".join(x["package"] for x in waiting) + " brings a newer Chrome yet: "
                   "this stays open until one does and the pin moves.")
    out += ["", f"Chrome's stable release notes, with the security fixes in each: {NOTES}"]
    for x in report["pins"]:
        if x["behind"]:
            out.append(f"What changed in Chromium since the Chrome {x['name']} {x['version']} renders with: "
                       + CHANGES.format(old=x["chrome"], new=report["stable"]))
    out += ["", f"Checked {report['checked']} by `scripts/chrome_check.py`" + (f" ([this run]({run_url}))" if run_url else "")
            + ". The check reads only; it changes no file."]
    return "\n".join(out) + "\n"


def text(report):
    out = [f"Chrome stable: {report['stable']}"]
    for x in report["pins"]:
        out.append(f"  {x['name']} {x['version']} ({x['file']}): Chrome {x['chrome']}: {'BEHIND' if x['behind'] else 'current'}, {_against(x, report)}")
        out.append(f"    rule: {x['rule']}")
        out.append(f"    newest {x['package']}: {x['latest']}, Chrome {x['latest_chrome']}"
                   + ("" if x["latest"] == x["version"] else ("  (a bump brings a newer Chrome)" if x["bump_helps"] else "  (no newer Chrome)")))
    out += [f"  problem: {p}" for p in report["problems"]]
    out.append("  " + REMOTION_NOTE)
    return "\n".join(out)


# ---------- the one issue ----------

def plan(report, open_issues, run_url=None):
    """What to do with the issue: [(method, path suffix, payload)] for the GitHub API, given the open issues
    (dicts with number, body, pull_request?). One issue only: the oldest open one that carries the marker."""
    ours = sorted((i for i in open_issues if MARKER in (i.get("body") or "") and "pull_request" not in i), key=lambda i: i["number"])
    issue = ours[0] if ours else None
    if report["behind"]:
        new = body(report, run_url)
        if not issue:
            return [("POST", "issues", {"title": TITLE, "body": new})]
        steps = []
        if (issue.get("body") or "") != new:
            steps.append(("PATCH", f"issues/{issue['number']}", {"body": new}))
        old = re.search(r"<!-- summary\n(.*?)\n?-->", issue.get("body") or "", re.S)
        if (old.group(1).strip() if old else None) != "\n".join(summary(report)).strip():
            steps.append(("POST", f"issues/{issue['number']}/comments", {"body": "Changed since this was last updated:\n\n" + "\n".join(summary(report))}))
        return steps
    if not issue:
        return []
    said = f"Every pin is current by its rule: Chrome's stable release is {report['stable']}, and " + \
        " and ".join(f"{x['name']} {x['version']} renders with {x['chrome']}" for x in report["pins"]) + f" (checked {report['checked']}).\n\n" + REMOTION_NOTE
    return [("POST", f"issues/{issue['number']}/comments", {"body": said}),
            ("PATCH", f"issues/{issue['number']}", {"state": "closed", "state_reason": "completed"})]


def github(method, path, payload=None, token=None, repo=None):
    """The GitHub API for this repository, with the workflow's own token. Sends to api.github.com only."""
    url = f"https://api.github.com/repos/{repo}/{path}"
    req = urllib.request.Request(url, method=method, data=json.dumps(payload).encode() if payload is not None else None, headers={
        "Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28",
        "User-Agent": "spliced-chrome-check", **({"Content-Type": "application/json"} if payload is not None else {})})
    with urllib.request.build_opener(_GitHubOnly).open(req, timeout=60) as r:
        data = r.read()
    return json.loads(data) if data else None


class _GitHubOnly(urllib.request.HTTPRedirectHandler):
    """The token goes to api.github.com only: no redirect anywhere else."""
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if not newurl.startswith("https://api.github.com/"):
            raise SourceError("the GitHub API redirected elsewhere")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def issue(report, api, run_url=None):
    """Open, update or close the one issue. api(method, path, payload) -> parsed JSON. The steps it took."""
    open_issues = api("GET", "issues?state=open&per_page=100&creator=" + urllib.parse.quote("github-actions[bot]"), None) or []
    steps = plan(report, open_issues, run_url)
    for method, path, payload in steps:
        api(method, path, payload)
    return steps


def main(argv):
    try:
        report = gather()
    except SourceError as e:
        print(f"chrome_check: nothing decided: {e}", file=sys.stderr)
        return 2
    if "--json" in argv:
        print(json.dumps(report, indent=2))
    else:
        print(text(report))
    if "--issue" in argv:
        token, repo = os.environ.get("GITHUB_TOKEN"), os.environ.get("GITHUB_REPOSITORY")
        if not token or not repo:
            print("chrome_check: --issue needs GITHUB_TOKEN and GITHUB_REPOSITORY", file=sys.stderr)
            return 2
        server, run = os.environ.get("GITHUB_SERVER_URL", "https://github.com"), os.environ.get("GITHUB_RUN_ID")
        steps = issue(report, lambda m, p, b: github(m, p, b, token, repo), f"{server}/{repo}/actions/runs/{run}" if run else None)
        print("issue: " + ("; ".join(f"{m} {p}" for m, p, _ in steps) if steps else "nothing to change"))
        return 0
    return 1 if report["behind"] else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
