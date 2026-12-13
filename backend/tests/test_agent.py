"""AI agent: rules-only intent mapping, knowledge retrieval, LLM output validation and safety guards."""

import json
import re
from pathlib import Path

import pytest

from app.agent import engine as agent_engine
from app.agent import knowledge
from app.agent.engine import guard
from app.agent.schemas import ROUTES, AgentRequest, AgentResponse
from app.intelligence.llm.base import LLMProvider


def ask(client, message: str, **extra) -> dict:
    res = client.post("/api/v1/agent/chat", json={"message": message, **extra})
    assert res.status_code == 200, res.text
    return res.json()


def types(out: dict) -> list[str]:
    return [a["type"] for a in out["actions"]]


@pytest.mark.parametrize(
    "message,route",
    [
        ("Take me to the customer management page.", "customers"),
        ("Where can I check my inventory?", "items"),
        ("open settings", "settings"),
        ("go to suppliers", "suppliers"),
        ("grahak dikhao", "customers"),
        ("स्टॉक कहाँ है", "items"),
        ("show me saved bills", "saved"),
    ],
)
def test_navigation_phrases(client, message, route):
    out = ask(client, message)
    assert out["intent"] == "navigation" and out["parser"] == "rules"
    assert out["actions"] == [{"type": "navigate", "route": route}]


def test_how_to_create_invoice_starts_guided_walkthrough(client):
    out = ask(client, "How do I create a sales invoice?")
    assert out["intent"] == "guided_workflow"
    assert out["actions"] == [{"type": "navigate", "route": "invoices"}]
    g = out["guidance"]
    assert g["enabled"] is True and g["workflow"] == "sales_invoice"
    targets = [s["target"] for s in g["steps"]]
    assert targets == ["create-invoice", "customer-select", "add-item", "product-select", "quantity-input", "add-to-bill", "save-invoice"]
    assert all(s["waitForUserAction"] is True and s["route"] == "invoices" for s in g["steps"])
    assert [s["id"] for s in g["steps"]][:2] == ["step-1", "step-2"]
    assert "sales_invoice" in out["sources"] and out["requires_confirmation"] is False


def test_purchase_invoice_help_guides_purchase_bill(client):
    out = ask(client, "Help me create a purchase invoice.")
    assert out["actions"] == [{"type": "navigate", "route": "bills"}]
    targets = [s["target"] for s in out["guidance"]["steps"]]
    assert targets[1] == "supplier-select" and "rate-input" in targets


@pytest.mark.parametrize(
    "message,workflow,route,first",
    [
        ("Where do I add a new customer?", "add_customer", "customers", "add-customer"),
        ("how do I add a supplier", "add_supplier", "suppliers", "add-supplier"),
        ("how to add a new product", "add_product", "items", "add-product"),
        ("show me how to record a payment", "record_payment", "receipts", "receipt-direction"),
        ("naya grahak kaise jodu", "add_customer", "customers", "add-customer"),
    ],
)
def test_where_do_i_add_guides_with_pointer(client, message, workflow, route, first):
    out = ask(client, message)
    assert out["intent"] == "guided_workflow", out
    assert out["actions"] == [{"type": "navigate", "route": route}]
    assert out["guidance"]["workflow"] == workflow and out["guidance"]["steps"][0]["target"] == first


def test_guidance_follows_reply_language(client):
    out = ask(client, "How do I create a sales invoice?", language="hi")
    assert out["guidance"]["steps"][1]["instruction"] == "इस इनवॉइस के लिए ग्राहक चुनिए।"


def test_doing_is_not_guiding(client):
    """Agent Action mode: "create an invoice" opens it and points; it does not start a walkthrough."""
    out = ask(client, "Create a sales invoice")
    assert out["guidance"] is None
    assert types(out) == ["open_create_invoice_form", "highlight"]
    assert out["actions"][1]["target"] == "customer-select"


def test_what_is_explains_without_navigating(client):
    out = ask(client, "What is a purchase invoice?")
    assert out["intent"] == "information" and out["actions"] == []
    assert "supplier" in out["message"].lower()


def test_create_invoice_for_named_customer_finds_them_read_only(client):
    out = ask(client, "Create a sales invoice for Amit")
    assert out["intent"] == "create_invoice"
    assert "Amit Sharma" in out["message"]
    assert types(out) == ["open_create_invoice_form", "highlight"]
    # The agent itself never changes data: no draft bill or party was touched by this call.
    assert all(a["type"] not in {"select_party", "save_invoice"} for a in out["actions"])


def test_create_invoice_for_unknown_customer_offers_to_add(client):
    out = ask(client, "create an invoice for Zyxwvut")
    assert "couldn't find" in out["message"]


def test_reports(client):
    out = ask(client, "Show me this month's sales report.")
    assert out["intent"] == "report"
    assert out["actions"][0]["type"] == "open_report"
    assert out["actions"][0]["kind"] == "sales" and out["actions"][0]["period"] == "this_month"
    out = ask(client, "purchase report last month")
    assert out["actions"][0]["kind"] == "purchase" and out["actions"][0]["period"] == "last_month"


def test_search_records(client):
    out = ask(client, "find customer amit")
    assert out["actions"] == [{"type": "search_records", "route": "customers", "query": "amit"}]


def test_save_request_never_saves(client):
    out = ask(client, "save the invoice")
    assert "save_invoice" not in types(out)
    assert {"type": "highlight", "target": "save-invoice", "note": None} in out["actions"]


def test_business_questions_still_answered(client):
    out = ask(client, "Who owes us the most money?")
    assert out["intent"] == "business_question" and out["actions"] == []


def test_app_help(client):
    out = ask(client, "How do I use this application?")
    assert "Dashboard" in out["message"] and "Udhaar" in out["message"]


def test_unknown_is_safe(client):
    out = ask(client, "blorp fizz wibble")
    assert out["intent"] == "unknown" and out["actions"] == [] and out["parser"] == "none"
    assert out["suggestions"]


def test_request_validation(client):
    assert client.post("/api/v1/agent/chat", json={"message": ""}).status_code == 422
    assert client.post("/api/v1/agent/chat", json={"message": "x" * 501}).status_code == 422


# ------------------------------------------------------------------ knowledge base
def test_knowledge_routes_exist_in_frontend():
    routes_ts = Path(__file__).resolve().parents[2] / "frontend" / "src" / "lib" / "routes.ts"
    union = re.search(r"export type RouteId =(.*?)\n\n", routes_ts.read_text(encoding="utf-8"), re.S).group(1)
    frontend = set(re.findall(r"'([a-z-]+)'", union))
    assert set(ROUTES) == frontend
    for m in knowledge.modules():
        assert m.route in ROUTES, m.id
        assert m.sections, m.id


def test_retrieval_finds_relevant_module():
    assert knowledge.retrieve("how to add opening stock for a product")[0].module.id == "inventory"
    assert knowledge.retrieve("record money received from customer")[0].module.id == "receipts"


# ------------------------------------------------------------------ LLM output is validated and guarded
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
        assert "knowledge" in user_prompt and "routes" in user_prompt
        return self.payload


def _llm(client, monkeypatch, payload) -> tuple[dict, FakeProvider]:
    provider = FakeProvider(payload if isinstance(payload, str) else json.dumps(payload))
    monkeypatch.setattr(agent_engine, "create_provider", lambda: provider)
    return ask(client, "qwzx something the rules cannot place"), provider


def test_llm_actions_are_allowlisted(client, monkeypatch):
    out, provider = _llm(
        client,
        monkeypatch,
        {
            "message": "Here you go.",
            "intent": "navigation",
            "actions": [
                {"type": "open_inventory"},  # alias -> navigate items
                {"type": "navigate", "route": "/admin/secret"},  # invented route: dropped
                {"type": "run_js", "code": "alert(1)"},  # unknown action: dropped
                {"type": "save_invoice"},  # not enabled yet: dropped
            ],
        },
    )
    assert provider.calls == 1 and out["parser"] == "llm"
    assert out["actions"] == [{"type": "navigate", "route": "items"}]


@pytest.mark.parametrize("payload", ["not json", json.dumps({"actions": []}), json.dumps({"message": ""})])
def test_bad_llm_output_falls_back_safely(client, monkeypatch, payload):
    out, provider = _llm(client, monkeypatch, payload)
    assert provider.calls == 1 and out["actions"] == [] and out["parser"] in {"none", "rules"}


def test_rules_answer_before_llm(client, monkeypatch):
    provider = FakeProvider("{}")
    monkeypatch.setattr(agent_engine, "create_provider", lambda: provider)
    ask(client, "open settings")
    assert provider.calls == 0


def test_guard_forces_confirmation_for_writes():
    resp = AgentResponse(message="ok", actions=[{"type": "save_invoice"}, {"type": "navigate", "route": "invoices"}])
    out = guard(resp, enabled={"save_invoice", "navigate"})
    assert out.requires_confirmation is True
    out = guard(AgentResponse(message="ok", actions=[{"type": "save_invoice"}]))
    assert out.actions == [] and out.requires_confirmation is False


def test_engine_language_templates(client):
    out = ask(client, "open customers", language="mr")
    assert "उघडत" in out["message"]
    assert AgentRequest(message="hi").language == "auto"


# ---------------------------------------------------------------- guidance validation
def test_guidance_schema_rejects_unknown_targets_and_duplicate_ids():
    from pydantic import ValidationError

    from app.agent.schemas import Guidance

    with pytest.raises(ValidationError):
        Guidance.model_validate({"steps": [{"id": "a", "target": "body > div:nth-child(3)", "instruction": "x"}]})
    with pytest.raises(ValidationError):
        Guidance.model_validate({"steps": [{"id": "a", "target": "add-item", "instruction": "x"}, {"id": "a", "target": "save-invoice", "instruction": "y"}]})
    with pytest.raises(ValidationError):
        Guidance.model_validate({"enabled": True, "steps": []})
    with pytest.raises(ValidationError):  # no arbitrary extras (e.g. a script or a selector)
        Guidance.model_validate({"steps": [{"id": "a", "target": "add-item", "instruction": "x", "selector": "#x"}]})
    g = Guidance.model_validate({"steps": [{"id": "a", "target": "add_item", "instruction": "x"}]})
    assert g.steps[0].target == "add-item"  # legacy names are normalised


def test_frontend_and_backend_target_catalogues_match():
    from app.agent.schemas import TARGETS

    ts = (Path(__file__).resolve().parents[2] / "frontend/src/agent/targets.ts").read_text(encoding="utf-8")
    base = ts[ts.index("const BASE = {"): ts.index("} as const satisfies")]
    front = set(re.findall(r"^\s*'?([a-z-]+)'?: \{ label", base, re.M))
    assert front == {t for t in TARGETS if not t.startswith("nav-")}


def test_every_workflow_builds_in_every_language():
    from app.agent import workflows

    for wf in workflows.WORKFLOWS:
        for lang in ("en", "hi", "mr"):
            g = workflows.build(wf, lang)
            assert g is not None and g.steps and all(s.route == workflows.route_of(wf) for s in g.steps)
    assert workflows.build("nope") is None


def test_llm_named_workflow_becomes_guidance_and_navigation(client, monkeypatch):
    out, _ = _llm(client, monkeypatch, {"message": "Let me show you.", "intent": "guidance",
                                        "actions": [{"type": "start_guidance", "workflow": "add_supplier"}]})
    assert out["guidance"]["workflow"] == "add_supplier" and out["intent"] == "guided_workflow"
    assert out["actions"] == [{"type": "navigate", "route": "suppliers"}]


def test_llm_custom_steps_are_validated(client, monkeypatch):
    ok, _ = _llm(client, monkeypatch, {"message": "Here.", "guidance": {"enabled": True, "steps": [
        {"id": "s1", "target": "add-item", "instruction": "Click Add item", "route": "invoices"}]}})
    assert ok["guidance"]["steps"][0]["target"] == "add-item"
    assert ok["actions"] == [{"type": "navigate", "route": "invoices"}]
    bad, _ = _llm(client, monkeypatch, {"message": "Here.", "guidance": {"enabled": True, "steps": [
        {"id": "s1", "target": "#delete-everything", "instruction": "Click"}]}})
    assert bad["guidance"] is None and bad["message"] == "Here."
