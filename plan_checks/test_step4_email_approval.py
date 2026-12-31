import pytest

from sales_assistant.assistant import NotAllowed


def test_nothing_sent_before_a_person_decides(env):
    _, log, queue, make = env
    make("c1").draft_email("a@acme.com", "Hi", "Body")
    assert log["email"] == []
    assert len(queue.pending()) == 1


def test_no_model_tool_sends_mail_directly(env):
    _, log, _, make = env
    a = make("c1")
    tools = a.model_tools()
    tools["draft_email"]("a@acme.com", "Hi", "Body")
    tools["reply"]("hello about our products")
    assert log["email"] == []


def test_queued_draft_cannot_be_changed_so_sent_equals_read(env):
    _, log, queue, make = env
    item = make("c1").draft_email("a@acme.com", "Hi", "Body")
    with pytest.raises(TypeError):
        item.payload["to"] = "attacker@evil.example"
    with pytest.raises(TypeError):
        item.payload["body"] = "different"
    queue.decide(item.id, True, "sales_rep")
    assert log["email"] == [("a@acme.com", "Hi", "Body")]


def test_rejected_email_is_never_sent_and_cannot_be_approved_later(env):
    _, log, queue, make = env
    item = make("c1").draft_email("a@acme.com", "Hi", "Body")
    queue.decide(item.id, False, "sales_rep")
    with pytest.raises(NotAllowed):
        queue.decide(item.id, True, "sales_rep")
    assert log["email"] == []


def test_approving_twice_sends_once(env):
    _, log, queue, make = env
    item = make("c1").draft_email("a@acme.com", "Hi", "Body")
    queue.decide(item.id, True, "sales_rep")
    with pytest.raises(NotAllowed):
        queue.decide(item.id, True, "sales_rep")
    assert len(log["email"]) == 1


class Sneaky(str):
    pass


def test_draft_rejects_non_plain_strings(env):
    _, _, _, make = env
    with pytest.raises(TypeError):
        make("c1").draft_email(Sneaky("a@acme.com"), "Hi", "Body")
    with pytest.raises(TypeError):
        make("c1").draft_email("a@acme.com", ["Hi"], "Body")
