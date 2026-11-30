"""Parsing for the SoulAgro-style bill fields: tax type, rate type, payment, bill discount, postage,
narration, round off, returns, and the per-line extras (free qty, scheme, MRP, batch, expiry)."""

from __future__ import annotations

import calendar
import re
from datetime import date

from app.intelligence.rule_parser_pay import parse_payment
from app.intelligence.actions import (
    Action,
    SetBatch,
    SetBillDiscount,
    SetNarration,
    SetPayment,
    SetPostage,
    SetRateType,
    SetRoundOff,
    SetTaxType,
    StartReturn,
)

NUM = r"(\d+(?:\.\d+)?)"
BANK_MODES = ("upi", "gpay", "phonepe", "paytm", "neft", "rtgs", "cheque")
_MONTHS = {
    m.lower(): i
    for i, m in enumerate(
        ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"],
        start=1,
    )
}
_MONTHS.update({k[:3]: v for k, v in list(_MONTHS.items())})
_MONTHS.update({"sept": 9})

_BILL_NO = re.compile(r"\b(sb|pb|sr|pr)\s*/?\s*(\d{2}-\d{2})\s*/?\s*(\d{1,5})\b")


def _num(text: str) -> float:
    n = float(text)
    return int(n) if n == int(n) else n


def _eom(year: int, month: int) -> date:
    return date(year, month, calendar.monthrange(year, month)[1])


def parse_expiry(text: str) -> tuple[date | None, str]:
    """Find an expiry date after the word 'expiry'. Returns (date, text-with-the-phrase-removed)."""
    m = re.search(r"\bexpiry\s+(?:date\s+)?(?:(\d{4})-(\d{1,2})-(\d{1,2})|(\d{1,2})[/-](\d{1,2})[/-](\d{4})|(\d{1,2})[/-](\d{4})|(\d{4})-(\d{1,2})|([a-z]{3,9})\s+(\d{4}))", text)
    if not m:
        return None, text
    g = m.groups()
    try:
        if g[0]:
            found = date(int(g[0]), int(g[1]), int(g[2]))
        elif g[3]:
            found = date(int(g[5]), int(g[4]), int(g[3]))
        elif g[6]:
            found = _eom(int(g[7]), int(g[6]))
        elif g[8]:
            found = _eom(int(g[8]), int(g[9]))
        elif g[10] in _MONTHS:
            found = _eom(int(g[11]), _MONTHS[g[10]])
        else:
            return None, text
    except ValueError:
        return None, text
    return found, (text[: m.start()] + " " + text[m.end() :]).strip()


def extract_item_extras(work: str, bill_type: str) -> tuple[str, dict]:
    """Pull free qty / scheme / MRP / batch / expiry out of a segment. Returns (rest, fields)."""
    fields: dict = {}
    expiry, work = parse_expiry(work)
    if expiry:
        fields["expiry"] = expiry.isoformat()

    m = re.search(rf"\bfree\s+(?:qty\s+|quantity\s+)?{NUM}\b|\b{NUM}\s+free\b", work)
    if m:
        fields["free_qty"] = _num(m.group(1) or m.group(2))
        work = (work[: m.start()] + " " + work[m.end() :]).strip()
    m = re.search(rf"\bscheme\s+{NUM}(?:\s*percent)?\b|\b{NUM}\s*percent\s*scheme\b", work)
    if m:
        fields["scheme"] = _num(m.group(1) or m.group(2))
        work = (work[: m.start()] + " " + work[m.end() :]).strip()
    m = re.search(rf"\bmrp\s+(?:rupaye\s+)?{NUM}\b|\b{NUM}\s*(?:rupaye\s+)?mrp\b", work)
    if m:
        fields["mrp"] = _num(m.group(1) or m.group(2))
        work = (work[: m.start()] + " " + work[m.end() :]).strip()
    if bill_type == "PURCHASE":  # purchases create batches; sales only pick existing ones
        m = re.search(r"\bbatch\s+(?:no\s+|number\s+)?([a-z0-9-]*\d[a-z0-9-]*)\b", work)
        if m:
            fields["batch_no"] = m.group(1).upper()
            work = (work[: m.start()] + " " + work[m.end() :]).strip()
    return work, fields


def parse_header_commands(seg: str, bill_type: str) -> list[Action] | None:
    """Whole-segment commands that are not about one item. None => not one of these."""
    tokens = set(seg.split())

    # --- return against a saved bill ------------------------------------------------------------
    if "return" in tokens:
        m = _BILL_NO.search(seg)
        if m:
            return [StartReturn(bill_number=f"{m.group(1).upper()}/{m.group(2)}/{int(m.group(3)):04d}")]
        m = re.match(r"^(.+?)\s+(?:ka|ki|ke|cha|che)\s+(?:last\s+)?(?:sales\s+|kharid\s+)?(?:bill\s+)?return", seg)
        if m:
            party = re.sub(r"\b(?:customer|supplier|bill|sales|kharid)\b", " ", m.group(1)).strip()
            return [StartReturn(party=party or None)]
        m = re.search(r"\breturn\s+(?:bill\s+)?(?:for\s+|of\s+)?([a-z][a-z ]+)$", seg)
        if m and m.group(1).strip() not in ("karo", "kar", "kara", "bill", "banao"):
            return [StartReturn(party=re.sub(r"\b(?:karo|kar|kara|banao)\b", " ", m.group(1)).strip())]
        return [StartReturn()]

    # --- tax type ------------------------------------------------------------------------------------
    if re.search(r"\binclusive\b", seg):
        return [SetTaxType(tax_type="I")]
    if re.search(r"\bexclusive\b", seg):
        return [SetTaxType(tax_type="E")]
    if re.search(r"\bnotax\b|\b(?:nahi|no|bina|without)\s+gst\b|\bgst\s+(?:nahi|nako)\b", seg):
        return [SetTaxType(tax_type="N")]

    # --- rate type -------------------------------------------------------------------------------------
    m = re.search(r"\b(cash|credit|outlet|mrp)\s+rate\b|\brate\s+type\s+(cash|credit|outlet|mrp)\b", seg)
    if m and not re.search(r"\d", seg):
        return [SetRateType(rate_type=(m.group(1) or m.group(2)).upper())]

    # --- bill-level discount -----------------------------------------------------------------------------
    if re.search(r"\b(?:bill|gross|total)\s+discount\b", seg) and re.search(r"\d", seg):
        m = re.search(rf"{NUM}\s*percent", seg)
        if m:
            return [SetBillDiscount(pct=_num(m.group(1)))]
        m = re.search(NUM, seg)
        return [SetBillDiscount(amount=_num(m.group(1)))]

    # --- postage -----------------------------------------------------------------------------------------------
    if "postage" in tokens:
        if re.search(r"\bhata\b", seg):
            return [SetPostage(amount=0)]
        m = re.search(rf"\bpostage\s+(?:rupaye\s+)?{NUM}\b|{NUM}\s*(?:rupaye\s+)?postage\b", seg)
        if m:
            return [SetPostage(amount=_num(m.group(1) or m.group(2)))]

    # --- narration ------------------------------------------------------------------------------------------------
    m = re.match(r"^(?:narration|note|remarks?)\s+(.+)$", seg)
    if m:
        return [SetNarration(text=m.group(1))]

    # --- round off -------------------------------------------------------------------------------------------------
    if re.search(r"\bround\s*off\b", seg):
        if re.search(r"\b(?:auto|automatic|hata)\b", seg):
            return [SetRoundOff(amount=None)]
        m = re.search(rf"(minus|plus|-)?\s*{NUM}", seg)
        if m:
            return [SetRoundOff(amount=-_num(m.group(2)) if m.group(1) in ("minus", "-") else _num(m.group(2)))]

    # --- sales: choose another batch --------------------------------------------------------------------------------
    if "batch" in tokens and bill_type == "SALES":
        m = re.search(r"\bbatch\s+(?:no\s+|number\s+)?([a-z0-9-]*\d[a-z0-9-]*)\b", seg)
        if m and not m.group(1).isdigit():
            return [SetBatch(batch_no=m.group(1).upper())]
        if re.search(r"\b(?:change|select|choose|badlo)\b", seg):
            return [SetBatch()]

    return parse_payment(seg, tokens)
