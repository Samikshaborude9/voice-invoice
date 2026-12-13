"""Udhaar: receipts / payments and party balances. Receipts are created and reversed, never edited."""

from __future__ import annotations

import uuid
from datetime import date, datetime
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.api_key_auth import require_api_key
from app.core.database import get_db
from app.models import Party
from app.services.receipt_service import ReceiptService

receipts = APIRouter(dependencies=[Depends(require_api_key)])


class ReceiptOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    receipt_number: str
    direction: Literal["RECEIVED", "PAID"]
    party_id: int
    party_name: str
    amount: float
    mode: str
    receipt_date: date
    narration: str | None = None
    status: Literal["ACTIVE", "REVERSED"]
    source: str
    created_at: datetime | None = None
    reversed_at: datetime | None = None


class ReceiptIn(BaseModel):
    party_id: int
    direction: Literal["RECEIVED", "PAID"]
    amount: float = Field(gt=0, le=1_00_00_00_000)
    mode: Literal["CASH", "UPI", "BANK"] = "CASH"
    narration: str | None = Field(default=None, max_length=300)


class ReceiptSavedOut(BaseModel):
    receipt: ReceiptOut
    outstanding: float  # party balance after this receipt (negative = advance)
    advance: float  # part of the amount beyond what was due


class PartyBalanceOut(BaseModel):
    party_id: int
    name: str
    party_type: Literal["CUSTOMER", "SUPPLIER"]
    phone: str | None = None
    city: str | None = None
    outstanding: float  # customer: owes us; supplier: we owe them. Negative = advance.


@receipts.get("/receipts", response_model=list[ReceiptOut])
def list_receipts(party_id: int | None = None, limit: int = Query(default=100, ge=1, le=500), db: Session = Depends(get_db)):
    return ReceiptService(db).list(party_id=party_id, limit=limit)


@receipts.post("/receipts", response_model=ReceiptSavedOut, status_code=201)
def create_receipt(body: ReceiptIn, db: Session = Depends(get_db)) -> ReceiptSavedOut:
    party = db.get(Party, body.party_id)
    if party is None or not party.is_active:
        raise HTTPException(status_code=404, detail="Party not found")
    svc = ReceiptService(db)
    preview = svc.preview(party, body.direction, body.amount)  # more than due is allowed: the rest is an advance
    receipt = svc.create(party, body.direction, body.amount, body.mode, body.narration, source="form")
    db.commit()
    return ReceiptSavedOut(receipt=ReceiptOut.model_validate(receipt), outstanding=float(preview.after), advance=float(preview.advance))


@receipts.post("/receipts/{receipt_id}/reverse", response_model=ReceiptOut)
def reverse_receipt(receipt_id: uuid.UUID, db: Session = Depends(get_db)):
    svc = ReceiptService(db)
    receipt = svc.reverse(svc.get(receipt_id))
    db.commit()
    return receipt


@receipts.get("/party-balances", response_model=list[PartyBalanceOut])
def party_balances(
    type: Literal["CUSTOMER", "SUPPLIER"] | None = None,
    nonzero: bool = False,
    db: Session = Depends(get_db),
) -> list[PartyBalanceOut]:
    stmt = select(Party).where(Party.is_active.is_(True))
    if type:
        stmt = stmt.where(Party.party_type == type)
    bills = ReceiptService(db).bills
    rows = [
        PartyBalanceOut(party_id=p.id, name=p.name, party_type=p.party_type, phone=p.phone, city=p.city,  # type: ignore[arg-type]
                        outstanding=float(bills.outstanding(p)))
        for p in db.scalars(stmt.order_by(Party.name))
    ]
    if nonzero:
        rows = [r for r in rows if abs(r.outstanding) >= 0.005]
    return sorted(rows, key=lambda r: -r.outstanding)
