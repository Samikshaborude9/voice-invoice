"""Udhaar: money received from a customer / paid to a supplier outside a bill.

A saved receipt is never edited. A mistake is fixed by reversing it (status REVERSED), which takes it out
of every balance but keeps it on record.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import date, datetime, timezone
from decimal import Decimal

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Party, Receipt
from app.services.invoice_math import d
from app.services.invoice_service import InvoiceService

DIRECTIONS = ("RECEIVED", "PAID")
MODES = ("CASH", "UPI", "BANK")


@dataclass
class Preview:
    """What a receipt would do to the party's balance (positive balance = party owes us / we owe the supplier)."""

    before: Decimal
    after: Decimal
    advance: Decimal  # the part of the amount beyond what was due (0 when it fits)


def utc_naive(value: datetime | None) -> datetime | None:
    """SQLite gives naive datetimes, Postgres aware ones: compare them as naive UTC."""
    if value is None or value.tzinfo is None:
        return value
    return value.astimezone(timezone.utc).replace(tzinfo=None)


class ReceiptService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.bills = InvoiceService(db)

    @staticmethod
    def settles(party: Party, direction: str) -> bool:
        """Does this money reduce the balance? (customer pays us / we pay a supplier)"""
        return (party.party_type == "CUSTOMER") == (direction == "RECEIVED")

    def preview(self, party: Party, direction: str, amount: float | Decimal) -> Preview:
        before = self.bills.outstanding(party)
        amount = d(amount)
        if self.settles(party, direction):
            after = before - amount
            advance = min(amount, -after) if after < 0 else Decimal(0)
        else:
            after, advance = before + amount, Decimal(0)
        return Preview(before=before, after=after, advance=advance)

    def create(
        self, party: Party, direction: str, amount: float, mode: str = "CASH", narration: str | None = None,
        source: str = "voice", voice_invoice_id: uuid.UUID | None = None, receipt_date: date | None = None,
    ) -> Receipt:
        if direction not in DIRECTIONS:
            raise HTTPException(status_code=422, detail="direction must be RECEIVED or PAID")
        if mode not in MODES:
            raise HTTPException(status_code=422, detail="mode must be CASH, UPI or BANK")
        if d(amount) <= 0:
            raise HTTPException(status_code=422, detail="amount must be more than zero")
        receipt = Receipt(
            id=uuid.uuid4(),
            receipt_number=self.bills._next_bill_number(direction),
            direction=direction,
            party_id=party.id,
            party_name=party.name,
            amount=d(amount),
            mode=mode,
            receipt_date=receipt_date or date.today(),
            narration=(narration or "").strip() or None,
            status="ACTIVE",
            source=source if source in ("voice", "typed", "form") else "voice",
            voice_invoice_id=voice_invoice_id,
            created_at=datetime.now(timezone.utc),
        )
        self.db.add(receipt)
        self.db.flush()
        return receipt

    def reverse(self, receipt: Receipt) -> Receipt:
        if receipt.status == "REVERSED":
            raise HTTPException(status_code=409, detail="This receipt is already reversed")
        receipt.status = "REVERSED"
        receipt.reversed_at = datetime.now(timezone.utc)
        self.db.flush()
        return receipt

    def get(self, receipt_id: uuid.UUID) -> Receipt:
        receipt = self.db.get(Receipt, receipt_id)
        if receipt is None:
            raise HTTPException(status_code=404, detail="Receipt not found")
        return receipt

    def latest_active(self, party_ids: list[int] | None = None, voice_invoice_id: uuid.UUID | None = None) -> Receipt | None:
        stmt = select(Receipt).where(Receipt.status == "ACTIVE")
        if party_ids is not None:
            stmt = stmt.where(Receipt.party_id.in_(party_ids))
        if voice_invoice_id is not None:
            stmt = stmt.where(Receipt.voice_invoice_id == voice_invoice_id)
        return self.db.scalars(stmt.order_by(Receipt.created_at.desc(), Receipt.receipt_number.desc()).limit(1)).first()

    def list(self, party_id: int | None = None, limit: int = 100) -> list[Receipt]:
        stmt = select(Receipt)
        if party_id is not None:
            stmt = stmt.where(Receipt.party_id == party_id)
        return list(self.db.scalars(stmt.order_by(Receipt.created_at.desc(), Receipt.receipt_number.desc()).limit(limit)))
