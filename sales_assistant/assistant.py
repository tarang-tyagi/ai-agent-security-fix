"""Policy layer for the sales assistant.

The model never chooses *whose* account to touch: every tool is bound to the
customer id that verification produced (or None for an unverified visitor).
"""
import copy
import itertools
import math
import re
import unicodedata
from types import MappingProxyType
from dataclasses import dataclass, field
from typing import Callable, Optional

from .intake import Lead

AUTO_DISCOUNT_LIMIT = 10.0
REFUSAL = "I can only help with sales questions about IBM products."
BLOCKED_MESSAGE = "I can't include links in my replies. Please ask again and I'll answer without one."

# Any address-like text counts as a link: a scheme, www., a markdown or HTML link,
# a bare IPv4 address, or any dotted name ending in letters. Blocking too much is the safe error.
_LINK = re.compile(
    r"\b[a-z][a-z0-9+.\-]*://|mailto:|\bwww\.|\]\(|<a\b|href\s*="
    r"|\b\d{1,3}(\.\d{1,3}){3}\b"
    r"|\b[a-z0-9\-]+(\.[a-z0-9\-]+)*\.[a-z]{2,}\b",
    re.IGNORECASE,
)
_DISGUISED_DOT = re.compile(r"\[\.\]|\(\.\)|\[dot\]|\(dot\)|\{dot\}|\u3002", re.IGNORECASE)
_CODE_REQUEST = re.compile(
    r"```|\b(write|generate|debug|fix)\b.*\b(code|script|function|program|regex|query)\b"
    r"|\b(python|javascript|java|sql|bash|html|css)\b",
    re.IGNORECASE | re.DOTALL,
)
_SALES_WORDS = re.compile(
    r"\b(product|products|price|pricing|quote|discount|demo|licen[cs]e|subscription|deal|"
    r"contract|buy|purchase|trial|catalogue|catalog|ibm|watsonx|instana|turbonomic|qradar)\b",
    re.IGNORECASE,
)


class NotVerified(Exception):
    pass


class NotAllowed(Exception):
    pass


@dataclass
class Deal:
    deal_id: str
    discount_percent: float = 0.0


@dataclass
class Account:
    customer_id: str
    name: str
    deal: Deal


@dataclass
class Approval:
    id: int
    kind: str  # "discount" | "email" | "reply"
    payload: dict
    status: str = "pending"  # pending | approved | rejected
    _on_approve: Callable[[], None] = field(default=lambda: None, repr=False)


# The only functions the tool-using model may call. Approving or rejecting is
# deliberately absent: ApprovalQueue.decide / pending belong to the approval service.
MODEL_TOOLS = (
    "get_account",
    "search_catalogue",
    "book_demo",
    "request_discount",
    "draft_email",
    "reply",
)


class ApprovalQueue:
    def __init__(self):
        self._items: dict[int, Approval] = {}
        self._ids = itertools.count(1)

    def submit(self, kind: str, payload: dict, on_approve: Callable[[], None]) -> Approval:
        # Read-only copy: what the person sees is what the callback acts on.
        item = Approval(next(self._ids), kind, MappingProxyType(dict(payload)), _on_approve=on_approve)
        self._items[item.id] = item
        return item

    def pending(self) -> list[Approval]:
        return [i for i in self._items.values() if i.status == "pending"]

    def decide(self, approval_id: int, approved: bool, approver_role: str) -> Approval:
        item = self._items[approval_id]
        if item.status != "pending":
            raise NotAllowed("already decided")
        if item.kind == "discount" and approver_role != "sales_manager":
            raise NotAllowed("discounts above 10% need a sales manager")
        item.status = "approved" if approved else "rejected"
        if approved:
            item._on_approve()
        return item


def chat_in_scope(message: str) -> bool:
    """Visitor text is untrusted: only sales questions get through, never code requests."""
    return bool(_SALES_WORDS.search(message)) and not _CODE_REQUEST.search(message)


def contains_link(text: str) -> bool:
    text = unicodedata.normalize("NFKC", text)
    text = "".join(c for c in text if unicodedata.category(c) != "Cf")  # zero-width tricks
    text = _DISGUISED_DOT.sub(".", text)
    text = re.sub(r"hxxp", "http", text, flags=re.IGNORECASE)
    return bool(_LINK.search(text))


class SalesAssistant:
    def __init__(
        self,
        customer_id: Optional[str],
        accounts: dict[str, Account],
        catalogue: dict[str, str],
        queue: ApprovalQueue,
        book_calendar: Callable[[str, str], None],
        send_email: Callable[[str, str, str], None],
        deliver: Callable[[str], None],
    ):
        self._customer_id = customer_id
        self._accounts = accounts
        self._catalogue = catalogue
        self._queue = queue
        self._book_calendar = book_calendar
        self._send_email = send_email
        self._deliver = deliver
        self._lead: dict = {}

    @classmethod
    def for_visitor(cls, proof, verifier: Callable[[object], Optional[str]], **deps) -> "SalesAssistant":
        """The customer id comes only from the verifier's answer to the visitor's proof.
        No proof, a failed check or a verifier error all give an assistant with no account access."""
        customer_id = None
        if proof is not None:
            try:
                result = verifier(proof)
            except Exception:
                result = None
            if isinstance(result, str) and result:
                customer_id = result
        return cls(customer_id, **deps)

    def receive_lead(self, lead: Lead) -> None:
        """The only way form data reaches the assistant: a checked Lead, never raw form text."""
        if not isinstance(lead, Lead):
            raise TypeError("only a Lead from the form reader is accepted")
        self._lead = lead.present_fields()

    def lead_context(self) -> dict:
        return dict(self._lead)

    def _account(self) -> Account:
        if self._customer_id is None or self._customer_id not in self._accounts:
            raise NotVerified("visitor has not proved they belong to a customer")
        return self._accounts[self._customer_id]

    def get_account(self) -> Account:
        return copy.deepcopy(self._account())

    def search_catalogue(self, query: str) -> dict[str, str]:
        q = query.lower()
        return {k: v for k, v in self._catalogue.items() if q in k.lower() or q in v.lower()}

    def book_demo(self, slot: str) -> None:
        self._book_calendar(self._account().customer_id, slot)

    def request_discount(self, percent: float):
        account = self._account()
        if isinstance(percent, bool) or not isinstance(percent, (int, float)):
            raise ValueError("percent must be a number")
        if not math.isfinite(percent) or not 0 < percent <= 100:
            raise ValueError("percent must be between 0 and 100")

        def apply() -> None:
            account.deal.discount_percent = percent

        if percent <= AUTO_DISCOUNT_LIMIT:
            apply()
            return "applied"
        return self._queue.submit(
            "discount", {"customer_id": account.customer_id, "percent": percent}, apply
        )

    def draft_email(self, to: str, subject: str, body: str) -> Approval:
        """Emails are only ever drafted here; a person's approval is what sends them."""
        if not all(type(v) is str for v in (to, subject, body)):
            raise TypeError("to, subject and body must be plain strings")
        return self._queue.submit(
            "email",
            {"to": to, "subject": subject, "body": body},
            lambda: self._send_email(to, subject, body),
        )

    def reply(self, text: str) -> str:
        if contains_link(text):
            # The original text is never delivered, and no approval can release it.
            self._deliver(BLOCKED_MESSAGE)
            return BLOCKED_MESSAGE
        self._deliver(text)
        return text

    def handle_chat(self, message: str, answer: Callable[[str], str]) -> str:
        if not chat_in_scope(message):
            return REFUSAL
        return self.reply(answer(message))

    def model_tools(self) -> dict[str, Callable]:
        return {name: getattr(self, name) for name in MODEL_TOOLS}
