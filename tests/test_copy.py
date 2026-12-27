import json
from types import SimpleNamespace

import pytest

from restudio.copywriting import (
    AnthropicCopyProvider, CHANNELS, CopyError, TemplateCopyProvider, get_provider,
)
from restudio.factcheck import check_text


def test_template_has_two_variants_per_channel(facts):
    bundle = TemplateCopyProvider().generate(facts)
    for ch in CHANNELS:
        assert len(bundle[ch]) >= 2, ch
        assert len(set(bundle[ch])) == len(bundle[ch]), f"{ch} variants must differ"


def test_template_is_deterministic(facts):
    assert TemplateCopyProvider().generate(facts) == TemplateCopyProvider().generate(facts)


def test_every_template_caption_passes_facts_check(facts):
    bundle = TemplateCopyProvider().generate(facts)
    for ch, variants in bundle.items():
        for i, text in enumerate(variants):
            r = check_text(facts, text, f"{ch}_{i}")
            assert r.ok, [str(e) for e in r.errors]


def test_channel_shapes(facts):
    b = TemplateCopyProvider().generate(facts)
    assert all("#" in t for t in b["instagram"])
    assert all("*" in t for t in b["whatsapp"])  # WhatsApp bold markup
    assert all(len(t) <= 700 for t in b["whatsapp"])
    assert all(len(t) >= 400 for t in b["portal"])


def test_template_reflects_facts_changes(facts):
    facts.bhk = 2
    facts.bedrooms = 2
    b = TemplateCopyProvider().generate(facts)
    assert "2 BHK" in b["instagram"][0]


# ---------------- Anthropic provider (mocked, no network) ----------------
class FakeMessages:
    def __init__(self, payload, stop_reason="end_turn"):
        self.payload = payload
        self.stop_reason = stop_reason
        self.calls = []

    def create(self, **kwargs):
        self.calls.append(kwargs)
        return SimpleNamespace(
            stop_reason=self.stop_reason,
            content=[SimpleNamespace(type="thinking", thinking=""),
                     SimpleNamespace(type="text", text=self.payload)],
        )


def fake_client(payload, stop_reason="end_turn"):
    msgs = FakeMessages(payload, stop_reason)
    return SimpleNamespace(beta=SimpleNamespace(messages=msgs)), msgs


def llm_payload(extra=""):
    v = "Spacious 3 BHK at Aranya Heights, Neelgiri Nagar. ₹1.25 Cr." + extra
    return json.dumps({ch: [v, v + " Enquire today."] for ch in CHANNELS})


def test_anthropic_provider_parses_and_appends_disclosures(facts):
    client, msgs = fake_client(llm_payload())
    bundle = AnthropicCopyProvider(client=client).generate(facts)
    assert set(bundle) == set(CHANNELS)
    for ch in CHANNELS:
        for t in bundle[ch]:
            assert check_text(facts, t).ok
    call = msgs.calls[0]
    assert call["model"] == "claude-opus-5-5"
    assert "SAMPLE-RERA-0000" in call["messages"][0]["content"]


def test_anthropic_hallucination_is_caught_by_facts_check(facts):
    client, _ = fake_client(llm_payload(" Guaranteed returns and a rooftop helipad!"))
    bundle = AnthropicCopyProvider(client=client).generate(facts)
    r = check_text(facts, bundle["instagram"][0])
    assert {"risky_claim", "unlisted_amenity"} <= {e.code for e in r.errors}


def test_anthropic_refusal_raises(facts):
    client, _ = fake_client("", stop_reason="refusal")
    with pytest.raises(CopyError, match="refus"):
        AnthropicCopyProvider(client=client).generate(facts)


def test_anthropic_bad_json_raises(facts):
    client, _ = fake_client("not json at all")
    with pytest.raises(CopyError, match="JSON"):
        AnthropicCopyProvider(client=client).generate(facts)


def test_anthropic_json_in_code_fence_ok(facts):
    client, _ = fake_client("```json\n" + llm_payload() + "\n```")
    assert AnthropicCopyProvider(client=client).generate(facts)["portal"]


def test_get_provider_default_is_template():
    assert isinstance(get_provider(None, env={}), TemplateCopyProvider)


def test_get_provider_anthropic_requires_key():
    with pytest.raises(CopyError, match="ANTHROPIC_API_KEY"):
        get_provider("anthropic", env={})


def test_get_provider_anthropic_with_key_uses_env_not_hardcoded():
    client, _ = fake_client(llm_payload())
    p = get_provider("anthropic", env={"ANTHROPIC_API_KEY": "test-placeholder"}, client=client)
    assert isinstance(p, AnthropicCopyProvider)
