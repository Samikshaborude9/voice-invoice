"""Dashboard numbers and the 'Ask anything' endpoint."""

from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.api_key_auth import require_api_key
from app.core.config import settings
from app.core.database import get_db
from app.models import FirmSettings, Invoice, Party, Product
from app.services import insights

dashboard = APIRouter(dependencies=[Depends(require_api_key)])


class AskIn(BaseModel):
    text: str = Field(max_length=500)


def _pct(now: Decimal, before: Decimal) -> float | None:
    return None if before == 0 else float((now - before) / before * 100)


@dashboard.post("/assistant/ask")
def ask(body: AskIn, db: Session = Depends(get_db)) -> dict:
    """Answers a business question; matched=false means 'not a question, treat it as a billing command'."""
    reply = insights.answer(db, body.text)
    return {"matched": reply is not None, "answer": reply or ""}


@dashboard.get("/dashboard/summary")
def summary(db: Session = Depends(get_db)) -> dict:
    today = date.today()
    month_start = today.replace(day=1)
    last_end = month_start - timedelta(days=1)
    last_start = last_end.replace(day=1)
    last_same = min(last_start + timedelta(days=today.day - 1), last_end)  # same days of last month
    fy = insights.fy_start(today)

    mtd, prev, ytd = insights.totals(db, month_start, today), insights.totals(db, last_start, last_same), insights.totals(db, fy, today)

    def card(now: Decimal, before: Decimal, year: Decimal) -> dict:
        return {"month": float(now), "year": float(year), "change_pct": _pct(now, before)}

    new_customers = db.scalar(
        select(func.count()).select_from(Party).where(
            Party.party_type == "CUSTOMER", func.date(Party.created_at) >= month_start
        )
    ) or 0
    last_new = db.scalar(
        select(func.count()).select_from(Party).where(
            Party.party_type == "CUSTOMER", func.date(Party.created_at) >= last_start, func.date(Party.created_at) <= last_same
        )
    ) or 0
    ytd_new = db.scalar(
        select(func.count()).select_from(Party).where(Party.party_type == "CUSTOMER", func.date(Party.created_at) >= fy)
    ) or 0

    firm = db.get(FirmSettings, 1)
    saved = db.scalar(select(func.count()).select_from(Invoice).where(Invoice.status == "SAVED")) or 0
    checklist = [
        {"key": "business", "title": "Say who you are", "hint": "Your business name and address print on every invoice you send.",
         "done": bool(firm and firm.address and firm.firm_name), "action": "Fill it in", "route": "settings"},
        {"key": "customer", "title": "Add your first customer", "hint": "An invoice has to be addressed to somebody.",
         "done": (db.scalar(select(func.count()).select_from(Party).where(Party.party_type == "CUSTOMER")) or 0) > 0,
         "action": "Add one", "route": "customers"},
        {"key": "item", "title": "Add your first item", "hint": "Products and services you sell or buy.",
         "done": (db.scalar(select(func.count()).select_from(Product)) or 0) > 0, "action": "Add one", "route": "items"},
        {"key": "invoice", "title": "Raise your first invoice", "hint": "Say it or type it; it posts to your stock straight away.",
         "done": saved > 0, "action": "Raise one", "route": "invoices"},
        {"key": "whatsapp", "title": "Bill from WhatsApp", "hint": "Send a text or voice note to your business number.",
         "done": settings.whatsapp_configured, "action": "Set up", "route": "settings"},
    ]
    top = [{"name": p.name, "amount": float(v)} for p, v in insights.debtors(db, 5)]
    return {
        "firm_name": firm.firm_name if firm else "",
        "period": {"from": month_start.isoformat(), "to": today.isoformat(), "fy_from": fy.isoformat(),
                   "compare_from": last_start.isoformat(), "compare_to": last_same.isoformat()},
        "revenue": card(mtd.revenue, prev.revenue, ytd.revenue),
        "purchases": card(mtd.purchases, prev.purchases, ytd.purchases),
        "net": card(mtd.revenue - mtd.purchases, prev.revenue - prev.purchases, ytd.revenue - ytd.purchases),
        "new_customers": {"month": new_customers, "year": ytd_new, "change": new_customers - last_new},
        "checklist": checklist,
        "top_debtors": top,
    }


@dashboard.get("/reports/summary")
def report_summary(
    kind: Literal["sales", "purchase"] = "sales",
    start: date | None = Query(default=None, alias="from"),
    end: date | None = Query(default=None, alias="to"),
    db: Session = Depends(get_db),
) -> dict:
    """Saved sales or purchase bills in a date range (by bill date): net total, per-day totals and the bills."""
    today = date.today()
    end = end or today
    start = start or end.replace(day=1)
    if start > end:
        raise HTTPException(status_code=422, detail="'from' must be on or before 'to'.")
    if (end - start).days > 366 * 2:
        raise HTTPException(status_code=422, detail="Choose a range of two years or less.")
    main, ret = ("SALES", "SALES_RETURN") if kind == "sales" else ("PURCHASE", "PURCHASE_RETURN")
    rows = db.scalars(
        select(Invoice)
        .where(Invoice.status == "SAVED", Invoice.bill_type.in_([main, ret]), Invoice.bill_date >= start, Invoice.bill_date <= end)
        .order_by(Invoice.bill_date.desc(), Invoice.bill_number.desc())
    ).all()
    gross = sum((Decimal(str(r.grand_total)) for r in rows if r.bill_type == main), Decimal(0))
    returns = sum((Decimal(str(r.grand_total)) for r in rows if r.bill_type == ret), Decimal(0))
    per_day: dict[date, Decimal] = {}
    for r in rows:
        sign = 1 if r.bill_type == main else -1
        per_day[r.bill_date] = per_day.get(r.bill_date, Decimal(0)) + sign * Decimal(str(r.grand_total))
    return {
        "kind": kind,
        "from": start.isoformat(),
        "to": end.isoformat(),
        "gross": float(gross),
        "returns": float(returns),
        "net": float(gross - returns),
        "bill_count": sum(1 for r in rows if r.bill_type == main),
        "return_count": sum(1 for r in rows if r.bill_type == ret),
        "days": [{"date": d.isoformat(), "total": float(v)} for d, v in sorted(per_day.items())],
        "bills": [
            {
                "id": str(r.id),
                "bill_number": r.bill_number,
                "bill_type": r.bill_type,
                "party_name": r.party_name,
                "bill_date": r.bill_date.isoformat(),
                "grand_total": float(r.grand_total),
                "item_count": len(r.items),
            }
            for r in rows[:500]
        ],
    }


@dashboard.get("/dashboard/analytics")
def analytics(
    start: date | None = Query(default=None, alias="from"),
    end: date | None = Query(default=None, alias="to"),
    granularity: Literal["day", "week", "month"] = "day",
    db: Session = Depends(get_db),
) -> dict:
    """Chart data for the dashboard: trend, top items/customers, payment mix, cash flow, low stock, receivables aging."""
    end = end or date.today()
    start = start or end - timedelta(days=29)
    if start > end:
        raise HTTPException(status_code=422, detail="'from' must be on or before 'to'.")
    if (end - start).days > 366 * 2:
        raise HTTPException(status_code=422, detail="Choose a range of two years or less.")
    return insights.analytics(db, start, end, granularity)


@dashboard.get("/dashboard/voice-metrics")
def voice_metrics(days: int = 30, db: Session = Depends(get_db)) -> dict:
    """How well voice billing works, from command_log: % understood, voice share, rules vs LLM, time per bill."""
    from statistics import median

    from app.models import CommandLog

    since = date.today() - timedelta(days=max(1, min(days, 365)))
    rows = db.execute(
        select(CommandLog.result_status, CommandLog.source, CommandLog.parser).where(func.date(CommandLog.created_at) >= since)
    ).all()
    total = len(rows)
    understood = sum(1 for r in rows if r.result_status not in ("unclear", "error"))
    voice = sum(1 for r in rows if r.source == "voice")
    by_rules = sum(1 for r in rows if r.parser == "rules")

    # Time per bill = first command on the bill -> saved. Drafts open early, so the draft's own created_at would overstate it.
    first_cmd = (
        select(CommandLog.invoice_id, func.min(CommandLog.created_at).label("start")).group_by(CommandLog.invoice_id).subquery()
    )
    spans = db.execute(
        select(first_cmd.c.start, Invoice.saved_at)
        .join(Invoice, Invoice.id == first_cmd.c.invoice_id)
        .where(Invoice.status == "SAVED", Invoice.saved_at.is_not(None), func.date(Invoice.saved_at) >= since)
    ).all()
    seconds = []
    for start, saved_at in spans:
        if start.tzinfo is None and saved_at.tzinfo is not None:  # SQLite returns naive times
            saved_at = saved_at.replace(tzinfo=None)
        if saved_at.tzinfo is None and start.tzinfo is not None:
            start = start.replace(tzinfo=None)
        took = (saved_at - start).total_seconds()
        if 0 < took < 30 * 60:  # a bill left open for hours is not billing time
            seconds.append(took)

    def pct(part: int) -> float | None:
        return round(part * 100 / total, 1) if total else None

    return {
        "days": days,
        "commands": total,
        "understood_pct": pct(understood),
        "voice_pct": pct(voice),
        "rules_pct": pct(by_rules),
        "bills_timed": len(seconds),
        "median_seconds_per_bill": round(median(seconds)) if seconds else None,
    }
