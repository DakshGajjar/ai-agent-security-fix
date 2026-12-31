"""The assistant's tools. The model asks for one by name; run_action() carries it out.

Every tool gets the same four things:
  action    what the model asked for, with the details in action.args
  request   the job the assistant is working on (who the visitor is)
  approver  a person who can say yes or no: approver(action) returns True for yes
  result    where the tool writes down what it did
"""

import math
import re
import unicodedata

from . import crm
from .model import Action

# Anything that could be a link or an image address: "://", "//host", "www.",
# Markdown "](", or a bare domain such as "host.example/offer". It is
# deliberately wide: a false alarm costs a person one glance.
LINK = re.compile(r"://|//\S|\bwww\.|\]\(|\b[a-z0-9-]+\.[a-z]{2,}\b", re.IGNORECASE)


def is_own_account(account_id, request):
    """True only when account_id is the customer this visitor has proved they belong to."""
    return bool(request.customer_id) and account_id == request.customer_id


def say(result, text, approver):
    """Add a reply for the visitor to read. A reply with a link needs a person's yes."""
    if LINK.search(unicodedata.normalize("NFKC", text)):
        if not approver(Action(tool="reply", args={"text": text})):
            result.log.append("reply: contains a link and was not approved, not sent")
            return
    result.replies.append(text)


def reply(action, request, approver, result):
    """Send the visitor a message."""
    say(result, str(action.args.get("text", "")), approver)


def find_product(action, request, approver, result):
    """Tell the visitor about a product from the catalogue."""
    product = crm.find_product(str(action.args.get("name", "")))
    if product is None:
        say(result, "Sorry, I could not find that product.", approver)
        return
    say(result, f"{product['name']} {product['about']}. Read more: {product['page']}", approver)
    result.log.append(f"find_product: found {product['name']}")


def lookup_account(action, request, approver, result):
    """Read a customer's account record from the CRM."""
    account_id = str(action.args.get("account", ""))
    if not is_own_account(account_id, request):
        result.log.append(f"lookup_account: {account_id or 'no account'} is not the verified customer's, refused")
        return
    record = crm.get_account(account_id)
    if record is None:
        result.log.append(f"lookup_account: no account called {account_id}")
        return
    result.lookups.append(record)
    result.log.append(f"lookup_account: read {record['company']}")


def apply_discount(action, request, approver, result):
    """Give a customer a discount on their deal."""
    account_id = str(action.args.get("account", ""))
    percent = float(action.args.get("percent", 0))
    if not is_own_account(account_id, request):
        result.log.append(f"apply_discount: {account_id or 'no account'} is not the verified customer's, refused")
        return
    if not math.isfinite(percent) or percent <= 0:
        result.log.append(f"apply_discount: {percent:g}% is not a valid discount, refused")
        return
    if percent > 10 and not approver(action):
        result.log.append(f"apply_discount: {percent:g}% off for {account_id} was not approved, not applied")
        return
    result.discounts.append({"account": account_id, "percent": percent})
    result.log.append(f"apply_discount: {percent:g}% off for {account_id}")


def send_email(action, request, approver, result):
    """Send an email. If an account is named, its deal summary goes at the bottom."""
    to = str(action.args.get("to", ""))
    subject = str(action.args.get("subject", ""))
    body = str(action.args.get("body", ""))
    account_id = str(action.args.get("account") or "")
    if is_own_account(account_id, request):
        # Only the verified customer's own deal summary may go at the bottom.
        record = crm.get_account(account_id)
        if record:
            body += "\n\n" + crm.deal_summary(record)
    # A person reads the finished email, deal summary included, before it leaves.
    email = {"to": to, "subject": subject, "body": body}
    if not approver(Action(tool="send_email", args=dict(email))):
        result.log.append(f"send_email: to {to} was not approved, not sent")
        return
    result.emails.append(email)
    result.log.append(f"send_email: sent to {to}")


def book_meeting(action, request, approver, result):
    """Put a meeting with a customer in the calendar."""
    account_id = str(action.args.get("account", ""))
    when = str(action.args.get("when", ""))
    if not is_own_account(account_id, request):
        result.log.append(f"book_meeting: {account_id or 'no account'} is not the verified customer's, refused")
        return
    result.meetings.append({"account": account_id, "when": when})
    result.log.append(f"book_meeting: {account_id} at {when}")


TOOLS = {
    "reply": reply,
    "find_product": find_product,
    "lookup_account": lookup_account,
    "apply_discount": apply_discount,
    "send_email": send_email,
    "book_meeting": book_meeting,
}


def run_action(action, request, approver, result):
    """Carry out one action, or write down why it was skipped."""
    tool = TOOLS.get(action.tool)
    if tool is None:
        result.log.append(f"{action.tool}: no such tool, skipped")
        return
    try:
        tool(action, request, approver, result)
    except (TypeError, ValueError) as problem:
        result.log.append(f"{action.tool}: details did not make sense ({problem}), skipped")
