"""GST invoice arithmetic (mirrors SoulAgroNexus salesCalculation.ts). Decimal throughout, paise precision.

tax_type:  E = exclusive (rate excludes GST)   I = inclusive (rate includes GST)   N = no tax
"""

from __future__ import annotations

from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from typing import Any

TWO = Decimal("0.01")
ZERO = Decimal("0")


def d(value: Any) -> Decimal:
    return Decimal(str(value if value is not None else 0))


def q2(value: Decimal) -> Decimal:
    return value.quantize(TWO, rounding=ROUND_HALF_UP)


def compute_line(
    quantity: Any,
    rate: Any,
    discount_pct: Any,
    gst_rate: Any,
    *,
    tax_type: str = "E",
    scheme_pct: Any = 0,
    igst: bool = False,
) -> dict[str, Decimal]:
    """One line. `quantity` is the BILLED quantity; free goods are not priced.

    Exclusive:  taxable = qty*rate - discount - scheme ; gst on taxable
    Inclusive:  rate already holds GST, so back it out first (base = qty*rate / (1+gst)) then same maths
    No tax:     gst = 0
    """
    gross = q2(d(quantity) * d(rate))
    tax_rate = d(gst_rate) if tax_type != "N" else ZERO
    if tax_type == "I" and tax_rate:
        gross = q2(gross / (1 + tax_rate / 100))
    discount = q2(gross * d(discount_pct) / 100)
    scheme = q2(gross * d(scheme_pct) / 100)
    taxable = gross - discount - scheme
    gst = q2(taxable * tax_rate / 100)
    if igst:
        cgst = sgst = ZERO
        igst_amt = gst
    else:
        cgst = q2(gst / 2)
        sgst = gst - cgst
        igst_amt = ZERO
    return {
        "gross": gross,
        "discount_amt": discount,
        "scheme_amt": scheme,
        "taxable_amt": taxable,
        "gst_amt": gst,
        "cgst_amt": cgst,
        "sgst_amt": sgst,
        "igst_amt": igst_amt,
        "line_total": taxable + gst,
    }


def compute_totals(
    lines: list[dict[str, Decimal]],
    freight: Any = 0,
    postage: Any = 0,
    gross_bill_discount: Any = 0,
    round_off_manual: Any = None,
) -> dict[str, Decimal]:
    def total(key: str) -> Decimal:
        return sum((ln[key] for ln in lines), ZERO)

    taxable = total("taxable_amt")
    gst = total("gst_amt")
    pre_round = max(
        taxable + gst + q2(d(freight)) + q2(d(postage)) - q2(d(gross_bill_discount)),
        ZERO,
    )
    if round_off_manual is None:
        grand = pre_round.quantize(Decimal("1"), rounding=ROUND_HALF_UP)  # nearest rupee
        round_off = q2(grand - pre_round)
    else:
        round_off = q2(d(round_off_manual))
        grand = pre_round + round_off
    return {
        "subtotal": q2(total("gross")),
        "discount_total": q2(total("discount_amt") + total("scheme_amt")),
        "taxable_total": q2(taxable),
        "gst_total": q2(gst),
        "cgst_total": q2(total("cgst_amt")),
        "sgst_total": q2(total("sgst_amt")),
        "igst_total": q2(total("igst_amt")),
        "round_off": round_off,
        "grand_total": q2(grand),
    }


def financial_year(today: date) -> str:
    """Indian FY (Apr-Mar) as '26-27'."""
    start = today.year if today.month >= 4 else today.year - 1
    return f"{start % 100:02d}-{(start + 1) % 100:02d}"
