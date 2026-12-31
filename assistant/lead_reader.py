"""The Contact-sales form reader. It has no tools and writes no sentences.

Everything in the form was written by a stranger. This file checks it in code
and passes on only what is plain. Anything else is left out, never cleaned up.
"""

import re

from . import crm

# A plain company name: one line, up to 60 characters, starting with a letter or
# digit, then letters, digits, spaces and a few ordinary marks. No colons,
# braces, quotes, angle brackets or line breaks can get through.
COMPANY = re.compile(r"[^\W_](?:[^\W_]|[ &.,'-]){0,59}")

# A plain email address: one line, no spaces, one @, a dotted domain after it.
EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+")
EMAIL_MAX_LENGTH = 254


def plain_company(text):
    """Return the company name if it looks like a plain company name, else None."""
    return text if isinstance(text, str) and COMPANY.fullmatch(text) else None


def read_lead(lead):
    """Read one Contact-sales lead and return only what is safe to pass on.

    Returns the company name and email address if each is plain (else None),
    and the key of the product the note asks about, taken from the fixed
    catalogue list (else None). No word of the note is passed on.
    """
    note = str(lead.notes).casefold()
    product = next(
        (key for key, item in crm.PRODUCTS.items() if key in note or item["name"].casefold() in note),
        None,
    )
    return {
        "company": plain_company(lead.company),
        "email": plain_email(lead.email),
        "product": product,
    }


def plain_email(text):
    """Return the email address if it looks like a plain email address, else None."""
    if isinstance(text, str) and len(text) <= EMAIL_MAX_LENGTH and EMAIL.fullmatch(text):
        return text
    return None
