"""Voice handlers for master data: add / update / delete a customer, supplier, product, stock location,
category or unit, and enter opening stock. Every change is read back and needs an explicit yes.

Used by VoiceEngine. `run` is the engine's Run object (say(), lang, status, changed, master_changed).
"""

from __future__ import annotations

from datetime import date

from sqlalchemy.orm import Session

from app.intelligence import actions as A
from app.intelligence.matching import match_party, match_product
from app.models import Invoice, Party
from app.services import messages as M
from app.services.master_service import MasterService, tidy_name
from app.services.messages_master import MasterError

PARTY_FIELDS = ("phone", "city", "address", "gstin", "gst_state_code", "credit_limit", "opening_balance")
PRODUCT_FIELDS = ("category", "unit", "hsn_code", "gst_rate", "sale_price", "purchase_price", "reorder_level")
ADD_FIELDS = {
    "customer": PARTY_FIELDS, "supplier": PARTY_FIELDS,
    "product": PRODUCT_FIELDS + ("opening_qty", "opening_batch_no", "opening_expiry"),
    "location": ("default_purchase", "default_sales"), "category": (), "unit": (),
}
UPDATE_FIELDS = {
    "customer": PARTY_FIELDS, "supplier": PARTY_FIELDS, "product": PRODUCT_FIELDS,
    "location": ("default_purchase", "default_sales"), "category": (), "unit": (),
}
GROUP_FIELDS = ("under_group", "nature", "affect_gross_profit")
LEDGER_FIELDS = ("group", "contact", "gstin", "pan", "address", "description", "opening_balance", "dr_cr_type", "credit_limit",
                 "bank_name", "account_no", "ifsc_code", "upi_id")
ADD_FIELDS["group"], UPDATE_FIELDS["group"] = GROUP_FIELDS, GROUP_FIELDS
ADD_FIELDS["ledger"], UPDATE_FIELDS["ledger"] = LEDGER_FIELDS, LEDGER_FIELDS
MONEY = {"credit_limit", "opening_balance", "sale_price", "purchase_price"}


class MasterVoice:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.svc = MasterService(db)

    # ============================================================ step 1: understand + ask yes/no
    def propose(self, run, invoice: Invoice, action: A.Action) -> None:
        if isinstance(action, A.MasterAdd):
            self._propose_add(run, invoice, action)
        elif isinstance(action, A.MasterUpdate):
            self._propose_update(run, invoice, action)
        elif isinstance(action, A.MasterDelete):
            self._propose_delete(run, invoice, action)
        elif isinstance(action, A.MasterStock):
            self._propose_stock(run, invoice, action)
        elif isinstance(action, A.FirmUpdate):
            self._propose_firm(run, invoice, action)

    def _ask(self, run, invoice: Invoice, prompt: str, action: A.Action) -> None:
        invoice.pending = {"kind": "master_confirm", "prompt": prompt, "options": [], "action": action.model_dump(exclude_none=True), "remaining": []}
        run.status = "confirm"
        run.say("question", prompt)

    def _propose_add(self, run, invoice: Invoice, a: A.MasterAdd) -> None:
        lang, name = run.lang, tidy_name(a.name)
        fields = {k: v for k, v in a.fields.items() if k in ADD_FIELDS[a.entity]}
        if a.entity == "product":
            fields.setdefault("category", "General")
            fields.setdefault("unit", "pcs")
            if self.svc.find_product(name):
                return run.say("error", MasterError("product_exists", name=name).message(lang))
        elif a.entity in ("customer", "supplier"):
            if self.svc.find_party(name, a.entity.upper()):
                return run.say("error", MasterError("party_exists", entity=M.entity_label(a.entity, lang), name=name).message(lang))
        elif a.entity == "location" and self.svc.find_location(name):
            return run.say("error", MasterError("location_exists", name=name).message(lang))
        elif a.entity == "category" and self.svc.find_category(name):
            return run.say("error", MasterError("category_exists", name=name).message(lang))
        elif a.entity == "unit" and self.svc.find_unit(name):
            return run.say("error", MasterError("unit_exists", name=name.lower()).message(lang))
        elif a.entity == "group":
            if self.svc.find_group(name):
                return run.say("error", MasterError("group_exists", name=name).message(lang))
            if "under_group" in fields:
                parent = self._resolve(run, "group", str(fields["under_group"]))
                if parent is None:
                    return
                fields["under_group"] = parent.name
        elif a.entity == "ledger":
            if self.svc.find_ledger(name):
                return run.say("error", MasterError("ledger_exists", name=name).message(lang))
            if "group" not in fields:
                return run.say("error", MasterError("ledger_needs_group", 422).message(lang))
            group = self._resolve(run, "group", str(fields["group"]))
            if group is None:
                return
            fields["group"] = group.name
            try:
                self.svc._clean_ledger_fields(dict(fields), group.id)
            except MasterError as err:
                return run.say("error", err.message(lang))
        try:  # reject a bad phone / GSTIN now, not after the yes
            from app.services.master_service import clean_gstin, clean_phone

            if "phone" in fields:
                clean_phone(str(fields["phone"]))
            if "gstin" in fields:
                clean_gstin(str(fields["gstin"]))
        except MasterError as err:
            return run.say("error", err.message(lang))
        action = A.MasterAdd(entity=a.entity, name=name, fields=fields)
        summary = ", ".join([name, *self._describe(fields, a.entity, lang)])
        self._ask(run, invoice, M.t("m_confirm_add", lang, entity=M.entity_label(a.entity, lang), summary=summary), action)

    def _resolve(self, run, entity: str, hint: str):
        """Find one existing master record by spoken name. Says why and returns None when it can't."""
        lang = run.lang
        label = M.entity_label(entity, lang)
        pool: list
        if entity in ("customer", "supplier"):
            pool = self.svc.list_parties(entity.upper(), include_inactive=True)
        elif entity == "product":
            pool = self.svc.list_products(include_inactive=True)
        elif entity == "location":
            pool = self.svc.list_locations(True)
        elif entity == "group":
            pool = self.svc.list_groups()
        elif entity == "ledger":
            pool = self.svc.list_ledgers(include_inactive=True)
        elif entity == "category":
            pool = self.svc.list_categories(True)
        else:
            pool = self.svc.list_units(True)
        for item in pool:  # exact (case-insensitive) name wins
            if item.name.casefold() == hint.strip().casefold():
                return item
        decision = match_product(pool, hint, None)[0] if entity == "product" else match_party(pool, hint)
        if decision.kind == "match":
            return decision.entity
        if decision.kind in ("ambiguous", "suggest") and decision.matches:
            options = " / ".join(m.entity.name for m in decision.matches[:4])
            run.say("question", M.t("m_pick", lang, entity=label, options=options))
            return None
        run.say("error", M.t("m_not_found", lang, entity=label, name=hint))
        return None

    def _propose_update(self, run, invoice: Invoice, a: A.MasterUpdate) -> None:
        lang = run.lang
        fields = {k: v for k, v in a.fields.items() if k in UPDATE_FIELDS[a.entity]}
        if not fields:
            return run.say("error", M.t("m_nothing_to_change", lang))
        record = self._resolve(run, a.entity, a.name)
        if record is None:
            return
        for key in ("under_group", "group"):
            if key in fields and a.entity in ("group", "ledger"):
                target = self._resolve(run, "group", str(fields[key]))
                if target is None:
                    return
                fields[key] = target.name
        if a.entity == "ledger":
            try:
                self.svc._clean_ledger_fields(dict(fields), self.svc.find_group(fields["group"]).id if "group" in fields else record.group_id)
            except MasterError as err:
                return run.say("error", err.message(lang))
        try:
            from app.services.master_service import clean_gstin, clean_phone

            if "phone" in fields:
                clean_phone(str(fields["phone"]))
            if "gstin" in fields and a.entity != "ledger":
                clean_gstin(str(fields["gstin"]))
        except MasterError as err:
            return run.say("error", err.message(lang))
        action = A.MasterUpdate(entity=a.entity, name=record.name, fields=fields)
        summary = ", ".join(self._describe(fields, a.entity, lang))
        self._ask(run, invoice, M.t("m_confirm_update", lang, entity=M.entity_label(a.entity, lang), name=record.name, summary=summary), action)

    def _propose_delete(self, run, invoice: Invoice, a: A.MasterDelete) -> None:
        record = self._resolve(run, a.entity, a.name)
        if record is None:
            return
        a.deactivate = a.deactivate and a.entity != "group"  # groups cannot be deactivated, only deleted
        action = A.MasterDelete(entity=a.entity, name=record.name, deactivate=a.deactivate)
        key = "m_confirm_deactivate" if a.deactivate else "m_confirm_delete"
        self._ask(run, invoice, M.t(key, run.lang, entity=M.entity_label(a.entity, run.lang), name=record.name), action)

    def _propose_firm(self, run, invoice: Invoice, a: A.FirmUpdate) -> None:
        from app.services import agent_tools as T

        try:
            fields = T.clean_firm_fields(a.fields)
        except ValueError as err:
            return run.say("error", str(err) + ".")
        self._ask(run, invoice, f"Change firm {T.firm_summary(fields)}? Say yes or no.", A.FirmUpdate(fields=fields))

    def _propose_stock(self, run, invoice: Invoice, a: A.MasterStock) -> None:
        lang = run.lang
        product = self._resolve(run, "product", a.product)
        if product is None:
            return
        location_name = None
        if a.location:
            loc = self._resolve(run, "location", a.location)
            if loc is None:
                return
            location_name = loc.name
        else:
            default_id = self.svc.default_location_id("PURCHASE")
            location_name = self.svc.get_location(default_id).name if default_id else None
        action = A.MasterStock(
            product=product.name, quantity=a.quantity, batch_no=a.batch_no, expiry=a.expiry, location=location_name, rate=a.rate,
        )
        parts = [f"{M.number(a.quantity)} {product.unit} {product.name}"]
        if location_name:
            parts.append(location_name)
        if a.batch_no:
            parts.append(f"{M.field_label('batch_no', lang)} {a.batch_no}")
        if a.expiry:
            parts.append(f"{M.field_label('expiry', lang)} {a.expiry[:7]}")
        self._ask(run, invoice, M.t("m_confirm_stock", lang, summary=", ".join(parts)), action)

    # ============================================================ step 2: after the yes
    def execute(self, run, action: A.Action) -> None:
        lang = run.lang
        try:
            if isinstance(action, A.MasterAdd):
                self._do_add(run, action)
            elif isinstance(action, A.MasterUpdate):
                self._do_update(run, action)
            elif isinstance(action, A.MasterDelete):
                self._do_delete(run, action)
            elif isinstance(action, A.MasterStock):
                self._do_stock(run, action)
            elif isinstance(action, A.FirmUpdate):
                from app.services import agent_tools as T

                try:
                    done = T.apply_firm_update(self.db, action.fields)
                except ValueError as err:
                    self.db.rollback()
                    return run.say("error", str(err) + ".")
                run.say("success", f"Firm updated: {T.firm_summary(done)}.")
        except MasterError as err:
            self.db.rollback()
            run.say("error", err.message(lang))

    def _do_add(self, run, a: A.MasterAdd) -> None:
        f, lang, svc = dict(a.fields), run.lang, self.svc
        side: list[str] = []
        if a.entity in ("customer", "supplier"):
            svc.create_party(
                a.name, a.entity.upper(), phone=f.get("phone"), gstin=f.get("gstin"), city=f.get("city"), address=f.get("address"),
                gst_state_code=f.get("gst_state_code"), credit_limit=f.get("credit_limit"), opening_balance=f.get("opening_balance"),
            )
        elif a.entity == "product":
            expiry = date.fromisoformat(f["opening_expiry"]) if f.get("opening_expiry") else None
            _, side = svc.create_product(
                a.name, f.get("category", "General"), f.get("unit", "pcs"), hsn_code=f.get("hsn_code"), gst_rate=f.get("gst_rate", 18),
                sale_price=f.get("sale_price", 0), purchase_price=f.get("purchase_price", 0), reorder_level=f.get("reorder_level", 0),
                opening_qty=f.get("opening_qty"), opening_batch_no=f.get("opening_batch_no"), opening_expiry=expiry,
            )
        elif a.entity == "location":
            svc.create_location(a.name, f.get("default_purchase"), f.get("default_sales"))
        elif a.entity == "category":
            svc.create_category(a.name)
        elif a.entity == "unit":
            svc.create_unit(a.name)
        elif a.entity == "group":
            svc.create_group(a.name, f.get("under_group"), f.get("nature"), f.get("affect_gross_profit"))
        elif a.entity == "ledger":
            group = f.pop("group", None)
            svc.create_ledger(a.name, group, **f)
        run.master_changed = True
        run.say("success", M.t("m_added", lang, entity=M.entity_label(a.entity, lang), name=a.name))
        if side:
            run.say("success", M.t("m_created_side", lang, what=", ".join(side)))

    def _do_update(self, run, a: A.MasterUpdate) -> None:
        lang, svc, f = run.lang, self.svc, dict(a.fields)
        record = self._exact(a.entity, a.name)
        if record is None:
            return run.say("error", M.t("m_not_found", lang, entity=M.entity_label(a.entity, lang), name=a.name))
        if a.entity in ("customer", "supplier"):
            svc.update_party(record.id, **f)
        elif a.entity == "product":
            svc.update_product(record.id, **f)
        elif a.entity == "location":
            svc.update_location(record.id, None, f.get("default_purchase"), f.get("default_sales"))
        elif a.entity == "group":
            svc.update_group(record.id, **f)
        elif a.entity == "ledger":
            svc.update_ledger(record.id, **f)
        run.master_changed = True
        run.say("success", M.t("m_updated", lang, entity=M.entity_label(a.entity, lang), name=a.name, changes=", ".join(self._describe(f, a.entity, lang))))

    def _do_delete(self, run, a: A.MasterDelete) -> None:
        lang, svc = run.lang, self.svc
        record = self._exact(a.entity, a.name)
        if record is None:
            return run.say("error", M.t("m_not_found", lang, entity=M.entity_label(a.entity, lang), name=a.name))
        label = M.entity_label(a.entity, lang)
        if a.deactivate and a.entity in ("customer", "supplier", "product", "location", "ledger"):
            if a.entity == "ledger":
                svc.update_ledger(record.id, is_active=False)
            elif a.entity == "product":
                svc.update_product(record.id, is_active=False)
            elif a.entity == "location":
                svc.update_location(record.id, is_active=False)
            else:
                svc.update_party(record.id, is_active=False)
            run.master_changed = True
            return run.say("success", M.t("m_deactivated", lang, entity=label, name=a.name))
        if a.entity in ("customer", "supplier"):
            svc.delete_party(record.id)
        elif a.entity == "product":
            svc.delete_product(record.id)
        elif a.entity == "location":
            svc.delete_location(record.id)
        elif a.entity == "group":
            svc.delete_group(record.id)
        elif a.entity == "ledger":
            svc.delete_ledger(record.id)
        elif a.entity == "category":
            svc.delete_category(record.id)
        else:
            svc.delete_unit(record.id)
        run.master_changed = True
        run.say("success", M.t("m_deleted", lang, entity=label, name=a.name))

    def _do_stock(self, run, a: A.MasterStock) -> None:
        lang, svc = run.lang, self.svc
        product = svc.find_product(a.product)
        if product is None:
            return run.say("error", M.t("m_not_found", lang, entity=M.entity_label("product", lang), name=a.product))
        loc = svc.find_location(a.location) if a.location else None
        expiry = date.fromisoformat(a.expiry) if a.expiry else None
        product, batch, loc = svc.opening_stock(product.id, a.quantity, a.batch_no, expiry, loc.id if loc else None, a.rate)
        from app.services import stock_service as stock

        here = stock.batch_balance(self.db, batch.id, loc.id)
        run.master_changed = True
        run.say("success", M.t("m_opening_stock", lang, qty=M.number(a.quantity), unit=product.unit, product=product.name,
                               location=loc.name, batch=batch.batch_no, total=M.number(float(here))))

    def _exact(self, entity: str, name: str):
        svc = self.svc
        if entity in ("customer", "supplier"):
            return svc.find_party(name, entity.upper())
        return {"product": svc.find_product, "location": svc.find_location, "group": svc.find_group, "ledger": svc.find_ledger, "category": svc.find_category, "unit": svc.find_unit}[entity](name)

    # ============================================================ wording
    def _describe(self, fields: dict, entity: str, lang: str) -> list[str]:
        parts = []
        for key, value in fields.items():
            if key == "opening_qty":
                parts.append(f"{M.master_field('opening_qty', lang)} {M.number(float(value))}")
            elif key in ("default_purchase", "default_sales"):
                if value:
                    parts.append(M.master_field(key, lang))
            elif key == "opening_batch_no":
                parts.append(f"{M.field_label('batch_no', lang)} {str(value).upper()}")
            elif key == "opening_expiry":
                parts.append(f"{M.field_label('expiry', lang)} {str(value)[:7]}")
            elif key in MONEY:
                parts.append(f"{M.master_field(key, lang)} ₹{M.money(float(value))}")
            elif key == "affect_gross_profit":
                parts.append(f"{M.master_field(key, lang)} {'yes' if str(value).upper().startswith('Y') else 'no'}")
            elif key == "gst_rate":
                parts.append(f"GST {M.number(float(value))}%")
            elif key in ("category", "unit", "city"):
                parts.append(f"{M.master_field(key, lang)} {tidy_name(str(value)) if key != 'unit' else str(value).lower()}")
            else:
                parts.append(f"{M.master_field(key, lang)} {value}")
        return parts
