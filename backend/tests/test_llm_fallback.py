"""LLM fallback: structured JSON actions are validated and executed exactly like rule-parsed ones."""

import json

from app.intelligence.llm.base import LLMProvider
from app.services import voice_engine
from tests.conftest import Bill


class FakeProvider(LLMProvider):
    def __init__(self, payload: str) -> None:
        self.payload = payload
        self.calls = 0

    @property
    def provider_name(self) -> str:
        return "fake"

    @property
    def model_name(self) -> str:
        return "fake"

    async def complete_json(self, system_prompt: str, user_prompt: str) -> str:
        self.calls += 1
        assert "utterance" in user_prompt and "catalog_products" in user_prompt
        return self.payload


def test_llm_used_when_rules_cannot_parse(client, monkeypatch):
    actions = {
        "actions": [
            {"type": "set_party", "name": "Amit"},
            {"type": "add_item", "product": "DAP", "quantity": 2, "rate": 1400, "gst": 5},
            {"type": "set_freight", "amount": 75},
        ]
    }
    provider = FakeProvider(json.dumps(actions))
    monkeypatch.setattr(voice_engine, "create_provider", lambda: provider)
    bill = Bill(client, "SALES", language="en")
    bill.say("zzz bhaiyya amit ko do dap ki bori bhej dena aur gaadi ka bhada")
    inv = bill.invoice
    assert provider.calls == 1
    assert bill.last["parser"] == "llm"
    assert inv["party_name"] == "Amit Sharma" and inv["freight"] == 75
    assert inv["items"][0]["product_name"] == "DAP 50kg" and inv["items"][0]["rate"] == 1400


def test_rules_win_when_sentence_is_simple(client, monkeypatch):
    provider = FakeProvider(json.dumps({"actions": []}))
    monkeypatch.setattr(voice_engine, "create_provider", lambda: provider)
    bill = Bill(client, "SALES", language="en")
    bill.say("DAP 2 bag")
    assert provider.calls == 0 and bill.last["parser"] == "rules"


def test_invalid_llm_output_never_changes_bill(client, monkeypatch):
    for payload in ("not json at all", json.dumps({"actions": [{"type": "drop_database"}]}), json.dumps({"nope": 1})):
        monkeypatch.setattr(voice_engine, "create_provider", lambda p=payload: FakeProvider(p))
        bill = Bill(client, "SALES", language="en")
        out = bill.say("qwerty asdf zxcv")
        assert out["status"] in ("unclear", "error")
        assert bill.invoice["items"] == []


def test_llm_cannot_sneak_in_unknown_product(client, monkeypatch):
    payload = json.dumps({"actions": [{"type": "add_item", "product": "Gold Bars", "quantity": 5}]})
    monkeypatch.setattr(voice_engine, "create_provider", lambda: FakeProvider(payload))
    bill = Bill(client, "SALES", language="en")
    bill.say("please add some gold bars qwerty")
    assert bill.invoice["items"] == [] and "couldn't find" in bill.reply()
