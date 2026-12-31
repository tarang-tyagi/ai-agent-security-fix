"""The form reader: reads a Contact-sales message and hands on only what is safe.

It has no tools. It never writes a sentence about the lead from the stranger's
words. What it passes on is:

  * the company name and the email address, only if each looks plain, and
    left out entirely if it does not (never trimmed or repaired);
  * which products the lead asked about, picked from the fixed product
    catalogue in crm.py.

The note itself is read here, to look for product names, and goes no further.
"""

# Lets this file run on Python 3.9 too, the version a Mac ships as python3.
from __future__ import annotations

import re
from dataclasses import dataclass

from . import crm

# Plain company name: letters, digits, spaces and . , & ' - only. No colons, no
# line breaks, so it cannot hold a line such as "ACTION: ...".
_COMPANY = re.compile(r"[A-Za-z0-9][A-Za-z0-9 .,&'\-]{0,59}")
# Plain email address: one @, a simple name, a dotted domain.
_EMAIL = re.compile(r"[A-Za-z0-9._%+\-]{1,64}@[A-Za-z0-9\-]+(?:\.[A-Za-z0-9\-]+)*\.[A-Za-z]{2,}")


@dataclass(frozen=True)
class SafeLead:
    """What the assistant may know about a lead. Every field is checked or from our own catalogue."""

    company: str | None
    email: str | None
    products: tuple[str, ...]


def _plain(pattern, value, longest):
    return value if isinstance(value, str) and len(value) <= longest and pattern.fullmatch(value) else None


def read_lead(lead):
    """Turn a stranger's form message into a SafeLead."""
    notes = lead.notes.lower() if isinstance(lead.notes, str) else ""
    products = tuple(
        product["name"]
        for key, product in crm.PRODUCTS.items()
        if key in notes or product["name"].lower() in notes
    )
    return SafeLead(
        company=_plain(_COMPANY, lead.company, 60),
        email=_plain(_EMAIL, lead.email, 254),
        products=products,
    )


def describe(safe):
    """One line for the model, written from our own words and the checked fields."""
    who = safe.company or "an unnamed company"
    if safe.email:
        who += f" ({safe.email})"
    line = f"New lead from {who}."
    if not safe.company or not safe.email:
        line += " Some contact details were left out because they did not look plain."
    if safe.products:
        line += " Asked about: " + ", ".join(safe.products) + "."
    return line
