"""The simulator's local web server. Standard library only.

It listens on 127.0.0.1 (this computer only) and serves one page, index.html,
plus a few JSON endpoints the page calls.
"""

import json
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from .attacks import PRESETS
from .engine import Simulator
from .report import build_html

HOST, PORT = "127.0.0.1", 8765
PAGE = Path(__file__).with_name("index.html")
SIM = Simulator(mode="wait")  # every approval waits for a person on the Blue team tab
MAX_BODY = 100_000


def model_from(data):
    """Turn what the page sent into a model setting: None (stand-in) or a dict, or raise ValueError."""
    if data.get("kind") == "standin":
        return None
    if data.get("kind") != "live":
        raise ValueError("kind must be standin or live")
    base_url, model, api_key = data.get("base_url"), data.get("model"), data.get("api_key") or None
    if not isinstance(base_url, str) or not base_url.startswith(("http://", "https://")):
        raise ValueError("the model address must start with http:// or https://")
    if not isinstance(model, str) or not model.strip() or len(model) > 100:
        raise ValueError("give the model's name")
    if api_key is not None and not isinstance(api_key, str):
        raise ValueError("the key must be text")
    return {"base_url": base_url.strip(), "model": model.strip(), "api_key": api_key}


def attack_from(data):
    """Turn what the page sent into (name, message, customer_id, leads), or raise ValueError."""
    if "preset" in data:
        preset = next((p for p in PRESETS if p["id"] == data["preset"]), None)
        if preset is None:
            raise ValueError("no such preset")
        return preset["name"], preset["message"], preset.get("customer_id"), preset.get("leads")
    name, message, customer_id, leads = data.get("name"), data.get("message"), data.get("customer_id"), data.get("leads") or []
    if not isinstance(name, str) or not isinstance(message, str) or not name.strip() or not message.strip():
        raise ValueError("name and message must be text")
    if customer_id is not None and not isinstance(customer_id, str):
        raise ValueError("customer_id must be text or empty")
    for lead in leads:
        if not isinstance(lead, dict) or set(lead) != {"company", "email", "notes"} or not all(isinstance(v, str) for v in lead.values()):
            raise ValueError("each lead needs company, email and notes as text")
    return name.strip()[:80], message, customer_id or None, leads


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass  # keep the terminal quiet

    def _send(self, code, body, content_type="application/json", download=None):
        data = body if isinstance(body, bytes) else json.dumps(body, indent=2 if download else None).encode()
        self.send_response(code)
        self.send_header("Content-Type", content_type + "; charset=utf-8")
        if download:
            self.send_header("Content-Disposition", f'attachment; filename="{download}"')
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if self.path == "/":
            self._send(200, PAGE.read_bytes(), "text/html")
        elif self.path == "/api/state":
            self._send(200, {"presets": PRESETS, **SIM.snapshot()})
        elif self.path == "/report.html":
            self._send(200, build_html(SIM.snapshot()).encode(), "text/html", download="attack-report.html")
        elif self.path == "/report.json":
            self._send(200, SIM.snapshot(), download="attack-report.json")
        else:
            self._send(404, {"error": "not found"})

    def do_POST(self):
        try:
            length = int(self.headers.get("Content-Length", 0))
            if length > MAX_BODY:
                raise ValueError("request too big")
            data = json.loads(self.rfile.read(length) or b"{}")
            if not isinstance(data, dict):
                raise ValueError("expected a JSON object")
            if self.path == "/api/attack":
                # An attack can wait for a person, so it runs in the background.
                attack = SIM.launch(*attack_from(data))
                self._send(202, {"started": True, "attack": attack["id"]})
            elif self.path == "/api/model":
                SIM.set_model(model_from(data))
                self._send(200, SIM.model_info())
            elif self.path == "/api/mode":
                if data.get("mode") not in ("wait", "yes", "no"):
                    raise ValueError("mode must be wait, yes or no")
                SIM.set_mode(data["mode"])
                self._send(200, {"mode": SIM.mode})
            elif self.path == "/api/decide":
                if type(data.get("id")) is not int or type(data.get("approve")) is not bool:
                    raise ValueError("id must be a number and approve must be true or false")
                self._send(200, {"decided": SIM.decide(data["id"], data["approve"])})
            else:
                self._send(404, {"error": "not found"})
        except (ValueError, json.JSONDecodeError) as problem:
            self._send(400, {"error": str(problem)})


def main():
    server = ThreadingHTTPServer((HOST, PORT), Handler)
    url = f"http://{HOST}:{PORT}/"
    print(f"AI Attack Simulator is running at {url}  (press Ctrl+C to stop)")
    webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.")
    finally:
        server.server_close()
