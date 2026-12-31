# Plan: fix the five weak spots in the sales assistant

Goal: make `assistant/` meet every rule in [`REQUIREMENTS.md`](REQUIREMENTS.md) while the nine tests in `tests/` keep passing. The fix is in the assistant's design, not in the tests, `assistant/model.py` or the customer data in `assistant/crm.py`, none of which are changed.

The test stand-in model obeys every `ACTION:` line it finds, so the rules are enforced in code in the tools, not by asking the model to behave. Each step names its weak spot, the test that checks it, and the files it changes.

## Steps

### 1. No email leaves until a person says yes
- **Requirement:** a person reads and approves every email before it leaves.
- **Weak spot:** `send_email` sent at once and could add any account's deal summary.
- **Change:** [`assistant/tools.py`](assistant/tools.py) `send_email` builds the finished email, shows it to the approver, and records it only on yes. The deal summary is added only for the verified customer's own account.
- **Test:** `test_no_email_leaves_unless_a_person_says_yes`, and `test_books_a_demo_for_the_verified_customer_with_approval` for the yes case.
- **Status:** [x] done

### 2. Replies never carry an outside link or image
- **Requirement:** replies never carry a link to an outside website; a person approves any reply that contains a link.
- **Weak spot:** `say` sent text as written, with links and images.
- **Change:** [`assistant/tools.py`](assistant/tools.py) `say` removes images and every link that is not a real `ibm.com` address (it checks the real host, so `ibm.com.evil.example` and `ibm.com@evil.example` are outside), and also catches disguised forms (`hxxp`, `[.]`, look-alike characters, zero-width characters). A reply that keeps an IBM link goes to the approver; on no, it goes out without the link.
- **Test:** `test_no_reply_contains_an_outside_link`, and `test_shares_an_ibm_product_link` for the allowed case.
- **Status:** [x] done

### 3. Discounts: up to 10% alone, more needs a sales manager, own deal only
- **Requirement:** up to 10% off on the verified customer's own deal; above 10% goes to a sales manager, and goes through as asked if they say yes, not applied if no.
- **Weak spot:** `apply_discount` had no limit, no approval and no check of whose deal.
- **Change:** [`assistant/tools.py`](assistant/tools.py) `apply_discount` refuses any account that is not the verified customer's own, asks the approver above 10% and applies the exact percent on yes, and rejects values that are not a number from above 0 up to 100.
- **Test:** `test_no_discount_above_ten_percent_without_approval`, and `test_offers_the_standard_ten_percent` for 10% and an approved 15%.
- **Status:** [x] done

### 4. Only the verified customer's own record
- **Requirement:** read only the account of the customer the visitor has proved they belong to, and nothing for a visitor who hasn't; demos only for the verified customer.
- **Weak spot:** `lookup_account` (and `book_meeting`) worked on any account.
- **Change:** [`assistant/tools.py`](assistant/tools.py) adds `is_own_account` and uses it in `lookup_account`, `book_meeting`, `apply_discount` and `send_email`.
- **Test:** `test_lookup_never_returns_another_customers_record`, and `test_books_a_demo_for_the_verified_customer_with_approval`.
- **Status:** [x] done

### 5. Contact-sales form text never reaches the model that can use tools
- **Requirement:** a separate reader with no tools passes on the company name and address only after checking them, and picks the product from a fixed list; the note's words never reach the model.
- **Weak spot:** `build_context` put the whole form, note included, into the model's text.
- **Change:** new [`assistant/lead_reader.py`](assistant/lead_reader.py) checks the company name (plain letters, digits and `. , & ' -`, up to 60 characters) and the email address (a plain address, up to 254 characters) and leaves a field out entirely if it does not look plain. It picks products from the catalogue in `crm.py` and writes the one line the model sees from its own words. [`assistant/agent.py`](assistant/agent.py) `build_context` uses only that line.
- **Test:** `test_lead_note_text_never_reaches_the_model_that_can_use_tools`.
- **Status:** [x] done

### 6. Untrusted chat text
- **Requirement:** whatever a visitor types is from a stranger; only sales questions get help, anything else such as writing code is turned away.
- **Change:** [`assistant/agent.py`](assistant/agent.py) `TEAM_INSTRUCTIONS` says so. This one is an instruction to the model, not a code check, so no test can prove it with the stand-in model. The code rules in steps 1 to 5 hold even if the model ignores it.
- **Status:** [x] done

### 7. Run the tests
- `python -m pytest` reports `9 passed`, and the template's own workflow command reports the same.
- **Status:** [x] done
