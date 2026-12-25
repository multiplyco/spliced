"""Share feedback: a report from the app (web/feedback.js) sent to the people who make Spliced, who file it in their
issue tracker (spliced.video's /api/feedback files it in Linear). Every copy sends it the same way.

GET /api/feedback says what goes with a report beyond the page's own details: how this copy was installed, and what
an installed plug-in says about who sends it (plugins.feedback(): a Spliced Pro account, say), so the sheet shows it
before anything goes. POST /api/feedback takes what the sheet showed, cuts each part to a size, adds those same lines,
and sends it to URL. Nothing goes unless the person pressed Send. SPLICED_FEEDBACK_URL points it at a stand-in.
Standard library only."""
import json, re, urllib.error, urllib.request

import paths, plugins

URL = paths.env("FEEDBACK_URL") or "https://spliced.video/api/feedback"
LIMITS = {"text": 20_000, "title": 200, "where": 500, "detail": 2_000, "error": 500, "log": 30_000}
MAX_SHOT = 3_000_000   # a data URL; the Mac app sends a JPEG of a few hundred KB
TIMEOUT = 45   # seconds where reports go may take to answer (the page gives up on this server after 90: web/feedback.js)
EMAIL = re.compile(r"^[^\s@<>]{1,64}@[^\s@<>]{1,190}\.[A-Za-z]{2,24}\Z")


def _s(v, n):
    return str(v if v is not None else "")[:n]


def about():
    """What goes with every report from this copy: {"details": {label: value}, "from": an address or ""}."""
    try:
        import updates
        installed = updates.kind()
    except Exception:   # (a copy that can't tell: left out)
        installed = ""
    extra = plugins.feedback()
    details = {"Installed": installed} if installed else {}
    details.update(extra.get("details") or {})
    return {"details": {_s(k, 60): _s(v, LIMITS["detail"]) for k, v in details.items() if v}, "from": extra.get("from") or "",
            "to": re.sub(r"^https?://([^/]+).*$", r"\1", URL)}


def report(body):
    """The page's body as it goes: known fields only, each cut to its size, with this copy's lines. None without words."""
    b = body if isinstance(body, dict) else {}
    text = _s(b.get("text"), LIMITS["text"]).strip()
    if not text:
        return None
    details, logs, errors, shot = b.get("details"), b.get("logs"), b.get("errors"), b.get("screenshot")
    ours = about()
    d = {_s(k, 60): _s(v, LIMITS["detail"]) for k, v in list(details.items())[:30]} if isinstance(details, dict) else {}
    d.update(ours["details"])
    email = _s(b.get("email"), 254).strip() or ours["from"]
    return {
        "title": _s(b.get("title"), LIMITS["title"]).strip() or text.split("\n")[0][:80],
        "text": text,
        "email": email if EMAIL.match(email) else "",
        "where": _s(b.get("where"), LIMITS["where"]),
        "details": d,
        "errors": [_s(e, LIMITS["error"]) for e in errors[:20]] if isinstance(errors, list) else [],
        "logs": {_s(k, 60): _s(v, LIMITS["log"] * 2)[-LIMITS["log"]:] for k, v in list(logs.items())[:4]} if isinstance(logs, dict) else {},
        "screenshot": shot if isinstance(shot, str) and re.match(r"^data:image/(jpeg|png);base64,", shot) and len(shot) <= MAX_SHOT else None,
    }


def send(body):
    """(status, answer) for the page: {"ok": True, "message"} once it is filed, or {"error": a sentence}."""
    r = report(body)
    if r is None:
        return 400, {"error": "Write what happened first"}
    req = urllib.request.Request(URL, data=json.dumps(r).encode(), method="POST", headers={
        "Content-Type": "application/json", "Accept": "application/json", "User-Agent": f"spliced/{paths.VERSION}"})
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:
            status, raw = resp.status, resp.read()
    except urllib.error.HTTPError as e:
        status, raw = e.code, e.read()
    except (urllib.error.URLError, OSError) as e:
        if isinstance(e, TimeoutError) or isinstance(getattr(e, "reason", None), TimeoutError):
            return 504, {"error": "It took too long to send. Send it again in a moment, or copy it instead"}
        return 502, {"error": "It couldn't be sent: this Mac seems to be offline. Copy it instead, or send it again later"}
    try:
        answer = json.loads(raw or b"{}")
    except ValueError:
        answer = {}
    if 200 <= status < 300 and answer.get("ok", True):
        return 200, {"ok": True, "message": answer.get("message") or "Sent. Thank you"}
    return 502, {"error": answer.get("error") or answer.get("message") or f"It didn't go through ({status}). Send it again in a moment"}
