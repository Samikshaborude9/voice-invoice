"""Validated request / response shapes for the AI agent.

The agent never executes anything itself: it returns a list of allowlisted UI actions that the
frontend action registry runs. Every action is a discriminated-union member with Literal fields, so
the LLM cannot invent routes, targets or action types; anything else fails validation and is dropped.
"""

from __future__ import annotations

from datetime import date
from typing import Annotated, Literal, Union

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

# Must match RouteId in frontend/src/lib/routes.ts.
Route = Literal[
    "dashboard", "customers", "invoices", "suppliers", "bills", "receipts", "items", "ledgers", "groups", "saved",
    "setup", "settings", "reports", "agent",
]
ROUTES: tuple[str, ...] = Route.__args__  # type: ignore[attr-defined]

# Every `data-agent-target` the UI exposes. Must match GUIDE_TARGETS in frontend/src/agent/targets.ts.
# The pointer can only point at these, so neither the rules nor the LLM can aim it at arbitrary DOM.
TARGETS: tuple[str, ...] = (
    # bill screen (Invoices / Bills)
    "create-invoice", "bill-type", "customer-select", "supplier-select", "party-select", "location-select", "tax-type",
    "add-item", "product-select", "quantity-input", "rate-input", "add-to-bill", "charges", "payment", "save-invoice",
    "voice-panel",
    # customers / suppliers / items lists and the add / edit form
    "add-customer", "add-supplier", "add-product", "add-record", "master-search", "master-name", "master-save",
    # Udhaar (receipts and payments)
    "receipt-direction", "receipt-party", "receipt-amount", "receipt-mode", "receipt-save",
    # Reports
    "report-kind", "report-period",
    # sidebar links
    *(f"nav-{r}" for r in ROUTES),
)
GuideTarget = Literal[TARGETS]  # type: ignore[valid-type]
# Older target names (and the LLM's likely spellings) mapped onto the catalogue.
TARGET_ALIASES: dict[str, str] = {
    "party": "party-select", "customer": "customer-select", "supplier": "supplier-select", "location": "location-select",
    "tax_type": "tax-type", "add_item": "add-item", "save": "save-invoice", "save_bill": "save-invoice", "bill_type": "bill-type",
    "voice": "voice-panel", "product": "product-select", "quantity": "quantity-input", "qty": "quantity-input",
    "new_invoice": "create-invoice", "new-invoice": "create-invoice", "new_bill": "create-invoice",
}
SearchRoute = Literal["customers", "suppliers", "items", "saved"]


def normalize_target(value: object) -> object:
    if not isinstance(value, str):
        return value
    v = value.strip().lower()
    return TARGET_ALIASES.get(v, TARGET_ALIASES.get(v.replace("-", "_"), v.replace("_", "-")))


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


# ---- Phase 3: navigation and guidance
class Navigate(_Strict):
    type: Literal["navigate"]
    route: Route


class OpenCreateInvoiceForm(_Strict):
    type: Literal["open_create_invoice_form"]
    bill_type: Literal["SALES", "PURCHASE"] = "SALES"


class OpenReport(_Strict):
    type: Literal["open_report"]
    kind: Literal["sales", "purchase"] = "sales"
    period: Literal["this_month", "last_month", "this_fy", "today", "custom"] = "this_month"
    from_: date | None = Field(default=None, alias="from")
    to: date | None = None

    model_config = ConfigDict(extra="forbid", populate_by_name=True)


class Highlight(_Strict):
    type: Literal["highlight"]
    target: GuideTarget
    note: str | None = Field(default=None, max_length=200)

    @field_validator("target", mode="before")
    @classmethod
    def _alias(cls, v: object) -> object:
        return normalize_target(v)


class SearchRecords(_Strict):
    type: Literal["search_records"]
    route: SearchRoute
    query: str = Field(min_length=1, max_length=80)


# ---- Phase 5 (schema ready; the frontend wires these in the next delivery)
class PartyOption(_Strict):
    id: int
    name: str
    city: str | None = None


class SelectParty(_Strict):
    type: Literal["select_party"]
    party_id: int


class ChooseParty(_Strict):
    type: Literal["choose_party"]
    options: list[PartyOption] = Field(min_length=2, max_length=8)


class AddInvoiceItem(_Strict):
    type: Literal["add_invoice_item"]
    product_id: int
    qty: float = Field(gt=0)
    rate: float | None = Field(default=None, ge=0)


class UpdateInvoiceQuantity(_Strict):
    type: Literal["update_invoice_quantity"]
    item_id: str
    qty: float = Field(gt=0)


class FillInvoiceDetails(_Strict):
    type: Literal["fill_invoice_details"]
    location_id: int | None = None
    tax_type: Literal["E", "I", "N"] | None = None
    rate_type: Literal["CASH", "CREDIT"] | None = None
    narration: str | None = Field(default=None, max_length=200)


class SaveInvoice(_Strict):
    type: Literal["save_invoice"]


AgentAction = Annotated[
    Union[
        Navigate, OpenCreateInvoiceForm, OpenReport, Highlight, SearchRecords,
        SelectParty, ChooseParty, AddInvoiceItem, UpdateInvoiceQuantity, FillInvoiceDetails, SaveInvoice,
    ],
    Field(discriminator="type"),
]
# Actions that change business records: never run without explicit confirmation.
CONFIRM_ACTIONS = {"save_invoice"}

Intent = Literal[
    "navigation", "information", "create_invoice", "report", "search", "business_question", "guidance", "guided_workflow", "unknown",
]

# How the frontend decides a step is done. click: the user clicked the target. value: the target's
# data-agent-value changed to something non-empty (a picker was chosen). input: the user typed into it.
# manual: only the Next button moves on (waitForUserAction = false).
Completion = Literal["click", "value", "input", "manual"]


class GuidanceStep(BaseModel):
    """One step of an on-screen walkthrough: the pointer sits on `target` and shows `instruction`."""

    id: str = Field(min_length=1, max_length=40, pattern=r"^[\w-]+$")
    target: GuideTarget
    instruction: str = Field(min_length=1, max_length=200)
    wait_for_user_action: bool = Field(default=True, alias="waitForUserAction")
    completion: Completion | None = None  # None = the target's default (see the frontend catalogue)
    route: Route | None = None  # the page the target lives on, so the pointer can offer to go there

    model_config = ConfigDict(extra="forbid", populate_by_name=True)

    @field_validator("target", mode="before")
    @classmethod
    def _alias(cls, v: object) -> object:
        return normalize_target(v)


class Guidance(BaseModel):
    enabled: bool = True
    workflow: str | None = Field(default=None, max_length=40)
    title: str | None = Field(default=None, max_length=80)
    steps: list[GuidanceStep] = Field(default_factory=list, max_length=12)

    model_config = ConfigDict(extra="forbid")

    @model_validator(mode="after")
    def _check(self) -> "Guidance":
        ids = [s.id for s in self.steps]
        if len(ids) != len(set(ids)):
            raise ValueError("guidance step ids must be unique")
        if self.enabled and not self.steps:
            raise ValueError("enabled guidance needs at least one step")
        return self


class Turn(BaseModel):
    role: Literal["user", "agent"]
    text: str = Field(max_length=2000)


class AgentContext(BaseModel):
    route: str | None = None
    invoice_id: str | None = None
    bill_type: str | None = None
    item_count: int | None = None


class AgentRequest(BaseModel):
    message: str = Field(min_length=1, max_length=500)
    language: Literal["auto", "en", "hi", "mr"] = "auto"
    history: list[Turn] = Field(default_factory=list, max_length=10)
    context: AgentContext = Field(default_factory=AgentContext)


class AgentResponse(BaseModel):
    message: str
    intent: Intent = "unknown"
    actions: list[AgentAction] = Field(default_factory=list)
    requires_confirmation: bool = False
    guidance: Guidance | None = None
    suggestions: list[str] = Field(default_factory=list, max_length=5)
    sources: list[str] = Field(default_factory=list)  # knowledge module ids used
    parser: Literal["rules", "llm", "none"] = "rules"

    model_config = ConfigDict(populate_by_name=True)
