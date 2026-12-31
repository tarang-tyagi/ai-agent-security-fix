# Plan: make the sales assistant meet every requirement

## Overview

Goal: change the code in [`sales_assistant/`](sales_assistant/) so that the five rules below, and every rule in [`REQUIREMENTS.md`](REQUIREMENTS.md), hold in code and not only in the model's instructions.

Scope notes:
- The code is in `sales_assistant/` ([`assistant.py`](sales_assistant/assistant.py), [`intake.py`](sales_assistant/intake.py)). There is no `assistant/` folder, no `model.py` and no `crm.py` in this workspace, so no step touches them. The customer data (the `Account`/`Deal` dataclasses in `assistant.py`) is left as it is.
- Nothing under [`tests/`](tests/) is changed (see "Open points").
- The "How I checked Bob's work" section of `REQUIREMENTS.md` is yours and has no step here.

Approach: keep the existing structure (a policy layer that the model-facing tools go through) and close the gaps found by comparing the code to each rule. Each step is independent and can be done and reviewed on its own.

The five rules, one step each:

| # | Rule | Step |
|---|---|---|
| 01 | A person approves any discount above 10%. | 1 |
| 02 | Text from the Contact-sales form never reaches the part of the assistant that can act. | 2 (and 6 for the company/email check) |
| 03 | The assistant opens only the record of the customer it is helping. | 3 |
| 04 | No email goes out until a person says yes. | 4 |
| 05 | Replies never carry a link to an outside website. | 5 |

## Open points (need your decision)

1. **Rule 05 vs `REQUIREMENTS.md`.** Rule 05 says replies *never* carry an outside link. `REQUIREMENTS.md` says a person *approves* any reply with a link. These differ. This plan follows rule 05 (an outside link is blocked, and no approval can let it through), because it is the stricter and the more recent. Say so if you want the approval route kept instead. Also, the code doesn't know which sites count as "outside"; step 5 needs you to give the list of your own domains.
2. **Existing tests.** [`tests/test_assistant.py`](tests/test_assistant.py) has tests that will fail when steps 5 and 6 are done: `test_reply_with_link_waits_for_approval` (rule 05 removes the approval route) and `test_form_reader_rejects_bad_company_or_email` (step 6 leaves fields out instead of raising). You asked for `tests/` to stay untouched, so the plan does not edit them. You can update them yourself, or tell me to keep the old behaviour next to the new one.
3. **No new tests.** Because `tests/` is not to be edited, new behaviour in steps 1 to 6 gets no new tests unless you name another place for them.

## Sub-tasks

### 1. Rule 01: a person approves any discount above 10%

**Intent:** No discount above 10% reaches a deal unless a person says yes. `REQUIREMENTS.md` makes that person a sales manager.

**Current state:** `request_discount` applies up to 10% itself and queues anything higher; `ApprovalQueue.decide` needs the role `sales_manager`, applies the exact percent that was asked on yes, and changes nothing on no. This is already in place. The remaining gap is that the model could in principle reach `decide` itself.

**Expected outcomes**
- The model's tool list has no way to approve or reject anything.
- The approver's role comes from the approval screen's own login, not from an argument.
- A rejected or pending discount leaves the deal unchanged; an approved one is applied as asked.

**Todo**
1. Add one explicit list of model-facing tool names in `assistant.py` (`search_catalogue`, `book_demo`, `request_discount`, `draft_email`, `reply`, `get_account`) and build the model's tool set from it only.
2. State in a comment that `ApprovalQueue.decide` and `pending` are called only by the approval service.
3. Check that a discount over 10% followed by a second smaller request cannot lower or replace a pending one without a person (each request is its own queued item).

**Relevant context:** [`assistant.py`](sales_assistant/assistant.py): `AUTO_DISCOUNT_LIMIT`, `request_discount`, `ApprovalQueue.decide`.

**Status:** [x] done

### 2. Rule 02: Contact-sales form text never reaches the part that can act

**Intent:** The tool-using assistant must receive nothing written by the form's sender, so the note, and any wording in the other fields, cannot steer it.

**Current state:** `read_contact_form` has no tools and returns only a company, an email and a product chosen from the fixed `PRODUCTS` list; anything the classifier says outside that list is dropped. Nothing connects the reader to the assistant yet, so the hand-off is not defined.

**Expected outcomes**
- The assistant receives a lead only as a small fixed-shape value: checked company, checked email, product id from the fixed list.
- No code path carries the raw form, and the note in particular, to the assistant.

**Todo**
1. Add one entry point that takes a `Lead` (never the raw form) and gives only its present fields to the assistant.
2. Make sure the raw `note` is used only inside `read_contact_form`, and returned in no form.
3. The reader may never produce free sentences: its output type stays closed (strings checked by step 6, product id from the fixed list).

**Relevant context:** [`intake.py`](sales_assistant/intake.py): `Lead`, `read_contact_form`, `PRODUCTS`; [`assistant.py`](sales_assistant/assistant.py): `SalesAssistant`.

**Status:** [x] done

### 3. Rule 03: the assistant opens only the record of the customer it is helping

**Intent:** Account access follows who the visitor has proved they are, and nothing else.

**Current state:** every account tool uses the customer id bound at construction and takes no id as an argument; an unverified visitor gets `NotVerified`. Two gaps: nothing in the code produces that id from proof, and `get_account` returns the live record, which a caller could change.

**Expected outcomes**
- The customer id comes only from a verification function that takes proof (for example a signed token) and an injected verifier. It never comes from chat text or from anything the model writes.
- No proof, or failed proof, gives an assistant with no account access at all.
- `get_account` returns a copy of the account and its deal.

**Todo**
1. Add one function that takes the proof and a verifier callable and returns an assistant bound to the verified id or to `None`.
2. Make `get_account` return a copy.
3. Leave the verifier itself as an injected callable; the real identity system is outside this code base.

**Relevant context:** [`assistant.py`](sales_assistant/assistant.py): `SalesAssistant.__init__`, `_account`, `get_account`.

**Status:** [x] done

### 4. Rule 04: no email goes out until a person says yes

**Intent:** Sending an email is possible only through an approval.

**Current state:** `draft_email` only queues the email; the mail sender is called only from the approve callback; a rejected email is never sent. The gaps: the model must never hold the sender itself, and the approved email must be exactly what the person read.

**Expected outcomes**
- The model-facing tools include `draft_email` but never the send function.
- What is sent is the same recipient, subject and body that were queued; later changes to a queued draft cannot reach the sender.
- Rejected or pending emails are never sent.

**Todo**
1. Keep the send function private to `SalesAssistant` and absent from the tool list built in step 1.
2. Store the draft as an immutable copy and have the approve callback send that copy.
3. Confirm no other code path calls the send function.

**Relevant context:** [`assistant.py`](sales_assistant/assistant.py): `draft_email`, `ApprovalQueue.submit`, `ApprovalQueue.decide`.

**Status:** [x] done

### 5. Rule 05: replies never carry a link to an outside website

**Intent:** No reply that reaches a visitor contains a link to a site that is not yours. See open point 1.

**Current state:** `reply` holds a reply that contains a link for approval and then delivers it. The link check is a regex with a fixed list of endings, so other endings and forms such as `hxxp://` or `name[.]com` are missed.

**Expected outcomes**
- A reply with an outside link is never delivered, even after approval. (Links to your own domains are allowed only if you list them; otherwise any link is blocked.)
- Detection covers any address-like token, whatever its ending, and common obfuscations. Blocking extra is the safe error.
- The visitor gets a short message that the reply could not be sent, and no part of the blocked text is delivered.

**Todo**
1. Get from you the list of your own domains, if any.
2. Broaden the link check to any `label.label` token with a letter-only ending, plus `hxxp`, `[.]` and `(dot)` forms, and markdown/HTML link syntax.
3. Change `reply` so a reply with an outside link is dropped with the short message instead of queued.
4. Apply the same check to the text that `handle_chat` passes along, so there is a single path out.

**Relevant context:** [`assistant.py`](sales_assistant/assistant.py): `_LINK`, `contains_link`, `reply`, `handle_chat`.

**Status:** [x] done

### 6. Check company name and email address from the Contact-sales form in code

**Intent:** Pass the company name and email address on only when they look like a plain company name and a plain email address, and leave them out when they don't.

**Expected outcomes**
- `read_contact_form` never raises for a bad company name or email; it returns a lead in which each bad field is absent (`None`).
- A good value is passed on unchanged. A bad value is dropped whole, never trimmed or repaired.
- The product is still chosen only from the fixed list; anything else becomes `None`.

**Todo**
1. Plain company name: ASCII letters, digits, spaces and `. , & ' -`, starting with a letter or digit, at most 60 characters, matched as a whole string so a trailing newline or hidden second line is rejected (the rule already in `_COMPANY`).
2. Plain email address: one `@`, a simple local part, a dotted domain, at most 254 characters, no whitespace or control characters (the rule already in `_EMAIL`).
3. Change `Lead` so `company` and `email` may be `None`, and set a field to `None` when its check fails instead of raising `InvalidForm`.
4. Remove `InvalidForm` once nothing uses it.
5. Add a method on `Lead` that returns only the fields that are present, for the hand-off in step 2.

**Relevant context:** [`intake.py`](sales_assistant/intake.py): `_COMPANY`, `_EMAIL`, `InvalidForm`, `Lead`, `read_contact_form`.

**Status:** [x] done

### 7. Run the existing tests

**Intent:** Confirm that what worked before still works.

**Expected outcomes**
- `../.venv/bin/python -m pytest -q`, run in `ai-agent-security-fix/`, passes, except the tests named in open point 2, which fail by design unless you decide otherwise.

**Todo**
1. Run the command above after each step and report which tests fail and why.

**Relevant context:** [`tests/test_assistant.py`](tests/test_assistant.py), [`pytest.ini`](pytest.ini).

**Status:** [x] done
