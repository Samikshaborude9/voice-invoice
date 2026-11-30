"""Payment phrases: "cash 500 bank 300 baki udhaar", "udhaar", "bank upi 300"."""

from __future__ import annotations

import re

from app.intelligence.actions import Action, SetPayment

NUM = r"(\d+(?:\.\d+)?)"
BANK_MODES = ("upi", "gpay", "phonepe", "paytm", "neft", "rtgs", "cheque")
_PAY_WORDS = {"cash", "bank", "credit", *BANK_MODES}
_FILLER = {"rupaye", "each", "karo", "kar", "kara", "de", "do", "payment", "paid", "mode", "by", "from", "aur", "baki", "only", "me", "mein"}
_BANK = r"(?:bank|upi|gpay|phonepe|paytm|neft|rtgs|cheque)"


def _num(text: str) -> float:
    n = float(text)
    return int(n) if n == int(n) else n


def parse_payment(seg: str, tokens: set[str]) -> list[Action] | None:
    if not tokens & _PAY_WORDS or re.search(r"\brate\b", seg):
        return None
    leftover = [t for t in seg.split() if t not in _PAY_WORDS and t not in _FILLER and not re.fullmatch(NUM, t)]
    if leftover:  # real words remain (a product / party name): this is not a payment sentence
        return None

    cash = bank = None
    rest = seg
    m = re.search(rf"\bcash\s+(?:rupaye\s+)?{NUM}\b|\b{NUM}\s*(?:rupaye\s+)?cash\b", rest)
    if m:
        cash = _num(m.group(1) or m.group(2))
        rest = (rest[: m.start()] + " " + rest[m.end() :]).strip()  # so "500" is not read as the bank amount
    m = re.search(rf"\b{_BANK}\s+(?:{_BANK}\s+)?(?:rupaye\s+)?{NUM}\b|\b{NUM}\s*(?:rupaye\s+)?{_BANK}\b", rest)
    if m:
        bank = _num(m.group(1) or m.group(2))
    mode_word = next((w for w in BANK_MODES if w in tokens), None)
    # an amount alone ("cash 1000") does not force cash mode: the engine decides by comparing it with the total
    mode = "CREDIT" if "credit" in tokens else ("CASH" if cash is None and bank is None and "cash" in tokens else None)
    if cash is None and bank is None and mode is None:
        return None
    return [SetPayment(mode=mode, cash=cash, bank=bank, bank_mode=(mode_word.upper() if mode_word else ("BANK" if bank is not None else None)))]
