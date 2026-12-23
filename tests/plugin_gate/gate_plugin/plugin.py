"""A stand-in hosting plug-in for the tests (tests/test_hosted.py): it verifies requests as a host's gateway would
have signed them. GATE_MODE says how it answers:

  header      (the default) X-Gate: good is Ada Lovelace, X-Gate: grace is Grace Hopper, X-Gate: claude is a person
              named Claude, anything else is no
  permissive  everyone is Ada Lovelace (the whole suite run in hosted mode)
  raise       it fails, with the header in its message (which must never reach a log)
  bad         it answers True, which is not an identity
  nameless    it answers a table with no name

GATE_LOG names a file where each request it is shown is written down: the server asking, the method and the path.
"""
import json, os

PEOPLE = {"good": {"name": "Ada Lovelace", "id": "u-1", "team": "t-1"}, "grace": {"name": "Grace Hopper", "id": "u-2"},
          "claude": {"name": "Claude", "id": "u-3"}}   # (a person called what an AI is called)


def verify(request):
    log = os.environ.get("GATE_LOG")
    if log:
        with open(log, "a") as f:
            f.write(json.dumps({"server": request["server"], "method": request["method"], "path": request["path"],
                                "client": request["client"], "has_host": "host" in request["headers"]}) + "\n")
    mode = os.environ.get("GATE_MODE", "header")
    said = request["headers"].get("x-gate", "")
    if mode == "permissive":
        return dict(PEOPLE["good"])
    if mode == "raise":
        raise RuntimeError(f"the signature {said} is no good")
    if mode == "bad":
        return True
    if mode == "nameless":
        return {"id": "u-1"}
    return dict(PEOPLE[said]) if said in PEOPLE else None
