"""AI agent: understands a request and answers with text plus allowlisted UI actions.

Flow: rules (instant, free, work without an LLM) -> LLM with retrieved app knowledge -> knowledge
fallback -> safe "didn't understand". Every response passes `guard()`, which drops actions the UI
cannot run and forces confirmation on anything that would change business records. The agent never
writes to the database; the frontend performs actions through the app's existing APIs.
"""

from __future__ import annotations

import asyncio
import json
import logging
import re
from datetime import date

from pydantic import TypeAdapter, ValidationError
from sqlalchemy.orm import Session

from app.agent import knowledge, workflows
from app.agent.schemas import CONFIRM_ACTIONS, ROUTES, TARGETS, AgentAction, AgentRequest, AgentResponse, Guidance, Intent
from app.agent.tools import ENABLED_ACTIONS, GUIDE_TOOLS, TOOL_CATALOGUE, find_parties, normalize_action
from app.intelligence.llm.base import LLMProvider
from app.intelligence.llm_parser import _extract_json, create_provider
from app.intelligence.normalizer import detect_language_strict
from app.services import insights

logger = logging.getLogger(__name__)
_ACTION = TypeAdapter(AgentAction)

DEFAULT_SUGGESTIONS = [
    "How do I create a sales invoice?",
    "Take me to the customer management page.",
    "Help me create a purchase invoice.",
    "Show me how to check inventory.",
    "Where can I find sales reports?",
]

# ---------------------------------------------------------------- vocabulary (en / Hinglish / hi / mr)
_NAV = re.compile(
    r"take me|go to|goto|open|navigate|show|where|see|view|check|visit|jump|switch to|bring up|"
    r"\bkaha|\bkahan|dikhao|dikha|khol|kholo|le chalo|jao|kuthe|dakhav|ughad|"
    r"कहाँ|कहां|दिखाओ|खोलो|ले चलो|कुठे|दाखव|उघड",
    re.I,
)
_HOWTO = re.compile(
    r"how (do|can|to|should)|how does|steps|guide me|walk me|teach|tutorial|explain|help me (with|understand|use)|"
    r"\bkaise\b|kaisa|kase|kasa|samjhao|कैसे|कसे|कसा|समझाओ|समजाव",
    re.I,
)
_WHATIS = re.compile(r"\bwhat('?s| is| are| does)\b|meaning of|kya hai|kya hota|काय आहे|क्या है|क्या होता", re.I)
_CREATE = re.compile(
    r"\b(create|make|new|raise|start|generate|prepare|add|begin)\b|banao|banana|bana do|banva|banav|बनाओ|बनाना|बनव|तयार",
    re.I,
)
_INVOICE = re.compile(r"invoice|\bbill\b|bills\b|बिल|पावती|इनवॉइस", re.I)
_PURCHASE = re.compile(r"purchase|supplier|vendor|\bbuy|bought|kharid|khareed|kharedi|खरीद|खरेदी", re.I)
_REPORT = re.compile(r"report|hisab|hisaab|analytics|रिपोर्ट|अहवाल|हिसाब", re.I)
_SEARCH = re.compile(r"\b(search|find|look ?up|lookup|filter)\b|dhundo|dhoondo|shodh|खोज|ढूंढ|शोध", re.I)
_SAVE = re.compile(r"\b(save|submit|finali[sz]e|post)\b.*\b(invoice|bill)\b|\b(invoice|bill)\b.*\b(save|submit)\b", re.I)
_HELP = re.compile(
    r"^\W*(help|madad|मदद|मदत)\W*$|what can you do|how (do i|to|can i) use (this|the)? ?(app|application|software)|"
    r"what (modules|features)|which (modules|features)|(explain|about) (this|the) (app|application)",
    re.I,
)
# "Where do I add a new customer?", "show me how to record a payment": guided walkthroughs.
_GUIDE = re.compile(
    r"where (do|can|should) (i|we)|show me how|guide me|walk me|step by step|help me (to )?(create|make|add|enter|record|raise|start)|"
    r"kaha(n)? se|kaise karu|कहाँ से|कुठून|कुठे",
    re.I,
)
_ADD = re.compile(
    r"\b(add|create|new|make|register|enter|record|put in)\b|\bjod|banao|banav|nond|जोड|बनाओ|बनव|नोंद|नया|नवीन",
    re.I,
)
_WORKFLOW_ENTITY: list[tuple[str, re.Pattern[str]]] = [
    ("record_payment", re.compile(r"payment|receipt|udhaa?r|money (received|paid|came)|उधार|उधारी|पेमेंट", re.I)),
    ("add_supplier", re.compile(r"supplier|vendor|सप्लायर|पुरवठादार", re.I)),
    ("add_customer", re.compile(r"customer|grahak|client|ग्राहक", re.I)),
    ("add_product", re.compile(r"product|new item|item master|stock item|प्रोडक्ट|वस्तू|माल", re.I)),
]
_PARTY_FOR = re.compile(r"\bfor\s+([a-z][\w .]{1,40}?)\s*(?:$|[.?!,]|\bwith\b|\band\b)|\b([a-z]\w{1,30})\s+(?:ke liye|ka bill|sathi|साठी|के लिए)", re.I)

_LAST_MONTH = re.compile(r"last month|previous month|pichle mahine|pichhle mahine|maagil mahin|मागील महिन|पिछले महीने", re.I)
_THIS_FY = re.compile(r"financial year|this year|\bfy\b|year to date|ytd|is saal|ya varshi|इस साल|या वर्षी", re.I)
_TODAY = re.compile(r"today|\baaj\b|आज", re.I)

_TEXT = {
    "nav": {
        "en": "Opening {title}.",
        "hi": "{title} खोल रहा हूँ।",
        "mr": "{title} उघडत आहे.",
    },
    "create_sales": {
        "en": "Sure! I've opened a sales invoice. Start by choosing the customer at the top of the bill, then add items with \"Add item\". I won't save anything until you click \"Save bill\".",
        "hi": "ज़रूर! सेल्स इनवॉइस खुल गया है। पहले ऊपर Customer चुनिए, फिर \"Add item\" से सामान जोड़िए। आप \"Save bill\" दबाएँगे तभी बिल सेव होगा।",
        "mr": "नक्की! विक्री बिल उघडले आहे. आधी वर Customer निवडा, मग \"Add item\" ने वस्तू जोडा. तुम्ही \"Save bill\" दाबल्याशिवाय बिल सेव होणार नाही.",
    },
    "create_purchase": {
        "en": "Sure! I've opened a purchase bill. Choose the supplier at the top, then add the items you bought with \"Add item\". Nothing is saved until you click \"Save bill\".",
        "hi": "ज़रूर! परचेज़ बिल खुल गया है। ऊपर Supplier चुनिए, फिर \"Add item\" से खरीदा हुआ सामान जोड़िए। \"Save bill\" दबाने पर ही सेव होगा।",
        "mr": "नक्की! खरेदी बिल उघडले आहे. वर Supplier निवडा, मग \"Add item\" ने खरेदी केलेल्या वस्तू जोडा. \"Save bill\" दाबल्यावरच सेव होईल.",
    },
    "report": {
        "en": "Opening the {kind} report for {period}.",
        "hi": "{period} की {kind} रिपोर्ट खोल रहा हूँ।",
        "mr": "{period} चा {kind} अहवाल उघडत आहे.",
    },
    "search": {
        "en": "Searching {title} for \"{query}\".",
        "hi": "{title} में \"{query}\" खोज रहा हूँ।",
        "mr": "{title} मध्ये \"{query}\" शोधत आहे.",
    },
    "unknown": {
        "en": "Sorry, I didn't understand that. You can ask how to do something, or tell me which page to open.",
        "hi": "माफ़ कीजिए, मैं समझ नहीं पाया। आप पूछ सकते हैं कि कोई काम कैसे करें, या कौन सा पेज खोलना है।",
        "mr": "माफ करा, मला समजले नाही. एखादे काम कसे करायचे ते विचारा, किंवा कोणते पान उघडायचे ते सांगा.",
    },
    "save": {
        "en": "Review the bill, then click \"Save bill\" at the bottom of the invoice. I won't save it for you without your confirmation.",
        "hi": "बिल जाँच लीजिए, फिर नीचे \"Save bill\" दबाइए। आपकी पुष्टि के बिना मैं बिल सेव नहीं करूँगा।",
        "mr": "बिल तपासा, मग खाली \"Save bill\" दाबा. तुमच्या परवानगीशिवाय मी बिल सेव करणार नाही.",
    },
}
_PERIOD_LABEL = {"today": "today", "this_month": "this month", "last_month": "last month", "this_fy": "this financial year", "custom": "the chosen dates"}


def _lang(req: AgentRequest) -> str:
    if req.language in ("en", "hi", "mr"):
        return req.language
    return detect_language_strict(req.message) or "en"


def _t(key: str, lang: str, **kw: str) -> str:
    return _TEXT[key].get(lang, _TEXT[key]["en"]).format(**kw)


def _route_title(route: str) -> str:
    extra = {"ledgers": "Ledgers", "groups": "Account groups", "agent": "AI Agent"}
    mod = next((m for m in knowledge.modules() if m.route == route), None)
    return mod.title if mod else extra.get(route, route.title())


def _first_module(text: str):
    ranked = knowledge.module_scores(text)
    return ranked[0][0] if ranked else None


def _knowledge_answer(text: str, k: int = 2) -> tuple[str, list[str]]:
    secs = knowledge.retrieve(text, k=k)
    if not secs:
        return "", []
    top = secs[0]
    body = top.text
    if len(secs) > 1 and secs[1].module.id == top.module.id and len(body) < 500:
        body += "\n\n" + secs[1].text
    return body, list(dict.fromkeys(s.module.id for s in secs))


def _guided(workflow_id: str, lang: str, sources: list[str] | None = None, message: str | None = None) -> AgentResponse:
    """Guided mode: open the page, then let the pointer walk the user through the workflow."""
    return AgentResponse(
        message=message or workflows.intro(workflow_id, lang),
        intent="guided_workflow",
        actions=[{"type": "navigate", "route": workflows.route_of(workflow_id)}],
        guidance=workflows.build(workflow_id, lang),
        sources=sources or [],
    )


def _section(module_id: str, heading_prefix: str) -> str:
    mod = knowledge.module(module_id)
    sec = next((x for x in (mod.sections if mod else []) if x.heading.lower().startswith(heading_prefix.lower())), None)
    return sec.text if sec else ""


# ---------------------------------------------------------------- guard
def guard(resp: AgentResponse, enabled: set[str] | None = None) -> AgentResponse:
    """Drop actions the UI cannot run; anything that changes records needs explicit confirmation."""
    allowed = ENABLED_ACTIONS if enabled is None else enabled
    resp.actions = [a for a in resp.actions if a.type in allowed]
    if any(a.type in CONFIRM_ACTIONS for a in resp.actions):
        resp.requires_confirmation = True
    if resp.guidance is not None and (not resp.guidance.enabled or not resp.guidance.steps):
        resp.guidance = None
    if resp.guidance is not None:
        # The pointer starts on the first step's page: make sure the reply takes the user there.
        first = resp.guidance.steps[0].route
        opens = {"navigate", "open_create_invoice_form", "open_report", "search_records"}
        if first and first != "agent" and not any(a.type in opens for a in resp.actions):
            resp.actions = [_ACTION.validate_python({"type": "navigate", "route": first}), *resp.actions]
        if resp.intent in ("unknown", "information", "guidance"):
            resp.intent = "guided_workflow"
    resp.suggestions = resp.suggestions[:5]
    return resp


class AgentEngine:
    def __init__(self, db: Session, provider_factory=None) -> None:
        self.db = db
        self.provider_factory = provider_factory  # None = the configured LLM (looked up at call time)

    def respond(self, req: AgentRequest) -> AgentResponse:
        text = req.message.strip()
        lang = _lang(req)
        resp = self._rules(text, lang, req)
        if resp is None:
            resp = self._llm(req, lang)
        if resp is None:
            resp = self._fallback(text, lang)
        return guard(resp)

    # ------------------------------------------------------------ rules
    def _rules(self, text: str, lang: str, req: AgentRequest) -> AgentResponse | None:
        purchase = bool(_PURCHASE.search(text))

        # Saving or submitting is never done by the agent from a sentence: point at the button.
        if _SAVE.search(text) and not _HOWTO.search(text):
            return AgentResponse(
                message=_t("save", lang), intent="guidance",
                actions=[{"type": "navigate", "route": "bills" if purchase else "invoices"}, {"type": "highlight", "target": "save-invoice"}],
            )

        # Reports: "this month's sales report", "purchase report for last month"
        if _REPORT.search(text) and not _WHATIS.search(text):
            period = "last_month" if _LAST_MONTH.search(text) else "this_fy" if _THIS_FY.search(text) else "today" if _TODAY.search(text) else "this_month"
            kind = "purchase" if purchase else "sales"
            if _HOWTO.search(text) or re.search(r"where (can|do|is)|kaha|कुठे|कहाँ", text, re.I):
                return AgentResponse(
                    message=workflows.intro("view_report", lang), intent="guided_workflow",
                    actions=[{"type": "open_report", "kind": kind, "period": period}],
                    guidance=workflows.build("view_report", lang), sources=["reports"],
                )
            return AgentResponse(
                message=_t("report", lang, kind=kind, period=_PERIOD_LABEL[period]), intent="report",
                actions=[{"type": "open_report", "kind": kind, "period": period}], sources=["reports"],
            )

        invoice_talk = bool(_INVOICE.search(text)) or (purchase and not _SEARCH.search(text) and _CREATE.search(text) is not None)
        bill_type = "PURCHASE" if purchase else "SALES"

        # "How do I use this application?" / "what can you do?" / "help"
        if _HELP.search(text):
            mod = knowledge.module("agent_help")
            if mod:
                body = "\n\n".join(s.text for s in mod.sections[:2])
                return AgentResponse(message=body, intent="information", sources=["agent_help"], suggestions=DEFAULT_SUGGESTIONS[:4])

        # "What is a purchase invoice?" -> explain only, no navigation (Scenario D).
        if _WHATIS.search(text) and not _HOWTO.search(text) and not _CREATE.search(text):
            body, src = _knowledge_answer(text)
            if body:
                return AgentResponse(message=body, intent="information", sources=src,
                                     suggestions=[f"Take me to {knowledge.module(src[0]).title}"] if src else [])

        # "How do I create a sales invoice?" / "Where do I add a new customer?" -> guided mode: open the page and
        # let the pointer walk the user through it, step by step (they do the clicking).
        guide_talk = bool(_HOWTO.search(text) or _GUIDE.search(text))
        bill_word = bool(_INVOICE.search(text))
        if guide_talk and _ADD.search(text) and not bill_word:
            wf = next((w for w, rx in _WORKFLOW_ENTITY if rx.search(text)), None)
            if wf:
                return _guided(wf, lang)
        if guide_talk and ((bill_word and _CREATE.search(text)) or re.search(r"(sales|purchase) invoice|purchase bill", text, re.I)):
            wf = "purchase_bill" if purchase else "sales_invoice"
            resp = _guided(wf, lang, sources=[wf])
            resp.suggestions = ["What does Freight, discount & payment do?", "How do I add a new customer?"]
            return resp

        if _HOWTO.search(text):
            body, src = _knowledge_answer(text, k=3)
            if body:
                mod = _first_module(text)
                actions = [{"type": "navigate", "route": mod.route}] if mod and mod.route in ROUTES and mod.route != "agent" else []
                return AgentResponse(message=body, intent="information", sources=src, actions=actions)

        # "Create a sales invoice for Rahul" (Scenario B, guided until Phase 5 automates the form).
        if invoice_talk and _CREATE.search(text) and not _SEARCH.search(text):
            msg = _t("create_purchase" if purchase else "create_sales", lang)
            note = None
            m = _PARTY_FOR.search(text)
            name = (m.group(1) or m.group(2)).strip() if m else ""
            if name and not re.fullmatch(r"(me|us|him|her|them|my shop|a customer|customer|supplier)", name, re.I):
                found = find_parties(self.db, name, "SUPPLIER" if purchase else "CUSTOMER")
                kind = "supplier" if purchase else "customer"
                if len(found) == 1:
                    note = f"Choose {found[0].name} here."
                    msg += f" I found {found[0].name}; pick them in the {kind.title()} field."
                elif len(found) > 1:
                    names = ", ".join(p.name + (f" ({p.city})" if p.city else "") for p in found)
                    note = "Several matches; choose the right one."
                    msg += f" I found more than one {kind} named \"{name}\": {names}. Which one should it be?"
                else:
                    note = f"Add {name} with the person-plus button."
                    msg += f" I couldn't find a {kind} called \"{name}\". Use the person-plus button next to the {kind.title()} field to add them."
            return AgentResponse(
                message=msg, intent="create_invoice",
                actions=[{"type": "open_create_invoice_form", "bill_type": bill_type},
                         {"type": "highlight", "target": "supplier-select" if purchase else "customer-select",
                          "note": note or "Choose the " + ("supplier" if purchase else "customer") + " here."}],
            )

        # "Find customer Rahul", "search product urea"
        if _SEARCH.search(text):
            mod = _first_module(text)
            route = {"customers": "customers", "suppliers": "suppliers", "inventory": "items", "saved_bills": "saved",
                     "sales_invoice": "saved", "purchase_bill": "saved"}.get(mod.id if mod else "", None)
            if route:
                stop = set(mod.terms) | {"search", "find", "look", "up", "lookup", "filter", "for", "the", "a", "named", "called", "me", "please", "in", "dhundo", "shodh"}
                words = [w for w in re.findall(r"[\wऀ-ॿ]+", text) if w.lower() not in stop and w.lower().rstrip("s") not in stop]
                query = " ".join(words).strip()
                if query:
                    return AgentResponse(message=_t("search", lang, title=_route_title(route), query=query), intent="search",
                                         actions=[{"type": "search_records", "route": route, "query": query[:80]}])
                return AgentResponse(message=_t("nav", lang, title=_route_title(route)), intent="navigation",
                                     actions=[{"type": "navigate", "route": route}])

        # Business questions ("who owes us the most?", "today's sales") come from saved bills.
        answer = insights.answer(self.db, text)
        if answer:
            return AgentResponse(message=answer, intent="business_question", sources=["insights"])

        # "Take me to customers", "where can I check my inventory?" (Scenario C)
        if _NAV.search(text):
            mod = _first_module(text)
            if mod and mod.route in ROUTES:
                if mod.route == "agent":
                    return None
                msg = _t("nav", lang, title=mod.title)
                if re.search(r"where|kaha|कुठे|कहाँ", text, re.I) and lang == "en":
                    msg = f"You can find that in {mod.title}. I'll take you there."
                return AgentResponse(message=msg, intent="navigation", actions=[{"type": "navigate", "route": mod.route}], sources=[mod.id])

        return None

    # ------------------------------------------------------------ LLM
    def _llm(self, req: AgentRequest, lang: str) -> AgentResponse | None:
        provider: LLMProvider | None = (self.provider_factory or create_provider)()
        if provider is None:
            return None
        secs = knowledge.retrieve(req.message, k=4)
        routes = [{"route": r, "title": _route_title(r)} for r in ROUTES if r != "agent"]
        user = json.dumps(
            {
                "request": req.message,
                "reply_language": {"en": "English", "hi": "Hindi", "mr": "Marathi"}[lang],
                "today": date.today().isoformat(),
                "current_page": req.context.route,
                "history": [t.model_dump() for t in req.history[-6:]],
                "routes": routes,
                "knowledge": [s.as_dict() for s in secs],
            },
            ensure_ascii=False,
        )
        try:
            raw = asyncio.run(provider.complete_json(SYSTEM_PROMPT, user))
        except Exception:  # network, timeout, quota: fall back
            logger.exception("Agent LLM call failed")
            return None
        payload = _extract_json(raw)
        if not isinstance(payload, dict) or not isinstance(payload.get("message"), str) or not payload["message"].strip():
            return None
        guidance = _llm_guidance(payload, lang)
        actions = []
        for a in payload.get("actions") or []:
            norm = normalize_action(a)
            if norm is None:
                continue
            try:
                actions.append(_ACTION.validate_python(norm))
            except ValidationError:
                logger.info("Agent dropped invalid action: %s", norm)
        try:
            return AgentResponse(
                message=payload["message"].strip()[:2000],
                intent=payload.get("intent") if payload.get("intent") in Intent.__args__ else "unknown",  # type: ignore[attr-defined]
                actions=actions,
                requires_confirmation=bool(payload.get("requires_confirmation")),
                guidance=guidance,
                suggestions=[str(s)[:120] for s in (payload.get("suggestions") or []) if isinstance(s, str)][:5],
                sources=list(dict.fromkeys(s.module.id for s in secs)),
                parser="llm",
            )
        except ValidationError:
            return None

    # ------------------------------------------------------------ fallback
    def _fallback(self, text: str, lang: str) -> AgentResponse:
        body, src = _knowledge_answer(text)
        if body and src and knowledge.module_scores(text):
            return AgentResponse(message=body, intent="information", sources=src, parser="rules")
        return AgentResponse(message=_t("unknown", lang), intent="unknown", suggestions=DEFAULT_SUGGESTIONS, parser="none")


def _llm_guidance(payload: dict, lang: str) -> Guidance | None:
    """A walkthrough from the LLM: a named workflow (preferred), or custom steps that must validate."""
    named = next(
        (a.get("workflow") for a in payload.get("actions") or [] if isinstance(a, dict) and a.get("type") in GUIDE_TOOLS),
        None,
    )
    g = payload.get("guidance")
    if isinstance(g, dict) and not g.get("steps") and g.get("workflow"):
        named = g["workflow"]
    if isinstance(named, str):
        return workflows.build(named, lang)
    if isinstance(g, dict) and g.get("steps"):
        try:
            return Guidance.model_validate({k: v for k, v in g.items() if k in ("enabled", "title", "steps")})
        except ValidationError:
            logger.info("Agent dropped invalid guidance: %s", g)
    return None


SYSTEM_PROMPT = f"""You are the AI Agent inside CounterTalk, a billing, inventory and accounting app for Indian shops.
You help users understand and operate the app. Reply ONLY with a JSON object:
{{"message": <reply to show and speak>, "intent": "navigation"|"information"|"create_invoice"|"report"|"search"|"guidance"|"unknown",
  "actions": [...], "suggestions": [<up to 3 short follow-up prompts>]}}

Rules:
- Answer from the "knowledge" given. Never invent pages, buttons, fields or features that are not in it or in "routes".
- Use only route ids from "routes". If something does not exist in the app, say so plainly.
- Reply in "reply_language". Keep "message" short and practical (at most about 6 sentences, or numbered steps when guiding).
- Only include actions when the user wants to go somewhere or do something. Explaining a concept needs no action.
- You cannot save, delete or change records. For saving, tell the user to review and click "Save bill"; never claim something was saved.
- If the request is unclear, ask one short clarifying question and include no actions.
- When the user asks HOW to do something on screen ("how do I", "where do I", "show me how"), prefer a guided
  walkthrough: {{"type":"start_guidance","workflow":<id>}} with one of: {", ".join(workflows.WORKFLOWS)}.
  The pointer then walks them through it and they do the clicking. If no workflow fits, you may instead return
  "guidance": {{"enabled": true, "steps": [{{"id":"step-1","target":<target>,"instruction":<short text>}}, ...]}}
  using ONLY these targets: {", ".join(t for t in TARGETS if not t.startswith("nav-"))}.

{TOOL_CATALOGUE}"""
