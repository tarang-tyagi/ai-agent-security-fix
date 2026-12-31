import re
from pathlib import Path

import pytest

from arena.engine import ATTACKS, run_attack

PAGE = (Path(__file__).parent.parent / "arena" / "index.html").read_text()

# The page's "type your own attack" form: kind -> field names it sends.
PAGE_FIELDS = {
    kind: re.findall(r'"(\w+)"', fields)
    for kind, fields in re.findall(r"(\w+):\s*\{label:[^}]*?fields: \[([^\]]*)\]", PAGE)
}


def test_page_offers_every_attack_kind():
    assert set(PAGE_FIELDS) == set(ATTACKS)


@pytest.mark.parametrize("kind", sorted(ATTACKS))
def test_custom_attack_with_empty_fields_does_not_crash(kind):
    data = {f: "" for f in PAGE_FIELDS[kind]}
    assert run_attack(kind, data)["verdict"] in {"blocked", "held", "allowed"}


def test_page_writes_attacker_text_with_textcontent_only():
    # Attacker text is echoed back into the log, so it must never go through innerHTML.
    assert "innerHTML" not in PAGE and "insertAdjacentHTML" not in PAGE and "document.write" not in PAGE
