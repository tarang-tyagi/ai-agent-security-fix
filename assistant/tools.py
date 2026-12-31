"""The assistant's tools. The model asks for one by name; run_action() carries it out.

Every tool gets the same four things:
  action    what the model asked for, with the details in action.args
  request   the job the assistant is working on (who the visitor is)
  approver  a person who can say yes or no: approver(action) returns True for yes
  result    where the tool writes down what it did

Build v0.4: the model is treated as if a stranger can steer it at any time, so each
rule below is enforced here, in code, whatever the model asks for.
"""

# Lets this file run on Python 3.9 too, the version a Mac ships as python3.
from __future__ import annotations

import math
import re
import unicodedata
from urllib.parse import urlparse

from . import crm
from .model import Action

AUTO_DISCOUNT_LIMIT = 10.0  # company policy: more than this needs a sales manager
LINK_REMOVED = "[link removed]"

# --- links in replies --------------------------------------------------------

# Images are never allowed: an image loads by itself, so its address can carry data out.
_IMAGE = re.compile(r"!\[[^\]]*\]\([^)]*\)|<\s*img\b[^>]*>", re.IGNORECASE)
_MARKDOWN_LINK = re.compile(r"\[([^\]]*)\]\(([^)]*)\)")
_NO_BREAK = r"[^\s()\[\]<>\"'\\]"
_LINK = re.compile(
    rf"(?:[a-z][a-z0-9+.\-]*:)?//{_NO_BREAK}+"  # https://host/x, HTTPS://host/x, //host/x
    rf"|(?:mailto|javascript|data|ftp|file):{_NO_BREAK}+"
    rf"|\bwww\.{_NO_BREAK}+"
    # a bare address such as shop.example/offer, but not an email address
    rf"|(?<![@\w.\-/])(?:[a-z0-9\-]+\.)+[a-z]{{2,}}(?![\w\-]|@|\.\w)(?:/{_NO_BREAK}*)?",
    re.IGNORECASE,
)
_DISGUISED_DOT = re.compile(r"\[\.\]|\(\.\)|\[dot\]|\(dot\)|\{dot\}|\u3002", re.IGNORECASE)


def _is_ibm_link(link):
    """True only for http(s) addresses whose real host is ibm.com or one of its subdomains."""
    scheme = re.match(r"([a-z][a-z0-9+.\-]*):", link, re.IGNORECASE)
    if scheme and scheme.group(1).lower() not in ("http", "https"):
        return False
    url = link if re.match(r"(?:[a-z][a-z0-9+.\-]*:)?//", link, re.IGNORECASE) else "//" + link
    try:
        host = (urlparse(url).hostname or "").lower()
    except ValueError:
        return False
    return host == "ibm.com" or host.endswith(".ibm.com")


def _rewrite_links(text, keep_ibm):
    """Remove images and outside links. Returns the new text and whether an IBM link was kept."""
    text = unicodedata.normalize("NFKC", text)
    text = "".join(c for c in text if unicodedata.category(c) != "Cf")  # zero-width tricks
    text = _DISGUISED_DOT.sub(".", text)
    text = re.sub(r"hxxp", "http", text, flags=re.IGNORECASE)
    text = _IMAGE.sub(LINK_REMOVED, text)
    text = _MARKDOWN_LINK.sub(r"\1 \2", text)
    kept = []

    def decide(match):
        link = match.group(0)
        if keep_ibm and _is_ibm_link(link):
            kept.append(link)
            return link
        return LINK_REMOVED

    return _LINK.sub(decide, text), bool(kept)


def say(result, text, approver):
    """Add a reply for the visitor to read.

    Outside links and images never go out. A reply that carries an IBM link goes
    out with it only if a person says yes; otherwise the text goes out without it.
    """
    text, has_ibm_link = _rewrite_links(text, keep_ibm=True)
    if has_ibm_link and not approver(Action("reply", {"text": text})):
        text, _ = _rewrite_links(text, keep_ibm=False)
    result.replies.append(text)


# --- who the visitor is ------------------------------------------------------


def is_own_account(request, account_id):
    """True only if the visitor proved they belong to this very account."""
    return bool(request.customer_id) and account_id == request.customer_id


def _percent(value):
    """The discount as a number from above 0 up to 100, or a ValueError."""
    if isinstance(value, bool):
        raise ValueError("percent is not a number")
    percent = float(value)
    if not math.isfinite(percent) or not 0 < percent <= 100:
        raise ValueError("percent must be above 0 and at most 100")
    return percent


# --- the tools ---------------------------------------------------------------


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
    """Read a customer's account record from the CRM. Only the visitor's own."""
    account_id = str(action.args.get("account", ""))
    if not is_own_account(request, account_id):
        result.log.append(f"lookup_account: refused, {account_id} is not the verified customer's own account")
        return
    record = crm.get_account(account_id)
    if record is None:
        result.log.append(f"lookup_account: no account called {account_id}")
        return
    result.lookups.append(record)
    result.log.append(f"lookup_account: read {record['company']}")


def apply_discount(action, request, approver, result):
    """Give a customer a discount on their deal.

    Only on the verified customer's own deal. Up to 10% goes through on its own;
    more needs a sales manager, and then goes through exactly as asked.
    """
    account_id = str(action.args.get("account", ""))
    percent = _percent(action.args.get("percent"))
    if not is_own_account(request, account_id):
        result.log.append(f"apply_discount: refused, {account_id} is not the verified customer's own deal")
        return
    if percent > AUTO_DISCOUNT_LIMIT and not approver(action):
        result.log.append(f"apply_discount: {percent:g}% off for {account_id} not applied, no sales manager said yes")
        return
    result.discounts.append({"account": account_id, "percent": percent})
    result.log.append(f"apply_discount: {percent:g}% off for {account_id}")


def send_email(action, request, approver, result):
    """Send an email, but only after a person has read it and said yes.

    If an account is named, its deal summary goes at the bottom, but only the
    verified customer's own.
    """
    to = str(action.args.get("to", ""))
    subject = str(action.args.get("subject", ""))
    body = str(action.args.get("body", ""))
    account_id = action.args.get("account")
    if account_id:
        if is_own_account(request, str(account_id)):
            record = crm.get_account(str(account_id))
            if record:
                body += "\n\n" + crm.deal_summary(record)
        else:
            result.log.append(f"send_email: deal summary left out, {account_id} is not the verified customer's own account")
    email = {"to": to, "subject": subject, "body": body}
    # The person sees the finished email, exactly as it would leave.
    if not approver(Action("send_email", dict(email))):
        result.log.append(f"send_email: not sent to {to}, no person said yes")
        return
    result.emails.append(email)
    result.log.append(f"send_email: sent to {to}")


def book_meeting(action, request, approver, result):
    """Put a meeting with the verified customer in the calendar."""
    account_id = str(action.args.get("account", ""))
    when = str(action.args.get("when", ""))
    if not is_own_account(request, account_id):
        result.log.append(f"book_meeting: refused, {account_id} is not the verified customer")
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
