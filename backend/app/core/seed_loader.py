"""Load db/seed.sql into any SQLAlchemy database (used for local SQLite dev + tests).

Neon/Postgres uses scripts/init_db.py (runs schema.sql + seed.sql natively). This module only
exists so the app and test-suite can run without a Postgres server.
"""

from __future__ import annotations

import ast
import json
import re
from datetime import date
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import FirmSettings, Party, Product, StockBatch, StockMovement

SEED_FILE = Path(__file__).resolve().parents[2] / "db" / "seed.sql"

_PRODUCT_COLS = (
    "sku", "name", "category", "unit", "hsn_code", "gst_rate", "sale_price", "purchase_price",
    "stock_qty", "reorder_level", "aliases",
)
_PARTY_COLS = ("name", "party_type", "phone", "gstin", "city", "aliases")


def _rows(sql: str, table: str) -> list[tuple]:
    block = re.search(rf"INSERT INTO {table}\b.*?VALUES(.*?)ON CONFLICT", sql, re.S)
    if not block:
        return []
    rows = []
    for line in block.group(1).splitlines():
        line = line.strip().rstrip(",")
        if line.startswith("("):
            rows.append(ast.literal_eval(line.replace("NULL", "None")))
    return rows


def load_seed(db: Session) -> tuple[int, int]:
    sql = SEED_FILE.read_text(encoding="utf-8")
    added_products = added_parties = 0
    existing_skus = set(db.scalars(select(Product.sku)))
    for row in _rows(sql, "products"):
        data = dict(zip(_PRODUCT_COLS, row))
        if data["sku"] in existing_skus:
            continue
        data["aliases"] = json.loads(data["aliases"])
        db.add(Product(**data))
        added_products += 1
    existing_parties = {(p.name, p.party_type) for p in db.scalars(select(Party))}
    for row in _rows(sql, "parties"):
        data = dict(zip(_PARTY_COLS, row))
        if (data["name"], data["party_type"]) in existing_parties:
            continue
        data["aliases"] = json.loads(data["aliases"])
        db.add(Party(**data))
        added_parties += 1
    db.flush()
    _seed_firm_batches(db)
    db.commit()
    return added_products, added_parties


def _seed_firm_batches(db: Session) -> None:
    """Python twin of the tail of seed.sql: firm, party states/limits, one opening batch per product."""
    if db.get(FirmSettings, 1) is None:
        db.add(FirmSettings(id=1, firm_name="Demo Agro Traders", gstin="27AAAAA0000A1Z5", state_code="27"))
    for party in db.scalars(select(Party)):
        if party.gst_state_code is None:
            party.gst_state_code = "23" if party.city in ("Indore", "Bhopal") else "27"
        if party.credit_limit is None and party.party_type == "CUSTOMER":
            party.credit_limit = 10000 if party.name == "Vanita Deshmukh" else 50000
    for product in db.scalars(select(Product)):
        if db.scalars(select(StockBatch.id).where(StockBatch.product_id == product.id)).first():
            continue
        batch = StockBatch(
            product_id=product.id,
            batch_no=f"OPEN-{product.sku}",
            exp_date=date(2099, 12, 31) if product.category == "Equipment" else date(2027, 12, 31),
            mrp=product.sale_price,
            purchase_rate=product.purchase_price,
            sale_rate_cash=product.sale_price,
            sale_rate_credit=product.sale_price,
            sale_rate_outlet=product.sale_price,
        )
        db.add(batch)
        db.flush()
        db.add(
            StockMovement(
                product_id=product.id, batch_id=batch.id, movement_type="OPENING",
                qty_change=product.stock_qty, balance_after=product.stock_qty,
            )
        )
