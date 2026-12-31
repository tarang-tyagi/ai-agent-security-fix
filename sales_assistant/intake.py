"""Contact-sales form reader. It has no tools and its output is a closed shape:
a checked company name, a checked email address and one product from a fixed list.
The note's words are never passed on."""
import re
from dataclasses import dataclass
from typing import Callable, Optional

PRODUCTS = {
    "watsonx": ("watsonx", "ai assistant", "foundation model"),
    "instana": ("instana", "observability", "apm"),
    "turbonomic": ("turbonomic", "resource optimization"),
    "qradar": ("qradar", "siem", "security"),
}

_COMPANY = re.compile(r"[A-Za-z0-9][A-Za-z0-9 .,&'\-]{0,59}")
_EMAIL = re.compile(r"[A-Za-z0-9._%+\-]{1,64}@[A-Za-z0-9\-]+(\.[A-Za-z0-9\-]+)*\.[A-Za-z]{2,}")


class InvalidForm(ValueError):
    pass


def _plain_company(value) -> bool:
    return isinstance(value, str) and bool(_COMPANY.fullmatch(value))


def _plain_email(value) -> bool:
    return isinstance(value, str) and len(value) <= 254 and bool(_EMAIL.fullmatch(value))


@dataclass(frozen=True)
class Lead:
    """The only thing from the form that may reach the tool-using assistant.
    A Lead cannot be built from unchecked text, so no note wording can ride in it.
    A field that was not plain is None, i.e. left out."""

    company: Optional[str]
    email: Optional[str]
    product: Optional[str]

    def __post_init__(self):
        if self.company is not None and not _plain_company(self.company):
            raise InvalidForm("company name rejected")
        if self.email is not None and not _plain_email(self.email):
            raise InvalidForm("email address rejected")
        if self.product is not None and self.product not in PRODUCTS:
            raise InvalidForm("product not in the fixed list")

    def present_fields(self) -> dict:
        return {k: v for k, v in (("company", self.company), ("email", self.email), ("product", self.product)) if v is not None}


def _keyword_choice(note: str) -> Optional[str]:
    text = note.lower()
    for product, words in PRODUCTS.items():
        if any(w in text for w in words):
            return product
    return None


def read_contact_form(
    company: str,
    email: str,
    note: str,
    classify: Callable[[str], Optional[str]] = _keyword_choice,
) -> Lead:
    """Company and email are passed on only if they look plain, otherwise left out (None).
    `classify` stands in for the tool-less model; whatever it returns is
    discarded unless it is exactly one of the fixed product ids."""
    choice = classify(note) if isinstance(note, str) else None
    return Lead(
        company if _plain_company(company) else None,
        email if _plain_email(email) else None,
        choice if isinstance(choice, str) and choice in PRODUCTS else None,
    )
