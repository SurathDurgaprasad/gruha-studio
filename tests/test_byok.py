"""Bring your own key: the web studio uses the visitor's X-Anthropic-Key for that request only.

No network: a stand-in `anthropic` module records which key each client was built with.
"""
import json
import logging
import sys
import threading
import types
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from realestate_studio.webapp import make_handler  # noqa: E402

KEY = "sk-ant-api03-TESTONLY" + "x" * 40          # shaped like a key; not a real one
SERVER_KEY = "sk-ant-api03-SERVERONLY" + "y" * 40
FACTS = json.loads((ROOT / "sample/neeladri-1204.json").read_text())

AI = {"description": [{"text": "A bright 3 BHK apartment in Kondapur, Hyderabad.", "facts": ["bhk", "locality", "city"]},
                      {"text": "It comes with a private helipad.", "facts": ["amenities"]}],
      "social": {"instagram": [], "facebook": [], "linkedin": []},
      "whatsapp": {"short": [], "broadcast": []}, "reel_voiceover": []}


class Fake:
    """Stand-in for the anthropic SDK. `built` lists the api_key of every client made."""

    def __init__(self, fail=False):
        self.built, self.fail = [], fail
        fake = self

        class Resp:
            stop_reason = "end_turn"
            model = "claude-opus-5-6"
            content = [types.SimpleNamespace(type="text", text=json.dumps(AI))]

        def create(**kw):
            if fake.fail:
                raise RuntimeError(f"401 invalid x-api-key {fake.built[-1]}")   # an SDK error that echoes the key
            return Resp()

        class Anthropic:
            def __init__(self, api_key=None):
                fake.built.append(api_key)
                self.beta = types.SimpleNamespace(messages=types.SimpleNamespace(create=create))

        self.module = types.SimpleNamespace(Anthropic=Anthropic)


@pytest.fixture
def server(tmp_path):
    started = []

    def start(rate_limit=0):
        srv = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(tmp_path, rate_limit=rate_limit))
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        started.append(srv)
        return f"http://127.0.0.1:{srv.server_port}"
    yield start
    for s in started:
        s.shutdown()


def call(url, body=None, headers=None, method="POST"):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data, {"Content-Type": "application/json", **(headers or {})}, method=method)
    try:
        with urllib.request.urlopen(req) as r:
            return r.status, dict(r.headers), r.read().decode()
    except urllib.error.HTTPError as e:
        return e.code, dict(e.headers), e.read().decode()


@pytest.fixture
def fake(monkeypatch):
    f = Fake()
    monkeypatch.setitem(sys.modules, "anthropic", f.module)
    monkeypatch.delenv("USE_SERVER_KEY", raising=False)
    monkeypatch.setenv("ANTHROPIC_API_KEY", SERVER_KEY)      # must be ignored by the web endpoints
    return f


def test_header_key_is_used_for_claude(server, fake):
    base = server()
    code, _, text = call(base + "/api/draft", {"facts": FACTS}, {"X-Anthropic-Key": KEY})
    out = json.loads(text)
    assert code == 200 and out["mode"] == "claude" and out["writer"] == "claude"
    assert fake.built == [KEY]
    desc = [l["text"] for l in out["pack"]["description"]]
    assert desc == ["A bright 3 BHK apartment in Kondapur, Hyderabad."]       # helipad held back
    assert any("helipad" in r["text"] for r in out["rejected"])


def test_no_header_means_template_mode_even_with_a_server_key(server, fake):
    base = server()
    code, _, text = call(base + "/api/draft", {"facts": FACTS})
    out = json.loads(text)
    assert code == 200 and out["mode"] == "template" and out["writer"] == "template"
    assert fake.built == []                                   # Claude was never called


def test_server_key_only_with_explicit_opt_in(server, fake, monkeypatch):
    monkeypatch.setenv("USE_SERVER_KEY", "1")
    base = server()
    code, _, text = call(base + "/api/draft", {"facts": FACTS})
    assert code == 200 and json.loads(text)["mode"] == "claude"
    assert fake.built == [None]                               # the SDK's own credentials, not a header


def test_key_never_echoed_in_responses_logs_or_files(server, fake, tmp_path, capsys, caplog):
    caplog.set_level(logging.DEBUG)
    base = server()
    seen = []
    seen.append(call(base + "/api/draft", {"facts": FACTS}, {"X-Anthropic-Key": KEY}))
    fake.fail = True                                          # an SDK error whose message holds the key
    code, headers, text = call(base + "/api/draft", {"facts": FACTS}, {"X-Anthropic-Key": KEY})
    seen.append((code, headers, text))
    out = json.loads(text)
    assert code == 200 and out["mode"] == "template" and "RuntimeError" in out["note"]
    seen.append(call(base + "/api/draft", {"facts": {"bad": 1}}, {"X-Anthropic-Key": KEY}))
    seen.append(call(base + "/api/draft", {"facts": FACTS}, {"X-Anthropic-Key": "not a key!"}))
    assert seen[-1][0] == 400
    for code, headers, text in seen:
        assert KEY not in text and KEY not in json.dumps(headers) and "not a key!" not in text
    cap = capsys.readouterr()
    assert KEY not in cap.out + cap.err and KEY not in caplog.text
    for f in tmp_path.rglob("*"):
        if f.is_file():
            assert KEY.encode() not in f.read_bytes(), f


def test_cors_allows_pages_origin_and_the_key_header(server, fake):
    base = server()
    code, headers, _ = call(base + "/api/draft", None, {"Origin": "https://surathdurgaprasad.github.io",
                                                        "Access-Control-Request-Headers": "x-anthropic-key"}, "OPTIONS")
    assert code == 204
    assert headers["Access-Control-Allow-Origin"] == "https://surathdurgaprasad.github.io"
    assert "X-Anthropic-Key" in headers["Access-Control-Allow-Headers"]
    _, headers, _ = call(base + "/api/draft", None, {"Origin": "http://localhost:8000"}, "OPTIONS")
    assert headers["Access-Control-Allow-Origin"] == "http://localhost:8000"
    _, headers, _ = call(base + "/api/draft", None, {"Origin": "https://evil.example"}, "OPTIONS")
    assert "Access-Control-Allow-Origin" not in headers


def test_publish_uses_the_previewed_claude_copy_after_the_facts_check(server, fake):
    base = server()
    _, _, text = call(base + "/api/draft", {"facts": FACTS}, {"X-Anthropic-Key": KEY})
    pack = json.loads(text)["pack"]
    pack["description"].append({"text": "Guaranteed returns of 12% a year.", "facts": []})   # tampered in the browser
    facts = dict(FACTS, photos=[])
    code, _, text = call(base + "/api/publish", {"facts": facts, "approved_by": "Ravi", "pack": pack})
    out = json.loads(text)
    assert code == 200, out
    assert any("Guaranteed" in r["text"] for r in out["held_back"])
    page = urllib.request.urlopen(base + out["base"] + "listing/index.html").read().decode()
    assert "A bright 3 BHK apartment in Kondapur" in page and "Guaranteed" not in page
    assert fake.built == [KEY]                               # publishing did not call Claude again


def test_rate_limit(server, fake):
    base = server(rate_limit=2)
    codes = [call(base + "/api/draft", {"facts": FACTS})[0] for _ in range(3)]
    assert codes == [200, 200, 429]
