"""Extra voice-agent abilities: richer business answers, firm settings, saved-bill search.

Everything here is English/Hinglish rule based; the LLM maps free-form speech onto the same actions.
"""

from __future__ import annotations

import re
from datetime import date, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.intelligence import actions as A
from app.models import FirmSettings, Invoice, Party, Product
from app.services import insights
from app.services.insights import money

FIRM_FIELDS = {
    "firm_name": r"name",
    "gstin": r"gstin|gst\s*(?:number|no)?",
    "phone": r"phone|mobile|contact(?:\s+number)?",
    "email": r"e-?mail",
    "address": r"address",
    "state_code": r"state(?:\s+code)?",
}
_FIRM = re.compile(
    r"^(?:please\s+)?(?:change|update|set|edit|make)\s+(?:my\s+|the\s+|our\s+)?(?:(?:firm|shop|company|business)(?:'s)?\s+)?(?P<field>" + "|".join(FIRM_FIELDS.values()) + r")\s+(?:of\s+(?:the\s+)?(?:firm|shop|company)\s+)?(?:to|as|=)?\s*(?P<value>.+)$",
    re.I,
)
_FIND = re.compile(
    r"\b(?:show|list|find|search|get|open|display|dikhao|batao)\b.*\b(?:bills?|invoices?)\b|\b(?:bills?|invoices?)\b.*\b(?:of|for|from|number|no)\b",
    re.I,
)
_BILLNO = re.compile(r"\b([A-Z]{1,5}[-/]?\d{1,6}(?:[-/]\d{1,6})*)\b")


def parse_firm_update(text: str) -> A.FirmUpdate | None:
    m = _FIRM.match(text.strip())
    if not m:
        return None
    field_word, value = m.group("field").lower(), m.group("value").strip().strip('."\'')
    if not value:
        return None
    for key, pattern in FIRM_FIELDS.items():
        if re.fullmatch(pattern, field_word):
            if key == "gstin":
                value = re.sub(r"\s+", "", value).upper()
            return A.FirmUpdate(fields={key: value})
    return None


def parse_find_invoices(db: Session, text: str) -> A.FindInvoices | None:
    if not _FIND.search(text) or re.search(r"\b(?:return|add|create|new)\b", text, re.I) and not re.search(r"\bshow|list|find\b", text, re.I):
        return None
    low = text.lower()
    kind = None
    if "purchase" in low or "kharid" in low:
        kind = "PURCHASE_RETURN" if "return" in low else "PURCHASE"
    elif "sale" in low or "sales" in low or "bikri" in low:
        kind = "SALES_RETURN" if "return" in low else "SALES"
    number = None
    m = _BILLNO.search(text)
    if m and any(ch.isdigit() for ch in m.group(1)):
        number = m.group(1)
    party = insights._mentioned(db, text, Party, "name")
    name = party.name if party else None
    if name is None and number is None:
        tail = re.search(r"\b(?:of|for|from|by)\s+(?:customer\s+|supplier\s+)?(.+)$", text, re.I)
        if tail:
            name = tail.group(1).strip(" .?")  # a party we do not know: report "no bills", never list everything
    return A.FindInvoices(bill_number=number, party=name, bill_type=kind)


def firm_summary(fields: dict) -> str:
    label = {"firm_name": "name", "gstin": "GSTIN", "phone": "phone", "email": "email", "address": "address", "state_code": "state code"}
    return ", ".join(f"{label.get(k, k)} {v}" for k, v in fields.items())


def clean_firm_fields(fields: dict) -> dict:
    out = {}
    for key, value in fields.items():
        if key not in FIRM_FIELDS:
            continue
        value = str(value).strip()
        if key == "gstin" and not re.fullmatch(r"\d{2}[A-Z]{5}\d{4}[A-Z][A-Z\d]Z[A-Z\d]", value.upper()):
            raise ValueError("GSTIN must be 15 characters like 27ABCDE1234F1Z5")
        if key == "state_code" and not re.fullmatch(r"\d{2}", value):
            raise ValueError("State code must be two digits")
        if key == "phone" and not re.fullmatch(r"\+?\d{10,13}", re.sub(r"[\s-]", "", value)):
            raise ValueError("Phone number must have 10 digits")
        out[key] = value.upper() if key == "gstin" else value
    if not out:
        raise ValueError("Nothing to change")
    return out


def apply_firm_update(db: Session, fields: dict) -> dict:
    fields = clean_firm_fields(fields)
    firm = db.get(FirmSettings, 1)
    if firm is None:
        raise ValueError("Firm settings are missing")
    for key, value in fields.items():
        setattr(firm, key, value)
    db.commit()
    return fields


def find_invoices(db: Session, a: A.FindInvoices, limit: int = 5) -> str:
    q = select(Invoice).where(Invoice.status == "SAVED")
    if a.bill_number:
        q = q.where(func.lower(Invoice.bill_number) == a.bill_number.lower())
    if a.bill_type:
        q = q.where(Invoice.bill_type == a.bill_type)
    if a.party:
        q = q.where(func.lower(Invoice.party_name).contains(a.party.lower()))
    rows = list(db.scalars(q.order_by(Invoice.saved_at.desc()).limit(limit)))
    if not rows:
        return "No saved bills found."
    lines = [f"{r.bill_number} {r.party_name or 'no party'} {money(r.grand_total)} on {r.bill_date:%d %b}" for r in rows]
    return f"{len(rows)} bill{'s' if len(rows) != 1 else ''}: " + "; ".join(lines) + "."


# ------------------------------------------------------------------ questions
_LOW = re.compile(r"low\s+stock|reorder|running\s+(?:out|low)|kam\s+stock|out\s+of\s+stock", re.I)
_COUNT = re.compile(r"how\s+many\s+(customers?|suppliers?|products?|bills?|invoices?)", re.I)
_DETAIL = re.compile(r"\b(phone|mobile|number|city|address|gstin)\b", re.I)
_FIRMQ = re.compile(r"\b(?:my|our)\s+(?:firm|shop|company)\b|firm\s+(?:details|info|name)", re.I)


_REVENUE = re.compile(r"revenue|income|turnover|earning|\bsales?\b|bikri|vikri|kamai|कमाई|बिक्री|विक्री", re.I)
_PURCH = re.compile(r"purchases?\b|expenses?|spend|spent|spending|kharid|खरीद|खरेदी", re.I)
_NET = re.compile(r"\bnet\b|profit|munafa|naffa|margin|नफा|मुनाफा|कमाया", re.I)
_FINQ = re.compile(r"^(?:what|what's|whats|how|tell|show|give|total|my|our|net|revenue|income|profit|sales?|purchases?|kitn|kya|aaj|kal|batao|sang|मेरा|मेरी|कितन|किती|बताओ)\b|\?\s*$", re.I)


def _period(text: str, today: date) -> tuple[date, date, str]:
    low = text.lower()
    if re.search(r"yesterday|\bkal\b|कल", low):
        d = today - timedelta(days=1)
        return d, d, "yesterday"
    if re.search(r"today|\baaj\b|\baj\b|आज", low):
        return today, today, "today"
    if re.search(r"last\s+month|pichhle\s+mahine|गेल्या\s+महिन|पिछले\s+महीन", low):
        end = today.replace(day=1) - timedelta(days=1)
        return end.replace(day=1), end, "last month"
    if re.search(r"this\s+week|\bweek\b|hafta|हफ्ता|आठवडा", low):
        return today - timedelta(days=today.weekday()), today, "this week"
    if re.search(r"this\s+month|\bmonth\b|mahina|mahine|महीन|महिन", low):
        return today.replace(day=1), today, "this month"
    if re.search(r"last\s+(?:financial\s+)?year|previous\s+year", low):
        start = insights.fy_start(today)
        return date(start.year - 1, 4, 1), start - timedelta(days=1), "last financial year"
    return insights.fy_start(today), today, "this financial year"


def _finance(db: Session, text: str) -> str | None:
    """Revenue / purchases / net for a period. Net = sales minus purchases (returns netted off), saved bills only."""
    if re.search(r"\b(?:bill|invoice)\b", text, re.I) and not _NET.search(text):
        return None
    wants_net, wants_buy, wants_rev = bool(_NET.search(text)), bool(_PURCHASE_ONLY(text)), bool(_REVENUE.search(text))
    if not (wants_net or wants_buy or wants_rev) or not _FINQ.search(text.strip()):
        return None
    start, end, label = _period(text, date.today())
    t = insights.totals(db, start, end)
    if wants_net or (wants_rev and wants_buy):
        net = t.revenue - t.purchases
        word = "Profit" if re.search(r"profit|munafa|naffa|margin|नफा|मुनाफा", text, re.I) else "Net"
        return f"{word} {label}: {money(net)} (sales {money(t.revenue)} minus purchases {money(t.purchases)})."
    if wants_buy:
        return f"Purchases {label}: {money(t.purchases)}."
    noun = "Revenue" if re.search(r"revenue|income|turnover|earning|kamai|कमाई", text, re.I) else "Sales"
    return f"{noun} {label}: {money(t.revenue)}."


def _PURCHASE_ONLY(text: str):
    return _PURCH.search(text)


def answer(db: Session, text: str) -> str | None:
    """Everything insights.answer() does, plus low stock, counts, party details and firm info."""
    text = (text or "").strip()
    if not text:
        return None
    money_answer = _finance(db, text)
    if money_answer:
        return money_answer
    if not (insights._ASKY.search(text) or _LOW.search(text) or _COUNT.search(text)):
        return None
    if _LOW.search(text):
        rows = list(db.scalars(select(Product).where(Product.is_active.is_(True), Product.stock_qty <= Product.reorder_level).order_by(Product.stock_qty).limit(8)))
        if not rows:
            return "No products are below their reorder level."
        return "Low stock: " + "; ".join(f"{p.name} {float(p.stock_qty):g} {p.unit}" for p in rows) + "."
    m = _COUNT.search(text)
    if m:
        word = m.group(1).lower()
        if word.startswith("customer") or word.startswith("supplier"):
            kind = "CUSTOMER" if word.startswith("customer") else "SUPPLIER"
            n = db.scalar(select(func.count()).select_from(Party).where(Party.party_type == kind, Party.is_active.is_(True)))
        elif word.startswith("product"):
            n = db.scalar(select(func.count()).select_from(Product).where(Product.is_active.is_(True)))
        else:
            n = db.scalar(select(func.count()).select_from(Invoice).where(Invoice.status == "SAVED"))
        return f"You have {n} {word if word.endswith('s') else word + 's'}."
    if _FIRMQ.search(text):
        f = db.get(FirmSettings, 1)
        if f:
            return f"{f.firm_name}, GSTIN {f.gstin or 'not set'}, phone {f.phone or 'not set'}, {f.address or 'no address'}."
    d = _DETAIL.search(text)
    if d:
        party = insights._mentioned(db, text, Party, "name")
        if party is not None:
            field = {"mobile": "phone", "number": "phone"}.get(d.group(1).lower(), d.group(1).lower())
            return f"{party.name}'s {field}: {getattr(party, field, None) or 'not set'}."
    return insights.answer(db, text)
