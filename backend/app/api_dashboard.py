"""Dashboard numbers and the 'Ask anything' endpoint."""

from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal

from fastapi import APIRouter, Depends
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
