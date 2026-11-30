"""HTTP API (all routes under /api/v1)."""

from __future__ import annotations

import uuid
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.core.api_key_auth import require_api_key
from app.core.database import get_db
from app.models import FirmSettings, Invoice, Party, Product
from app.schemas import (
    BatchOut,
    FirmOut,
    OutstandingOut,
    StartReturnIn,
    CreateInvoiceIn,
    InvoiceOut,
    InvoiceSummaryOut,
    MessageOut,
    PartyOut,
    PatchInvoiceIn,
    PendingOption,
    PendingOut,
    ProductOut,
    VoiceIn,
    VoiceOut,
)
from app.services import returns_service, stock_service
from app.services.invoice_service import BillError, InvoiceService
from app.services.voice_engine import VoiceEngine

router = APIRouter(prefix="/api/v1")


@router.get("/health")
def health(db: Session = Depends(get_db)) -> dict[str, str]:
    db.execute(select(1))
    return {"status": "ok"}


protected = APIRouter(dependencies=[Depends(require_api_key)])


def _invoice_out(invoice: Invoice) -> InvoiceOut:
    out = InvoiceOut.model_validate(invoice)
    pending = invoice.pending
    if pending:
        out.pending = PendingOut(
            kind=pending["kind"],
            prompt=pending["prompt"],
            options=[PendingOption(index=o["index"], label=o["label"]) for o in pending.get("options", [])],
        )
    return out


# ---------------------------------------------------------------- catalog
@protected.get("/products", response_model=list[ProductOut])
def list_products(
    search: str | None = Query(default=None, max_length=100),
    category: str | None = None,
    db: Session = Depends(get_db),
) -> list[Product]:
    stmt = select(Product).where(Product.is_active.is_(True)).order_by(Product.category, Product.name)
    if category:
        stmt = stmt.where(Product.category == category)
    if search:
        like = f"%{search.strip()}%"
        stmt = stmt.where(or_(Product.name.ilike(like), Product.sku.ilike(like)))
    return list(db.scalars(stmt))


@protected.get("/parties", response_model=list[PartyOut])
def list_parties(
    type: Literal["CUSTOMER", "SUPPLIER"] | None = None,
    db: Session = Depends(get_db),
) -> list[Party]:
    stmt = select(Party).where(Party.is_active.is_(True)).order_by(Party.party_type, Party.name)
    if type:
        stmt = stmt.where(Party.party_type == type)
    return list(db.scalars(stmt))


@protected.get("/products/{product_id}/batches", response_model=list[BatchOut])
def product_batches(product_id: int, db: Session = Depends(get_db)) -> list[BatchOut]:
    rows = stock_service.batches_for_product(db, product_id)
    return [
        BatchOut(
            id=s.batch.id, batch_no=s.batch.batch_no, exp_date=s.batch.exp_date, expired=s.expired, mrp=float(s.batch.mrp),
            purchase_rate=float(s.batch.purchase_rate), sale_rate_cash=float(s.batch.sale_rate_cash),
            sale_rate_credit=float(s.batch.sale_rate_credit), sale_rate_outlet=float(s.batch.sale_rate_outlet),
            on_hand=float(s.on_hand),
        )
        for s in rows
    ]


@protected.get("/parties/{party_id}/outstanding", response_model=OutstandingOut)
def party_outstanding(party_id: int, db: Session = Depends(get_db)) -> OutstandingOut:
    party = db.get(Party, party_id)
    if party is None:
        raise HTTPException(status_code=404, detail="Party not found")
    return OutstandingOut(
        party_id=party.id, name=party.name, outstanding=float(InvoiceService(db).outstanding(party)),
        credit_limit=float(party.credit_limit) if party.credit_limit is not None else None,
    )


@protected.get("/firm", response_model=FirmOut)
def get_firm(db: Session = Depends(get_db)) -> FirmSettings:
    firm = db.get(FirmSettings, 1)
    if firm is None:
        raise HTTPException(status_code=404, detail="Firm settings missing - run scripts/init_db.py")
    return firm


# ---------------------------------------------------------------- invoices
@protected.post("/invoices", response_model=InvoiceOut, status_code=201)
def create_invoice(body: CreateInvoiceIn, db: Session = Depends(get_db)) -> InvoiceOut:
    return _invoice_out(InvoiceService(db).create_draft(body.bill_type, body.language))


@protected.get("/invoices", response_model=list[InvoiceSummaryOut])
def list_invoices(
    status: Literal["DRAFT", "SAVED", "ALL"] = "SAVED",
    limit: int = Query(default=50, ge=1, le=200),
    db: Session = Depends(get_db),
) -> list[InvoiceSummaryOut]:
    stmt = select(Invoice).order_by(Invoice.created_at.desc()).limit(limit)
    stmt = stmt.where(Invoice.status == status) if status != "ALL" else stmt.where(Invoice.status != "CANCELLED")
    rows = db.scalars(stmt).all()
    return [
        InvoiceSummaryOut(
            id=r.id, bill_type=r.bill_type, bill_number=r.bill_number, status=r.status, party_name=r.party_name,
            grand_total=float(r.grand_total), item_count=len(r.items), created_at=r.created_at, saved_at=r.saved_at,
        )
        for r in rows
    ]


@protected.get("/invoices/{invoice_id}", response_model=InvoiceOut)
def get_invoice(invoice_id: uuid.UUID, db: Session = Depends(get_db)) -> InvoiceOut:
    return _invoice_out(InvoiceService(db).get(invoice_id))


@protected.patch("/invoices/{invoice_id}", response_model=InvoiceOut)
def patch_invoice(invoice_id: uuid.UUID, body: PatchInvoiceIn, db: Session = Depends(get_db)) -> InvoiceOut:
    """Manual header edits (bill type switch, party picker) for when voice is not convenient."""
    svc = InvoiceService(db)
    invoice = svc.get_draft(invoice_id)
    if body.language:
        invoice.language = body.language
    if invoice.bill_type in ("SALES_RETURN", "PURCHASE_RETURN") and (body.bill_type or body.tax_type or body.pay_mode):
        raise HTTPException(status_code=409, detail="A return follows its original bill")
    for attr in ("tax_type", "rate_type", "pay_mode", "narration"):
        value = getattr(body, attr)
        if value is not None:
            setattr(invoice, attr, value)
    if body.bill_type and body.bill_type != invoice.bill_type:
        if invoice.items:
            raise HTTPException(status_code=409, detail="Remove the items before changing the bill type")
        invoice.bill_type = body.bill_type
        svc.set_party(invoice, None)
    if "party_id" in body.model_fields_set:
        if body.party_id is None:
            svc.set_party(invoice, None)
        else:
            party = db.get(Party, body.party_id)
            wanted = "CUSTOMER" if invoice.bill_type == "SALES" else "SUPPLIER"
            if party is None or party.party_type != wanted:
                raise HTTPException(status_code=422, detail=f"Pick a {wanted.lower()} for this bill")
            svc.set_party(invoice, party)
    invoice.pending = None
    svc.recalc(invoice)
    db.commit()
    return _invoice_out(invoice)


@protected.post("/invoices/return", response_model=InvoiceOut, status_code=201)
def start_return(body: StartReturnIn, db: Session = Depends(get_db)) -> InvoiceOut:
    """New draft return pre-filled from a saved bill; edit quantities, then save like any bill."""
    svc = InvoiceService(db)
    original = svc.get(body.source_invoice_id)
    draft = svc.create_draft(original.bill_type, original.language)
    try:
        returns_service.start_return(svc, draft, original)
    except BillError as err:
        draft.status = "CANCELLED"
        db.commit()
        raise HTTPException(status_code=422, detail=err.key.replace("_", " "))
    db.commit()
    return _invoice_out(draft)


@protected.delete("/invoices/{invoice_id}", status_code=204, response_class=Response)
def delete_invoice(invoice_id: uuid.UUID, confirm: bool = Query(default=False), db: Session = Depends(get_db)) -> Response:
    """Discard a draft. Requires ?confirm=true; saved bills can never be deleted."""
    if not confirm:
        raise HTTPException(status_code=400, detail="Deleting a bill needs confirm=true")
    invoice = InvoiceService(db).get_draft(invoice_id)
    invoice.status = "CANCELLED"
    invoice.pending = None
    db.commit()
    return Response(status_code=204)


@protected.post("/invoices/{invoice_id}/voice", response_model=VoiceOut)
def send_command(invoice_id: uuid.UUID, body: VoiceIn, db: Session = Depends(get_db)) -> VoiceOut:
    invoice = InvoiceService(db).get_draft(invoice_id)
    reply = VoiceEngine(db).process(invoice, body.text, source=body.source, language=body.language)
    return VoiceOut(
        invoice=_invoice_out(reply.invoice),
        messages=[MessageOut(kind=m.kind, text=m.text) for m in reply.messages],  # type: ignore[arg-type]
        speak=reply.speak,
        status=reply.status,  # type: ignore[arg-type]
        lang=reply.lang,
        transcript=reply.transcript,
        normalized=reply.normalized,
        parser=reply.parser,
        actions=reply.actions,
        listen_again=reply.listen_again,
    )


@protected.post("/invoices/{invoice_id}/undo", response_model=VoiceOut)
def undo_last(invoice_id: uuid.UUID, language: str = "auto", db: Session = Depends(get_db)) -> VoiceOut:
    return send_command(invoice_id, VoiceIn(text="undo last", source="typed", language=language), db)  # type: ignore[arg-type]


router.include_router(protected)
