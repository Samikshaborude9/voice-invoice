"""API request / response models."""

from __future__ import annotations

import uuid
from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

Language = Literal["auto", "en", "hi", "mr"]
BillType = Literal["SALES", "PURCHASE", "SALES_RETURN", "PURCHASE_RETURN"]


class ORM(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class ProductOut(ORM):
    id: int
    sku: str
    name: str
    category: str
    unit: str
    hsn_code: str | None = None
    gst_rate: float
    sale_price: float
    purchase_price: float
    stock_qty: float
    reorder_level: float


class PartyOut(ORM):
    id: int
    name: str
    party_type: Literal["CUSTOMER", "SUPPLIER"]
    phone: str | None = None
    gstin: str | None = None
    city: str | None = None
    gst_state_code: str | None = None
    credit_limit: float | None = None


class InvoiceItemOut(ORM):
    id: uuid.UUID
    line_no: int
    product_id: int
    product_name: str
    unit: str
    hsn_code: str | None = None
    quantity: float
    rate: float
    discount_pct: float
    discount_amt: float
    gst_rate: float
    taxable_amt: float
    gst_amt: float
    line_total: float
    batch_id: int | None = None
    batch_no: str | None = None
    exp_date: date | None = None
    mrp: float = 0
    free_qty: float = 0
    scheme_pct: float = 0
    scheme_amt: float = 0
    cgst_amt: float = 0
    sgst_amt: float = 0
    igst_amt: float = 0
    ref_item_id: uuid.UUID | None = None
    returned_qty: float = 0


class PendingOption(BaseModel):
    index: int
    label: str


class PendingOut(BaseModel):
    kind: Literal["product", "party", "quantity", "batch", "confirm_save", "confirm_delete"]
    prompt: str
    options: list[PendingOption] = []


class InvoiceOut(ORM):
    id: uuid.UUID
    bill_type: BillType
    bill_number: str | None = None
    status: Literal["DRAFT", "SAVED", "CANCELLED"]
    party_id: int | None = None
    party_name: str | None = None
    language: str
    subtotal: float
    discount_total: float
    taxable_total: float
    gst_total: float
    freight: float
    round_off: float
    grand_total: float
    bill_date: date | None = None
    tax_type: Literal["E", "I", "N"] = "E"
    rate_type: Literal["CASH", "CREDIT", "OUTLET", "MRP"] = "CASH"
    pay_mode: Literal["CASH", "CREDIT"] = "CASH"
    payment_term: str | None = None
    cash_paid: float = 0
    bank_paid: float = 0
    bank_mode: str | None = None
    credit_amount: float = 0
    postage: float = 0
    gross_bill_discount: float = 0
    narration: str | None = None
    supplier_bill_no: str | None = None
    cgst_total: float = 0
    sgst_total: float = 0
    igst_total: float = 0
    ref_invoice_id: uuid.UUID | None = None
    items: list[InvoiceItemOut] = []
    pending: PendingOut | None = None
    current_line_id: uuid.UUID | None = None
    highlight_line_id: uuid.UUID | None = None
    version: int
    created_at: datetime
    saved_at: datetime | None = None


class BatchOut(BaseModel):
    id: int
    batch_no: str
    exp_date: date
    expired: bool
    mrp: float
    purchase_rate: float
    sale_rate_cash: float
    sale_rate_credit: float
    sale_rate_outlet: float
    on_hand: float


class OutstandingOut(BaseModel):
    party_id: int
    name: str
    outstanding: float
    credit_limit: float | None = None


class FirmOut(ORM):
    firm_name: str
    gstin: str | None = None
    state_code: str


class StartReturnIn(BaseModel):
    source_invoice_id: uuid.UUID


class InvoiceSummaryOut(ORM):
    id: uuid.UUID
    bill_type: BillType
    bill_number: str | None
    status: str
    party_name: str | None
    grand_total: float
    item_count: int
    created_at: datetime
    saved_at: datetime | None


class CreateInvoiceIn(BaseModel):
    bill_type: Literal["SALES", "PURCHASE"] = "SALES"
    language: Language = "auto"


class PatchInvoiceIn(BaseModel):
    bill_type: Literal["SALES", "PURCHASE"] | None = None
    tax_type: Literal["E", "I", "N"] | None = None
    rate_type: Literal["CASH", "CREDIT", "OUTLET", "MRP"] | None = None
    pay_mode: Literal["CASH", "CREDIT"] | None = None
    narration: str | None = None
    party_id: int | None = None
    language: Language | None = None


class VoiceIn(BaseModel):
    text: str = Field(default="", max_length=1000)
    source: Literal["voice", "typed"] = "voice"
    language: Language = "auto"


class MessageOut(BaseModel):
    kind: Literal["success", "error", "question", "warning"]
    text: str


class VoiceOut(BaseModel):
    invoice: InvoiceOut
    messages: list[MessageOut]
    speak: str
    status: Literal["ok", "clarify", "confirm", "unclear", "error", "saved", "deleted"]
    lang: str
    transcript: str
    normalized: str
    parser: str
    actions: list[dict]
    listen_again: bool
