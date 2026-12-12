"""Master data: products, customers / suppliers, stock locations, categories, units, opening stock.

Rules are lifted from SoulAgroNexus (nest_api/src/master-data/*):
  * stock location: max 5 per firm, name unique, first one is the default for sales and purchase,
    only one default per side, cannot delete while stock exists / bills use it,
  * party: (name, type) unique, GSTIN + phone validated, type locked once bills exist,
    cannot delete a party that has saved bills,
  * product: name unique, category and unit are masters, cannot delete a product used in bills,
  * category / unit: name unique, cannot delete while products use them (409).

Used by the REST routes (api_masters.py) and by the voice engine, so both behave the same.
"""

from __future__ import annotations

import re
from datetime import date
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import (
    AccGroup,
    AccLedger,
    Category,
    Invoice,
    InvoiceItem,
    Party,
    Product,
    StockBatch,
    StockLocation,
    StockMovement,
    Unit,
)
from app.services import stock_service as stock
from app.services.invoice_math import d
from app.services.messages_master import MasterError

MAX_LOCATIONS = 5
FIXED_GROUP_MAX = 28   # SoulAgroNexus: AccGroups 1-28 are fixed
FIXED_LEDGER_MAX = 30  # ... and AccLedgers 1-30 cannot be deleted
NATURES = ("Assets", "Liabilities", "Income", "Expenses")
PAN_RE = re.compile(r"^[A-Z]{5}\d{4}[A-Z]$")
IFSC_RE = re.compile(r"^[A-Z]{4}0[A-Z0-9]{6}$")
UPI_RE = re.compile(r"^[\w.\-_]{2,256}@[a-zA-Z]{2,64}$")
BANK_GROUPS = (7, 8)
GSTIN_RE = re.compile(r"^\d{2}[A-Z]{5}\d{4}[A-Z][1-9A-Z]Z[0-9A-Z]$")


def tidy_name(text: str) -> str:
    """'  urea   45kg ' -> 'Urea 45kg' (only lowercase-initial words are capitalised)."""
    words = re.sub(r"\s+", " ", text or "").strip().split(" ")
    return " ".join(w[:1].upper() + w[1:] if w and w[0].islower() else w for w in words if w)


def _same(a: str, b: str) -> bool:
    return a.strip().casefold() == b.strip().casefold()


def clean_phone(value: str | None) -> str | None:
    if value is None or not value.strip():
        return None
    digits = re.sub(r"\D", "", value)
    if len(digits) > 10 and digits.startswith("91"):
        digits = digits[2:]
    digits = digits.lstrip("0") if len(digits) == 11 and digits.startswith("0") else digits
    if len(digits) != 10:
        raise MasterError("bad_phone", 422, value=value.strip())
    return digits


def clean_gstin(value: str | None) -> str | None:
    if value is None or not value.strip():
        return None
    gstin = re.sub(r"\s+", "", value).upper()
    if not GSTIN_RE.match(gstin):
        raise MasterError("bad_gstin", 422, value=value.strip())
    return gstin


def _aliases(values: list[str] | None, *extra: str) -> list[str]:
    seen: dict[str, str] = {}
    for v in [*(values or []), *extra]:
        v = (v or "").strip()
        if v:
            seen.setdefault(v.casefold(), v)
    return list(seen.values())


class MasterService:
    def __init__(self, db: Session) -> None:
        self.db = db

    # =================================================================== stock locations
    def location_out(self, loc: StockLocation) -> dict:
        return {
            "id": loc.id, "name": loc.name, "default_purchase": bool(loc.default_purchase),
            "default_sales": bool(loc.default_sales), "is_active": bool(loc.is_active),
            "stock_qty": float(stock.location_total(self.db, loc.id)),
        }

    def list_locations(self, include_inactive: bool = False) -> list[StockLocation]:
        stmt = select(StockLocation).order_by(StockLocation.id)
        if not include_inactive:
            stmt = stmt.where(StockLocation.is_active.is_(True))
        return list(self.db.scalars(stmt))

    def find_location(self, name: str) -> StockLocation | None:
        return next((l for l in self.list_locations(True) if _same(l.name, name)), None)

    def get_location(self, location_id: int) -> StockLocation:
        loc = self.db.get(StockLocation, location_id)
        if loc is None:
            raise MasterError("location_not_found", 404, name=str(location_id))
        return loc

    def create_location(self, name: str, default_purchase: bool | None = None, default_sales: bool | None = None,
                        aliases: list[str] | None = None) -> StockLocation:
        name = tidy_name(name)
        if self.find_location(name):
            raise MasterError("location_exists", 409, name=name)
        if len(self.list_locations()) >= MAX_LOCATIONS:
            raise MasterError("location_limit", 400, max=MAX_LOCATIONS)
        first = not self.list_locations(True)
        loc = StockLocation(name=name, aliases=_aliases(aliases), is_active=True,
                            default_purchase=bool(default_purchase) or first, default_sales=bool(default_sales) or first)
        self.db.add(loc)
        self.db.flush()
        self._single_default(loc)
        self.db.commit()
        return loc

    def _single_default(self, keep: StockLocation) -> None:
        """Only one location may be the default for purchase and one for sales (the newest flag wins)."""
        for flag in ("default_purchase", "default_sales"):
            if getattr(keep, flag):
                for other in self.db.scalars(select(StockLocation).where(StockLocation.id != keep.id)):
                    setattr(other, flag, False)

    def _ensure_defaults(self) -> None:
        active = self.list_locations()
        for flag in ("default_purchase", "default_sales"):
            if active and not any(getattr(l, flag) for l in active):
                setattr(active[0], flag, True)

    def update_location(self, location_id: int, name: str | None = None, default_purchase: bool | None = None,
                        default_sales: bool | None = None, is_active: bool | None = None) -> StockLocation:
        loc = self.get_location(location_id)
        if name is not None:
            name = tidy_name(name)
            clash = self.find_location(name)
            if clash and clash.id != loc.id:
                raise MasterError("location_exists", 409, name=name)
            loc.name = name
        if is_active is False and loc.is_active:
            if len(self.list_locations()) <= 1:
                raise MasterError("location_last", 409)
            loc.is_active = False
            loc.default_purchase = loc.default_sales = False
        elif is_active is True:
            if not loc.is_active and len(self.list_locations()) >= MAX_LOCATIONS:
                raise MasterError("location_limit", 400, max=MAX_LOCATIONS)
            loc.is_active = True
        if loc.is_active:
            if default_purchase is not None:
                loc.default_purchase = default_purchase
            if default_sales is not None:
                loc.default_sales = default_sales
            self._single_default(loc)
        self.db.flush()
        self._ensure_defaults()
        self.db.commit()
        return loc

    def delete_location(self, location_id: int) -> StockLocation:
        loc = self.get_location(location_id)
        if len(self.list_locations(True)) <= 1:
            raise MasterError("location_last", 409)
        total = stock.location_total(self.db, loc.id)
        if total != 0:
            raise MasterError("location_has_stock", 409, name=loc.name, qty=float(total))
        used = self.db.scalar(select(func.count()).select_from(Invoice).where(Invoice.location_id == loc.id, Invoice.status == "SAVED")) or 0
        if used:
            raise MasterError("location_in_use", 409, name=loc.name, count=int(used))
        for inv in self.db.scalars(select(Invoice).where(Invoice.location_id == loc.id)):
            inv.location_id = None  # drafts / cancelled bills fall back to the default on next change
        for mv in self.db.scalars(select(StockMovement).where(StockMovement.location_id == loc.id)):
            mv.location_id = None
        self.db.delete(loc)
        self.db.flush()
        self._ensure_defaults()
        for inv in self.db.scalars(select(Invoice).where(Invoice.location_id.is_(None), Invoice.status == "DRAFT")):
            inv.location_id = self.default_location_id(inv.bill_type)
        self.db.commit()
        return loc

    def default_location_id(self, bill_type: str) -> int | None:
        purchase = bill_type in ("PURCHASE", "PURCHASE_RETURN")
        column = StockLocation.default_purchase if purchase else StockLocation.default_sales
        return self.db.scalars(
            select(StockLocation.id).where(StockLocation.is_active.is_(True)).order_by(column.desc(), StockLocation.id).limit(1)
        ).first()

    # =================================================================== categories + units
    def list_categories(self, include_inactive: bool = False) -> list[Category]:
        stmt = select(Category).order_by(Category.name)
        if not include_inactive:
            stmt = stmt.where(Category.is_active.is_(True))
        return list(self.db.scalars(stmt))

    def list_units(self, include_inactive: bool = False) -> list[Unit]:
        stmt = select(Unit).order_by(Unit.name)
        if not include_inactive:
            stmt = stmt.where(Unit.is_active.is_(True))
        return list(self.db.scalars(stmt))

    def find_category(self, name: str) -> Category | None:
        return next((c for c in self.list_categories(True) if _same(c.name, name)), None)

    def find_unit(self, name: str) -> Unit | None:
        return next((u for u in self.list_units(True) if _same(u.name, name)), None)

    def product_count(self, column, name: str) -> int:
        return int(self.db.scalar(select(func.count()).select_from(Product).where(func.lower(column) == name.casefold())) or 0)

    def ensure_category(self, name: str, commit: bool = True) -> tuple[Category, bool]:
        found = self.find_category(name)
        if found:
            if not found.is_active:
                found.is_active = True
            return found, False
        cat = Category(name=tidy_name(name)[:40], is_active=True)
        self.db.add(cat)
        self.db.flush()
        if commit:
            self.db.commit()
        return cat, True

    def ensure_unit(self, name: str, commit: bool = True) -> tuple[Unit, bool]:
        found = self.find_unit(name)
        if found:
            if not found.is_active:
                found.is_active = True
            return found, False
        unit = Unit(name=name.strip().lower()[:20], is_active=True)
        self.db.add(unit)
        self.db.flush()
        if commit:
            self.db.commit()
        return unit, True

    def create_category(self, name: str) -> Category:
        if self.find_category(name):
            raise MasterError("category_exists", 409, name=tidy_name(name))
        return self.ensure_category(name)[0]

    def create_unit(self, name: str) -> Unit:
        if self.find_unit(name):
            raise MasterError("unit_exists", 409, name=name.strip().lower())
        return self.ensure_unit(name)[0]

    def rename_category(self, category_id: int, name: str) -> Category:
        cat = self.db.get(Category, category_id)
        if cat is None:
            raise MasterError("m_not_found", 404, entity="category", name=str(category_id))
        clash = self.find_category(name)
        if clash and clash.id != cat.id:
            raise MasterError("category_exists", 409, name=tidy_name(name))
        old, cat.name = cat.name, tidy_name(name)[:40]
        for product in self.db.scalars(select(Product).where(func.lower(Product.category) == old.casefold())):
            product.category = cat.name
        self.db.commit()
        return cat

    def rename_unit(self, unit_id: int, name: str) -> Unit:
        unit = self.db.get(Unit, unit_id)
        if unit is None:
            raise MasterError("m_not_found", 404, entity="unit", name=str(unit_id))
        clash = self.find_unit(name)
        if clash and clash.id != unit.id:
            raise MasterError("unit_exists", 409, name=name.strip().lower())
        old, unit.name = unit.name, name.strip().lower()[:20]
        for product in self.db.scalars(select(Product).where(func.lower(Product.unit) == old.casefold())):
            product.unit = unit.name
        self.db.commit()
        return unit

    def delete_category(self, category_id: int) -> Category:
        cat = self.db.get(Category, category_id)
        if cat is None:
            raise MasterError("m_not_found", 404, entity="category", name=str(category_id))
        count = self.product_count(Product.category, cat.name)
        if count:
            raise MasterError("category_in_use", 409, name=cat.name, count=count)
        self.db.delete(cat)
        self.db.commit()
        return cat

    def delete_unit(self, unit_id: int) -> Unit:
        unit = self.db.get(Unit, unit_id)
        if unit is None:
            raise MasterError("m_not_found", 404, entity="unit", name=str(unit_id))
        count = self.product_count(Product.unit, unit.name)
        if count:
            raise MasterError("unit_in_use", 409, name=unit.name, count=count)
        self.db.delete(unit)
        self.db.commit()
        return unit

    # =================================================================== parties
    def list_parties(self, party_type: str | None = None, include_inactive: bool = False) -> list[Party]:
        stmt = select(Party).order_by(Party.party_type, Party.name)
        if party_type:
            stmt = stmt.where(Party.party_type == party_type)
        if not include_inactive:
            stmt = stmt.where(Party.is_active.is_(True))
        return list(self.db.scalars(stmt))

    def find_party(self, name: str, party_type: str, include_inactive: bool = True) -> Party | None:
        return next((p for p in self.list_parties(party_type, include_inactive) if _same(p.name, name)), None)

    def get_party(self, party_id: int) -> Party:
        party = self.db.get(Party, party_id)
        if party is None:
            raise MasterError("m_not_found", 404, entity="party", name=str(party_id))
        return party

    def create_party(self, name: str, party_type: str, phone: str | None = None, gstin: str | None = None,
                     city: str | None = None, address: str | None = None, gst_state_code: str | None = None,
                     credit_limit: float | None = None, opening_balance: float | None = None,
                     aliases: list[str] | None = None) -> Party:
        name = tidy_name(name)
        if self.find_party(name, party_type):
            raise MasterError("party_exists", 409, entity=party_type.lower(), name=name)
        gstin = clean_gstin(gstin)
        party = Party(
            name=name, party_type=party_type, phone=clean_phone(phone), gstin=gstin, city=tidy_name(city) if city else None,
            address=(address or None), aliases=_aliases(aliases),
            gst_state_code=(gst_state_code or (gstin[:2] if gstin else None) or self._firm_state()),
            credit_limit=credit_limit, opening_balance=opening_balance or 0, is_active=True,
        )
        self.db.add(party)
        self.db.commit()
        return party

    def _firm_state(self) -> str | None:
        from app.models import FirmSettings

        firm = self.db.get(FirmSettings, 1)
        return firm.state_code if firm else None

    def update_party(self, party_id: int, **fields) -> Party:
        party = self.get_party(party_id)
        if fields.get("name") is not None:
            name = tidy_name(fields["name"])
            kind = fields.get("party_type") or party.party_type
            clash = self.find_party(name, kind)
            if clash and clash.id != party.id:
                raise MasterError("party_exists", 409, entity=kind.lower(), name=name)
            party.name = name
        new_type = fields.get("party_type")
        if new_type and new_type != party.party_type:
            if self._party_bill_count(party.id, any_status=True):
                raise MasterError("party_type_locked", 409, name=party.name)
            clash = self.find_party(party.name, new_type)
            if clash:
                raise MasterError("party_exists", 409, entity=new_type.lower(), name=party.name)
            party.party_type = new_type
        if "phone" in fields and fields["phone"] is not None:
            party.phone = clean_phone(fields["phone"])
        if "gstin" in fields and fields["gstin"] is not None:
            party.gstin = clean_gstin(fields["gstin"])
            if party.gstin and fields.get("gst_state_code") is None:
                party.gst_state_code = party.gstin[:2]
        for key in ("address", "gst_state_code", "credit_limit", "opening_balance", "is_active"):
            if fields.get(key) is not None:
                setattr(party, key, fields[key])
        if fields.get("city") is not None:
            party.city = tidy_name(fields["city"]) or None
        if fields.get("aliases") is not None:
            party.aliases = _aliases(fields["aliases"])
        self.db.commit()
        return party

    def _party_bill_count(self, party_id: int, any_status: bool = False) -> int:
        stmt = select(func.count()).select_from(Invoice).where(Invoice.party_id == party_id)
        if not any_status:
            stmt = stmt.where(Invoice.status == "SAVED")
        else:
            stmt = stmt.where(Invoice.status != "CANCELLED")
        return int(self.db.scalar(stmt) or 0)

    def delete_party(self, party_id: int) -> Party:
        party = self.get_party(party_id)
        count = self._party_bill_count(party.id)
        if count:
            raise MasterError("party_in_use", 409, name=party.name, count=count)
        for inv in self.db.scalars(select(Invoice).where(Invoice.party_id == party.id)):
            inv.party_id = inv.party_name = None  # open drafts / cancelled bills only
        self.db.delete(party)
        self.db.commit()
        return party

    # =================================================================== products
    def list_products(self, include_inactive: bool = False) -> list[Product]:
        stmt = select(Product).order_by(Product.category, Product.name)
        if not include_inactive:
            stmt = stmt.where(Product.is_active.is_(True))
        return list(self.db.scalars(stmt))

    def find_product(self, name: str) -> Product | None:
        return next((p for p in self.list_products(True) if _same(p.name, name)), None)

    def get_product(self, product_id: int) -> Product:
        product = self.db.get(Product, product_id)
        if product is None:
            raise MasterError("m_not_found", 404, entity="product", name=str(product_id))
        return product

    def _make_sku(self, name: str, category: str) -> str:
        prefix = re.sub(r"[^A-Z]", "", category.upper())[:3].ljust(3, "X")
        slug = re.sub(r"[^A-Z0-9]+", "-", name.upper()).strip("-")[:18]
        base = f"{prefix}-{slug}"[:26]
        sku, n = base, 1
        taken = set(self.db.scalars(select(Product.sku)))
        while sku in taken:
            n += 1
            sku = f"{base}-{n}"
        return sku

    def create_product(self, name: str, category: str, unit: str = "pcs", sku: str | None = None,
                       hsn_code: str | None = None, gst_rate: float = 18, sale_price: float = 0,
                       purchase_price: float = 0, reorder_level: float = 0, aliases: list[str] | None = None,
                       opening_qty: float | None = None, opening_batch_no: str | None = None,
                       opening_expiry: date | None = None, opening_location_id: int | None = None) -> tuple[Product, list[str]]:
        """Returns (product, side_effects) - side effects name any category / unit that was created on the way."""
        name = tidy_name(name)
        if self.find_product(name):
            raise MasterError("product_exists", 409, name=name)
        if sku and self.db.scalars(select(Product.id).where(func.lower(Product.sku) == sku.casefold())).first():
            raise MasterError("sku_exists", 409, name=sku)
        side: list[str] = []
        cat, new_cat = self.ensure_category(category, commit=False)
        unit_row, new_unit = self.ensure_unit(unit, commit=False)
        if new_cat:
            side.append(f"category {cat.name}")
        if new_unit:
            side.append(f"unit {unit_row.name}")
        product = Product(
            sku=sku or self._make_sku(name, cat.name), name=name, category=cat.name, unit=unit_row.name,
            hsn_code=hsn_code or None, gst_rate=gst_rate, sale_price=sale_price, purchase_price=purchase_price,
            stock_qty=0, reorder_level=reorder_level, aliases=_aliases(aliases), is_active=True,
        )
        self.db.add(product)
        self.db.flush()
        if opening_qty:
            self._opening_stock(product, opening_qty, opening_batch_no, opening_expiry, opening_location_id, None)
        self.db.commit()
        return product, side

    def update_product(self, product_id: int, **fields) -> Product:
        product = self.get_product(product_id)
        if fields.get("name") is not None:
            name = tidy_name(fields["name"])
            clash = self.find_product(name)
            if clash and clash.id != product.id:
                raise MasterError("product_exists", 409, name=name)
            product.name = name
        if fields.get("category") is not None:
            product.category = self.ensure_category(fields["category"], commit=False)[0].name
        if fields.get("unit") is not None:
            product.unit = self.ensure_unit(fields["unit"], commit=False)[0].name
        for key in ("hsn_code", "gst_rate", "sale_price", "purchase_price", "reorder_level", "is_active"):
            if fields.get(key) is not None:
                setattr(product, key, fields[key])
        if fields.get("aliases") is not None:
            product.aliases = _aliases(fields["aliases"])
        self.db.commit()
        return product

    def delete_product(self, product_id: int) -> Product:
        product = self.get_product(product_id)
        count = int(
            self.db.scalar(
                select(func.count()).select_from(InvoiceItem).join(Invoice, Invoice.id == InvoiceItem.invoice_id)
                .where(InvoiceItem.product_id == product.id, Invoice.status == "SAVED")
            ) or 0
        )
        if count:
            raise MasterError("product_in_use", 409, name=product.name, count=count)
        if d(product.stock_qty) != 0:
            raise MasterError("product_has_stock", 409, name=product.name, qty=float(product.stock_qty))
        for item in self.db.scalars(select(InvoiceItem).where(InvoiceItem.product_id == product.id)):
            self.db.delete(item)  # lines of open drafts / cancelled bills
        self.db.flush()
        for mv in self.db.scalars(select(StockMovement).where(StockMovement.product_id == product.id)):
            self.db.delete(mv)
        self.db.flush()
        for batch in self.db.scalars(select(StockBatch).where(StockBatch.product_id == product.id)):
            self.db.delete(batch)
        self.db.delete(product)
        self.db.commit()
        return product

    # =================================================================== stock entry
    def opening_stock(self, product_id: int, quantity: float, batch_no: str | None = None, expiry: date | None = None,
                      location_id: int | None = None, purchase_rate: float | None = None) -> tuple[Product, StockBatch, StockLocation]:
        product = self.get_product(product_id)
        batch, loc = self._opening_stock(product, quantity, batch_no, expiry, location_id, purchase_rate)
        self.db.commit()
        return product, batch, loc

    def _opening_stock(self, product: Product, quantity: float, batch_no: str | None, expiry: date | None,
                       location_id: int | None, purchase_rate: float | None) -> tuple[StockBatch, StockLocation]:
        loc = self.get_location(location_id) if location_id else self.db.get(StockLocation, self.default_location_id("PURCHASE") or 0)
        if loc is None:
            raise MasterError("no_location", 409)
        batch_no = (batch_no or f"OPEN-{product.sku}").strip()
        batch = self.db.scalars(select(StockBatch).where(StockBatch.product_id == product.id, StockBatch.batch_no == batch_no)).first()
        if batch is None:
            batch = StockBatch(
                product_id=product.id, batch_no=batch_no, exp_date=expiry or stock.NO_EXPIRY, mrp=product.sale_price,
                purchase_rate=purchase_rate if purchase_rate is not None else product.purchase_price,
                sale_rate_cash=product.sale_price, sale_rate_credit=product.sale_price, sale_rate_outlet=product.sale_price,
            )
            self.db.add(batch)
            self.db.flush()
        qty = Decimal(str(quantity))
        product.stock_qty = d(product.stock_qty) + qty
        self.db.add(StockMovement(
            product_id=product.id, batch_id=batch.id, location_id=loc.id, movement_type="OPENING",
            qty_change=qty, balance_after=product.stock_qty,
        ))
        self.db.flush()
        return batch, loc

    def adjust_stock(self, batch_id: int, qty_change: float, location_id: int | None = None) -> StockBatch:
        batch = self.db.get(StockBatch, batch_id)
        if batch is None:
            raise MasterError("m_not_found", 404, entity="batch", name=str(batch_id))
        loc_id = location_id or self.default_location_id("SALES")
        if loc_id is None:
            raise MasterError("no_location", 409)
        change = Decimal(str(qty_change))
        balance = stock.batch_balance(self.db, batch.id, loc_id)
        if balance + change < 0:
            raise MasterError("adjust_negative", 409, batch=batch.batch_no, stock=float(balance))
        product = self.get_product(batch.product_id)
        product.stock_qty = d(product.stock_qty) + change
        self.db.add(StockMovement(
            product_id=product.id, batch_id=batch.id, location_id=loc_id, movement_type="ADJUST",
            qty_change=change, balance_after=product.stock_qty,
        ))
        self.db.commit()
        return batch

    def stock_rows(self, location_id: int | None = None, product_id: int | None = None) -> list[dict]:
        """Non-zero stock per product / batch / location."""
        stmt = (
            select(StockMovement.batch_id, StockMovement.location_id, func.sum(StockMovement.qty_change))
            .group_by(StockMovement.batch_id, StockMovement.location_id)
        )
        if location_id:
            stmt = stmt.where(StockMovement.location_id == location_id)
        rows = []
        names = {l.id: l.name for l in self.list_locations(True)}
        for batch_id, loc_id, total in self.db.execute(stmt):
            if not total or batch_id is None:
                continue
            batch = self.db.get(StockBatch, batch_id)
            product = self.db.get(Product, batch.product_id)
            if product_id and product.id != product_id:
                continue
            rows.append({
                "product_id": product.id, "product_name": product.name, "unit": product.unit, "location_id": loc_id,
                "location_name": names.get(loc_id), "batch_id": batch.id, "batch_no": batch.batch_no,
                "exp_date": batch.exp_date, "on_hand": float(total),
            })
        rows.sort(key=lambda r: (r["product_name"], r["exp_date"]))
        return rows


    # =================================================================== account groups
    def list_groups(self, ledger_type: str | None = None) -> list[AccGroup]:
        """ledger_type as in SoulAgroNexus get_AccGroups: B bank, E expense, O other; None = every group."""
        stmt = select(AccGroup).order_by(AccGroup.id)
        kind = (ledger_type or "").upper()
        if kind == "B":
            stmt = stmt.where(AccGroup.id.in_(BANK_GROUPS))
        elif kind == "E":
            stmt = stmt.where(AccGroup.id.in_((5, 6)))
        elif kind == "O":
            stmt = stmt.where(AccGroup.id.not_in((25, 26, 5, 6, 7, 8, 11)))
        return list(self.db.scalars(stmt))

    def find_group(self, name: str) -> AccGroup | None:
        return next((g for g in self.list_groups() if _same(g.name, name)), None)

    def get_group(self, group_id: int) -> AccGroup:
        group = self.db.get(AccGroup, group_id)
        if group is None:
            raise MasterError("group_not_found", 404, name=str(group_id))
        return group

    def _group_by_ref(self, ref: int | str | None) -> AccGroup | None:
        if ref in (None, "", 0):
            return None
        if isinstance(ref, int) or str(ref).isdigit():
            return self.get_group(int(ref))
        found = self.find_group(str(ref))
        if found is None:
            raise MasterError("group_not_found", 404, name=str(ref))
        return found

    @staticmethod
    def _nature(value: str | None) -> str:
        if not value or not value.strip():
            return ""
        match = next((n for n in NATURES if n.casefold() == value.strip().casefold()), None)
        if match is None:
            raise MasterError("bad_nature", 422)
        return match

    def create_group(self, name: str, under_group: int | str | None = None, nature: str | None = None,
                     affect_gross_profit: str | None = None) -> AccGroup:
        name = tidy_name(name)
        if self.find_group(name):
            raise MasterError("group_exists", 409, name=name)
        parent = self._group_by_ref(under_group)
        new_id = max(FIXED_GROUP_MAX, self.db.scalar(select(func.max(AccGroup.id))) or 0) + 1
        group = AccGroup(
            id=new_id, name=name, under_group_id=parent.id if parent else None,
            nature=self._nature(nature) or (parent.nature if parent else ""),
            affect_gross_profit="Y" if str(affect_gross_profit or "N").upper().startswith("Y") else "N",
        )
        self.db.add(group)
        self.db.commit()
        return group

    def update_group(self, group_id: int, **fields) -> AccGroup:
        if group_id <= FIXED_GROUP_MAX:
            raise MasterError("group_fixed_edit", 400)
        group = self.get_group(group_id)
        if fields.get("name") is not None:
            name = tidy_name(fields["name"])
            clash = self.find_group(name)
            if clash and clash.id != group.id:
                raise MasterError("group_exists", 409, name=name)
            group.name = name
        if "under_group" in fields and fields["under_group"] is not None:
            parent = self._group_by_ref(fields["under_group"])
            node = parent
            while node is not None:  # no loops: a group cannot move under itself or its own children
                if node.id == group.id:
                    raise MasterError("group_loop", 409)
                node = self.db.get(AccGroup, node.under_group_id) if node.under_group_id else None
            group.under_group_id = parent.id if parent else None
        if fields.get("nature") is not None:
            group.nature = self._nature(fields["nature"])
        if fields.get("affect_gross_profit") is not None:
            group.affect_gross_profit = "Y" if str(fields["affect_gross_profit"]).upper().startswith(("Y", "T")) else "N"
        self.db.commit()
        return group

    def delete_group(self, group_id: int) -> AccGroup:
        if group_id <= FIXED_GROUP_MAX:
            raise MasterError("group_fixed_delete", 409)
        group = self.get_group(group_id)
        ledgers = int(self.db.scalar(select(func.count()).select_from(AccLedger).where(AccLedger.group_id == group.id)) or 0)
        if ledgers:
            raise MasterError("group_has_ledgers", 409, name=group.name, count=ledgers)
        children = int(self.db.scalar(select(func.count()).select_from(AccGroup).where(AccGroup.under_group_id == group.id)) or 0)
        if children:
            raise MasterError("group_has_children", 409, name=group.name, count=children)
        self.db.delete(group)
        self.db.commit()
        return group

    def group_out(self, group: AccGroup) -> dict:
        parent = self.db.get(AccGroup, group.under_group_id) if group.under_group_id else None
        return {
            "id": group.id, "name": group.name, "under_group_id": group.under_group_id,
            "under_group_name": parent.name if parent else None, "affect_gross_profit": group.affect_gross_profit,
            "nature": group.nature or "", "is_fixed": group.id <= FIXED_GROUP_MAX,
            "ledger_count": int(self.db.scalar(select(func.count()).select_from(AccLedger).where(AccLedger.group_id == group.id)) or 0),
        }

    # =================================================================== account ledgers
    def list_ledgers(self, ledger_type: str | None = None, group_id: int | None = None, include_inactive: bool = False) -> list[AccLedger]:
        stmt = select(AccLedger).order_by(AccLedger.name)
        kind = (ledger_type or "").upper()
        groups = {"B": (7, 8), "E": (5, 6), "C": (11,), "BC": (7, 8, 11)}.get(kind)
        if groups:
            stmt = stmt.where(AccLedger.group_id.in_(groups))
        elif kind == "O":
            stmt = stmt.where(AccLedger.group_id.not_in((25, 26, 5, 6, 7, 8, 11)))
        elif group_id is not None:
            stmt = stmt.where(AccLedger.group_id == group_id)
        if not include_inactive:
            stmt = stmt.where(AccLedger.is_active.is_(True))
        return list(self.db.scalars(stmt))

    def find_ledger(self, name: str) -> AccLedger | None:
        return next((l for l in self.list_ledgers(include_inactive=True) if _same(l.name, name)), None)

    def get_ledger(self, ledger_id: int) -> AccLedger:
        ledger = self.db.get(AccLedger, ledger_id)
        if ledger is None:
            raise MasterError("m_not_found", 404, entity="ledger", name=str(ledger_id))
        return ledger

    def _clean_ledger_fields(self, fields: dict, group_id: int) -> dict:
        """Validation from the SoulAgroNexus ledger form (ledgerValidation.ts)."""
        out = dict(fields)
        if out.get("pan") not in (None, ""):
            pan = re.sub(r"\s+", "", str(out["pan"])).upper()
            if not PAN_RE.match(pan):
                raise MasterError("bad_pan", 422, value=out["pan"])
            out["pan"] = pan
        if out.get("gstin") not in (None, ""):
            out["gstin"] = clean_gstin(out["gstin"])
            out.setdefault("gst_state_code", out["gstin"][:2])
        if out.get("contact") not in (None, ""):
            out["contact"] = clean_phone(out["contact"])
        if out.get("upi_id") not in (None, "") and not UPI_RE.match(str(out["upi_id"]).strip()):
            raise MasterError("bad_upi", 422, value=out["upi_id"])
        if group_id in BANK_GROUPS:  # bank ledgers: account number + IFSC are checked
            if out.get("account_no") not in (None, "") and not re.fullmatch(r"\d{9,18}", str(out["account_no"]).strip()):
                raise MasterError("bad_account_no", 422)
            if out.get("ifsc_code") not in (None, ""):
                ifsc = str(out["ifsc_code"]).strip().upper()
                if not IFSC_RE.match(ifsc):
                    raise MasterError("bad_ifsc", 422, value=out["ifsc_code"])
                out["ifsc_code"] = ifsc
        if out.get("dr_cr_type") is not None:
            kind = str(out["dr_cr_type"]).strip().upper()
            kind = {"DEBIT": "DR", "CREDIT": "CR"}.get(kind, kind)
            if kind not in ("DR", "CR"):
                raise MasterError("bad_dr_cr", 422)
            out["dr_cr_type"] = kind
        return out

    LEDGER_FIELDS = ("contact", "gstin", "pan", "address", "email", "gst_state_code", "credit_limit", "opening_balance", "dr_cr_type",
                     "opening_as_on", "description", "bank_name", "account_no", "ifsc_code", "upi_id", "is_default_bank")

    def create_ledger(self, name: str, group: int | str | None, **fields) -> AccLedger:
        if not name or not name.strip():
            raise MasterError("m_need_name", 400, entity="ledger")
        name = tidy_name(name)
        if self.find_ledger(name):
            raise MasterError("ledger_exists", 409, name=name)
        parent = self._group_by_ref(group)
        if parent is None:
            raise MasterError("ledger_needs_group", 422)
        clean = self._clean_ledger_fields({k: v for k, v in fields.items() if k in self.LEDGER_FIELDS and v is not None}, parent.id)
        clean.setdefault("dr_cr_type", "CR" if parent.id in BANK_GROUPS else ("CR" if parent.nature in ("Liabilities", "Income") else "DR"))
        new_id = max(FIXED_LEDGER_MAX, self.db.scalar(select(func.max(AccLedger.id))) or 0) + 1
        ledger = AccLedger(id=new_id, name=name, group_id=parent.id, is_active=True, **clean)
        if clean.get("is_default_bank"):
            self._single_default_bank(ledger)
        self.db.add(ledger)
        self.db.commit()
        return ledger

    def _single_default_bank(self, keep: AccLedger) -> None:
        for other in self.db.scalars(select(AccLedger).where(AccLedger.is_default_bank.is_(True), AccLedger.id != (keep.id or -1))):
            other.is_default_bank = False

    def update_ledger(self, ledger_id: int, **fields) -> AccLedger:
        ledger = self.get_ledger(ledger_id)
        if fields.get("name") is not None:
            name = tidy_name(fields["name"])
            clash = self.find_ledger(name)
            if clash and clash.id != ledger.id:
                raise MasterError("ledger_exists", 409, name=name)
            ledger.name = name
        if fields.get("group") is not None:
            ledger.group_id = self._group_by_ref(fields["group"]).id
        clean = self._clean_ledger_fields({k: v for k, v in fields.items() if k in self.LEDGER_FIELDS and v is not None}, ledger.group_id)
        for key, value in clean.items():
            setattr(ledger, key, value)
        if clean.get("is_default_bank"):
            self._single_default_bank(ledger)
        if fields.get("is_active") is not None:
            ledger.is_active = bool(fields["is_active"])
        self.db.commit()
        return ledger

    def delete_ledger(self, ledger_id: int) -> AccLedger:
        if ledger_id <= FIXED_LEDGER_MAX:
            raise MasterError("ledger_fixed_delete", 400)
        ledger = self.get_ledger(ledger_id)
        # SoulAgroNexus also blocks delete when voucher rows exist; voice-invoice has no vouchers yet.
        self.db.delete(ledger)
        self.db.commit()
        return ledger

    def ledger_out(self, ledger: AccLedger) -> dict:
        group = self.db.get(AccGroup, ledger.group_id)
        return {
            **{c: getattr(ledger, c) for c in ("id", "name", "group_id", "contact", "gstin", "pan", "address", "email", "gst_state_code",
                                                "opening_as_on", "description", "bank_name", "account_no", "ifsc_code", "upi_id",
                                                "is_default_bank", "is_active", "dr_cr_type")},
            "group_name": group.name if group else None,
            "credit_limit": float(ledger.credit_limit) if ledger.credit_limit is not None else None,
            "opening_balance": float(ledger.opening_balance or 0),
            "is_fixed": ledger.id <= FIXED_LEDGER_MAX,
        }
