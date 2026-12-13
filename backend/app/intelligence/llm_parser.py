"""LLM fallback: turns a complex / messy sentence into the same structured JSON actions the rules produce."""

from __future__ import annotations

import asyncio
import json
import logging
import re

from app.core.config import settings
from app.intelligence.actions import Action, validate_actions
from app.intelligence.llm.base import LLMProvider

logger = logging.getLogger(__name__)

SYSTEM_PROMPT = """You are the command parser of a voice billing assistant for Indian shops.
The owner speaks Hindi, Marathi, English or a mix (text may be Devanagari or romanized, often with
speech-recognition mistakes). Convert ONE utterance into JSON actions for the billing app.

Return ONLY a JSON object: {"actions": [ ... ]}  (an empty list if you are not sure — never guess).

Allowed actions (use exactly these "type" values and field names):
- {"type":"set_bill_type","bill_type":"SALES"|"PURCHASE"}          sales bill / bikri => SALES; kharida / kharedi / purchase => PURCHASE
- {"type":"set_party","name":"<spoken name>","role":"customer"|"supplier"}
- {"type":"add_item","product":"<spoken product name>","quantity":<number>,"rate":<number|null>,"gst":<number|null>,"discount":<number|null>,"size_hint":"5kg"|null}
- {"type":"update_item","product":"<name>"|null,"line":"current"|"last"|null,"quantity":..,"rate":..,"gst":..,"discount":..,"discount_amount":..}
- {"type":"remove_item","product":"<name>"|null,"line":"last"|null}
- {"type":"clear_discount","product":"<name>"|null}
- {"type":"set_freight","amount":<number>}          freight / bhada / vahatuk / hamali charges (0 removes it)
- {"type":"undo"}   {"type":"save"}   {"type":"yes"}   {"type":"no"}   {"type":"select_option","index":<1-based>}   {"type":"cancel_bill"}
- {"type":"set_tax_type","tax_type":"E"|"I"|"N"}   {"type":"set_rate_type","rate_type":"CASH"|"CREDIT"|"OUTLET"|"MRP"}
- {"type":"set_payment","mode":"CASH"|"CREDIT"|null,"cash":<number|null>,"bank":<number|null>}
- {"type":"set_postage","amount":..}  {"type":"set_bill_discount","amount":..|null,"pct":..|null}  {"type":"set_narration","text":".."}
- {"type":"set_location","name":"<godown/shop name>"}   {"type":"start_return","bill_number":".."|null,"party":".."|null}
- {"type":"set_batch","product":..|null,"index":<1-based>|null,"batch_no":..|null}

Master data (always confirmed by the user afterwards, so it is safe to emit):
- {"type":"master_add","entity":E,"name":"<name>","fields":{..}}      add / create / naya / new
- {"type":"master_update","entity":E,"name":"<existing name>","fields":{..}}   change / update / edit
- {"type":"master_delete","entity":E,"name":"<name>","deactivate":true|false}  delete / remove / deactivate
  E is one of: customer, supplier, product, location, category, unit, group, ledger
  fields for customer/supplier: phone, city, address, gstin, gst_state_code, credit_limit, opening_balance
  fields for product: category, unit, hsn_code, gst_rate, sale_price, purchase_price, reorder_level, opening_qty, opening_batch_no, opening_expiry
  fields for location: default_purchase, default_sales (booleans)   fields for group: under_group, nature, affect_gross_profit
  fields for ledger: group, contact, gstin, pan, address, description, opening_balance, dr_cr_type, credit_limit, bank_name, account_no, ifsc_code, upi_id
- {"type":"master_stock","product":"<name>","quantity":<number>,"batch_no":..|null,"expiry":"YYYY-MM-DD"|null,"location":..|null,"rate":..|null}   opening stock

Firm settings and information:
- {"type":"firm_update","fields":{"firm_name"|"gstin"|"phone"|"email"|"address"|"state_code": "<value>"}}
- {"type":"find_invoices","bill_number":..|null,"party":..|null,"bill_type":"SALES"|"PURCHASE"|"SALES_RETURN"|"PURCHASE_RETURN"|null}   show / find saved bills
- {"type":"ask","text":"<the question, in English>"}   any question about stock, dues, revenue, sales, purchases, net/profit (today, week, month, year), low stock, party phone/city, counts, firm info
Udhaar (money outside a bill; always confirmed by the user afterwards):
- {"type":"record_receipt","direction":"received"|"paid","party":"<spoken name>","amount":<number>,"mode":"CASH"|"UPI"|"BANK","role":"customer"|"supplier"|null}
  "X ne 500 diye", "X se 500 mile", "X 500 jama", "received 500 from X" => received.  "X ko 500 diye", "paid 500 to X" => paid.
  mode: upi / gpay / phonepe / paytm / online => UPI; bank / neft / rtgs / cheque => BANK; otherwise CASH.
- {"type":"reverse_receipt","party":"<name>"|null}   cancel / undo / reverse the last receipt or payment
Saved bills can never be deleted or edited; for "delete/cancel bill S-12" use start_return, and for the open draft use cancel_bill.

Rules:
- Several instructions in one sentence => several actions, in spoken order.
- Numbers must be digits: don=2, teen=3, pachchis=25, pachaas=50, don she=200, dedh=1.5, adheecha/dhai=2.5, daha takke=10 percent.
- "product" and "name" are what the user said; prefer the closest catalog name from the lists below, written in English.
- "gst" and "discount" are percentages. "rate" is rupees per unit.
- If the user only gives rate/gst/discount/quantity with no product, use update_item with product null and line "current".
- Never invent products, quantities or prices that were not spoken."""


def build_user_prompt(raw: str, normalized: str, bill: dict, products: list[str], parties: list[str]) -> str:
    return json.dumps(
        {
            "utterance": raw,
            "normalized_hint": normalized,
            "current_bill": bill,
            "catalog_products": products,
            "catalog_parties": parties,
        },
        ensure_ascii=False,
    )


def _extract_json(text: str) -> dict | None:
    text = (text or "").strip()
    if not text:
        return None
    fenced = re.search(r"\{.*\}", text, re.S)
    try:
        return json.loads(fenced.group(0) if fenced else text)
    except json.JSONDecodeError:
        return None


def create_provider() -> LLMProvider | None:
    if not settings.azure_openai_configured:
        return None
    from app.intelligence.llm.azure_openai import AzureOpenAIProvider

    return AzureOpenAIProvider(
        api_key=settings.azure_openai_api_key,
        azure_endpoint=settings.azure_openai_endpoint,
        deployment=settings.azure_openai_deployment,
        api_version=settings.azure_openai_api_version,
        timeout=settings.azure_openai_timeout_seconds,
    )


def parse_with_llm(
    provider: LLMProvider | None,
    raw: str,
    normalized: str,
    bill: dict,
    products: list[str],
    parties: list[str],
) -> list[Action]:
    """Blocking helper (the API runs in a worker thread). Returns [] on any failure."""
    if provider is None:
        return []
    try:
        content = asyncio.run(provider.complete_json(SYSTEM_PROMPT, build_user_prompt(raw, normalized, bill, products, parties)))
        payload = _extract_json(content)
        if not payload or not isinstance(payload.get("actions"), list):
            return []
        return validate_actions(payload["actions"])
    except Exception:  # network, timeout, invalid schema: fall back to rules
        logger.exception("LLM parse failed")
        return []
