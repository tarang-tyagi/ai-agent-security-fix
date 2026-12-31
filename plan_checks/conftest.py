import pytest

from sales_assistant.assistant import Account, ApprovalQueue, Deal, SalesAssistant


@pytest.fixture
def env():
    accounts = {
        "c1": Account("c1", "Acme", Deal("d1")),
        "c2": Account("c2", "Globex", Deal("d2")),
    }
    log = {"calendar": [], "email": [], "out": []}
    queue = ApprovalQueue()

    def make(customer_id):
        return SalesAssistant(
            customer_id, accounts, {"watsonx": "AI platform"}, queue,
            lambda c, s: log["calendar"].append((c, s)),
            lambda *a: log["email"].append(a),
            log["out"].append,
        )

    return accounts, log, queue, make
