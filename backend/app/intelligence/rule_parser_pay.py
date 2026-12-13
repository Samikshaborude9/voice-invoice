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


# ============================================================================ udhaar: receipts and payments
# "Ramesh ne 500 diye" / "Rahul se 1000 mile" / "Ramesh 500 jama"  => money RECEIVED from the party
# "Supplier Patil ko 2000 diye" / "paid 2000 to Patil"             => money PAID to the party
# Patterns are anchored to the whole sentence, so a bill line ("Rahul ko 5 urea diye") never matches.
from app.intelligence.actions import RecordReceipt, ReverseReceipt  # noqa: E402

_DEV_CHAR = re.compile(r"[\u0900-\u097F]")
_MODE_WORDS = {
    "UPI": {"upi", "gpay", "googlepay", "phonepe", "paytm", "online", "यूपीआई", "ऑनलाइन", "ऑनलाईन"},
    "BANK": {"bank", "neft", "rtgs", "imps", "cheque", "check", "chek", "transfer", "बैंक", "बँक", "चेक", "बँकेत", "बँकेने"},
    "CASH": {"cash", "nagad", "naqad", "rokh", "rokha", "rokda", "rokad", "कैश", "कॅश", "नकद", "नगद", "रोख", "रोकड"},
}
_AFTER_MODE = {"se", "me", "mein", "main", "ne", "by", "via", "through", "in", "madhun", "dwara", "mode", "pe", "par", "var",
               "से", "में", "ने", "मधून", "द्वारे", "द्वारा"}
_RC_FILLER = {"rupaye", "rupaya", "rupees", "rupee", "rs", "rupay", "rupye", "रुपये", "रुपए", "रुपया", "₹", "ji", "जी",
              "aaj", "today", "आज", "abhi", "अभी", "ata", "आता"}
_TRAILING = {"kiye", "kiya", "kie", "kia", "kele", "kela", "keli", "किए", "किये", "किया", "केले", "केला", "केली",
             "karo", "kara", "करो", "करा", "kar", "कर", "do", "दो", "dijiye", "दीजिए", "gaye", "gaya", "gayi", "गए", "गये", "गया",
             "hue", "hua", "hui", "हुए", "हुआ", "zale", "jhale", "zala", "jhala", "झाले", "झाला", "hai", "he", "hain", "है", "हैं",
             "aahe", "आहे", "the", "थे", "hote", "होते", "please", "plz"}
_LEADING = {"maine", "mai", "main", "humne", "hum", "मैंने", "हमने", "mi", "मी", "amhi", "आम्ही", "aaj", "आज", "abhi", "अभी"}
_ROLE_WORDS = {"customer": "customer", "grahak": "customer", "ग्राहक": "customer",
               "supplier": "supplier", "vendor": "supplier", "सप्लायर": "supplier", "पुरवठादार": "supplier",
               "party": None, "पार्टी": None}
_GLUED = ("कडून", "पासून", "ने", "ला", "को", "से", "नी")
_GLUED_LATIN = ("kadun", "pasun", "ne", "la", "ko", "se", "ni")  # Devanagari speech comes back romanized: "rahulane"
_BEFORE_MODE = {"by", "via", "through", "in", "pe", "par", "on", "with", "using"}

_GIVER = r"ne|ni|ने|नी|नि"                    # the party gave
_FROM = r"se|kadun|kadoon|pasun|कडून|से|पासून"  # from the party
_TO = r"ko|la|laa|को|ला"                        # to the party
_GIVE = (r"de|diye|diya|diyo|dia|die|di|dile|dila|dili|दिए|दिये|दिया|दी|दे|दिले|दिला|दिली|bheje|bheja|bhej|भेजे|भेजा|"
         r"pathavle|pathavla|pathvle|पाठवले|पाठवला|chukaye|chukaya|चुकाए|चुकाया|lautaye|lautaya|लौटाए|"
         r"payment|bhugtan|भुगतान|पेमेंट")
_GET = (r"mile|mila|mili|milale|milala|milali|मिले|मिला|मिली|मिळाले|मिळाला|मिळाली|liye|liya|li|लिए|लिये|लिया|"
        r"ghetle|ghetla|घेतले|घेतला|aaye|aaya|aye|aya|aale|aala|ale|आए|आये|आया|आले|आला|wasool|vasool|vasul|wasul|वसूल")
_JAMA = r"jama|jamaa|जमा"
_OF = r"(?:(?:ka|ki|ke|che|cha|chi|का|की|के|चे|चा|ची)\s+)?"
_AMT_RC = r"(?P<amt>\d+(?:\.\d+)?)"
_NAME = r"(?P<name>[^\d]+?)"

_RECORD_PATTERNS: list[tuple[re.Pattern[str], str]] = [
    (re.compile(rf"^{_NAME}\s+(?:{_GIVER})\s+{_AMT_RC}\s+{_OF}(?:{_GIVE}|{_JAMA})$"), "received"),
    (re.compile(rf"^{_NAME}\s+(?:{_FROM})\s+{_AMT_RC}\s+(?:{_GET}|{_JAMA})$"), "received"),
    (re.compile(rf"^{_NAME}\s+(?:{_TO})\s+{_AMT_RC}\s+{_OF}(?:{_GIVE})$"), "paid"),
    (re.compile(rf"^{_NAME}\s+{_OF}{_AMT_RC}\s+(?:{_JAMA})$"), "received"),
    # English
    (re.compile(rf"^(?:received|got|collected|recovered)\s+{_AMT_RC}\s+from\s+{_NAME}$"), "received"),
    (re.compile(rf"^{_AMT_RC}\s+(?:received|got|collected)\s+from\s+{_NAME}$"), "received"),
    (re.compile(rf"^{_NAME}\s+(?:paid|gave|deposited)\s+(?:us\s+|me\s+)?{_AMT_RC}$"), "received"),
    (re.compile(rf"^(?:paid|gave|sent|pay)\s+{_AMT_RC}\s+to\s+{_NAME}$"), "paid"),
    (re.compile(rf"^{_AMT_RC}\s+(?:paid|given|sent)\s+to\s+{_NAME}$"), "paid"),
]

_RCPT_WORD = re.compile(r"receipt|reciept|reciet|rasida?|raseed|rasheed|रसीद|रसिद|पावती|pavti|paavti|\bjama\b|जमा|"
                        r"(?:last|pichl\w*|aakhri|akhri|पिछल\S*|शेवट\S*|आखिरी)\s+(?:payment|पेमेंट)", re.I)
_REV_WORD = re.compile(r"cancel|cancle|undo|reverse|revert|delete|remove|hatao|hata\s*do|hatado|\bradd?\b|रद्द|wapas|vapas|"
                       r"वापस|ulta|galat|गलत|kadha|काढा|mitao|मिटाओ|हटाओ|हटा", re.I)
_REV_STRIP = re.compile(r"\b(?:ki|ka|ke|chi|cha|che|wali|vali|last|pichl\w*|aakhri|akhri|the|my|of)\b|की|का|के|ची|चा|चे|"
                        r"वाली|पिछल\S*|शेवट\S*|आखिरी", re.I)


def _mode_and_clean(tokens: list[str]) -> tuple[str, list[str]]:
    mode = "CASH"
    out: list[str] = []
    skip_next = False
    for tok in tokens:
        if skip_next and tok in _AFTER_MODE:
            skip_next = False
            continue
        skip_next = False
        found = next((m for m, words in _MODE_WORDS.items() if tok in words), None)
        if found:
            mode = found if found != "CASH" or mode == "CASH" else mode
            skip_next = True
            if out and out[-1] in _BEFORE_MODE:  # "paid 500 by upi"
                out.pop()
            continue
        if tok in _RC_FILLER:
            continue
        out.append(tok)
    return mode, out


def _split_glued(tokens: list[str], devanagari: bool) -> list[str]:
    """'राहुलने 500 दिए' -> 'राहुल ने 500 दिए' (only the word right before the amount)."""
    for i, tok in enumerate(tokens):
        if re.fullmatch(r"\d+(?:\.\d+)?", tok):
            prev = tokens[i - 1] if i else ""
            suffixes = _GLUED if _DEV_CHAR.search(prev) else (_GLUED_LATIN if devanagari else ())
            if prev and not re.fullmatch(rf"{_GIVER}|{_FROM}|{_TO}", prev):
                for suffix in suffixes:
                    if prev.endswith(suffix) and len(prev) > len(suffix) + 1:
                        return tokens[: i - 1] + [prev[: -len(suffix)], suffix] + tokens[i:]
            break
    return tokens


def _clean_name(name: str) -> tuple[str, str | None] | None:
    words = name.split()
    role = None
    while words and words[0] in _LEADING:
        words = words[1:]
    while words and words[-1] in ("haan", "ji", "जी"):  # "Ramesh ji" (the normalizer reads "ji" as a yes)
        words = words[:-1]
    if words and words[0] in _ROLE_WORDS:
        role = _ROLE_WORDS[words[0]]
        words = words[1:]
    if words and words[-1] in _ROLE_WORDS:  # "Patil supplier ko 2000 diye"
        role = role or _ROLE_WORDS[words[-1]]
        words = words[:-1]
    name = " ".join(words).strip()
    if len(name) < 2 or len(words) > 5 or re.search(r"\d", name):
        return None
    return name, role


def parse_reverse_receipt(raw: str) -> list[ReverseReceipt] | None:
    text = re.sub(r"\s+", " ", (raw or "").strip().lower().rstrip(".?!"))
    rc = _RCPT_WORD.search(text)
    if not rc or not _REV_WORD.search(text):
        return None
    before = _REV_STRIP.sub(" ", text[: rc.start()])
    words = [w for w in before.split() if w not in _LEADING and w not in _RC_FILLER]
    party = " ".join(words).strip()
    return [ReverseReceipt(party=party if len(party) >= 2 and not re.search(r"\d", party) else None)]


def parse_receipt(normalized: str, raw: str = "") -> list[Action] | None:
    """Udhaar commands. Returns None when the sentence is not about receipts / payments."""
    reverse = parse_reverse_receipt(raw or normalized)
    if reverse:
        return reverse
    text = (normalized or "").lower().replace("₹", " ")
    text = re.sub(r"(?<=\d)\s*,\s*(?=\d{2,3}\b)", "", text)  # "5,000" / "5 , 000" / "1,20,000"
    text = re.sub(r"[.?!।]+$", "", text.strip())
    if not re.search(r"\d", text):
        return None
    mode, tokens = _mode_and_clean(_split_glued(text.split(), bool(_DEV_CHAR.search(raw or ""))))
    while tokens and tokens[-1] in _TRAILING:
        tokens = tokens[:-1]
    sentence = " ".join(tokens)
    for pattern, direction in _RECORD_PATTERNS:
        m = pattern.match(sentence)
        if not m:
            continue
        cleaned = _clean_name(m.group("name"))
        amount = float(m.group("amt"))
        if cleaned is None or amount <= 0:
            return None
        name, role = cleaned
        return [RecordReceipt(direction=direction, party=name, amount=amount, mode=mode, role=role)]
    return None
