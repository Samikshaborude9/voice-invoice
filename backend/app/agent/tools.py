"""The agent's tool catalogue: what the LLM may ask the UI to do, and alias normalisation.

The LLM sees friendly tool names (open_inventory, open_sales_invoice, ...). They all collapse onto a
handful of action types the frontend registry implements, so new phrasings never need new code.
"""

from __future__ import annotations

import re

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Party

# Shortcut tools that are just navigation.
NAV_ALIASES: dict[str, str] = {
    "open_dashboard": "dashboard",
    "open_sales_invoice": "invoices",
    "open_purchase_invoice": "bills",
    "open_customer_management": "customers",
    "open_supplier_management": "suppliers",
    "open_inventory": "items",
    "open_reports": "reports",
    "open_receipts": "receipts",
    "open_saved_bills": "saved",
    "open_settings": "settings",
}
# Information tools are answered in `message` from the knowledge base; they carry no UI action.
INFO_TOOLS = {"explain_application_module", "explain_invoice_creation", "get_navigation_help", "get_module_information"}
# Guided walkthroughs are not UI actions: the engine turns them into the response's "guidance".
GUIDE_TOOLS = {"start_guidance", "start_workflow", "guide", "guide_user"}

# Action types the frontend can run today. Phase 5 adds select_party, choose_party, add_invoice_item,
# update_invoice_quantity, fill_invoice_details and save_invoice.
ENABLED_ACTIONS = {"navigate", "open_create_invoice_form", "open_report", "highlight", "search_records"}

TOOL_CATALOGUE = """\
Return UI actions in "actions" using ONLY these shapes:
- {"type":"navigate","route":<route id>}                       open a page (shortcuts: open_dashboard, open_sales_invoice, open_purchase_invoice, open_customer_management, open_supplier_management, open_inventory, open_reports)
- {"type":"open_create_invoice_form","bill_type":"SALES"|"PURCHASE"}   open the bill screen with a draft ready
- {"type":"highlight","target":<target>,"note":<short hint>}   move the on-screen pointer to one control (only after opening its page).
  Bill screen targets: create-invoice, bill-type, customer-select, supplier-select, location-select, tax-type, add-item,
  charges, payment, save-invoice, voice-panel. Lists: add-customer, add-supplier, add-product, master-search.
  Udhaar: receipt-party, receipt-amount, receipt-save. Reports: report-kind, report-period.
- {"type":"start_guidance","workflow":<workflow id>}   walk the user through a task step by step with the pointer
- {"type":"search_records","route":"customers"|"suppliers"|"items"|"saved","query":<text>}   open a list filtered by text
- {"type":"open_report","kind":"sales"|"purchase","period":"today"|"this_month"|"last_month"|"this_fy"|"custom","from":"YYYY-MM-DD","to":"YYYY-MM-DD"}
Information requests (explain a module, how-to, what is X) need no action: answer in "message" from the knowledge given.
"""


def normalize_action(raw: object) -> dict | None:
    """Map tool-style output ({"type":"open_inventory"} or {"name":..,"args":{..}}) to an action dict."""
    if not isinstance(raw, dict):
        return None
    if "name" in raw and "type" not in raw:  # function-call style
        args = raw.get("args") or raw.get("arguments") or {}
        raw = {"type": raw["name"], **(args if isinstance(args, dict) else {})}
    kind = str(raw.get("type", ""))
    if kind in NAV_ALIASES:
        return {"type": "navigate", "route": NAV_ALIASES[kind]}
    if kind == "navigate_to_page":
        return {"type": "navigate", "route": raw.get("route") or raw.get("page")}
    if kind in INFO_TOOLS or kind in GUIDE_TOOLS:
        return None
    if kind == "search":
        kind = "search_records"
    return {**raw, "type": kind}


def find_parties(db: Session, name: str, party_type: str = "CUSTOMER", limit: int = 8) -> list[Party]:
    """Read-only: active parties whose name (or alias) contains every word of `name`."""
    words = [w for w in re.findall(r"\w+", name.lower()) if len(w) > 1]
    if not words:
        return []
    out = []
    for p in db.scalars(select(Party).where(Party.party_type == party_type, Party.is_active.is_(True))):
        hay = " ".join([p.name, *(str(a) for a in (p.aliases or []))]).lower()
        if all(re.search(rf"\b{re.escape(w)}", hay) for w in words):
            out.append(p)
    return sorted(out, key=lambda p: len(p.name))[:limit]
