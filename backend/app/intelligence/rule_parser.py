"""Rule-based parser for common billing commands (fast path, no LLM).

Input is the canonical text from normalizer.normalize(). One spoken sentence may hold many
commands ("Nexa 2 nag, 200 rupaye each, 18% GST"), so we split into segments and parse each.
A segment with no product refers to the line touched last.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from app.intelligence.rule_parser_extra import extract_item_extras, parse_header_commands
from app.intelligence.actions import (
    Action,
    AddItem,
    CancelBill,
    ClearDiscount,
    No,
    RemoveItem,
    Save,
    SelectOption,
    SetBillType,
    SetFreight,
    SetParty,
    Undo,
    UpdateItem,
    Yes,
)

NUM = r"(\d+(?:\.\d+)?)"
QTY_UNITS = r"(?:nag|packet|bag|bottle|piece|roll|pump|unit|units|box|bori|carton|can|tin|sachet|strip|tube|jar|drum|sack|set|pair|dozen|tray|pcs|pkt|litre|ltr)"
SIZE_UNITS = r"(?:kg|gm|g|ml|l|m|mm)"

STOPWORDS = {
    "ke", "ka", "ki", "ko", "se", "ne", "la", "cha", "che", "chya", "pe", "par", "mein", "me", "madhe", "the", "a",
    "an", "of", "add", "karo", "kar", "kara", "banao", "nag", "each", "rupaye", "percent", "discount", "gst",
    "freight", "hata", "bill", "sales", "kharid", "quantity", "daal", "daalo", "dalo", "tak", "taka", "de", "dena",
    "please", "item", "this", "it", "is", "are", "aur", "jodo", "joda", "set", "change", "chahiye",
    "chahie", "lagao", "laga", "rakho", "rate", "ye", "yeh", "is", "isko", "ise", "isse", "hyala", "iska", "iski",
    "new", "naya", "naam", "liye", "sathi", "for", "to", "from", "haan", "nahi", "last", "sab", "all", "total",
    "amount", "wala", "wali", "wale", "ek", "one", "packet", "bag", "bottle", "piece", "roll", "pump", "unit",
    "units", "box", "bori", "kg", "customer", "supplier", "update", "make", "create", "i", "want", "need", "give", "product",
    "dya", "dyaa", "dijiye", "dijie", "diijiye", "lavla", "lavlo", "on", "par", "pe", "wali", "wala", "chi",
}

_SEG_SPLIT = re.compile(r"\s*,\s*|\s+aur\s+")
_ORDINALS = {"pehla": 1, "dusra": 2, "teesra": 3, "chautha": 4, "paanchva": 5}


@dataclass(slots=True)
class ParseResult:
    actions: list[Action] = field(default_factory=list)
    leftovers: list[str] = field(default_factory=list)  # segments we could not understand


def _num(value: str) -> float:
    number = float(value)
    return int(number) if number == int(number) else number


def _clean_hint(text: str) -> str:
    text = re.sub(r"\bproduct\s+([a-z])\b", r"product_\1", text)  # "product A" is a name, not noise
    words = [w for w in re.split(r"\s+", text.strip()) if w and w not in STOPWORDS]
    return " ".join(words).strip().replace("product_", "product ")


def _size_hint(text: str) -> tuple[str, str | None]:
    """Pull '5kg' / '10 kg' / '500ml' size tokens out of a product hint."""
    match = re.search(rf"\b{NUM}\s*({SIZE_UNITS})\b", text)
    if not match:
        return text, None
    size = f"{match.group(1)}{match.group(2)}"
    return (text[: match.start()] + " " + text[match.end() :]).strip(), size


# ------------------------------------------------------------------ header (bill type + party)
_PARTY_MARKERS = r"(?:ke liye|ke naam|ko|ke|sathi|ka|ki|la|cha|che|ke paas)"
_HEADER_WORDS = ("bill", "banao", "sales", "kharid")


def _party_from_header(seg: str) -> tuple[str | None, str | None, str]:
    """Return (party_hint, role, remainder) for header-style sentences."""
    role = "supplier" if re.search(r"\bkharid\b", seg) else None

    # "<name> ke liye|ke naam|sathi ... sales bill banao"
    m = re.match(rf"^(?:customer |supplier )?(.+?)\s+{_PARTY_MARKERS}\s+(.*\b(?:sales|bill|kharid|banao)\b.*)$", seg)
    if m:
        return m.group(1), role, m.group(2)
    # "sales bill for rahul" / "create purchase bill from sharma traders"
    m = re.search(r"\b(?:for|to|from|of)\s+(?:customer |supplier )?(.+)$", seg)
    if m and re.search(r"\b(?:bill|sales|kharid)\b", seg[: m.start()]):
        return m.group(1), role or ("supplier" if re.search(r"\bfrom\b", seg) else None), seg[: m.start()]
    # "customer rahul" / "supplier sharma traders"
    m = re.search(r"\b(customer|supplier)\s+(.+?)(?:\s+(?:bill|sales|kharid|banao)\b.*)?$", seg)
    if m:
        return m.group(2), m.group(1), seg[: m.start()]
    # "<name> bill banao" with no marker: "rahul sales bill banao"
    m = re.match(r"^(.+?)\s+(?:sales\s+bill|kharid\s+bill|bill)\s*(?:banao|karo)?$", seg)
    if m and not re.search(r"\d", m.group(1)):
        return m.group(1), role, ""
    return None, role, seg


# purchase: "<supplier> se|kadun ... kharid"
_PURCHASE_FROM = re.compile(r"^(?P<name>[a-z][a-z .&'-]*?)\s+(?:se|kadun|kadoon|ke paas se)\s+(?P<rest>.+)$")


# ------------------------------------------------------------------ field extraction
def _take(pattern: str, text: str) -> tuple[re.Match[str] | None, str]:
    m = re.search(pattern, text)
    if not m:
        return None, text
    return m, (text[: m.start()] + " " + text[m.end() :]).strip()


def _parse_segment(seg: str, bill_type: str) -> tuple[list[Action], bool]:
    """Parse one comma-separated segment. Returns (actions, understood)."""
    seg = re.sub(r"\s+", " ", seg).strip()
    if not seg:
        return [], True
    tokens = seg.split()
    tokset = set(tokens)

    # --- control words --------------------------------------------------------------
    if "undo" in tokset:
        return [Undo()], True
    if re.fullmatch(r"(?:haan\s*)+(?:karo|kar|save|confirm)?(?:\s*haan)*", seg) or seg in ("haan karo", "haan save karo"):
        return [Yes(word="yes")], True
    if re.fullmatch(r"(?:nahi\s*)+(?:karo|kar)?", seg):
        return [No()], True
    if re.fullmatch(r"(?:cancel|nahi cancel|cancel karo|cancel kar)", seg) and "bill" not in tokset:
        return [No()], True

    ordinal = _select_option(seg)
    if ordinal:
        return [SelectOption(index=ordinal)], True

    if "cancel" in tokset and "bill" in tokset or ("bill" in tokset and "hata" in tokset and not re.search(r"\d", seg)):
        return [CancelBill()], True
    if re.fullmatch(r"(?:bill |invoice )?(?:save|confirm)(?: bill| karo| kar| it| now| invoice)*", seg) or (
        tokset & {"save", "confirm"} and not re.search(r"\d", seg) and len(tokens) <= 4
    ):
        if "confirm" in tokset and len(tokens) == 1:
            return [Save()], True
        return [Save()], True

    header_actions = parse_header_commands(seg, bill_type)
    if header_actions is not None:
        return header_actions, True

    actions: list[Action] = []
    work = seg

    # --- bill type / party header -----------------------------------------------------
    header_hit = False
    explicit_type: str | None = None
    if re.search(r"\bkharid\b", work):
        explicit_type = "PURCHASE"
    elif re.search(r"\bsales\b", work) and re.search(r"\bbill\b|\bbanao\b", work):
        explicit_type = "SALES"

    purchase_from = _PURCHASE_FROM.match(work) if re.search(r"\bkharid\b", work) and not re.search(r"\bbill\b", work.split(" se ")[0]) else None
    party_hint: str | None = None
    party_role: str | None = None
    if purchase_from and not re.match(r"^\d", purchase_from.group("name")):
        party_hint, party_role, work = purchase_from.group("name"), "supplier", purchase_from.group("rest")
        header_hit = True
    elif any(w in work for w in _HEADER_WORDS) and re.search(r"\b(?:bill|banao)\b", work):
        party_hint, party_role, remainder = _party_from_header(work)
        header_hit = True
        # drop words consumed by the header from the remainder before item parsing
        work = remainder if party_hint else work
        work = re.sub(r"\b(?:sales|bill|banao|kharid|karo|kar|kara)\b", " ", work).strip() if party_hint else work

    if explicit_type:
        actions.append(SetBillType(bill_type=explicit_type))
    if party_hint:
        hint = re.sub(r"\b(?:customer|supplier|bill|sales|kharid|ko|ke|ka|ki|la)\b", " ", party_hint)
        hint = re.sub(r"\s+", " ", hint).strip()
        if hint:
            actions.append(SetParty(name=hint, role=party_role if party_role in ("customer", "supplier") else None))

    if header_hit and not re.search(r"\d|\b(?:freight|gst|discount|hata)\b", work):
        # pure header sentence (possibly just "sales bill banao")
        leftover = _clean_hint(work)
        if not leftover and actions:
            return actions, True
        if not leftover and not actions:
            # "bill banao" alone: no type, no party
            return [], False
        if not actions:
            return [], False

    # --- freight ------------------------------------------------------------------------
    if "freight" in work.split():
        if re.search(r"\bfreight\b.*\bhata\b|\bhata\b.*\bfreight\b", work):
            actions.append(SetFreight(amount=0))
            return actions, True
        m = re.search(rf"\bfreight\s+(?:rupaye\s+)?{NUM}\b|{NUM}\s*(?:rupaye\s+)?freight\b", work)
        if m:
            actions.append(SetFreight(amount=_num(m.group(1) or m.group(2))))
            return actions, True
        return actions, bool(actions)

    work = re.sub(rf"\beach\s+{QTY_UNITS}\b", "each", work)  # "per bag" => "each"
    work, extras = extract_item_extras(work, bill_type)

    # --- discount ---------------------------------------------------------------------------
    clear_discount = bool(re.search(r"\bdiscount\b", work)) and bool(re.search(r"\bhata\b|\b(?:zero|0|nahi)\b\s*$", work))
    discount: float | None = None
    discount_amount: float | None = None
    if not clear_discount and "discount" in work.split():
        m, work2 = _take(rf"{NUM}\s*percent\s*(?:ki|ka|ke|ko|wali|wala|cha|chi)?\s*discount|discount\s*{NUM}\s*percent|discount\s+{NUM}\b(?!\s*rupaye)|{NUM}\s*discount\b(?!\s*rupaye)", work)
        if m:
            discount = _num(next(g for g in m.groups() if g))
            work = work2
        else:
            m, work2 = _take(rf"discount\s+{NUM}\s*rupaye|{NUM}\s*rupaye\s*discount", work)
            if m:
                discount_amount = _num(next(g for g in m.groups() if g))
                work = work2

    # --- gst -----------------------------------------------------------------------------------
    gst: float | None = None
    if "gst" in work.split():
        m, work2 = _take(rf"{NUM}\s*percent\s*gst|gst\s*{NUM}\s*percent|gst\s+{NUM}\b|{NUM}\s*gst\b", work)
        if m:
            gst = _num(next(g for g in m.groups() if g))
            work = work2

    # --- rate ------------------------------------------------------------------------------------
    rate: float | None = None
    m, work2 = _take(rf"{NUM}\s*rupaye(?:\s+(?:each|ka|ke|ki|rate))?|\brate\s+{NUM}(?:\s*rupaye)?|{NUM}\s*rate\b", work)
    if m:
        rate = _num(next(g for g in m.groups() if g))
        work = re.sub(r"\beach\b", " ", work2)
    else:
        work = re.sub(r"\beach\b", " ", work)

    # --- quantity ---------------------------------------------------------------------------------
    quantity: float | None = None
    explicit_quantity = False
    qty_with_unit = False
    m, work2 = _take(rf"\bquantity\s+{NUM}\b|\b{NUM}\s+quantity\b", work)
    if m:
        quantity = _num(next(g for g in m.groups() if g))
        explicit_quantity = True
        work = work2
    else:
        m, work2 = _take(rf"\b{NUM}\s*{QTY_UNITS}\b", work)
        if m:
            quantity = _num(m.group(1))
            qty_with_unit = True
            work = work2

    work, size = _size_hint(work)
    # leftover bare number -> quantity (e.g. "nexa 12", "12 nexa", "nexa 12 karo")
    if quantity is None:
        nums = re.findall(rf"(?<![\w.]){NUM}(?![\w.])", work)
        if len(nums) == 1:
            quantity = _num(nums[0])
            work = re.sub(rf"(?<![\w.]){NUM}(?![\w.])", " ", work, count=1)
    work = re.sub(r"\d+(?:\.\d+)?", " ", work)
    hint = _clean_hint(work)
    if hint in ("last", "item last") or re.fullmatch(r"(?:last\s*)+", hint or ""):
        hint = ""
    wants_last = bool(re.search(r"\blast\b", seg))
    wants_remove = bool(re.search(r"\bhata\b", seg))

    # --- assemble ----------------------------------------------------------------------------------
    if clear_discount:
        hint = _clean_hint(re.sub(r"\b(?:discount|hata)\b", " ", seg))
        actions.append(ClearDiscount(product=hint or None))
        return actions, True

    if wants_remove:
        actions.append(RemoveItem(product=hint or None, line="last" if wants_last or not hint else None))
        return actions, True

    has_modifier = any(v is not None for v in (rate, gst, discount, discount_amount)) or bool(extras)

    if hint and (quantity is not None or has_modifier):
        updating = (
            explicit_quantity
            or (quantity is None and has_modifier)
            or bool(
                re.search(r"\b(?:karo|kar|kara|change|update|set)\b", seg)
                and not re.search(r"\badd\b", seg)
                and quantity is not None
                and not qty_with_unit
                and rate is None
                and gst is None
            )
        )
        if updating:
            actions.append(
                UpdateItem(
                    product=hint, quantity=quantity, rate=rate, gst=gst,
                    discount=discount, discount_amount=discount_amount, **extras,
                )
            )
        else:
            actions.append(AddItem(product=hint, quantity=quantity, rate=rate, gst=gst, discount=discount, size_hint=size, **extras))
        return actions, True

    if hint and not has_modifier and quantity is None:
        # "nexa" / "2 nexa" handled above; a lone word => add one unit (explicit by speaking the product)
        if len(hint.split()) <= 4 and not header_hit:
            actions.append(AddItem(product=hint, quantity=None, size_hint=size))
            return actions, True
        return actions, bool(actions)

    if not hint and (quantity is not None or has_modifier):
        actions.append(
            UpdateItem(
                product=None, line="current", quantity=quantity, rate=rate, gst=gst,
                discount=discount, discount_amount=discount_amount, **extras,
            )
        )
        return actions, True

    return actions, bool(actions)


def _select_option(seg: str) -> int | None:
    if seg in _ORDINALS:
        return _ORDINALS[seg]
    m = re.fullmatch(rf"(?:(?:option|batch|number|no|item)\s+)?(\d{{1,2}})(?:\s*(?:number|wala|nambar|option))?(?:\s+(?:karo|kar|select|chuno|nivda))?", seg)
    if m:
        return int(m.group(1))
    m = re.fullmatch(r"(?:option |batch |number )?(pehla|dusra|teesra|chautha|paanchva)(?: wala| option| batch| number| item)?(?: karo| select)?", seg)
    if m:
        return _ORDINALS[m.group(1)]
    return None


def parse(text: str, bill_type: str = "SALES") -> ParseResult:
    """Parse canonical text (see normalizer.normalize) into structured actions."""
    result = ParseResult()
    for seg in _SEG_SPLIT.split(text):
        seg = seg.strip()
        if not seg:
            continue
        actions, understood = _parse_segment(seg, bill_type)
        if actions:
            result.actions.extend(actions)
        if not understood or not actions:
            result.leftovers.append(seg)
    return result
