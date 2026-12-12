"""Batch-wise stock (SoulAgro PhStock style): stock is the sum of signed movement rows per batch."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import InvoiceItem, StockBatch, StockMovement
from app.services.invoice_math import d

NO_EXPIRY = date(2099, 12, 31)


@dataclass(slots=True)
class BatchStock:
    batch: StockBatch
    on_hand: Decimal  # ledger balance
    reserved: Decimal  # already on the open draft bill
    expired: bool

    @property
    def available(self) -> Decimal:
        return self.on_hand - self.reserved


def batches_for_product(
    db: Session,
    product_id: int,
    draft_items: list[InvoiceItem] | None = None,
    today: date | None = None,
    location_id: int | None = None,
) -> list[BatchStock]:
    """All batches of a product in FEFO order (earliest expiry first), with stock on hand.

    With `location_id`, on-hand counts only the movements at that stock location.
    """
    today = today or date.today()
    join = StockMovement.batch_id == StockBatch.id
    if location_id is not None:
        join = join & (StockMovement.location_id == location_id)
    rows = db.execute(
        select(StockBatch, func.coalesce(func.sum(StockMovement.qty_change), 0))
        .outerjoin(StockMovement, join)
        .where(StockBatch.product_id == product_id)
        .group_by(StockBatch.id)
        .order_by(StockBatch.exp_date, StockBatch.id)
    ).all()
    reserved: dict[int, Decimal] = {}
    for item in draft_items or []:
        if item.batch_id:
            reserved[item.batch_id] = reserved.get(item.batch_id, Decimal(0)) + d(item.quantity) + d(item.free_qty)
    return [
        BatchStock(batch, d(on_hand), reserved.get(batch.id, Decimal(0)), batch.exp_date < today)
        for batch, on_hand in rows
    ]


def sellable(stocks: list[BatchStock]) -> list[BatchStock]:
    """Non-expired batches with stock left, FEFO order."""
    return [s for s in stocks if not s.expired and s.available > 0]


@dataclass(slots=True)
class Allocation:
    lines: list[tuple[BatchStock, Decimal]]
    shortfall: Decimal
    all_expired: bool


def allocate(stocks: list[BatchStock], quantity: Decimal) -> Allocation:
    """Split `quantity` over batches in FEFO order (one bill line per batch, like SoulAgro)."""
    remaining = quantity
    lines: list[tuple[BatchStock, Decimal]] = []
    for stock in sellable(stocks):
        if remaining <= 0:
            break
        take = min(stock.available, remaining)
        lines.append((stock, take))
        remaining -= take
    has_stock = any(s.available > 0 for s in stocks)
    return Allocation(lines, max(remaining, Decimal(0)), all_expired=has_stock and not sellable(stocks))


def batch_balance(db: Session, batch_id: int, location_id: int | None = None) -> Decimal:
    stmt = select(func.coalesce(func.sum(StockMovement.qty_change), 0)).where(StockMovement.batch_id == batch_id)
    if location_id is not None:
        stmt = stmt.where(StockMovement.location_id == location_id)
    return d(db.scalar(stmt))


def location_total(db: Session, location_id: int) -> Decimal:
    """Everything on hand at a location (used for the delete guard and the list view)."""
    return d(db.scalar(select(func.coalesce(func.sum(StockMovement.qty_change), 0)).where(StockMovement.location_id == location_id)))
