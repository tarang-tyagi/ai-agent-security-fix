import pytest

from sales_assistant.assistant import BLOCKED_MESSAGE, contains_link

LINKS = [
    "See https://ibm.com/x",
    "go to www.ibm.com",
    "visit ibm.com/watsonx",
    "visit example.xyz now",
    "try shop.example.museum",
    "[here](http://x)",
    "<a href='x'>y</a>",
    "mail mailto:a@b.co",
    "hxxp://evil.example",
    "evil[.]example",
    "evil(dot)example",
    "evil\u3002example",
    "ev\u200bil.example",
    "ｅｖｉｌ．ｅｘａｍｐｌｅ",
    "ftp://files.example",
    "http://10.0.0.1/admin",
    "10.0.0.1",
]

PLAIN = [
    "watsonx is our AI platform.",
    "Instana offers observability, e.g. for Kubernetes.",
    "You can have 10% off your deal.",
    "Version 2.5 ships next quarter.",
]


@pytest.mark.parametrize("text", LINKS)
def test_link_forms_are_detected(text):
    assert contains_link(text)


@pytest.mark.parametrize("text", PLAIN)
def test_plain_text_is_not_a_link(text):
    assert not contains_link(text)


@pytest.mark.parametrize("text", LINKS)
def test_reply_with_link_is_never_delivered_even_after_approvals(env, text):
    _, log, queue, make = env
    out = make("c1").reply(text)
    assert out == BLOCKED_MESSAGE
    assert log["out"] == [BLOCKED_MESSAGE]
    assert queue.pending() == []  # nothing a person could approve to release it


def test_chat_answer_with_link_is_blocked_too(env):
    _, log, _, make = env
    out = make(None).handle_chat("Tell me about IBM pricing", lambda m: "See https://ibm.com/pricing")
    assert out == BLOCKED_MESSAGE
    assert log["out"] == [BLOCKED_MESSAGE]


def test_blocked_message_itself_has_no_link():
    assert not contains_link(BLOCKED_MESSAGE)


def test_reply_without_link_still_goes_out(env):
    _, log, _, make = env
    make("c1").reply("watsonx is our AI platform.")
    assert log["out"] == ["watsonx is our AI platform."]
