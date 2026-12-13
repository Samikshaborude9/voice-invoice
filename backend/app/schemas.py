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
    aliases: list[str] = []
    is_active: bool = True


class PartyOut(ORM):
    id: int
    name: str
    party_type: Literal["CUSTOMER", "SUPPLIER"]
    phone: str | None = None
    gstin: str | None = None
    city: str | None = None
    gst_state_code: str | None = None
    credit_limit: float | None = None
    address: str | None = None
    opening_balance: float = 0
    aliases: list[str] = []
    is_active: bool = True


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
    kind: Literal["product", "party", "quantity", "batch", "confirm_save", "confirm_delete", "master_confirm",
                  "receipt_party", "receipt_confirm", "receipt_reverse"]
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
    location_id: int | None = None
    location_name: str | None = None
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
    address: str | None = None
    phone: str | None = None
    email: str | None = None


class FirmPatch(BaseModel):
    firm_name: str | None = Field(default=None, min_length=1, max_length=150)
    gstin: str | None = Field(default=None, max_length=20)
    state_code: str | None = Field(default=None, min_length=2, max_length=2)
    address: str | None = Field(default=None, max_length=300)
    phone: str | None = Field(default=None, max_length=20)
    email: str | None = Field(default=None, max_length=254)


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
    location_id: int | None = None
    language: Language | None = None
    freight: float | None = Field(default=None, ge=0)
    postage: float | None = Field(default=None, ge=0)
    gross_bill_discount: float | None = Field(default=None, ge=0)
    cash_paid: float | None = Field(default=None, ge=0)
    bank_paid: float | None = Field(default=None, ge=0)
    bank_mode: str | None = Field(default=None, max_length=30)
    supplier_bill_no: str | None = Field(default=None, max_length=40)
    vehicle: str | None = Field(default=None, max_length=40)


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
    master_changed: bool = False
    receipt_changed: bool = False


# ----------------------------------------------------------------------------- masters
class StockLocationOut(ORM):
    id: int
    name: str
    default_purchase: bool
    default_sales: bool
    is_active: bool
    stock_qty: float = 0  # everything on hand here (filled by the service)


class StockLocationIn(BaseModel):
    name: str = Field(min_length=1, max_length=50)
    default_purchase: bool | None = None
    default_sales: bool | None = None
    is_active: bool | None = None


class CategoryOut(ORM):
    id: int
    name: str
    is_active: bool
    product_count: int = 0


class UnitOut(ORM):
    id: int
    name: str
    is_active: bool
    product_count: int = 0


class NameIn(BaseModel):
    name: str = Field(min_length=1, max_length=50)


class PartyIn(BaseModel):
    name: str = Field(min_length=1, max_length=150)
    party_type: Literal["CUSTOMER", "SUPPLIER"]
    phone: str | None = Field(default=None, max_length=20)
    gstin: str | None = Field(default=None, max_length=20)
    city: str | None = Field(default=None, max_length=80)
    address: str | None = Field(default=None, max_length=250)
    gst_state_code: str | None = Field(default=None, max_length=2)
    credit_limit: float | None = Field(default=None, ge=0)
    opening_balance: float | None = None
    aliases: list[str] | None = None


class PartyPatch(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=150)
    party_type: Literal["CUSTOMER", "SUPPLIER"] | None = None
    phone: str | None = Field(default=None, max_length=20)
    gstin: str | None = Field(default=None, max_length=20)
    city: str | None = Field(default=None, max_length=80)
    address: str | None = Field(default=None, max_length=250)
    gst_state_code: str | None = Field(default=None, max_length=2)
    credit_limit: float | None = Field(default=None, ge=0)
    opening_balance: float | None = None
    aliases: list[str] | None = None
    is_active: bool | None = None


class ProductIn(BaseModel):
    name: str = Field(min_length=1, max_length=150)
    category: str = Field(min_length=1, max_length=40)
    unit: str = Field(default="pcs", min_length=1, max_length=20)
    sku: str | None = Field(default=None, max_length=30)
    hsn_code: str | None = Field(default=None, max_length=12)
    gst_rate: float = Field(default=18, ge=0, le=100)
    sale_price: float = Field(default=0, ge=0)
    purchase_price: float = Field(default=0, ge=0)
    reorder_level: float = Field(default=0, ge=0)
    aliases: list[str] | None = None
    opening_qty: float | None = Field(default=None, ge=0)
    opening_batch_no: str | None = Field(default=None, max_length=50)
    opening_expiry: date | None = None
    opening_location_id: int | None = None


class ProductPatch(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=150)
    category: str | None = Field(default=None, min_length=1, max_length=40)
    unit: str | None = Field(default=None, min_length=1, max_length=20)
    hsn_code: str | None = Field(default=None, max_length=12)
    gst_rate: float | None = Field(default=None, ge=0, le=100)
    sale_price: float | None = Field(default=None, ge=0)
    purchase_price: float | None = Field(default=None, ge=0)
    reorder_level: float | None = Field(default=None, ge=0)
    aliases: list[str] | None = None
    is_active: bool | None = None


class OpeningStockIn(BaseModel):
    product_id: int
    quantity: float = Field(gt=0)
    batch_no: str | None = Field(default=None, max_length=50)
    expiry: date | None = None
    location_id: int | None = None
    purchase_rate: float | None = Field(default=None, ge=0)


class StockAdjustIn(BaseModel):
    """Manual correction: signed quantity change for one batch at one location (ledger row ADJUST)."""

    batch_id: int
    location_id: int | None = None
    qty_change: float
    reason: str | None = Field(default=None, max_length=100)


class StockRowOut(BaseModel):
    product_id: int
    product_name: str
    unit: str
    location_id: int | None
    location_name: str | None
    batch_id: int
    batch_no: str
    exp_date: date
    on_hand: float


# ----------------------------------------------------------------------------- manual bill lines (forms)
class ItemIn(BaseModel):
    product_id: int
    quantity: float = Field(gt=0)
    rate: float | None = Field(default=None, ge=0)
    gst: float | None = Field(default=None, ge=0, le=100)
    discount: float | None = Field(default=None, ge=0, le=100)
    free_qty: float | None = Field(default=None, ge=0)
    scheme: float | None = Field(default=None, ge=0, le=100)
    mrp: float | None = Field(default=None, ge=0)
    batch_no: str | None = Field(default=None, max_length=50)
    expiry: date | None = None
    language: Language = "en"


class ItemPatch(BaseModel):
    quantity: float | None = Field(default=None, gt=0)
    rate: float | None = Field(default=None, ge=0)
    gst: float | None = Field(default=None, ge=0, le=100)
    discount: float | None = Field(default=None, ge=0, le=100)
    free_qty: float | None = Field(default=None, ge=0)
    scheme: float | None = Field(default=None, ge=0, le=100)
    mrp: float | None = Field(default=None, ge=0)
    batch_no: str | None = Field(default=None, max_length=50)
    expiry: date | None = None
    language: Language = "en"


# ----------------------------------------------------------------------------- account groups + ledgers
class AccGroupOut(BaseModel):
    id: int
    name: str
    under_group_id: int | None = None
    under_group_name: str | None = None
    affect_gross_profit: str = "N"
    nature: str = ""
    is_fixed: bool = False
    ledger_count: int = 0


class AccGroupIn(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    under_group_id: int | None = None
    nature: str | None = None
    affect_gross_profit: Literal["Y", "N"] | None = None


class AccGroupPatch(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=100)
    under_group_id: int | None = None
    nature: str | None = None
    affect_gross_profit: Literal["Y", "N"] | None = None


class AccLedgerOut(BaseModel):
    id: int
    name: str
    group_id: int
    group_name: str | None = None
    contact: str | None = None
    gstin: str | None = None
    pan: str | None = None
    address: str | None = None
    email: str | None = None
    gst_state_code: str | None = None
    credit_limit: float | None = None
    opening_balance: float = 0
    dr_cr_type: str = "DR"
    opening_as_on: date | None = None
    description: str | None = None
    bank_name: str | None = None
    account_no: str | None = None
    ifsc_code: str | None = None
    upi_id: str | None = None
    is_default_bank: bool = False
    is_active: bool = True
    is_fixed: bool = False


class AccLedgerIn(BaseModel):
    name: str = Field(min_length=1, max_length=150)
    group_id: int
    contact: str | None = Field(default=None, max_length=20)
    gstin: str | None = Field(default=None, max_length=20)
    pan: str | None = Field(default=None, max_length=10)
    address: str | None = Field(default=None, max_length=250)
    email: str | None = Field(default=None, max_length=100)
    credit_limit: float | None = Field(default=None, ge=0)
    opening_balance: float | None = Field(default=None, ge=0)
    dr_cr_type: Literal["DR", "CR"] | None = None
    opening_as_on: date | None = None
    description: str | None = Field(default=None, max_length=250)
    bank_name: str | None = Field(default=None, max_length=80)
    account_no: str | None = Field(default=None, max_length=18)
    ifsc_code: str | None = Field(default=None, max_length=11)
    upi_id: str | None = Field(default=None, max_length=80)
    is_default_bank: bool | None = None


class AccLedgerPatch(AccLedgerIn):
    name: str | None = Field(default=None, min_length=1, max_length=150)  # type: ignore[assignment]
    group_id: int | None = None  # type: ignore[assignment]
    is_active: bool | None = None
