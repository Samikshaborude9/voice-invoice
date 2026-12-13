"""Invoice persistence: draft editing, recalculation, undo snapshots, payments, and the final save."""

from __future__ import annotations

import uuid
from datetime import date, datetime, timezone
from decimal import Decimal
from typing import Any

from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import (
    BillSequence, FirmSettings, Invoice, InvoiceItem, Party, Product, Receipt, StockBatch, StockLocation, StockMovement,
)
from app.services import stock_service as stock
from app.services.invoice_math import compute_line, compute_totals, d, financial_year

BILL_PREFIX = {"SALES": "SB", "PURCHASE": "PB", "SALES_RETURN": "SR", "PURCHASE_RETURN": "PR", "RECEIVED": "RC", "PAID": "PY"}
RETURN_TYPES = ("SALES_RETURN", "PURCHASE_RETURN")
ZERO = Decimal(0)

HEADER_FIELDS = (
    "bill_type", "party_id", "party_name", "freight", "postage", "gross_bill_discount", "round_off_manual",
    "tax_type", "rate_type", "pay_mode", "cash_paid", "bank_paid", "bank_mode", "payment_term", "narration",
    "vehicle", "supplier_bill_no", "ref_invoice_id", "location_id",
)
ITEM_FIELDS = (
    "line_no", "product_id", "product_name", "hsn_code", "unit", "quantity", "rate", "discount_pct", "gst_rate",
    "batch_id", "batch_no", "mfg_date", "exp_date", "mrp", "free_qty", "scheme_pct", "sale_rate_cash",
    "sale_rate_credit", "sale_rate_outlet", "ref_item_id",
)
_DATE_FIELDS = {"mfg_date", "exp_date"}
_UUID_FIELDS = {"ref_item_id", "ref_invoice_id"}


class BillError(Exception):
    """A business-rule failure with a message key + params (rendered in the user's language)."""

    def __init__(self, key: str, **params: object) -> None:
        super().__init__(key)
        self.key = key
        self.params = params


def _ser(value: Any) -> Any:
    if isinstance(value, (date, datetime)):
        return value.isoformat()
    if isinstance(value, uuid.UUID):
        return str(value)
    if isinstance(value, Decimal):
        return float(value)
    return value


def _de(field: str, value: Any) -> Any:
    if value is None:
        return None
    if field in _DATE_FIELDS:
        return date.fromisoformat(value)
    if field in _UUID_FIELDS:
        return uuid.UUID(value)
    return value


class InvoiceService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self._firm_state: str | None = None

    # ------------------------------------------------------------------ lifecycle
    def create_draft(self, bill_type: str = "SALES", language: str = "auto") -> Invoice:
        invoice = Invoice(bill_type=bill_type, language=language, status="DRAFT", bill_date=date.today())
        invoice.location_id = self.default_location_id(bill_type)
        self.db.add(invoice)
        self.db.commit()
        return invoice

    def default_location_id(self, bill_type: str) -> int | None:
        """The firm's default stock location for this bill type (purchase side vs sales side)."""
        column = StockLocation.default_purchase if bill_type in ("PURCHASE", "PURCHASE_RETURN") else StockLocation.default_sales
        found = self.db.scalars(
            select(StockLocation.id).where(StockLocation.is_active.is_(True)).order_by(column.desc(), StockLocation.id).limit(1)
        ).first()
        return found

    def get(self, invoice_id: uuid.UUID) -> Invoice:
        invoice = self.db.get(Invoice, invoice_id)
        if invoice is None:
            raise HTTPException(status_code=404, detail="Invoice not found")
        return invoice

    def get_draft(self, invoice_id: uuid.UUID) -> Invoice:
        invoice = self.get(invoice_id)
        if invoice.status != "DRAFT":
            raise HTTPException(status_code=409, detail="This bill is already finalised")
        return invoice

    # ------------------------------------------------------------------ items
    def next_line_no(self, invoice: Invoice) -> int:
        return max((i.line_no for i in invoice.items), default=0) + 1

    def add_item(self, invoice: Invoice, product: Product, quantity: float, rate: float, gst: float | None = None,
                 discount: float | None = None, **extra: Any) -> InvoiceItem:
        item = InvoiceItem(
            id=uuid.uuid4(),
            invoice_id=invoice.id,
            line_no=self.next_line_no(invoice),
            product_id=product.id,
            product_name=product.name,
            hsn_code=product.hsn_code,
            unit=product.unit,
            quantity=quantity,
            rate=rate,
            discount_pct=discount or 0,
            gst_rate=gst if gst is not None else product.gst_rate,
            **extra,
        )
        invoice.items.append(item)
        invoice.current_line_id = invoice.highlight_line_id = item.id
        self.recalc(invoice)
        return item

    def remove_item(self, invoice: Invoice, item: InvoiceItem) -> None:
        invoice.items.remove(item)
        self.db.delete(item)
        self.db.flush()
        for number, remaining in enumerate(invoice.items, start=1):
            remaining.line_no = number
        invoice.current_line_id = invoice.items[-1].id if invoice.items else None
        invoice.highlight_line_id = None
        self.recalc(invoice)

    def find_item(self, invoice: Invoice, item_id: uuid.UUID | None) -> InvoiceItem | None:
        return next((i for i in invoice.items if i.id == item_id), None) if item_id else None

    # ------------------------------------------------------------------ tax state / maths
    def firm_state(self) -> str | None:
        if self._firm_state is None:
            firm = self.db.get(FirmSettings, 1)
            self._firm_state = firm.state_code if firm else ""
        return self._firm_state or None

    def is_igst(self, invoice: Invoice) -> bool:
        """Inter-state supply (firm state differs from party state) => IGST, otherwise CGST+SGST."""
        if not invoice.party_id:
            return False
        party = self.db.get(Party, invoice.party_id)
        firm, theirs = self.firm_state(), party.gst_state_code if party else None
        return bool(firm and theirs and firm != theirs)

    def recalc(self, invoice: Invoice) -> None:
        igst = self.is_igst(invoice)
        lines = []
        for item in invoice.items:
            calc = compute_line(
                item.quantity, item.rate, item.discount_pct, item.gst_rate,
                tax_type=invoice.tax_type, scheme_pct=item.scheme_pct, igst=igst,
            )
            item.discount_amt = calc["discount_amt"]
            item.scheme_amt = calc["scheme_amt"]
            item.taxable_amt = calc["taxable_amt"]
            item.gst_amt = calc["gst_amt"]
            item.cgst_amt, item.sgst_amt, item.igst_amt = calc["cgst_amt"], calc["sgst_amt"], calc["igst_amt"]
            item.line_total = calc["line_total"]
            lines.append(calc)
        totals = compute_totals(
            lines, invoice.freight, invoice.postage, invoice.gross_bill_discount, invoice.round_off_manual
        )
        for key, value in totals.items():
            setattr(invoice, key, value)
        self._settle_payment(invoice)
        invoice.version = (invoice.version or 0) + 1
        invoice.updated_at = datetime.now(timezone.utc)

    @staticmethod
    def _settle_payment(invoice: Invoice) -> None:
        grand = d(invoice.grand_total)
        if invoice.bill_type in RETURN_TYPES:  # a return is a credit note against the party's balance
            invoice.cash_paid, invoice.bank_paid, invoice.credit_amount = 0, 0, grand
        elif invoice.pay_mode == "CASH":
            invoice.cash_paid = max(grand - d(invoice.bank_paid), ZERO)
            invoice.credit_amount = 0
        else:
            invoice.credit_amount = max(grand - d(invoice.cash_paid) - d(invoice.bank_paid), ZERO)

    # ------------------------------------------------------------------ undo snapshots
    def snapshot(self, invoice: Invoice) -> dict[str, Any]:
        return {
            "header": {f: _ser(getattr(invoice, f)) for f in HEADER_FIELDS},
            "current_line_id": _ser(invoice.current_line_id),
            "highlight_line_id": _ser(invoice.highlight_line_id),
            "items": [{"id": str(i.id), **{f: _ser(getattr(i, f)) for f in ITEM_FIELDS}} for i in invoice.items],
        }

    def restore(self, invoice: Invoice, snap: dict[str, Any]) -> None:
        for item in list(invoice.items):
            invoice.items.remove(item)
            self.db.delete(item)
        self.db.flush()
        for field, value in snap["header"].items():
            setattr(invoice, field, _de(field, value))
        invoice.pending = None
        for row in snap["items"]:
            data = {f: _de(f, row[f]) for f in ITEM_FIELDS if f in row}
            invoice.items.append(InvoiceItem(id=uuid.UUID(row["id"]), invoice_id=invoice.id, **data))
        invoice.current_line_id = uuid.UUID(snap["current_line_id"]) if snap["current_line_id"] else None
        invoice.highlight_line_id = uuid.UUID(snap["highlight_line_id"]) if snap["highlight_line_id"] else None
        self.recalc(invoice)

    # ------------------------------------------------------------------ party
    def set_party(self, invoice: Invoice, party: Party | None) -> None:
        invoice.party_id = party.id if party else None
        invoice.party_name = party.name if party else None

    def outstanding(self, party: Party) -> Decimal:
        """Balance the party still owes us (customer) / we owe them (supplier): saved bills plus receipts.

        Negative means an advance (the customer paid ahead / we paid the supplier ahead)."""
        sale_type, return_type = (
            ("SALES", "SALES_RETURN") if party.party_type == "CUSTOMER" else ("PURCHASE", "PURCHASE_RETURN")
        )
        # A customer's balance falls when they pay us; a supplier's balance falls when we pay them.
        settles, adds = ("RECEIVED", "PAID") if party.party_type == "CUSTOMER" else ("PAID", "RECEIVED")

        def moved(direction: str) -> Decimal:
            return d(
                self.db.scalar(
                    select(func.coalesce(func.sum(Receipt.amount), 0)).where(
                        Receipt.party_id == party.id, Receipt.direction == direction, Receipt.status == "ACTIVE"
                    )
                )
            )

        def total(bill_type: str, column) -> Decimal:
            return d(
                self.db.scalar(
                    select(func.coalesce(func.sum(column), 0)).where(
                        Invoice.party_id == party.id, Invoice.bill_type == bill_type, Invoice.status == "SAVED"
                    )
                )
            )

        return (
            d(party.opening_balance) + total(sale_type, Invoice.credit_amount) - total(return_type, Invoice.grand_total)
            - moved(settles) + moved(adds)
        )

    # ------------------------------------------------------------------ saving
    def validate_for_save(self, invoice: Invoice) -> None:
        """Raise BillError for the first rule that blocks saving. Mutates nothing."""
        if not invoice.items:
            raise BillError("no_items")
        today = date.today()
        grand = d(invoice.grand_total)

        if invoice.bill_type in ("SALES", "PURCHASE"):
            paid = d(invoice.cash_paid) + d(invoice.bank_paid) + d(invoice.credit_amount)
            if abs(paid - grand) > Decimal("0.01"):
                raise BillError("payment_mismatch", total=float(grand), paid=float(paid))
            if invoice.pay_mode == "CREDIT" and not invoice.party_id:
                raise BillError("credit_needs_party")
            if d(invoice.bank_paid) > 0 and not invoice.bank_mode:
                invoice.bank_mode = "BANK"

        needed: dict[int, Decimal] = {}
        for item in invoice.items:
            qty = d(item.quantity) + d(item.free_qty)
            if invoice.bill_type == "PURCHASE":
                continue
            if not item.batch_id:
                raise BillError("batch_missing", product=item.product_name)
            needed[item.batch_id] = needed.get(item.batch_id, ZERO) + qty
            if invoice.bill_type == "SALES":
                batch = self.db.get(StockBatch, item.batch_id)
                if batch and batch.exp_date < today:
                    raise BillError("expired_batch", product=item.product_name, batch=batch.batch_no)
            if invoice.bill_type in RETURN_TYPES:
                original = self.db.get(InvoiceItem, item.ref_item_id) if item.ref_item_id else None
                if original is None or d(item.quantity) > d(original.quantity) - d(original.returned_qty):
                    left = (d(original.quantity) - d(original.returned_qty)) if original else ZERO
                    raise BillError("return_exceeds", product=item.product_name, max=float(left))

        if invoice.bill_type in ("SALES", "PURCHASE_RETURN"):
            for batch_id, qty in needed.items():
                balance = stock.batch_balance(self.db, batch_id, invoice.location_id)
                if balance < qty:
                    batch = self.db.get(StockBatch, batch_id)
                    product = self.db.get(Product, batch.product_id)
                    key = "insufficient_stock" if invoice.bill_type == "SALES" else "stock_sold"
                    raise BillError(key, product=product.name, stock=float(balance))

        if invoice.bill_type == "PURCHASE":
            for item in invoice.items:
                if item.batch_no:
                    existing = self.db.scalars(
                        select(StockBatch).where(StockBatch.product_id == item.product_id, StockBatch.batch_no == item.batch_no)
                    ).first()
                    if existing and (
                        abs(d(existing.purchase_rate) - d(item.rate)) > Decimal("0.005")
                        or existing.exp_date != (item.exp_date or stock.NO_EXPIRY)
                    ):
                        raise BillError("batch_conflict", product=item.product_name, batch=item.batch_no)

        if invoice.bill_type == "SALES" and d(invoice.credit_amount) > 0 and invoice.party_id:
            party = self.db.get(Party, invoice.party_id)
            limit = d(party.credit_limit)
            if limit > 0:
                owed = self.outstanding(party)
                if owed + d(invoice.credit_amount) > limit:
                    raise BillError("credit_limit", party=party.name, limit=float(limit), outstanding=float(owed))

    def _next_bill_number(self, bill_type: str) -> str:
        fy = financial_year(date.today())
        stmt = select(BillSequence).where(BillSequence.bill_type == bill_type, BillSequence.fin_year == fy).with_for_update()
        seq = self.db.scalars(stmt).first()
        if seq is None:
            try:
                with self.db.begin_nested():
                    self.db.add(BillSequence(bill_type=bill_type, fin_year=fy, last_number=0))
            except IntegrityError:  # another request created it first
                pass
            seq = self.db.scalars(stmt).one()
        seq.last_number += 1
        return f"{BILL_PREFIX[bill_type]}/{fy}/{seq.last_number:04d}"

    def finalize(self, invoice: Invoice) -> Invoice:
        """Validate, assign the bill number and move stock by batch. Caller already has an explicit yes."""
        if invoice.status != "DRAFT":
            raise HTTPException(status_code=409, detail="This bill is already finalised")
        self.validate_for_save(invoice)
        invoice.bill_number = self._next_bill_number(invoice.bill_type)

        if invoice.bill_type == "PURCHASE":
            self._create_purchase_batches(invoice)

        movement = {"SALES": ("SALE", -1), "PURCHASE": ("PURCHASE", 1), "SALES_RETURN": ("SALES_RETURN", 1), "PURCHASE_RETURN": ("PURCHASE_RETURN", -1)}
        kind, sign = movement[invoice.bill_type]
        for item in invoice.items:
            change = Decimal(sign) * (d(item.quantity) + d(item.free_qty))
            product = self.db.scalars(select(Product).where(Product.id == item.product_id).with_for_update()).one()
            product.stock_qty = d(product.stock_qty) + change
            if invoice.bill_type == "PURCHASE":
                product.purchase_price = d(item.rate)
            self.db.add(
                StockMovement(
                    product_id=product.id, invoice_id=invoice.id, batch_id=item.batch_id, location_id=invoice.location_id,
                    movement_type=kind, qty_change=change, balance_after=product.stock_qty,
                )
            )
            if invoice.bill_type in RETURN_TYPES and item.ref_item_id:
                original = self.db.get(InvoiceItem, item.ref_item_id)
                original.returned_qty = d(original.returned_qty) + d(item.quantity)

        invoice.status = "SAVED"
        invoice.saved_at = datetime.now(timezone.utc)
        invoice.pending = None
        invoice.highlight_line_id = None
        invoice.version = (invoice.version or 0) + 1
        return invoice

    def _create_purchase_batches(self, invoice: Invoice) -> None:
        for item in invoice.items:
            batch_no = item.batch_no or f"{invoice.bill_number}-{item.line_no}"
            exp = item.exp_date or stock.NO_EXPIRY
            batch = self.db.scalars(
                select(StockBatch).where(StockBatch.product_id == item.product_id, StockBatch.batch_no == batch_no)
            ).first()
            if batch is None:
                product = self.db.get(Product, item.product_id)
                batch = StockBatch(
                    product_id=item.product_id, batch_no=batch_no, mfg_date=item.mfg_date, exp_date=exp,
                    mrp=item.mrp or product.sale_price, purchase_rate=item.rate,
                    sale_rate_cash=item.sale_rate_cash or product.sale_price,
                    sale_rate_credit=item.sale_rate_credit or product.sale_price,
                    sale_rate_outlet=item.sale_rate_outlet or product.sale_price,
                    purchase_invoice_id=invoice.id,
                )
                self.db.add(batch)
                self.db.flush()
            item.batch_id, item.batch_no, item.exp_date = batch.id, batch.batch_no, batch.exp_date
