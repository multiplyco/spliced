"""Says in one issue that main's scheduled checks went red, and closes it when they are all green again.

  RESULTS='<toJSON(needs)>' python3 scripts/night_issue.py     # only the scheduled runs of the workflows in JOBS run it

GitHub itself tells one person about a scheduled run that failed. An issue reaches everyone who watches the repository. It says
which parts failed and links to the run, nothing else. Each workflow has a part of its own in it (`<!-- part <workflow> -->`) and
changes only that one, so a green night doesn't close what a scan has to say. A comment says when other parts failed than before.
"""
import json, os, re, sys, urllib.parse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from chrome_check import github  # noqa: E402 (the one way a script here talks to the GitHub API)

MARKER = "<!-- nightly-check -->"
TITLE = "The scheduled checks of main are failing"
# The jobs of each workflow, by the names a person sees (tests/test_ci.py holds this to the workflows)
JOBS = {
    "nightly": {"look": "What to check", "unit": "Unit tests", "browser": "The app in a real browser", "mac-app": "The Mac app"},
    "codeql": {"analyze": "Analyze (Python, JavaScript or the workflows)"},
    "codeql swift": {"look": "Whether mac/ changed", "analyze": "Analyze (swift)"},
}


def red(workflow, needs):
    """The parts that failed, from the workflow's `needs`. One that ran out of time or was ended counts; one that wasn't needed doesn't."""
    first = next(iter(JOBS[workflow]))   # (it always has something to say)
    return [name for job, name in JOBS[workflow].items() if (needs.get(job) or {}).get("result") not in (("success",) if job == first else ("success", "skipped"))]


def parts(body):
    """{workflow: what its part of the issue says}. A body with no parts in it (somebody rewrote it) is kept as the nightly's."""
    body = (body or "").replace("\r\n", "\n")
    found = {k: v.strip() for k, v in re.findall(r"(?s)<!-- part (.+?) -->\n(.*?)<!-- end -->", body)}
    return found or {"nightly": body.replace(MARKER, "").strip()}


def written(said):
    return f"{MARKER}\n" + "".join(f"<!-- part {k} -->\n{said[k]}\n<!-- end -->\n\n" for k in JOBS if k in said) + \
        "Each check runs again on its schedule until it passes. This issue closes itself when they all do."


def plan(workflow, failed, open_issues, run_url):
    """[(method, path, payload)] for the GitHub API. One issue only: the oldest open one that carries the marker."""
    ours = sorted((i for i in open_issues if MARKER in (i.get("body") or "") and "pull_request" not in i), key=lambda i: i["number"])
    at = f"issues/{ours[0]['number']}" if ours else None
    said = parts(ours[0]["body"]) if ours else {}
    before = said.pop(workflow, None)
    names = "\n".join(f"- {name}" for name in failed)
    if failed:
        said[workflow] = f"What failed in **{workflow}**:\n\n{names}\n\nThe last run: {run_url}"
        if not at:
            return [("POST", "issues", {"title": TITLE, "body": written(said)})]
        same = before is not None and re.findall(r"(?m)^- (.+)$", before) == failed
        return [("PATCH", at, {"body": written(said)})] + ([] if same else [("POST", f"{at}/comments", {"body": f"Now failing in {workflow}:\n\n{names}\n\n{run_url}"})])
    if before is None:
        return []
    green = ("POST", f"{at}/comments", {"body": f"Green again: {workflow}, {run_url}"})
    return [green, ("PATCH", at, {"body": written(said)} if said else {"state": "closed", "state_reason": "completed"})]


def main(env=os.environ, api=github):
    repo, token, workflow = env["GITHUB_REPOSITORY"], env["GITHUB_TOKEN"], env["GITHUB_WORKFLOW"]
    failed = red(workflow, json.loads(env["RESULTS"]))
    found = api("GET", "issues?state=open&per_page=100&creator=" + urllib.parse.quote("github-actions[bot]"), None, token, repo) or []
    steps = plan(workflow, failed, found, f"{env.get('GITHUB_SERVER_URL', 'https://github.com')}/{repo}/actions/runs/{env['GITHUB_RUN_ID']}")
    for method, path, payload in steps:
        api(method, path, payload, token, repo)
    print(f"failed: {', '.join(failed) or 'nothing'}; issue: " + ("; ".join(f"{m} {p}" for m, p, _ in steps) or "nothing to change"))


if __name__ == "__main__":
    main()
