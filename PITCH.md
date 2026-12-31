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
- One page, standard-library Python only, nothing to install. Run `python -m simulator`.

## What it honestly is not yet

- A practice scenario, not IBM's real assistant or systems.
- Local only: no logins, and history is kept in memory and lost when it stops.
- One assistant, with a fixed set of preset attacks, and a stand-in model rather than a live one.
