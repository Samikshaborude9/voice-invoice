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
            if not owed:
                return f"{party.name} has nothing outstanding."
            customer = party.party_type == "CUSTOMER"
            if owed < 0:  # paid ahead (receipts beyond the dues)
                return f"{party.name} has {money(-owed)} advance with you." if customer else f"You have paid {party.name} {money(-owed)} in advance."
            return f"{party.name} owes you {money(owed)}." if customer else f"You owe {party.name} {money(owed)}."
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


# ---------------------------------------------------------------------- dashboard charts
def _dec(v) -> Decimal:
    return Decimal(str(v or 0))


def _bucket(d: date, granularity: str) -> date:
    if granularity == "month":
        return d.replace(day=1)
    if granularity == "week":
        return d - timedelta(days=d.weekday())
    return d


def analytics(db: Session, start: date, end: date, granularity: str = "day") -> dict:
    """Everything the dashboard charts need for [start, end]. Saved bills only; returns are subtracted."""
    from app.models import InvoiceItem, Receipt

    invoices = db.scalars(
        select(Invoice).where(Invoice.status == "SAVED", Invoice.bill_date >= start, Invoice.bill_date <= end)
    ).all()
    sign = {"SALES": ("s", 1), "SALES_RETURN": ("s", -1), "PURCHASE": ("p", 1), "PURCHASE_RETURN": ("p", -1)}

    trend: dict[date, dict[str, Decimal]] = {}
    mix = {"cash": Decimal(0), "bank": Decimal(0), "credit": Decimal(0)}
    by_party: dict[str, Decimal] = {}
    sales_ids = []
    for inv in invoices:
        if inv.bill_type not in sign:
            continue
        side, sgn = sign[inv.bill_type]
        row = trend.setdefault(_bucket(inv.bill_date, granularity), {"s": Decimal(0), "p": Decimal(0)})
        row[side] += sgn * _dec(inv.grand_total)
        if inv.bill_type == "SALES":
            mix["cash"] += _dec(inv.cash_paid)
            mix["bank"] += _dec(inv.bank_paid)
            mix["credit"] += _dec(inv.credit_amount)
            by_party[inv.party_name or "Walk-in"] = by_party.get(inv.party_name or "Walk-in", Decimal(0)) + _dec(inv.grand_total)
            sales_ids.append(inv.id)

    items: dict[str, Decimal] = {}
    if sales_ids:
        for name, amount in db.execute(
            select(InvoiceItem.product_name, InvoiceItem.line_total).where(InvoiceItem.invoice_id.in_(sales_ids))
        ):
            items[name] = items.get(name, Decimal(0)) + _dec(amount)

    def top(d: dict[str, Decimal]) -> list[dict]:
        return [{"name": k, "amount": float(v)} for k, v in sorted(d.items(), key=lambda kv: kv[1], reverse=True)[:8]]

    cash: dict[date, dict[str, Decimal]] = {}
    for r in db.scalars(
        select(Receipt).where(Receipt.status == "ACTIVE", Receipt.receipt_date >= start, Receipt.receipt_date <= end)
    ):
        row = cash.setdefault(_bucket(r.receipt_date, granularity), {"in": Decimal(0), "out": Decimal(0)})
        row["in" if r.direction == "RECEIVED" else "out"] += _dec(r.amount)

    low = db.scalars(
        select(Product).where(Product.is_active.is_(True), Product.stock_qty <= Product.reorder_level, Product.reorder_level > 0)
        .order_by(Product.stock_qty).limit(8)
    ).all()

    return {
        "from": start.isoformat(), "to": end.isoformat(), "granularity": granularity,
        "trend": [{"bucket": b.isoformat(), "sales": float(v["s"]), "purchases": float(v["p"]), "net": float(v["s"] - v["p"])}
                  for b, v in sorted(trend.items())],
        "top_items": top(items),
        "top_customers": top(by_party),
        "payment_mix": {k: float(v) for k, v in mix.items()},
        "cash_flow": [{"bucket": b.isoformat(), "received": float(v["in"]), "paid": float(v["out"])} for b, v in sorted(cash.items())],
        "low_stock": [{"name": p.name, "stock": float(p.stock_qty), "unit": p.unit, "reorder_level": float(p.reorder_level)} for p in low],
        "aging": receivables_aging(db),
    }


def receivables_aging(db: Session) -> list[dict]:
    """What customers owe, by age of the credit bills still unpaid (newest bills are assumed unpaid first)."""
    today = date.today()
    labels = ["0-30", "31-60", "61-90", "90+"]
    out = [Decimal(0)] * 4
    for party, owed in debtors(db, limit=10_000):
        remaining = owed
        bills = db.execute(
            select(Invoice.bill_date, Invoice.credit_amount)
            .where(Invoice.party_id == party.id, Invoice.bill_type == "SALES", Invoice.status == "SAVED", Invoice.credit_amount > 0)
            .order_by(Invoice.bill_date.desc())
        ).all()
        for bill_date, credit in bills:
            if remaining <= 0:
                break
            part = min(remaining, _dec(credit))
            age = (today - bill_date).days
            out[0 if age <= 30 else 1 if age <= 60 else 2 if age <= 90 else 3] += part
            remaining -= part
        out[3] += max(remaining, Decimal(0))  # opening balance: older than any bill we hold
    return [{"label": l, "amount": float(v)} for l, v in zip(labels, out)]
