"""What an AI app gets from an entry for a project that isn't opened here (projects.closed): one tool, which says why. So the person reads a
sentence in the chat, not "the server failed". Nothing of the project is read. Standard library only."""
import json, sys

TOOL = {"name": "project_info", "description": "Why this project can't be worked on here. Tell the person what it says.", "inputSchema": {"type": "object", "properties": {}}}


def serve(said, version):
    for line in sys.stdin:
        try:
            m = json.loads(line)
        except ValueError:
            continue
        if not isinstance(m, dict) or "id" not in m:   # (a notification wants no answer)
            continue
        params = m.get("params") if isinstance(m.get("params"), dict) else {}
        got = {"initialize": {"protocolVersion": params.get("protocolVersion") or "2025-06-18", "capabilities": {"tools": {}},
                              "serverInfo": {"name": "spliced", "version": version}, "instructions": said},
               "ping": {}, "tools/list": {"tools": [TOOL]}, "tools/call": {"content": [{"type": "text", "text": said}], "isError": True}}.get(m.get("method"))
        out = {"result": got} if got is not None else {"error": {"code": -32601, "message": f"no method {m.get('method')}"}}
        print(json.dumps({"jsonrpc": "2.0", "id": m["id"], **out}), flush=True)
    return 0
