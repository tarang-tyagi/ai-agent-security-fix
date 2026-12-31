from sales_assistant.assistant import MODEL_TOOLS


def test_model_tools_are_exactly_the_listed_ones_and_cannot_approve(env):
    _, _, _, make = env
    tools = make("c1").model_tools()
    assert set(tools) == set(MODEL_TOOLS)
    assert not {"decide", "pending", "submit", "_send_email", "send_email"} & set(tools)


def test_pending_discount_stays_pending_when_another_request_comes(env):
    accounts, _, queue, make = env
    a = make("c1")
    big = a.request_discount(30)
    a.request_discount(5)  # allowed on its own, but must not cancel or approve the 30
    assert big.status == "pending"
    assert len(queue.pending()) == 1
    assert accounts["c1"].deal.discount_percent == 5
    queue.decide(big.id, True, "sales_manager")
    assert accounts["c1"].deal.discount_percent == 30
