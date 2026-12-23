"""Says in one issue that a night's checks of main went red, and closes it when a night is green again.

  RESULTS='<toJSON(needs)>' python3 scripts/night_issue.py     # only .github/workflows/nightly.yml runs it, on its schedule

GitHub itself tells one person about a scheduled run that failed. An issue reaches everyone who watches the repository. It says
which parts failed and links to the run, nothing else. The next red night updates it, with a comment when other parts failed.
"""
import json, os, re, sys, urllib.parse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from chrome_check import github  # noqa: E402 (the one way a script here talks to the GitHub API)

MARKER = "<!-- nightly-check -->"
TITLE = "The nightly checks of main are failing"
# The jobs of nightly.yml, by the names a person sees (tests/test_ci.py holds this to the workflow)
JOBS = {"look": "What to check", "unit": "Unit tests", "browser": "The app in a real browser", "mac-app": "The Mac app"}


def red(needs):
    """The parts that failed, from the workflow's `needs`. One that ran out of time or was ended counts; one that wasn't needed doesn't."""
    fine = {"look": ("success",)}   # (it always has something to say)
    return [name for job, name in JOBS.items() if (needs.get(job) or {}).get("result") not in fine.get(job, ("success", "skipped"))]


def plan(failed, open_issues, run_url):
    """[(method, path, payload)] for the GitHub API. One issue only: the oldest open one that carries the marker."""
    ours = sorted((i for i in open_issues if MARKER in (i.get("body") or "") and "pull_request" not in i), key=lambda i: i["number"])
    at = f"issues/{ours[0]['number']}" if ours else None
    if not failed:
        return [("POST", f"{at}/comments", {"body": f"Green again: {run_url}"}),
                ("PATCH", at, {"state": "closed", "state_reason": "completed"})] if at else []
    parts = "\n".join(f"- {name}" for name in failed)
    body = f"{MARKER}\nWhat failed:\n\n{parts}\n\nThe last run: {run_url}\n\nThe checks run again every night until they pass. This issue then closes itself."
    if not at:
        return [("POST", "issues", {"title": TITLE, "body": body})]
    before = re.findall(r"(?m)^- (.+?)\r?$", ours[0]["body"])
    return [("PATCH", at, {"body": body})] + ([("POST", f"{at}/comments", {"body": f"Now failing:\n\n{parts}\n\n{run_url}"})] if before != failed else [])


def main(env=os.environ, api=github):
    repo, token = env["GITHUB_REPOSITORY"], env["GITHUB_TOKEN"]
    failed = red(json.loads(env["RESULTS"]))
    found = api("GET", "issues?state=open&per_page=100&creator=" + urllib.parse.quote("github-actions[bot]"), None, token, repo) or []
    steps = plan(failed, found, f"{env.get('GITHUB_SERVER_URL', 'https://github.com')}/{repo}/actions/runs/{env['GITHUB_RUN_ID']}")
    for method, path, payload in steps:
        api(method, path, payload, token, repo)
    print(f"failed: {', '.join(failed) or 'nothing'}; issue: " + ("; ".join(f"{m} {p}" for m, p, _ in steps) or "nothing to change"))


if __name__ == "__main__":
    main()
