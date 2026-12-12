"""Rule parser for master-data commands (fast path, like rule_parser.py, no LLM).

Input is the canonical text from normalizer.normalize(). Output is a list with one master action,
or None when the sentence is not a master command (the billing parser then gets it).

    new customer Ramesh Patil phone 9876543210 city Pune credit limit 20000
    add supplier Sharma Traders gstin 27ABCDE1234F1Z5
    new product Urea 45kg category fertilizer unit bag hsn 31021000 gst 5 sale price 270 purchase price 250 opening stock 100
    add stock location Godown 2
    new category Seeds / new unit bag
    update customer Ramesh phone 9999999999        (edit / modify work too)
    delete customer Ramesh / deactivate product Urea
    opening stock Urea 45kg 50 bag batch B1 expiry 12/2027 location Godown 2
    location Godown 2                              (bill header: take stock from this location)

Billing keeps working: "add urea 2 bag" and "customer rahul" are NOT master commands.
"""

from __future__ import annotations

import re

from app.intelligence.actions import (
    Action,
    MasterAdd,
    MasterDelete,
    MasterStock,
    MasterUpdate,
    SetLocation,
)
from app.intelligence.rule_parser_extra import parse_expiry
from app.intelligence.transliteration import to_invoice_english

ENTITY_WORDS = {
    "customer": "customer", "supplier": "supplier", "vendor": "supplier", "product": "product",
    "location": "location", "godown": "location", "warehouse": "location", "category": "category", "unit": "unit",
    "group": "group", "ledger": "ledger",
}
_ENTITY = "|".join(sorted(ENTITY_WORDS, key=len, reverse=True))

# --- which field a spoken keyword means -----------------------------------------------------------
_FIELD_WORDS = {
    "phone": "phone", "mobile": "phone", "contact": "phone", "whatsapp": "phone",
    "city": "city", "town": "city",
    "address": "address",
    "gstin": "gstin",
    "state": "gst_state_code",
    "limit": "credit_limit", "credit": "credit_limit",
    "balance": "opening_balance", "outstanding": "opening_balance",
    "category": "category",
    "unit": "unit",
    "hsn": "hsn_code",
    "gst": "gst_rate", "tax": "gst_rate",
    "rate": "sale_price", "price": "sale_price", "sale": "sale_price", "sales": "sale_price", "selling": "sale_price",
    "mrp": "sale_price",
    "purchase": "purchase_price", "cost": "purchase_price", "buying": "purchase_price", "kharid": "purchase_price",
    "reorder": "reorder_level", "minimum": "reorder_level", "min": "reorder_level",
    "opening": "opening_qty", "stock": "opening_qty", "quantity": "opening_qty", "qty": "opening_qty",
    "batch": "opening_batch_no",
    "expiry": "opening_expiry",
    "default": "default",
    # account groups + ledgers
    "under": "under_group", "nature": "nature", "group": "group", "gross": "affect_gross_profit",
    "pan": "pan", "bank": "bank_name", "ifsc": "ifsc_code", "upi": "upi_id", "account": "account_no",
}
_NUMERIC = {"phone", "credit_limit", "opening_balance", "gst_rate", "sale_price", "purchase_price", "reorder_level",
            "opening_qty", "hsn_code", "gst_state_code"}
_SKIP_WORDS = {"group", "profit", "rate", "price", "at", "is", "of", "to", "rupaye", "rs", "rupees", "percent", "number", "no", "code", "set", "as",
               "ka", "ki", "ke", "hai", "stock", "qty", "quantity", "a", "an", "the", "level", "amount", "karo", "kara", "kar"}
_FILLERS = {"add", "new", "create", "register", "make", "insert", "named", "called", "naam", "name", "please", "a", "an",
            "the", "naya", "nayi", "karo", "kara", "kar", "banao", "jodo", "joda", "ka", "ki", "ke", "stock", "is", "ko", "to",
            "edit", "update", "modify", "change", "delete", "remove", "deactivate", "disable", "hata", "do", "de", "dena", "close"}
_GSTIN = re.compile(r"^\d{2}[a-z]{5}\d{4}[a-z][1-9a-z]z[0-9a-z]$")
_NUM = re.compile(r"^\d+(?:\.\d+)?$")
_QTY_WORDS = {"nag", "packet", "bag", "bottle", "piece", "pieces", "roll", "pump", "unit", "units", "box", "bori", "pcs", "kg"}

_TRIGGER_ADD = re.compile(rf"\b(?:(?:new|create|register)\s+(?:stock\s+)?(?:account\s+)?|add\s+new\s+(?:stock\s+)?(?:account\s+)?|add\s+(?:stock\s+)?(?:account\s+)?(?=(?:customer|supplier|vendor|product|location|godown|warehouse|category|unit|group|ledger)\b))({_ENTITY})\b")
_TRIGGER_UPDATE = re.compile(rf"\b(?:update|edit|modify)\s+(?:the\s+)?(?:account\s+)?({_ENTITY})\b|\bchange\s+(?:the\s+)?(?:account\s+)?(customer|supplier|vendor|location|godown|warehouse|category|unit|group|ledger)\b")
_TRIGGER_DELETE = re.compile(rf"\b(delete|remove|hata|deactivate|disable|close)\s+(?:the\s+)?(?:account\s+)?({_ENTITY})\b")
_DELETE_TAIL = re.compile(rf"\b({_ENTITY})\s+(.+?)\s+(delete|remove|deactivate|disable|hata)(?:\s+(?:do|de|karo|kar))?\s*$")
_TRIGGER_STOCK = re.compile(r"\b(?:opening\s+stock|stock\s+entry|add\s+stock|stock\s+add|stock\s+jodo)\b")
_LOCATION_SWITCH = re.compile(r"^(?:use\s+|select\s+|set\s+|change\s+)?(?:stock\s+)?(?:location|godown|warehouse)\s+(?:to\s+)?(.+)$")


def schwa_fixes(raw: str) -> dict[str, str]:
    """Hindi/Marathi names transliterate with a trailing 'a' (रमेश -> 'ramesha'). Map them back (-> 'ramesh').

    Only words whose Devanagari spelling ends in a bare consonant lose the 'a'; शर्मा (ends in ा) keeps it.
    """
    fixes: dict[str, str] = {}
    for word in re.split(r"[\s,]+", raw or ""):
        word = word.strip(".?!\"'()")
        if not word or not re.search(r"[ऀ-ॿ]", word):
            continue
        if not ("क" <= word[-1] <= "ह" or word[-1] in "क़ख़ग़ज़ड़ढ़फ़य़"):
            continue
        latin = to_invoice_english(word).lower()
        if len(latin) > 3 and latin.endswith("a"):
            fixes[latin] = latin[:-1]
    return fixes


def _value_tokens(tokens: list[str], i: int, field: str) -> tuple[str | None, int]:
    """Read the value of `field` starting at tokens[i]. Returns (value, next_index)."""
    while i < len(tokens) and tokens[i] in _SKIP_WORDS and not _NUM.match(tokens[i]):
        i += 1
    if i >= len(tokens):
        return None, i
    if field == "affect_gross_profit":
        word = tokens[i]
        return ("Y" if word in ("yes", "y", "haan", "true") else "N" if word in ("no", "n", "nahi", "false") else None), i + 1
    if field in ("phone", "account_no"):
        digits, j = "", i
        while j < len(tokens) and re.fullmatch(r"\+?\d+", tokens[j]) and len(digits) < (18 if field == "account_no" else 12):
            digits += tokens[j].lstrip("+")
            j += 1
        return (digits or None), (j if digits else i)
    if field in _NUMERIC:
        m = _NUM.match(tokens[i])
        return (tokens[i], i + 1) if m else (None, i)
    if field == "gstin":
        return tokens[i].upper(), i + 1
    if field in ("unit", "opening_batch_no", "pan", "ifsc_code", "upi_id"):
        return tokens[i], i + 1
    # text: city / category / address take words up to the next keyword
    j = i
    while j < len(tokens) and not _is_keyword(tokens, j):
        j += 1
    return (" ".join(tokens[i:j]) or None), j


def _is_keyword(tokens: list[str], i: int) -> bool:
    word = tokens[i]
    if word not in _FIELD_WORDS:
        return False
    if word == "account":  # "account no 123456" is a field; "Cash account" is a name
        return i + 1 < len(tokens) and (tokens[i + 1] in ("no", "number") or bool(_NUM.match(tokens[i + 1])))
    # "stock"/"unit"/"rate" etc. are only keywords when something can follow
    return i + 1 < len(tokens) or word in ("default",)


def _extract_fields(tokens: list[str], entity: str) -> tuple[list[str], dict]:
    """Split tokens into (name_tokens, fields). The name runs up to the first keyword."""
    name: list[str] = []
    fields: dict = {}
    i = 0
    while i < len(tokens):
        word = tokens[i]
        if _GSTIN.match(word):
            fields["gstin"] = word.upper()
            i += 1
            continue
        if _is_keyword(tokens, i):
            kind = _FIELD_WORDS[word]
            i += 1
            if word == "opening" and i < len(tokens) and tokens[i] == "balance":
                kind, i = "opening_balance", i + 1
            if kind == "affect_gross_profit" and i < len(tokens) and tokens[i] == "profit":
                i += 1
            if kind == "default":
                nxt = tokens[i] if i < len(tokens) else ""
                if nxt in ("purchase", "kharid"):
                    fields["default_purchase"] = True
                    i += 1
                elif nxt in ("sales", "sale", "bikri"):
                    fields["default_sales"] = True
                    i += 1
                continue
            if kind == "sale_price" and word in ("sale", "sales", "selling") and i < len(tokens) and tokens[i] in ("rate", "price"):
                i += 1
            if kind == "opening_qty" and word == "opening" and i < len(tokens) and tokens[i] == "stock":
                i += 1
            if kind == "credit_limit" and word == "credit" and i < len(tokens) and tokens[i] == "limit":
                i += 1
            value, i = _value_tokens(tokens, i, kind)
            if value is not None:
                fields[kind] = value
            if kind == "opening_balance" and value is not None and i < len(tokens) and tokens[i] in ("dr", "cr", "debit", "credit"):
                fields["dr_cr_type"] = {"debit": "DR", "credit": "CR"}.get(tokens[i], tokens[i].upper())
                i += 1
            continue
        if not fields:
            name.append(word)
        i += 1
    return name, fields


def _clean_name(tokens: list[str], fixes: dict[str, str]) -> str:
    words = [fixes.get(w, w) for w in tokens if w not in _FILLERS]
    return " ".join(words).strip(" ,")


def _typed(fields: dict, fixes: dict[str, str], entity: str = "") -> dict:
    out: dict = {}
    for key, value in fields.items():
        if entity == "ledger" and key == "phone":
            key = "contact"  # a ledger calls the mobile number "contact"
        if isinstance(value, bool):
            out[key] = value
        elif key in ("gst_rate", "sale_price", "purchase_price", "reorder_level", "opening_qty", "credit_limit", "opening_balance"):
            out[key] = float(value)
        elif key in ("city", "category", "address", "under_group", "group", "nature", "bank_name"):
            out[key] = " ".join(fixes.get(w, w) for w in str(value).split())
        else:
            out[key] = value
    return out


def parse_location_switch(text: str) -> SetLocation | None:
    m = _LOCATION_SWITCH.match(text.strip())
    if not m:
        return None
    name = " ".join(w for w in m.group(1).split() if w not in _FILLERS)
    return SetLocation(name=name) if name else None


def parse(text: str, raw: str = "") -> list[Action] | None:
    """Return a one-action list for a master command, else None."""
    text = re.sub(r"\s+", " ", text.lower()).strip()
    if not text:
        return None
    fixes = schwa_fixes(raw)

    # opening stock: "opening stock <product> <qty> [batch ..] [expiry ..] [location ..]"
    if _TRIGGER_STOCK.search(text) and not _TRIGGER_ADD.search(text):
        return _parse_stock(text, fixes)

    m = _TRIGGER_DELETE.search(text)
    if m:
        name = _clean_name(text[m.end():].split(), fixes)
        if name:
            return [MasterDelete(entity=ENTITY_WORDS[m.group(2)], name=name, deactivate=m.group(1) in ("deactivate", "disable", "close"))]
    m = _DELETE_TAIL.search(text)
    if m:
        name = _clean_name(m.group(2).split(), fixes)
        if name:
            return [MasterDelete(entity=ENTITY_WORDS[m.group(1)], name=name, deactivate=m.group(3) in ("deactivate", "disable"))]

    m = _TRIGGER_UPDATE.search(text)
    if m:
        entity = ENTITY_WORDS[m.group(1) or m.group(2)]
        name_tokens, fields = _extract_fields(text[m.end():].split(), entity)
        name = _clean_name(name_tokens, fixes)
        if name and fields:
            return [MasterUpdate(entity=entity, name=name, fields=_typed(fields, fixes, entity))]
        if name and entity in ("category", "unit") and "to" in text:
            pass  # rename is a UI action; voice keeps to field edits

    m = _TRIGGER_ADD.search(text)
    if m:
        entity = ENTITY_WORDS[m.group(1)]
        tail = text[m.end():].split()
        head = [w for w in text[: m.start()].split() if w not in _FILLERS]  # Hindi order: "<name> ... naya customer"
        name_tokens, fields = _extract_fields(tail, entity)
        name = _clean_name(name_tokens, fixes) or _clean_name(head, fixes)
        if name:
            return [MasterAdd(entity=entity, name=name, fields=_typed(fields, fixes, entity))]
    return None


def _parse_stock(text: str, fixes: dict[str, str]) -> list[Action] | None:
    m = _TRIGGER_STOCK.search(text)
    rest = (text[: m.start()] + " " + text[m.end():]).strip()
    expiry, rest = parse_expiry(rest)
    fields: dict = {}
    tokens = rest.split()
    head: list[str] = []
    i = 0
    while i < len(tokens):
        word = tokens[i]
        if word in ("batch", "location", "godown", "warehouse", "rate", "price", "cost") and i + 1 < len(tokens):
            key = {"batch": "batch_no", "rate": "rate", "price": "rate", "cost": "rate"}.get(word, "location")
            j = i + 1
            while j < len(tokens) and tokens[j] in ("rate", "price", "no", "number", "is", "at", "to", "in"):
                j += 1
            if key in ("batch_no", "rate"):
                if j < len(tokens):
                    fields[key] = tokens[j]
                    j += 1
            else:
                k = j
                while k < len(tokens) and tokens[k] not in ("batch", "rate", "price", "cost", "expiry"):
                    k += 1
                fields[key] = " ".join(tokens[j:k])
                j = k
            i = j
            continue
        head.append(word)
        i += 1
    numbers = [k for k, w in enumerate(head) if _NUM.match(w)]
    if not numbers:
        return None
    qty_at = numbers[-1]
    quantity = float(head[qty_at])
    product_tokens = [w for k, w in enumerate(head) if k != qty_at and w not in _QTY_WORDS]
    product = _clean_name(product_tokens, fixes)
    if not product or quantity <= 0:
        return None
    rate = float(fields["rate"]) if fields.get("rate") and _NUM.match(str(fields["rate"])) else None
    return [
        MasterStock(
            product=product, quantity=quantity, batch_no=(fields.get("batch_no") or "").upper() or None,
            expiry=expiry.isoformat() if expiry else None, location=fields.get("location") or None, rate=rate,
        )
    ]
