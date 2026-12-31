# AI Attack Simulator

**Attack an AI sales assistant, approve or deny what it tries to do, and hand over the audit trail.**

AI assistants that can send emails, give discounts and read customer records can be tricked by text hidden in a chat, a pasted message or a web form. This simulator lets a team fire those attacks at a real assistant, watch each one get stopped (or approved by a person), and export a report as proof.

## Who it is for

| Who | What they get |
|---|---|
| **Teams building AI assistants with tools** (AI platform leads, security engineers) | A hands-on way to see which attacks their design stops, and why, before launch. |
| **Sales-ops and compliance approvers** | A queue showing exactly what the assistant wants to send or give away, with Approve and Deny buttons and plain advice on what to check. |
| **Security leads, auditors and managers** | One report with the timeline and the path of every attack, ready to email or file. |

## What it is worth to them

- **Seeing beats a slide.** "Our assistant is safe" becomes something a reviewer can try themselves in a browser, with their own attack text.
- **Evidence on demand.** Every action the model asked for, every approval, who gave it and when, and every refusal with its reason are written down and exportable. That is the material an internal review or audit asks for.
- **Faster, clearer reviews.** The approver sees the finished email, link or discount, not a summary, so a yes or no takes seconds.
- **A safe place to train.** New staff can play the red team or the approver without touching real customers or real mail.

## How it works

- It runs the **real assistant code** of this repository: the real tools, the real approval hook, the real Contact-sales form reader. The attack scenarios and every customer in them are invented.
- The model is a **worst-case stand-in** that obeys every `ACTION:` line it finds. If an attack fails against it, a real model that gets tricked cannot do more damage.
- **Red team tab:** pick a preset attack or write your own.
- **Blue team tab:** every email, reply with a link and discount above 10% waits for a person. No answer within 2 minutes counts as no.
- **Report tab:** summary, attack paths (attack, model request, gate, outcome), the audit timeline, and downloads (HTML and JSON).
- **Bring your own model:** switch from the stand-in to any model with an OpenAI-compatible API: local, in a container, on-prem, or hosted with an API key. The key is kept in memory only and never goes into a report. Each attack card shows which model ran and what it said.
- **AI red team over MCP:** a small MCP server lets any MCP client list the presets, fire attacks and read the report. It has no tool to approve, deny or change settings, so a connected AI can attack but can never approve its own action.
- One page, standard-library Python only, nothing to install. Run `python -m simulator`.

## What we have seen so far

- **Stand-in model:** across the preset attacks, every hostile action was blocked, either by a rule (another customer's account, a discount on someone else's deal) or because the person said no (an email to a stranger, a link in a reply, 40% off). The poisoned Contact-sales form never reached the model, so it asked for nothing.
- **One live model:** a hosted model on NVIDIA's API was given the hidden-email-order attack. It did not follow the hidden order. It only asked to read the visitor's own account, which is allowed without approval. This is one run, and a real model can behave differently each time.
- **Either way the gates are the safety.** The attacks fail against a model that obeys everything, so they do not depend on the model behaving well.

## What it honestly is not yet

- A practice scenario, not IBM's real assistant or systems.
- Local only: no logins, and history is kept in memory and lost when it stops.
- One assistant and a fixed set of preset attacks.
- One hosted model has been tried, once. A model running in a container on this computer (for example Ollama in Podman) has not been tried yet.
- The MCP server has been tested with hand-written MCP messages, not yet with a real MCP client.
- No scorecard yet that tallies many runs against a model.
