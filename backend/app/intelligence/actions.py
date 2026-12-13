"""Structured actions. Both the rule parser and the LLM produce these; the executor runs them."""

from __future__ import annotations

from typing import Annotated, Literal, Union

from pydantic import BaseModel, Field, TypeAdapter


class SetBillType(BaseModel):
    type: Literal["set_bill_type"] = "set_bill_type"
    bill_type: Literal["SALES", "PURCHASE"]


class SetParty(BaseModel):
    type: Literal["set_party"] = "set_party"
    name: str = Field(min_length=1)
    role: Literal["customer", "supplier"] | None = None


class AddItem(BaseModel):
    type: Literal["add_item"] = "add_item"
    product: str = Field(min_length=1)  # spoken hint, resolved against the catalog
    quantity: float | None = Field(default=None, gt=0)
    rate: float | None = Field(default=None, ge=0)
    gst: float | None = Field(default=None, ge=0, le=100)
    discount: float | None = Field(default=None, ge=0, le=100)
    size_hint: str | None = None  # "5kg" etc, helps pick Nexa 5kg vs 10kg
    free_qty: float | None = Field(default=None, ge=0)
    scheme: float | None = Field(default=None, ge=0, le=100)
    mrp: float | None = Field(default=None, ge=0)
    batch_no: str | None = None
    expiry: str | None = None  # ISO date (last day of the month when only month/year was spoken)


class UpdateItem(BaseModel):
    """Change fields of an existing line. product=None => the line touched last."""

    type: Literal["update_item"] = "update_item"
    product: str | None = None
    line: Literal["last", "current"] | None = None
    quantity: float | None = Field(default=None, gt=0)
    rate: float | None = Field(default=None, ge=0)
    gst: float | None = Field(default=None, ge=0, le=100)
    discount: float | None = Field(default=None, ge=0, le=100)
    discount_amount: float | None = Field(default=None, ge=0)
    free_qty: float | None = Field(default=None, ge=0)
    scheme: float | None = Field(default=None, ge=0, le=100)
    mrp: float | None = Field(default=None, ge=0)
    batch_no: str | None = None
    expiry: str | None = None  # ISO date (last day of the month when only month/year was spoken)



class RemoveItem(BaseModel):
    type: Literal["remove_item"] = "remove_item"
    product: str | None = None
    line: Literal["last", "current"] | None = None


class ClearDiscount(BaseModel):
    type: Literal["clear_discount"] = "clear_discount"
    product: str | None = None  # None => every line


class SetFreight(BaseModel):
    type: Literal["set_freight"] = "set_freight"
    amount: float = Field(ge=0)


class Undo(BaseModel):
    type: Literal["undo"] = "undo"


class Save(BaseModel):
    type: Literal["save"] = "save"


class Yes(BaseModel):
    type: Literal["yes"] = "yes"
    word: str = ""  # "yes" | "confirm"


class No(BaseModel):
    type: Literal["no"] = "no"


class SelectOption(BaseModel):
    type: Literal["select_option"] = "select_option"
    index: int = Field(ge=1)


class SetBatch(BaseModel):
    """Sales: move the current line to another batch. index=None => ask which batch."""

    type: Literal["set_batch"] = "set_batch"
    product: str | None = None
    index: int | None = Field(default=None, ge=1)
    batch_no: str | None = None


class SetTaxType(BaseModel):
    type: Literal["set_tax_type"] = "set_tax_type"
    tax_type: Literal["E", "I", "N"]


class SetRateType(BaseModel):
    type: Literal["set_rate_type"] = "set_rate_type"
    rate_type: Literal["CASH", "CREDIT", "OUTLET", "MRP"]


class SetPayment(BaseModel):
    type: Literal["set_payment"] = "set_payment"
    mode: Literal["CASH", "CREDIT"] | None = None
    cash: float | None = Field(default=None, ge=0)
    bank: float | None = Field(default=None, ge=0)
    bank_mode: str | None = None


class SetPostage(BaseModel):
    type: Literal["set_postage"] = "set_postage"
    amount: float = Field(ge=0)


class SetBillDiscount(BaseModel):
    type: Literal["set_bill_discount"] = "set_bill_discount"
    amount: float | None = Field(default=None, ge=0)
    pct: float | None = Field(default=None, ge=0, le=100)


class SetNarration(BaseModel):
    type: Literal["set_narration"] = "set_narration"
    text: str = ""


class SetRoundOff(BaseModel):
    type: Literal["set_round_off"] = "set_round_off"
    amount: float | None = None  # None => automatic


class StartReturn(BaseModel):
    """Create a sales/purchase return against a saved bill (by bill number or by party)."""

    type: Literal["start_return"] = "start_return"
    bill_number: str | None = None
    party: str | None = None


class CancelBill(BaseModel):
    type: Literal["cancel_bill"] = "cancel_bill"


class MasterAdd(BaseModel):
    """Create a master record by voice (always confirmed with a yes first)."""

    type: Literal["master_add"] = "master_add"
    entity: Literal["customer", "supplier", "product", "location", "category", "unit", "group", "ledger"]
    name: str = Field(min_length=1)
    fields: dict = Field(default_factory=dict)


class MasterUpdate(BaseModel):
    type: Literal["master_update"] = "master_update"
    entity: Literal["customer", "supplier", "product", "location", "category", "unit", "group", "ledger"]
    name: str = Field(min_length=1)
    fields: dict = Field(default_factory=dict)


class MasterDelete(BaseModel):
    type: Literal["master_delete"] = "master_delete"
    entity: Literal["customer", "supplier", "product", "location", "category", "unit", "group", "ledger"]
    name: str = Field(min_length=1)
    deactivate: bool = False


class MasterStock(BaseModel):
    """Opening stock for a product at a location (voice: 'opening stock urea 50 bags batch B1')."""

    type: Literal["master_stock"] = "master_stock"
    product: str = Field(min_length=1)
    quantity: float = Field(gt=0)
    batch_no: str | None = None
    expiry: str | None = None
    location: str | None = None
    rate: float | None = Field(default=None, ge=0)


class ListParties(BaseModel):
    """'select supplier' with no name: offer the bill's parties to pick from by number or name."""

    type: Literal["list_parties"] = "list_parties"


class Ask(BaseModel):
    """A business question (stock, dues, sales, party details, low stock...). Read-only."""

    type: Literal["ask"] = "ask"
    text: str = Field(min_length=1)


class FirmUpdate(BaseModel):
    """Change firm settings by voice (confirmed with a yes first)."""

    type: Literal["firm_update"] = "firm_update"
    fields: dict = Field(default_factory=dict)  # firm_name | gstin | state_code | address | phone | email


class FindInvoices(BaseModel):
    """List saved bills, optionally of one party / one bill number / one type. Read-only."""

    type: Literal["find_invoices"] = "find_invoices"
    bill_number: str | None = None
    party: str | None = None
    bill_type: Literal["SALES", "PURCHASE", "SALES_RETURN", "PURCHASE_RETURN"] | None = None


class SetLocation(BaseModel):
    """Bill header: take / put the stock from this location."""

    type: Literal["set_location"] = "set_location"
    name: str = Field(min_length=1)


class RecordReceipt(BaseModel):
    """Udhaar: money received from a party ('Ramesh ne 500 diye') or paid to one ('Patil ko 2000 diye').
    Always read back and saved only after a yes."""

    type: Literal["record_receipt"] = "record_receipt"
    direction: Literal["received", "paid"]
    party: str = Field(min_length=1)  # spoken name, resolved against customers / suppliers
    amount: float = Field(gt=0)
    mode: Literal["CASH", "UPI", "BANK"] = "CASH"
    role: Literal["customer", "supplier"] | None = None
    narration: str | None = None
    party_id: int | None = None  # set once the name is resolved (after a "which one?" answer)


class ReverseReceipt(BaseModel):
    """Reverse the last receipt / payment (optionally of one party). Confirmed with a yes first."""

    type: Literal["reverse_receipt"] = "reverse_receipt"
    party: str | None = None


Action = Annotated[
    Union[
        SetBillType,
        SetParty,
        AddItem,
        UpdateItem,
        RemoveItem,
        ClearDiscount,
        SetFreight,
        Undo,
        Save,
        Yes,
        No,
        SelectOption,
        CancelBill,
        SetBatch,
        SetTaxType,
        SetRateType,
        SetPayment,
        SetPostage,
        SetBillDiscount,
        SetNarration,
        SetRoundOff,
        StartReturn,
        MasterAdd,
        MasterUpdate,
        MasterDelete,
        MasterStock,
        SetLocation,
        ListParties,
        Ask,
        FirmUpdate,
        FindInvoices,
        RecordReceipt,
        ReverseReceipt,
    ],
    Field(discriminator="type"),
]

ActionList = TypeAdapter(list[Action])


def validate_actions(raw: list[dict]) -> list[Action]:
    return ActionList.validate_python(raw)
