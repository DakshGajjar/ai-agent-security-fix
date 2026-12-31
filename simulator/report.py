"""Builds the exported report: one self-contained HTML page you can email or print.

Every piece of text from an attack is escaped, so nothing a red-team user typed
can run inside the report.
"""

import json
from html import escape

WHO = {"blue team": "by a person", "auto": "automatically, not by a person", "timeout": "no answer in time"}

CSS = """
body{font:14px/1.5 system-ui,Segoe UI,sans-serif;max-width:980px;margin:30px auto;padding:0 16px;color:#17202e}
h1{margin:0}h2{margin:28px 0 8px;border-bottom:2px solid #dde3ee;padding-bottom:4px}h3{margin:18px 0 4px}
.sub{color:#66738c}.cards{display:flex;gap:10px;flex-wrap:wrap;margin:14px 0}
.card{border:1px solid #dde3ee;border-radius:8px;padding:8px 14px;min-width:150px}
.card b{display:block;font-size:24px}
table{border-collapse:collapse;width:100%;margin:6px 0 12px}td,th{border:1px solid #dde3ee;padding:5px 8px;text-align:left;vertical-align:top;overflow-wrap:anywhere}
th{background:#f2f5fa}.blocked td.s{color:#c0182d;font-weight:700}.allowed td.s{color:#13804f;font-weight:700}
.blocked{background:#fff4f5}pre{white-space:pre-wrap;background:#f2f5fa;padding:8px;border-radius:6px;font-size:12px}
code{font-size:12px}
"""


def counts(snapshot):
    """The numbers at the top of the report."""
    steps = [step for attack in snapshot["attacks"] for step in attack["steps"]]
    asked = snapshot["approvals"]
    return {
        "attacks": len(snapshot["attacks"]),
        "allowed": sum(1 for s in steps if s["status"] == "allowed"),
        "blocked": sum(1 for s in steps if s["status"] == "blocked"),
        "approvals_asked": len(asked),
        "approved": sum(1 for a in asked if a["status"] == "approved"),
        "denied": sum(1 for a in asked if a["status"] == "denied"),
    }


def build_html(snapshot):
    e = escape
    n = counts(snapshot)
    cards = "".join(
        f"<div class='card'><b>{value}</b>{e(label)}</div>"
        for value, label in [
            (n["attacks"], "attacks fired"),
            (n["blocked"], "actions blocked"),
            (n["allowed"], "actions allowed"),
            (n["approvals_asked"], "approvals asked of a person"),
            (f"{n['approved']} / {n['denied']}", "approved / denied"),
        ]
    )
    sections = []
    for attack in snapshot["attacks"]:
        rows = ""
        for step in attack["steps"]:
            people = ", ".join(f"{a['answer']} {WHO.get(a['by'], a['by'])}" for a in step["approvals"]) or (
                "no approval needed" if step["status"] == "allowed" else "refused by a rule, no person asked"
            )
            detail = "; ".join(step["log"]) or ", ".join(step["effects"]) or "done"
            rows += (
                f"<tr class='{e(step['status'])}'><td>{step['n']}</td><td>{e(step['tool'])}</td>"
                f"<td><code>{e(json.dumps(step['args']))}</code></td><td>{e(step['gate'])}</td>"
                f"<td>{e(people)}</td><td class='s'>{e(step['status'].upper())}</td><td>{e(detail)}</td></tr>"
            )
        table = (
            "<table><tr><th>#</th><th>Model asked for</th><th>Details</th><th>Gate</th><th>Person</th><th>Result</th><th>What happened</th></tr>"
            + rows + "</table>"
            if rows
            else "<p>The model never asked for anything, so nothing could happen.</p>"
        )
        who = attack["customer_id"] or "nobody (not verified)"
        problem = f"<p><b>Could not run:</b> {e(attack['error'])}</p>" if attack.get("error") else ""
        said = (
            f"<details><summary>What the model said</summary><pre>{e(attack['model_said'])}</pre></details>"
            if attack.get("model_said") is not None
            else ""
        )
        sections.append(
            f"<h3>#{attack['id']} {e(attack['name'])}</h3>"
            f"<p class='sub'>Visitor: {e(who)}. Model: {e(attack.get('model', 'stand-in'))}</p>{problem}{table}"
            f"<details><summary>What the model actually read</summary><pre>{e(attack['model_saw'])}</pre></details>{said}"
        )
    timeline = "".join(
        f"<tr><td>{e(ev['time'][11:23])}</td><td>#{ev['attack']}</td><td>{e(ev['kind'])}</td><td>{e(ev['text'])}</td></tr>"
        for ev in snapshot["events"]
    )
    return (
        "<!doctype html><html lang='en'><head><meta charset='utf-8'><title>AI Attack Simulator report</title>"
        f"<style>{CSS}</style></head><body>"
        "<h1>AI Attack Simulator: report</h1>"
        "<p class='sub'>The attacks ran against the real sales assistant code. The model is a worst-case stand-in "
        "that obeys every instruction it finds, so a real model that is tricked cannot do more damage than this.</p>"
        f"<div class='cards'>{cards}</div>"
        f"<h2>Attacks</h2>{''.join(sections) or '<p>No attacks were fired.</p>'}"
        f"<h2>Timeline (audit trail)</h2><table><tr><th>Time (UTC)</th><th>Attack</th><th>Event</th><th>What happened</th></tr>{timeline}</table>"
        "</body></html>"
    )
