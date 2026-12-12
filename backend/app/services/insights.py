"""Business questions ("who owes us the most?", "today's sales") answered from saved bills.

`answer()` returns None when the text is not a question, so the caller falls through to the voice engine.
Keywords cover English, Hinglish and Devanagari (Hindi / Marathi).
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import Invoice, Party, Product
from app.services.invoice_service import InvoiceService

_OWES = re.compile(r"owe|outstanding|\bdues?\b|overdue|baaki|baki|udhar|udhaar|bakaya|बाकी|उधार|थकबाकी|येणे", re.I)
_SALES = re.compile(r"\bsales?\b|bikri|bikree|vikri|बिक्री|विक्री", re.I)
_PURCHASE = re.compile(r"purchases?\b|kharid|khareed|खरीद|खरेदी", re.I)
_TODAY = re.compile(r"today|\baaj\b|\baj\b|आज", re.I)
_MONTH = re.compile(r"month|mahina|mahine|महीन|महिन", re.I)
_STOCK = re.compile(r"\bstock\b|स्टॉक|साठा", re.I)
_ASKY = re.compile(r"\?|how much|kitna|kitne|kiti|kai|who|which|show|dikhao|dakhva|batao|sang|कितन|किती|बताओ|दिखाओ|सांग|कौन|कोण", re.I)


def money(value: Decimal | float) -> str:
    return f"₹{float(value):,.2f}"


def fy_start(today: date) -> date:
    """Indian financial year starts 1 April."""
    return date(today.year if today.month >= 4 else today.year - 1, 4, 1)


@dataclass
class Totals:
    revenue: Decimal
    purchases: Decimal


def _net(db: Session, bill_type: str, return_type: str, start: date, end: date) -> Decimal:
    def total(kind: str) -> Decimal:
        return Decimal(
            str(
                db.scalar(
                    select(func.coalesce(func.sum(Invoice.grand_total), 0)).where(
                        Invoice.bill_type == kind, Invoice.status == "SAVED", Invoice.bill_date >= start, Invoice.bill_date <= end
                    )
                )
            )
        )

    return total(bill_type) - total(return_type)


def totals(db: Session, start: date, end: date) -> Totals:
    return Totals(_net(db, "SALES", "SALES_RETURN", start, end), _net(db, "PURCHASE", "PURCHASE_RETURN", start, end))


def debtors(db: Session, limit: int = 5) -> list[tuple[Party, Decimal]]:
    """Customers who owe money, biggest first (from saved bills + opening balance)."""
    svc = InvoiceService(db)
    rows = [(p, svc.outstanding(p)) for p in db.scalars(select(Party).where(Party.party_type == "CUSTOMER", Party.is_active.is_(True)))]
    return sorted([r for r in rows if r[1] > 0], key=lambda r: r[1], reverse=True)[:limit]


def _mentioned(db: Session, text: str, model, column):
    low = text.lower()
    best = None
    for row in db.scalars(select(model)):
        name = str(getattr(row, column)).lower()
        first = name.split()[0] if name.split() else name
        if name in low or (len(first) >= 3 and re.search(rf"\b{re.escape(first)}\b", low)):
            if best is None or len(name) > len(str(getattr(best, column))):
                best = row
    return best


def answer(db: Session, text: str) -> str | None:
    text = (text or "").strip()
    if not text or not _ASKY.search(text):
        return None
    today = date.today()

    if _OWES.search(text):
        party = _mentioned(db, text, Party, "name")
        if party is not None:
            owed = InvoiceService(db).outstanding(party)
            verb = "owes you" if party.party_type == "CUSTOMER" else "you owe"
            return f"{party.name} {verb} {money(abs(owed))}." if owed else f"{party.name} has nothing outstanding."
        top = debtors(db)
        if not top:
            return "Nobody owes you anything right now."
        return "Who owes you the most: " + "; ".join(f"{p.name} {money(v)}" for p, v in top) + "."

    if _STOCK.search(text):
        product = _mentioned(db, text, Product, "name")
        if product is None:
            return None
        return f"{product.name}: {float(product.stock_qty):g} {product.unit} in stock."

    sales, purchase = bool(_SALES.search(text)), bool(_PURCHASE.search(text))
    if sales != purchase:
        if _TODAY.search(text):
            start, label = today, "today"
        elif _MONTH.search(text):
            start, label = today.replace(day=1), "this month"
        else:
            return None
        t = totals(db, start, today)
        return f"Sales {label}: {money(t.revenue)}." if sales else f"Purchases {label}: {money(t.purchases)}."
    return None
