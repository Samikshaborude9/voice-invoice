"""Sales / purchase returns: a return is a draft invoice pre-filled from a saved bill.

The user then trims it (remove a line, change a quantity) by voice or UI and saves it like any bill.
Saving a sales return puts stock back into the ORIGINAL batch; a purchase return takes it out.
"""

from __future__ import annotations

import uuid
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Invoice, InvoiceItem
from app.services.invoice_math import d
from app.services.invoice_service import BillError, InvoiceService

RETURN_OF = {"SALES": "SALES_RETURN", "PURCHASE": "PURCHASE_RETURN"}


def find_saved_bill(db: Session, bill_number: str) -> Invoice | None:
    wanted = bill_number.replace(" ", "").upper()
    rows = db.scalars(
        select(Invoice).where(Invoice.status == "SAVED", Invoice.bill_type.in_(tuple(RETURN_OF)))
    ).all()
    return next((r for r in rows if (r.bill_number or "").replace(" ", "").upper() == wanted), None)


def latest_saved_bill_for_party(db: Session, party_id: int, prefer: str | None = None) -> Invoice | None:
    stmt = (
        select(Invoice)
        .where(Invoice.status == "SAVED", Invoice.party_id == party_id, Invoice.bill_type.in_(tuple(RETURN_OF)))
        .order_by(Invoice.saved_at.desc())
    )
    rows = db.scalars(stmt).all()
    if prefer:
        rows = sorted(rows, key=lambda r: r.bill_type != prefer)  # stable: keeps recency within a type
    return rows[0] if rows else None


def start_return(svc: InvoiceService, draft: Invoice, original: Invoice) -> int:
    """Turn the (empty) draft into a return against `original`. Returns the number of lines copied."""
    if original.status != "SAVED" or original.bill_type not in RETURN_OF:
        raise BillError("return_bill_not_found", hint=original.bill_number or "")
    draft.bill_type = RETURN_OF[original.bill_type]
    draft.ref_invoice_id = original.id
    draft.location_id = original.location_id  # stock goes back to / leaves the same place
    draft.party_id, draft.party_name = original.party_id, original.party_name
    draft.tax_type, draft.rate_type = original.tax_type, original.rate_type
    draft.freight = draft.postage = draft.gross_bill_discount = 0
    draft.round_off_manual = None
    draft.narration = f"Return against {original.bill_number}"
    copied = 0
    for line in original.items:
        left = d(line.quantity) - d(line.returned_qty)
        if left <= 0:
            continue
        draft.items.append(
            InvoiceItem(
                id=uuid.uuid4(), invoice_id=draft.id, line_no=len(draft.items) + 1,
                product_id=line.product_id, product_name=line.product_name, hsn_code=line.hsn_code, unit=line.unit,
                quantity=left, rate=line.rate, discount_pct=line.discount_pct, gst_rate=line.gst_rate,
                batch_id=line.batch_id, batch_no=line.batch_no, mfg_date=line.mfg_date, exp_date=line.exp_date,
                mrp=line.mrp, scheme_pct=line.scheme_pct, ref_item_id=line.id,
            )
        )
        copied += 1
    if not copied:
        raise BillError("return_nothing_left", number=original.bill_number)
    draft.current_line_id = draft.items[-1].id
    svc.recalc(draft)
    return copied


def returnable_left(line: InvoiceItem, original: InvoiceItem | None) -> Decimal:
    return (d(original.quantity) - d(original.returned_qty)) if original else Decimal(0)
