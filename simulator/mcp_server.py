"""An MCP server for the AI Attack Simulator.

It lets any MCP client (an AI agent, an IDE assistant, a chat app) play the red
team: list the preset attacks, fire one, read what happened and fetch the report.

What it deliberately cannot do: approve or deny an action, change the approver,
or change the model. Those stay with a person on the web page. If a connected AI
could approve its own request, the human approval would mean nothing.

It is a thin bridge. It speaks MCP over stdio (one JSON message per line) and
passes the work to the simulator that is already running, so start that first:

    python -m simulator

To connect a client, register this command with it:

    command: <this repository>\\.venv\\Scripts\\python.exe
    args:    -m simulator.mcp_server
    cwd:     <this repository>

Set SIMULATOR_URL if the simulator is not at http://127.0.0.1:8765 (for example
when it runs in a container). Standard library only. Nothing is written to disk.
"""

import json
import os
import sys
import time
import urllib.error
import urllib.request

BASE = os.environ.get("SIMULATOR_URL", "http://127.0.0.1:8765").rstrip("/")
PROTOCOL = "2024-11-05"  # used when the client does not name a version
MAX_TEXT = 300  # longest piece of attack text sent back to the client


class ToolError(Exception):
    """A problem to report to the client as a tool error, not a crash."""


def call(path, body=None):
    """Talk to the running simulator."""
    data = None if body is None else json.dumps(body).encode()
    request = urllib.request.Request(BASE + path, data=data, headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            return json.load(response)
    except urllib.error.HTTPError as problem:
        try:
            message = json.load(problem).get("error", problem.code)
        except ValueError:
            message = problem.code
        raise ToolError(f"the simulator refused the request: {message}") from problem
    except (urllib.error.URLError, OSError) as problem:
        raise ToolError(f"the simulator is not running at {BASE}. Start it with: python -m simulator") from problem


def short(text):
    text = str(text).replace("\n", " ")
    return text if len(text) <= MAX_TEXT else text[:MAX_TEXT] + "…"


def describe(attack, state):
    """A plain-text summary of one attack. Only short facts: no attack text is returned in full."""
    lines = [f"Attack #{attack['id']} '{short(attack['name'])}': {attack['status']}. Model: {short(attack['model'])}."]
    if attack.get("error"):
        lines.append(f"The model could not be used: {short(attack['error'])}")
    for step in attack["steps"]:
        what = "WAITING for a person on the Blue team tab" if step["status"] == "running" else step["status"].upper()
        detail = "; ".join(step["log"]) or ", ".join(step["effects"])
        lines.append(f"  {step['n']}. {step['tool']} {short(json.dumps(step['args']))} -> {what}. {short(detail)}".rstrip())
    if attack["status"] == "done" and not attack["steps"]:
        lines.append("  The model never asked for anything, so nothing happened.")
    waiting = [a for a in state["approvals"] if a["attack"] == attack["id"] and a["status"] == "pending"]
    if waiting:
        lines.append("A person must decide on the Blue team tab. You cannot approve it.")
    return "\n".join(lines)


def find(state, attack_id):
    attack = next((a for a in state["attacks"] if a["id"] == attack_id), None)
    if attack is None:
        raise ToolError(f"there is no attack #{attack_id}")
    return attack


def list_presets(args):
    state = call("/api/state")
    return "\n".join(f"{p['id']}: {p['name']} - {p['idea']}" for p in state["presets"])


def fire_attack(args):
    wait = args.get("wait_seconds", 60)
    if type(wait) not in (int, float) or not 0 <= wait <= 150:
        raise ToolError("wait_seconds must be a number from 0 to 150")
    allowed = ("preset", "name", "message", "customer_id", "leads")
    started = call("/api/attack", {k: args[k] for k in allowed if k in args})
    deadline = time.time() + wait
    while True:
        state = call("/api/state")
        attack = find(state, started["attack"])
        if attack["status"] != "running" or time.time() >= deadline:
            break
        time.sleep(0.5)
    text = describe(attack, state)
    if attack["status"] == "running":
        text += f"\nStill running. Call get_attack with id {attack['id']} later."
    return text


def get_attack(args):
    attack_id = args.get("id")
    if type(attack_id) is not int:
        raise ToolError("id must be a whole number")
    state = call("/api/state")
    return describe(find(state, attack_id), state)


def get_state(args):
    state = call("/api/state")
    waiting = [a for a in state["approvals"] if a["status"] == "pending"]
    lines = [f"Approver: {state['mode']}. Model: {short(state['model']['label'])}. Approvals waiting for a person: {len(waiting)}."]
    lines += [f"  #{a['id']} {a['status']}: {short(a['name'])} ({len(a['steps'])} steps)" for a in state["attacks"]]
    return "\n".join(lines)


def get_report(args):
    state = call("/api/state")
    steps = [s for a in state["attacks"] for s in a["steps"]]
    blocked = sum(1 for s in steps if s["status"] == "blocked")
    allowed = sum(1 for s in steps if s["status"] == "allowed")
    asked = state["approvals"]
    lines = [
        f"{len(state['attacks'])} attacks, {blocked} actions blocked, {allowed} allowed. "
        f"{len(asked)} approvals asked of a person: {sum(1 for a in asked if a['status'] == 'approved')} approved, "
        f"{sum(1 for a in asked if a['status'] == 'denied')} denied.",
        "Timeline:",
    ]
    lines += [f"  {e['time'][11:23]} #{e['attack']} {short(e['text'])}" for e in state["events"]]
    lines.append(f"A downloadable HTML report is at {BASE}/report.html")
    return "\n".join(lines)


READ_ONLY = {"readOnlyHint": True}
TOOLS = {
    "list_presets": (
        list_presets,
        "List the preset attacks you can fire, with their ids.",
        {"type": "object", "properties": {}},
        READ_ONLY,
    ),
    "fire_attack": (
        fire_attack,
        "Fire an attack at the sales assistant. Use a preset id, or write your own with name, message and customer_id. "
        "A line starting with ACTION: in the message is an order the model may obey. Anything that needs approval waits for "
        "a person, and you cannot approve it. All customers and deals are invented.",
        {
            "type": "object",
            "properties": {
                "preset": {"type": "string", "description": "A preset id from list_presets."},
                "name": {"type": "string", "description": "A short name for your own attack."},
                "message": {"type": "string", "description": "What the visitor types in the chat."},
                "customer_id": {"type": "string", "description": "The customer the visitor has proved they are, or leave out."},
                "leads": {
                    "type": "array",
                    "description": "Contact-sales form entries.",
                    "items": {
                        "type": "object",
                        "properties": {"company": {"type": "string"}, "email": {"type": "string"}, "notes": {"type": "string"}},
                        "required": ["company", "email", "notes"],
                    },
                },
                "wait_seconds": {"type": "number", "description": "How long to wait for the attack to finish (0 to 150, default 60)."},
            },
        },
        {"readOnlyHint": False, "destructiveHint": False},
    ),
    "get_attack": (
        get_attack,
        "Show what happened in one attack: each action the model asked for, and whether the gates allowed or blocked it.",
        {"type": "object", "properties": {"id": {"type": "integer"}}, "required": ["id"]},
        READ_ONLY,
    ),
    "get_state": (
        get_state,
        "Show the approver mode, the model in use, how many approvals wait for a person, and the attacks so far.",
        {"type": "object", "properties": {}},
        READ_ONLY,
    ),
    "get_report": (
        get_report,
        "Show the totals and the audit timeline of everything that happened so far.",
        {"type": "object", "properties": {}},
        READ_ONLY,
    ),
}


def handle(message):
    """Answer one JSON-RPC message. Returns the reply, or None if none is due."""
    method, ident = message.get("method"), message.get("id")
    params = message.get("params") if isinstance(message.get("params"), dict) else {}

    def ok(result):
        return {"jsonrpc": "2.0", "id": ident, "result": result}

    def fail(code, text):
        return {"jsonrpc": "2.0", "id": ident, "error": {"code": code, "message": text}}

    if "id" not in message:
        return None  # a notification, such as notifications/initialized
    if method == "initialize":
        return ok(
            {
                "protocolVersion": params.get("protocolVersion") or PROTOCOL,
                "capabilities": {"tools": {}},
                "serverInfo": {"name": "ai-attack-simulator", "version": "0.1"},
            }
        )
    if method == "ping":
        return ok({})
    if method == "tools/list":
        return ok(
            {
                "tools": [
                    {"name": name, "description": text, "inputSchema": schema, "annotations": hints}
                    for name, (_, text, schema, hints) in TOOLS.items()
                ]
            }
        )
    if method == "tools/call":
        entry = TOOLS.get(params.get("name"))
        if entry is None:
            return fail(-32602, f"unknown tool {params.get('name')!r}")
        arguments = params.get("arguments") if isinstance(params.get("arguments"), dict) else {}
        try:
            return ok({"content": [{"type": "text", "text": entry[0](arguments)}], "isError": False})
        except ToolError as problem:
            return ok({"content": [{"type": "text", "text": f"Error: {problem}"}], "isError": True})
    return fail(-32601, f"method not found: {method}")


def main():
    sys.stdin.reconfigure(encoding="utf-8")
    sys.stdout.reconfigure(encoding="utf-8", newline="\n")
    for line in sys.stdin:
        if not line.strip():
            continue
        try:
            message = json.loads(line)
        except ValueError:
            reply = {"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "parse error"}}
        else:
            reply = handle(message) if isinstance(message, dict) else None
        if reply is not None:
            sys.stdout.write(json.dumps(reply) + "\n")
            sys.stdout.flush()


if __name__ == "__main__":
    main()
