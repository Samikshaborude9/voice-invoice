"""SQLAlchemy models. Mirror backend/db/schema.sql (the source of truth for Neon)."""

import uuid
from datetime import date, datetime

from sqlalchemy import (
    JSON,
    Boolean,
    Date,
    DateTime,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    Uuid,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


class Party(Base):
    __tablename__ = "parties"
    __table_args__ = (UniqueConstraint("name", "party_type", name="uq_parties_name_type"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(150), nullable=False)
    party_type: Mapped[str] = mapped_column(String(10), nullable=False)  # CUSTOMER | SUPPLIER
    phone: Mapped[str | None] = mapped_column(String(20))
    gstin: Mapped[str | None] = mapped_column(String(20))
    city: Mapped[str | None] = mapped_column(String(80))
    address: Mapped[str | None] = mapped_column(String(250))
    aliases: Mapped[list] = mapped_column(JSON, default=list)
    gst_state_code: Mapped[str | None] = mapped_column(String(2))
    credit_limit: Mapped[float | None] = mapped_column(Numeric(14, 2))
    opening_balance: Mapped[float] = mapped_column(Numeric(14, 2), default=0)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class FirmSettings(Base):
    __tablename__ = "firm_settings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, default=1)
    firm_name: Mapped[str] = mapped_column(String(150), default="My Agro Shop")
    gstin: Mapped[str | None] = mapped_column(String(20))
    state_code: Mapped[str] = mapped_column(String(2), default="27")


class StockBatch(Base):
    __tablename__ = "stock_batches"
    __table_args__ = (UniqueConstraint("product_id", "batch_no", name="uq_stock_batches_product_batch"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id"), nullable=False)
    batch_no: Mapped[str] = mapped_column(String(50), nullable=False)
    mfg_date: Mapped[date | None] = mapped_column(Date)
    exp_date: Mapped[date] = mapped_column(Date, default=date(2099, 12, 31))
    mrp: Mapped[float] = mapped_column(Numeric(12, 2), default=0)
    purchase_rate: Mapped[float] = mapped_column(Numeric(12, 2), default=0)
    sale_rate_cash: Mapped[float] = mapped_column(Numeric(12, 2), default=0)
    sale_rate_credit: Mapped[float] = mapped_column(Numeric(12, 2), default=0)
    sale_rate_outlet: Mapped[float] = mapped_column(Numeric(12, 2), default=0)
    purchase_invoice_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("invoices.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Product(Base):
    __tablename__ = "products"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    sku: Mapped[str] = mapped_column(String(30), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(150), unique=True, nullable=False)
    category: Mapped[str] = mapped_column(String(40), nullable=False)
    unit: Mapped[str] = mapped_column(String(20), default="pcs")
    hsn_code: Mapped[str | None] = mapped_column(String(12))
    gst_rate: Mapped[float] = mapped_column(Numeric(5, 2), default=18)
    sale_price: Mapped[float] = mapped_column(Numeric(12, 2), default=0)
    purchase_price: Mapped[float] = mapped_column(Numeric(12, 2), default=0)
    stock_qty: Mapped[float] = mapped_column(Numeric(14, 3), default=0)
    reorder_level: Mapped[float] = mapped_column(Numeric(14, 3), default=0)
    aliases: Mapped[list] = mapped_column(JSON, default=list)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Invoice(Base):
    __tablename__ = "invoices"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    bill_type: Mapped[str] = mapped_column(String(20), default="SALES")
    bill_number: Mapped[str | None] = mapped_column(String(30), unique=True)
    status: Mapped[str] = mapped_column(String(12), default="DRAFT")
    party_id: Mapped[int | None] = mapped_column(ForeignKey("parties.id"))
    party_name: Mapped[str | None] = mapped_column(String(150))
    language: Mapped[str] = mapped_column(String(10), default="auto")
    subtotal: Mapped[float] = mapped_column(Numeric(14, 2), default=0)
    discount_total: Mapped[float] = mapped_column(Numeric(14, 2), default=0)
    taxable_total: Mapped[float] = mapped_column(Numeric(14, 2), default=0)
    gst_total: Mapped[float] = mapped_column(Numeric(14, 2), default=0)
    freight: Mapped[float] = mapped_column(Numeric(14, 2), default=0)
    round_off: Mapped[float] = mapped_column(Numeric(8, 2), default=0)
    grand_total: Mapped[float] = mapped_column(Numeric(14, 2), default=0)
    notes: Mapped[str | None] = mapped_column(Text)
    ref_invoice_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("invoices.id"))
    bill_date: Mapped[date] = mapped_column(Date, default=date.today)
    tax_type: Mapped[str] = mapped_column(String(1), default="E")
    rate_type: Mapped[str] = mapped_column(String(10), default="CASH")
    pay_mode: Mapped[str] = mapped_column(String(10), default="CASH")
    payment_term: Mapped[str | None] = mapped_column(String(40))
    cash_paid: Mapped[float] = mapped_column(Numeric(14, 2), default=0)
    bank_paid: Mapped[float] = mapped_column(Numeric(14, 2), default=0)
    bank_mode: Mapped[str | None] = mapped_column(String(30))
    credit_amount: Mapped[float] = mapped_column(Numeric(14, 2), default=0)
    postage: Mapped[float] = mapped_column(Numeric(14, 2), default=0)
    gross_bill_discount: Mapped[float] = mapped_column(Numeric(14, 2), default=0)
    round_off_manual: Mapped[float | None] = mapped_column(Numeric(8, 2))
    narration: Mapped[str | None] = mapped_column(Text)
    vehicle: Mapped[str | None] = mapped_column(String(40))
    crop_type: Mapped[str | None] = mapped_column(String(40))
    supplier_bill_no: Mapped[str | None] = mapped_column(String(40))
    cgst_total: Mapped[float] = mapped_column(Numeric(14, 2), default=0)
    sgst_total: Mapped[float] = mapped_column(Numeric(14, 2), default=0)
    igst_total: Mapped[float] = mapped_column(Numeric(14, 2), default=0)
    pending: Mapped[dict | None] = mapped_column(JSON(none_as_null=True))
    current_line_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True))
    highlight_line_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True))
    version: Mapped[int] = mapped_column(Integer, default=1)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    saved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    items: Mapped[list["InvoiceItem"]] = relationship(
        back_populates="invoice", order_by="InvoiceItem.line_no", cascade="all, delete-orphan"
    )


class InvoiceItem(Base):
    __tablename__ = "invoice_items"
    __table_args__ = (UniqueConstraint("invoice_id", "line_no", name="uq_invoice_items_line"),)

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    invoice_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("invoices.id", ondelete="CASCADE"), nullable=False)
    line_no: Mapped[int] = mapped_column(Integer, nullable=False)
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id"), nullable=False)
    product_name: Mapped[str] = mapped_column(String(150), nullable=False)
    hsn_code: Mapped[str | None] = mapped_column(String(12))
    unit: Mapped[str] = mapped_column(String(20), default="pcs")
    quantity: Mapped[float] = mapped_column(Numeric(14, 3), nullable=False)
    rate: Mapped[float] = mapped_column(Numeric(12, 2), nullable=False)
    discount_pct: Mapped[float] = mapped_column(Numeric(5, 2), default=0)
    discount_amt: Mapped[float] = mapped_column(Numeric(14, 2), default=0)
    gst_rate: Mapped[float] = mapped_column(Numeric(5, 2), default=0)
    taxable_amt: Mapped[float] = mapped_column(Numeric(14, 2), default=0)
    gst_amt: Mapped[float] = mapped_column(Numeric(14, 2), default=0)
    line_total: Mapped[float] = mapped_column(Numeric(14, 2), default=0)
    batch_id: Mapped[int | None] = mapped_column(ForeignKey("stock_batches.id"))
    batch_no: Mapped[str | None] = mapped_column(String(50))
    mfg_date: Mapped[date | None] = mapped_column(Date)
    exp_date: Mapped[date | None] = mapped_column(Date)
    mrp: Mapped[float] = mapped_column(Numeric(12, 2), default=0)
    free_qty: Mapped[float] = mapped_column(Numeric(14, 3), default=0)
    scheme_pct: Mapped[float] = mapped_column(Numeric(5, 2), default=0)
    scheme_amt: Mapped[float] = mapped_column(Numeric(14, 2), default=0)
    cgst_amt: Mapped[float] = mapped_column(Numeric(14, 2), default=0)
    sgst_amt: Mapped[float] = mapped_column(Numeric(14, 2), default=0)
    igst_amt: Mapped[float] = mapped_column(Numeric(14, 2), default=0)
    sale_rate_cash: Mapped[float | None] = mapped_column(Numeric(12, 2))
    sale_rate_credit: Mapped[float | None] = mapped_column(Numeric(12, 2))
    sale_rate_outlet: Mapped[float | None] = mapped_column(Numeric(12, 2))
    ref_item_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("invoice_items.id"))
    returned_qty: Mapped[float] = mapped_column(Numeric(14, 3), default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    invoice: Mapped["Invoice"] = relationship(back_populates="items")


class BillSequence(Base):
    __tablename__ = "bill_sequences"

    bill_type: Mapped[str] = mapped_column(String(20), primary_key=True)
    fin_year: Mapped[str] = mapped_column(String(7), primary_key=True)
    last_number: Mapped[int] = mapped_column(Integer, default=0)


class StockMovement(Base):
    __tablename__ = "stock_movements"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id"), nullable=False)
    invoice_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("invoices.id"))
    batch_id: Mapped[int | None] = mapped_column(ForeignKey("stock_batches.id"))
    movement_type: Mapped[str] = mapped_column(String(20), nullable=False)
    qty_change: Mapped[float] = mapped_column(Numeric(14, 3), nullable=False)
    balance_after: Mapped[float] = mapped_column(Numeric(14, 3), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class CommandLog(Base):
    __tablename__ = "command_log"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    invoice_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("invoices.id", ondelete="CASCADE"), nullable=False)
    source: Mapped[str] = mapped_column(String(10), default="voice")
    raw_text: Mapped[str] = mapped_column(Text, nullable=False)
    normalized_text: Mapped[str | None] = mapped_column(Text)
    detected_lang: Mapped[str | None] = mapped_column(String(10))
    parser: Mapped[str | None] = mapped_column(String(10))
    actions: Mapped[list] = mapped_column(JSON, default=list)
    result_status: Mapped[str] = mapped_column(String(20), nullable=False)
    reply_text: Mapped[str | None] = mapped_column(Text)
    snapshot_before: Mapped[dict | None] = mapped_column(JSON(none_as_null=True))
    undone: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
