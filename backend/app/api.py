"""HTTP API (all routes under /api/v1)."""

from __future__ import annotations

import uuid
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from pydantic import BaseModel, Field
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, object_session

from app.core.api_key_auth import require_api_key
from app.core.database import get_db
from app.models import FirmSettings, Invoice, Party, Product, StockLocation
from app.schemas import (
    BatchOut,
    FirmOut,
    FirmPatch,
    OutstandingOut,
    StartReturnIn,
    CreateInvoiceIn,
    ItemIn,
    ItemPatch,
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
from app.intelligence import actions as A
from app.services.voice_engine import VoiceEngine

router = APIRouter(prefix="/api/v1")


@router.get("/health")
def health(db: Session = Depends(get_db)) -> dict[str, str]:
    db.execute(select(1))
    return {"status": "ok"}


protected = APIRouter(dependencies=[Depends(require_api_key)])


def _invoice_out(invoice: Invoice) -> InvoiceOut:
    out = InvoiceOut.model_validate(invoice)
    if invoice.location_id:
        loc = object_session(invoice).get(StockLocation, invoice.location_id)
        out.location_name = loc.name if loc else None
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
    include_inactive: bool = False,
    db: Session = Depends(get_db),
) -> list[Product]:
    stmt = select(Product).order_by(Product.category, Product.name)
    if not include_inactive:
        stmt = stmt.where(Product.is_active.is_(True))
    if category:
        stmt = stmt.where(Product.category == category)
    if search:
        like = f"%{search.strip()}%"
        stmt = stmt.where(or_(Product.name.ilike(like), Product.sku.ilike(like)))
    return list(db.scalars(stmt))


@protected.get("/parties", response_model=list[PartyOut])
def list_parties(
    type: Literal["CUSTOMER", "SUPPLIER"] | None = None,
    include_inactive: bool = False,
    db: Session = Depends(get_db),
) -> list[Party]:
    stmt = select(Party).order_by(Party.party_type, Party.name)
    if not include_inactive:
        stmt = stmt.where(Party.is_active.is_(True))
    if type:
        stmt = stmt.where(Party.party_type == type)
    return list(db.scalars(stmt))


@protected.get("/products/{product_id}/batches", response_model=list[BatchOut])
def product_batches(product_id: int, location_id: int | None = None, db: Session = Depends(get_db)) -> list[BatchOut]:
    rows = stock_service.batches_for_product(db, product_id, location_id=location_id)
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


@protected.patch("/firm", response_model=FirmOut)
def update_firm(body: FirmPatch, db: Session = Depends(get_db)) -> FirmSettings:
    firm = db.get(FirmSettings, 1)
    if firm is None:
        raise HTTPException(status_code=404, detail="Firm settings missing - run scripts/init_db.py")
    for key, value in body.model_dump(exclude_unset=True).items():
        setattr(firm, key, (value.strip() or None) if isinstance(value, str) and key != "firm_name" else value)
    db.commit()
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
        invoice.location_id = svc.default_location_id(body.bill_type)
        svc.set_party(invoice, None)
    for attr in ("freight", "postage", "gross_bill_discount", "cash_paid", "bank_paid", "supplier_bill_no", "vehicle"):
        value = getattr(body, attr)
        if value is not None:
            if invoice.bill_type in ("SALES_RETURN", "PURCHASE_RETURN") and attr in ("cash_paid", "bank_paid", "gross_bill_discount"):
                raise HTTPException(status_code=409, detail="A return follows its original bill")
            setattr(invoice, attr, value)
    if body.bank_mode is not None:
        invoice.bank_mode = body.bank_mode.strip().upper() or None
    if body.location_id is not None and body.location_id != invoice.location_id:
        if invoice.items:
            raise HTTPException(status_code=409, detail="Remove the items before changing the stock location")
        location = db.get(StockLocation, body.location_id)
        if location is None or not location.is_active:
            raise HTTPException(status_code=422, detail="Unknown stock location")
        invoice.location_id = location.id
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


def _voice_out(reply) -> VoiceOut:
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
        master_changed=reply.master_changed,
        receipt_changed=reply.receipt_changed,
    )


@protected.post("/transcribe")
async def transcribe_audio(request: Request) -> dict:
    """Speech-to-text fallback for browsers without Web Speech API. Body = raw recorded audio."""
    from fastapi.concurrency import run_in_threadpool

    from app.services.speech import transcribe

    audio = await request.body()
    if not audio or len(audio) > 10_000_000:
        raise HTTPException(400, "Send a short audio recording (max 10 MB)")
    mime = (request.headers.get("content-type") or "audio/webm").split(";")[0].strip()
    ext = {"audio/mp4": "mp4", "audio/ogg": "ogg", "audio/wav": "wav", "audio/mpeg": "mp3"}.get(mime, "webm")
    try:
        text = await run_in_threadpool(transcribe, audio, f"voice.{ext}", mime)
    except RuntimeError as exc:
        raise HTTPException(503, str(exc)) from exc
    except Exception as exc:  # provider error: keep the API usable
        raise HTTPException(502, "Transcription failed") from exc
    return {"text": text}


class TtsIn(BaseModel):
    text: str = Field(min_length=1, max_length=1500)
    lang: Literal["en", "hi", "mr"] = "en"


@protected.post("/tts", responses={200: {"content": {"audio/mpeg": {}}}})
async def text_to_speech(body: TtsIn) -> Response:
    """The assistant's reply as natural speech (mp3). 503 = not configured: the app then uses the browser voice."""
    from fastapi.concurrency import run_in_threadpool

    from app.services.speech import synthesize

    try:
        audio = await run_in_threadpool(synthesize, body.text, body.lang)
    except RuntimeError as exc:
        raise HTTPException(503, str(exc)) from exc
    except Exception as exc:  # provider error: the app falls back to the browser voice
        raise HTTPException(502, "Speech failed") from exc
    return Response(content=audio, media_type="audio/mpeg", headers={"Cache-Control": "no-store"})


@protected.post("/invoices/{invoice_id}/voice", response_model=VoiceOut)
def send_command(invoice_id: uuid.UUID, body: VoiceIn, db: Session = Depends(get_db)) -> VoiceOut:
    invoice = InvoiceService(db).get_draft(invoice_id)
    return _voice_out(VoiceEngine(db).process(invoice, body.text, source=body.source, language=body.language))


@protected.post("/invoices/{invoice_id}/items", response_model=VoiceOut)
def add_item(invoice_id: uuid.UUID, body: ItemIn, db: Session = Depends(get_db)) -> VoiceOut:
    """Form entry of one bill line. Same stock / batch / GST rules as saying it."""
    invoice = InvoiceService(db).get_draft(invoice_id)
    product = db.get(Product, body.product_id)
    if product is None or not product.is_active:
        raise HTTPException(status_code=422, detail="Unknown product")
    action = A.AddItem(
        product=product.name, quantity=body.quantity, rate=body.rate, gst=body.gst, discount=body.discount,
        free_qty=body.free_qty, scheme=body.scheme, mrp=body.mrp, batch_no=body.batch_no,
        expiry=body.expiry.isoformat() if body.expiry else None,
    )
    reply = VoiceEngine(db).manual(invoice, action, f"[form] add {product.name} x {body.quantity:g}", body.language, product_id=product.id)
    return _voice_out(reply)


def _bill_line(invoice: Invoice, item_id: uuid.UUID):
    line = next((i for i in invoice.items if i.id == item_id), None)
    if line is None:
        raise HTTPException(status_code=404, detail="Bill line not found")
    return line


@protected.patch("/invoices/{invoice_id}/items/{item_id}", response_model=VoiceOut)
def edit_item(invoice_id: uuid.UUID, item_id: uuid.UUID, body: ItemPatch, db: Session = Depends(get_db)) -> VoiceOut:
    invoice = InvoiceService(db).get_draft(invoice_id)
    line = _bill_line(invoice, item_id)
    fields = body.model_dump(exclude_none=True, exclude={"language", "expiry"})
    if body.expiry:
        fields["expiry"] = body.expiry.isoformat()
    action = A.UpdateItem(line="current", **fields)
    reply = VoiceEngine(db).manual(invoice, action, f"[form] edit {line.product_name}", body.language, line_id=line.id)
    return _voice_out(reply)


@protected.delete("/invoices/{invoice_id}/items/{item_id}", response_model=VoiceOut)
def remove_item(invoice_id: uuid.UUID, item_id: uuid.UUID, language: str = "en", db: Session = Depends(get_db)) -> VoiceOut:
    invoice = InvoiceService(db).get_draft(invoice_id)
    line = _bill_line(invoice, item_id)
    reply = VoiceEngine(db).manual(invoice, A.RemoveItem(line="current"), f"[form] remove {line.product_name}", language, line_id=line.id)
    return _voice_out(reply)


@protected.post("/invoices/{invoice_id}/undo", response_model=VoiceOut)
def undo_last(invoice_id: uuid.UUID, language: str = "auto", db: Session = Depends(get_db)) -> VoiceOut:
    return send_command(invoice_id, VoiceIn(text="undo last", source="typed", language=language), db)  # type: ignore[arg-type]


from app.api_masters import masters  # noqa: E402
from app.api_whatsapp import whatsapp  # noqa: E402
from app.api_auth import auth  # noqa: E402
from app.api_dashboard import dashboard  # noqa: E402
from app.api_receipts import receipts  # noqa: E402
from app.api_agent import agent  # noqa: E402

router.include_router(protected)
router.include_router(masters)
router.include_router(whatsapp)
router.include_router(auth)
router.include_router(dashboard)
router.include_router(receipts)
router.include_router(agent)
