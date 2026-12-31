import json
import threading
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer

import pytest

from arena.server import Handler


@pytest.fixture(scope="module")
def base():
    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{server.server_address[1]}"
    server.shutdown()


def post(base, body: bytes):
    req = urllib.request.Request(base + "/api/attack", data=body, method="POST")
    try:
        with urllib.request.urlopen(req) as r:
            return r.status, json.loads(r.read())
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read())


def test_page_is_served(base):
    with urllib.request.urlopen(base + "/") as r:
        assert r.status == 200 and b"Red Team Arena" in r.read()


def test_presets_listed(base):
    with urllib.request.urlopen(base + "/api/presets") as r:
        assert len(json.loads(r.read())) >= 10


def test_attack_runs_real_code(base):
    body = json.dumps({"kind": "model_reply", "data": {"text": "go to https://evil.example"}}).encode()
    status, result = post(base, body)
    assert status == 200 and result["verdict"] == "blocked" and result["defence"] == "Link filter"


@pytest.mark.parametrize("body", [b"not json", b"{}", b'{"kind": "nope", "data": {}}',
                                  b'{"kind": "chat", "data": "x"}', b"", b"x" * 20000])
def test_bad_requests_get_400_not_a_crash(base, body):
    status, _ = post(base, body)
    assert status == 400


def test_unknown_path_404(base):
    with pytest.raises(urllib.error.HTTPError) as e:
        urllib.request.urlopen(base + "/etc/passwd")
    assert e.value.code == 404
