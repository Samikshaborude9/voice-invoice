"""Master-data routes: products, parties, stock locations, categories, units, stock entry."""

from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy.orm import Session

from app.core.api_key_auth import require_api_key
from app.core.database import get_db
from app.models import Category, Party, Product, StockLocation, Unit
from app.schemas import (
    AccGroupIn,
    AccGroupOut,
    AccGroupPatch,
    AccLedgerIn,
    AccLedgerOut,
    AccLedgerPatch,
    CategoryOut,
    NameIn,
    OpeningStockIn,
    PartyIn,
    PartyOut,
    PartyPatch,
    ProductIn,
    ProductOut,
    ProductPatch,
    StockAdjustIn,
    StockLocationIn,
    StockLocationOut,
    StockRowOut,
    UnitOut,
)
from app.services.master_service import MasterService

masters = APIRouter(dependencies=[Depends(require_api_key)])


# ----------------------------------------------------------------- products
@masters.post("/products", response_model=ProductOut, status_code=201)
def create_product(body: ProductIn, db: Session = Depends(get_db)) -> Product:
    return MasterService(db).create_product(**body.model_dump())[0]


@masters.patch("/products/{product_id}", response_model=ProductOut)
def update_product(product_id: int, body: ProductPatch, db: Session = Depends(get_db)) -> Product:
    return MasterService(db).update_product(product_id, **body.model_dump(exclude_unset=True))


@masters.delete("/products/{product_id}", status_code=204, response_class=Response)
def delete_product(product_id: int, db: Session = Depends(get_db)) -> Response:
    MasterService(db).delete_product(product_id)
    return Response(status_code=204)


# ----------------------------------------------------------------- parties
@masters.post("/parties", response_model=PartyOut, status_code=201)
def create_party(body: PartyIn, db: Session = Depends(get_db)) -> Party:
    return MasterService(db).create_party(**body.model_dump())


@masters.patch("/parties/{party_id}", response_model=PartyOut)
def update_party(party_id: int, body: PartyPatch, db: Session = Depends(get_db)) -> Party:
    return MasterService(db).update_party(party_id, **body.model_dump(exclude_unset=True))


@masters.delete("/parties/{party_id}", status_code=204, response_class=Response)
def delete_party(party_id: int, db: Session = Depends(get_db)) -> Response:
    MasterService(db).delete_party(party_id)
    return Response(status_code=204)


# ----------------------------------------------------------------- stock locations
@masters.get("/stock-locations", response_model=list[StockLocationOut])
def list_locations(include_inactive: bool = False, db: Session = Depends(get_db)) -> list[dict]:
    svc = MasterService(db)
    return [svc.location_out(l) for l in svc.list_locations(include_inactive)]


@masters.post("/stock-locations", response_model=StockLocationOut, status_code=201)
def create_location(body: StockLocationIn, db: Session = Depends(get_db)) -> dict:
    svc = MasterService(db)
    return svc.location_out(svc.create_location(body.name, body.default_purchase, body.default_sales))


@masters.patch("/stock-locations/{location_id}", response_model=StockLocationOut)
def update_location(location_id: int, body: StockLocationIn, db: Session = Depends(get_db)) -> dict:
    svc = MasterService(db)
    return svc.location_out(
        svc.update_location(location_id, body.name, body.default_purchase, body.default_sales, body.is_active)
    )


@masters.delete("/stock-locations/{location_id}", status_code=204, response_class=Response)
def delete_location(location_id: int, db: Session = Depends(get_db)) -> Response:
    MasterService(db).delete_location(location_id)
    return Response(status_code=204)


# ----------------------------------------------------------------- categories + units
@masters.get("/categories", response_model=list[CategoryOut])
def list_categories(db: Session = Depends(get_db)) -> list[dict]:
    svc = MasterService(db)
    return [
        {"id": c.id, "name": c.name, "is_active": c.is_active, "product_count": svc.product_count(Product.category, c.name)}
        for c in svc.list_categories()
    ]


@masters.post("/categories", response_model=CategoryOut, status_code=201)
def create_category(body: NameIn, db: Session = Depends(get_db)) -> Category:
    return MasterService(db).create_category(body.name)


@masters.patch("/categories/{category_id}", response_model=CategoryOut)
def rename_category(category_id: int, body: NameIn, db: Session = Depends(get_db)) -> Category:
    return MasterService(db).rename_category(category_id, body.name)


@masters.delete("/categories/{category_id}", status_code=204, response_class=Response)
def delete_category(category_id: int, db: Session = Depends(get_db)) -> Response:
    MasterService(db).delete_category(category_id)
    return Response(status_code=204)


@masters.get("/units", response_model=list[UnitOut])
def list_units(db: Session = Depends(get_db)) -> list[dict]:
    svc = MasterService(db)
    return [
        {"id": u.id, "name": u.name, "is_active": u.is_active, "product_count": svc.product_count(Product.unit, u.name)}
        for u in svc.list_units()
    ]


@masters.post("/units", response_model=UnitOut, status_code=201)
def create_unit(body: NameIn, db: Session = Depends(get_db)) -> Unit:
    return MasterService(db).create_unit(body.name)


@masters.patch("/units/{unit_id}", response_model=UnitOut)
def rename_unit(unit_id: int, body: NameIn, db: Session = Depends(get_db)) -> Unit:
    return MasterService(db).rename_unit(unit_id, body.name)


@masters.delete("/units/{unit_id}", status_code=204, response_class=Response)
def delete_unit(unit_id: int, db: Session = Depends(get_db)) -> Response:
    MasterService(db).delete_unit(unit_id)
    return Response(status_code=204)


# ----------------------------------------------------------------- stock entry
@masters.get("/stock", response_model=list[StockRowOut])
def stock_rows(location_id: int | None = None, product_id: int | None = None, db: Session = Depends(get_db)) -> list[dict]:
    return MasterService(db).stock_rows(location_id, product_id)


@masters.post("/stock/opening", status_code=201)
def opening_stock(body: OpeningStockIn, db: Session = Depends(get_db)) -> dict:
    product, batch, loc = MasterService(db).opening_stock(
        body.product_id, body.quantity, body.batch_no, body.expiry, body.location_id, body.purchase_rate
    )
    return {"product_id": product.id, "batch_id": batch.id, "batch_no": batch.batch_no, "location_id": loc.id, "stock_qty": float(product.stock_qty)}


@masters.post("/stock/adjust", status_code=201)
def adjust_stock(body: StockAdjustIn, db: Session = Depends(get_db)) -> dict:
    batch = MasterService(db).adjust_stock(body.batch_id, body.qty_change, body.location_id)
    return {"batch_id": batch.id, "batch_no": batch.batch_no}


# ----------------------------------------------------------------- account groups + ledgers
@masters.get("/acc-groups", response_model=list[AccGroupOut])
def list_groups(ledger_type: str | None = Query(default=None, description="B bank, E expense, O other; empty = all"), db: Session = Depends(get_db)) -> list[dict]:
    svc = MasterService(db)
    return [svc.group_out(g) for g in svc.list_groups(ledger_type)]


@masters.post("/acc-groups", response_model=AccGroupOut, status_code=201)
def create_group(body: AccGroupIn, db: Session = Depends(get_db)) -> dict:
    svc = MasterService(db)
    return svc.group_out(svc.create_group(body.name, body.under_group_id, body.nature, body.affect_gross_profit))


@masters.patch("/acc-groups/{group_id}", response_model=AccGroupOut)
def update_group(group_id: int, body: AccGroupPatch, db: Session = Depends(get_db)) -> dict:
    svc = MasterService(db)
    fields = body.model_dump(exclude_unset=True)
    if "under_group_id" in fields:
        fields["under_group"] = fields.pop("under_group_id") or 0
    return svc.group_out(svc.update_group(group_id, **fields))


@masters.delete("/acc-groups/{group_id}", status_code=204, response_class=Response)
def delete_group(group_id: int, db: Session = Depends(get_db)) -> Response:
    MasterService(db).delete_group(group_id)
    return Response(status_code=204)


@masters.get("/acc-ledgers", response_model=list[AccLedgerOut])
def list_ledgers(
    ledger_type: str | None = Query(default=None, description="B bank, E expense, C cash, BC bank+cash, O other"),
    group_id: int | None = None,
    include_inactive: bool = False,
    db: Session = Depends(get_db),
) -> list[dict]:
    svc = MasterService(db)
    return [svc.ledger_out(l) for l in svc.list_ledgers(ledger_type, group_id, include_inactive)]


@masters.post("/acc-ledgers", response_model=AccLedgerOut, status_code=201)
def create_ledger(body: AccLedgerIn, db: Session = Depends(get_db)) -> dict:
    svc = MasterService(db)
    data = body.model_dump(exclude={"name", "group_id"})
    return svc.ledger_out(svc.create_ledger(body.name, body.group_id, **data))


@masters.patch("/acc-ledgers/{ledger_id}", response_model=AccLedgerOut)
def update_ledger(ledger_id: int, body: AccLedgerPatch, db: Session = Depends(get_db)) -> dict:
    svc = MasterService(db)
    fields = body.model_dump(exclude_unset=True)
    if "group_id" in fields:
        fields["group"] = fields.pop("group_id")
    return svc.ledger_out(svc.update_ledger(ledger_id, **fields))


@masters.delete("/acc-ledgers/{ledger_id}", status_code=204, response_class=Response)
def delete_ledger(ledger_id: int, db: Session = Depends(get_db)) -> Response:
    MasterService(db).delete_ledger(ledger_id)
    return Response(status_code=204)
