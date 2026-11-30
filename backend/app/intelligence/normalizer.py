"""Turn raw speech-to-text (Hindi / Marathi / English / mixed, Devanagari or Latin)
into one canonical lowercase Latin command string the rule parser can read.

    "नेक्सा दोन नग, दो सौ रुपये प्रति, 18 प्रतिशत जीएसटी"  ->  "nexa 2 nag , 200 rupaye each , 18 percent gst"
    "Urea ka daha takke discount do"                      ->  "urea ka 10 percent discount"
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass

from app.intelligence.lexicon import (
    DEVANAGARI_COMMANDS,
    DEVANAGARI_DIGITS,
    DEVANAGARI_FRACTIONS,
    DEVANAGARI_HALF_PREFIX,
    DEVANAGARI_MULTIPLIERS,
    DEVANAGARI_NUMBERS,
    DEVANAGARI_PHRASES,
)
from app.intelligence.number_words import fix_stt_number_words, normalize_spoken_numbers
from app.intelligence.transliteration import to_invoice_english

_DEV = re.compile(r"[ऀ-ॿ]")

# ------------------------------------------------------------------ roman spelling variants
_ROMAN_VARIANTS: list[tuple[re.Pattern[str], str]] = [
    (re.compile(p, re.I), r)
    for p, r in [
        (r"₹\s*(\d[\d,]*(?:\.\d+)?)", r"\1 rupaye"),
        (r"\brs\.?\s*(\d[\d,]*(?:\.\d+)?)", r"\1 rupaye"),
        (r"\b(?:rupees?|rupiya|rupaya|rupay|rupaye|rupye|rupaiye|rs|rupayas|rupayat|rupyat)\b\.?", "rupaye"),
        (r"\bg\.?\s*s\.?\s*t\.?\b", "gst"),
        (r"\b(?:jst|gest|jeest|gst\s*tax|tax|taxes|tex)\b", "gst"),
        (r"\b(?:per\s*cent|percentage|pratishat|pratishata|takke|takka|takki|takkya|takyane|taka|takky)\b|%", "percent"),
        (r"\b(?:disc|discount[a-z]*|chhoot|chhut|chut|chute|savalat|savlat|sut|soot|diskaunt|dis count)\b", "discount"),
        (r"\b(?:freight|frate|fright|bhada|bhade|bhara|bhaada|bhaade|kiraya|dhulai|vahatuk|malbhada|maal\s*bhada|hamali)\b", "freight"),
        (r"\b(?:hatao|hataiye|hatana|hatav|hatva|kadhun\s*tak[a]?|kadhun|kadha|kadho|nikalo|nikal\s*do|remove|delete|nikaalo|kaadhun|kaadha|hata)\b", "hata"),
        (r"\b(?:banao|banaiye|banaiye|banav[a]?|banvaa|banva|banaye|banaao|banana|bana|create|make|generate|tayar|taiyar)\b", "banao"),
        (r"\b(?:kharida|kharidi|kharidna|kharedi|kharedy|khareedi|khareed|kharid|kharidle|kharidli|khardi|khareeda|buy|bought|purchases?)\b", "kharid"),
        (r"\b(?:vikri|vikraya|vikree|bikri|bikree|bechna|vechna|sale|sales|selling|sell|sold)\b", "sales"),
        (r"\b(?:bil|bills|invoice|invoices|pavti|receipt)\b", "bill"),
        (r"\b(?:undo|un\s*do|andu|pichla\s+wapas|pichhla\s+wapas|mage\s+ja)\b", "undo"),
        (r"\b(?:pichla|pichhla|pichhle|pichle|mage|maage|magcha|magchi|magche|previous|latest|aakhri|akhri|akhir|shevatcha|shevatchi|shevatche)\b", "last"),
        (r"\b(?:haa|haan|han|yes|yeah|yep|yup|ho|hoy|hoye|haanji|haan\s*ji|ji\s*haan|ji|okay|ok|theek\s*hai|thik\s*hai|barobar|sahi|sahi\s*hai|correct|sure|kar\s*do\s*save|bilkul)\b", "haan"),
        (r"\b(?:nahi|nahin|nai|nako|no|nope|na|naka|nay)\b", "nahi"),
        (r"\b(?:quantity|qty|quantiti|matra|maatra|kitna|kitni|kiti)\b", "quantity"),
        (r"\b(?:nos|no\.?s|numbers?|pcs|pieces?|piece|nag|naag|nagg)\b", "nag"),
        (r"\b(?:packets?|pkts?|pakit|pakeet|pack|packs|packet[a-z]*)\b", "packet"),
        (r"\b(?:bags?|baig|bori|gony|goni|sacks?)\b", "bag"),
        (r"\b(?:kilogram|kilograms|kilo|kilos|kgs)\b", "kg"),
        (r"\b(?:litre|litres|liter|liters|ltr)\b", "l"),
        (r"\b(?:bottles?|botal|batli|batali)\b", "bottle"),
        (r"\b(?:per|prati|pratek|prateyek|pratyeki|har|harek|ekek|a\s+piece|apiece)\b", "each"),
        (r"\b(?:rate|bhav|bhaav|daam|dam|kimmat|kimat|keemat|price)\b", "rate"),
        (r"\b(?:supplier|suppliers|vendor|party)\b", "supplier"),
        (r"\b(?:customer|grahak|grahakache|client)\b", "customer"),
        (r"\b(?:inclusive|including|incl|sahit|samaavisht|samavisht)\b", "inclusive"),
        (r"\b(?:exclusive|excluding|excl)\b", "exclusive"),
        (r"\b(?:udhaar|udhar|udhari|uddhar|baaki|baki|ugahi)\b", "credit"),
        (r"\b(?:nakad|nagad|rokh|rokhi|rok)\b", "cash"),
        (r"\b(?:postage|tapal|dak|daak)\b", "postage"),
        (r"\b(?:muft|mufat|fukat|free)\b", "free"),
        (r"\b(?:expiry|expire|expires|expired|exp|mudat)\b", "expiry"),
        (r"\b(?:return|returns|wapas|vapas|wapsi|vapsi|parat|paratni|raitarn)\b", "return"),
        (r"\b(?:badlo|badla|badal|badalo|badlao)\b", "change"),
        (r"\b(?:and|aur|ani|aani|phir|fir|then|also|tatha|aaniki)\b", "aur"),
        (r"\b(?:confirm|confirmed|finalize|finalise|final|pakka|pakki)\b", "confirm"),
        (r"\b(?:save|saved|saving|jatan|jatn|sev)\b", "save"),
        (r"\b(?:cancel|cancelled|radd|rad)\b", "cancel"),
        (r"\b(?:ke\s+lie|ke\s+liye|ke\s+liyen)\b", "ke liye"),
        (r"\b(?:ke\s+nam|ke\s+naam\s+se|ke\s+naam|ke\s+name|name\s+of|naam\s+se)\b", "ke naam"),
        (r"\b(?:chya|cha|che|chi|ka|ki|ke)\s+(?:naavane|navane|naave|nave|navavar|naavavar|nawane|naavane|navaane)\b", "ke naam"),
        (r"\b(?:pahila|pehla|pehle|pahle|pahili|first|ek\s*number|number\s*one)\b", "pehla"),
        (r"\b(?:dusra|dusre|dusri|doosra|dusara|dusari|second)\b", "dusra"),
        (r"\b(?:teesra|tisra|tisre|tisara|tisari|teesre|third)\b", "teesra"),
        (r"\b(?:chautha|chothaa|chauthaa|fourth)\b", "chautha"),
        (r"\b(?:nexa|nexia|necksa|neksa|next\s*a|nekza|neksaa)\b", "nexa"),
        (r"\b(?:yuriya|yuria|uria|urea|euria)\b", "urea"),
        (r"\b(?:di\s*a\s*p|dee\s*ay\s*pee|dap)\b", "dap"),
        (r"\b(?:banita|wanita|vinita|vaneta|vanitha)\b", "vanita"),
        (r"\b(?:mahadan|mahadhana)\b", "mahadhan"),
    ]
]

# Words where "do" means "give" (Hindi दो / Marathi द्या), not the number 2.
_NOT_TWO_BEFORE = {
    "discount", "freight", "hata", "gst", "percent", "rate", "rupaye", "save", "confirm", "karo", "kar", "kara",
}
_TWO_NEXT = {
    "nag", "packet", "bag", "kg", "l", "bottle", "piece", "rupaye", "percent", "sau", "she", "hazar", "hajar",
    "roll", "pump", "pcs", "each", "unit", "units", "box", "gm", "ml",
}
_TWO_PREV = {"quantity", "batch", "option", "number", "no", "nag", "qty", "pehla", "dusra", "from", "se", "kharid"}

_SEGMENT_PUNCT = re.compile(r"[,;।|]+")

DEV_NUM_TOKEN = "\u0001"  # marker prefix for tokens already converted to numbers


@dataclass(slots=True)
class Normalized:
    raw: str
    text: str  # canonical Latin command text
    lang: str  # detected spoken language: hi | mr | en
    has_devanagari: bool


# ------------------------------------------------------------------ language detection
_MR_ROMAN = {
    "don", "ahe", "aahe", "kara", "kele", "kela", "sathi", "saathi", "takke", "nako", "hoy", "tak", "taka",
    "pahila", "kadhun", "kadun", "banav", "banva", "pachchis", "pachis", "dahaa", "daha", "ashi", "kharedi",
    "aani", "ani", "zhale", "zale", "pahije", "dya", "dyaa", "la", "ch", "cha", "che", "madhe", "nagg",
    "shevatcha", "shevatche", "tyala", "hyala", "vikat", "bhade",
}
_MR_DEV = {
    "दोन", "आहे", "करा", "केले", "साठी", "टक्के", "नको", "होय", "टाका", "काढा", "पहिला", "बनवा", "द्या", "कडून",
    "आणि", "खरेदी", "आणखी", "ला", "चा", "ची", "चे", "मध्ये", "झाले", "पाहिजे", "नऊ", "पाच", "सहा", "दहा", "सेव्ह",
    "टाक", "बनव", "ह्याला", "त्याला", "शंभर", "वाहतूक", "भाडे", "नग",
}
_HI_ROMAN = {
    "karo", "kar", "haan", "nahi", "banao", "hata", "rupaye", "ke", "ki", "ka", "se", "kharida", "dena", "do",
    "aur", "liye", "naam", "hai", "diye", "diya", "dijiye", "chahiye", "wala", "wali", "bhai", "mein", "main",
    "pachaas", "dedh", "dhai", "teen", "paanch", "pehla", "dusra", "wapas", "kijiye", "kijie", "ko", "sab",
}
_HI_DEV = {
    "करो", "हाँ", "हां", "नहीं", "बनाओ", "हटाओ", "रुपये", "के", "की", "का", "से", "खरीदा", "दो", "और", "लिए", "नाम",
    "है", "दिए", "दीजिए", "चाहिए", "वाला", "में", "पचास", "डेढ़", "ढाई", "तीन", "पांच", "पहला", "दूसरा", "वापस",
    "कीजिए", "को", "सब", "बनाइए", "हटा",
}
_EN_WORDS = {
    "the", "bill", "sales", "purchase", "add", "remove", "discount", "quantity", "make", "create", "save", "confirm",
    "yes", "no", "undo", "last", "freight", "rate", "each", "for", "from", "of", "to", "it", "set", "change", "packets",
    "bags", "and", "with", "item", "items", "customer", "supplier", "please", "delete", "price", "per", "tax", "gst",
    "percent", "rupees", "first", "second", "option", "batch",
}


def detect_language_strict(raw: str) -> str | None:
    """Like detect_language but returns None when the text carries no language evidence
    (e.g. just "2" or "1"), so callers can fall back to the previous utterance's language."""
    text = unicodedata.normalize("NFKC", raw or "").lower()
    tokens = re.findall(r"[ऀ-ॿ]+|[a-z]+", text)
    known = _MR_DEV | _MR_ROMAN | _HI_DEV | _HI_ROMAN | _EN_WORDS
    if not any(t in known for t in tokens) and not _DEV.search(text):
        return None
    return detect_language(raw)


def detect_language(raw: str) -> str:
    """Best-effort spoken-language guess from the raw transcript: 'hi' | 'mr' | 'en'."""
    text = unicodedata.normalize("NFKC", raw or "").lower()
    tokens = re.findall(r"[ऀ-ॿ]+|[a-z]+", text)
    if not tokens:
        return "en"
    mr = sum(1 for t in tokens if t in _MR_DEV or t in _MR_ROMAN)
    hi = sum(1 for t in tokens if t in _HI_DEV or t in _HI_ROMAN)
    en = sum(1 for t in tokens if t in _EN_WORDS)
    has_dev = bool(_DEV.search(text))
    if mr > hi and mr >= 1:
        return "mr"
    if hi >= 1 and hi >= mr and hi >= en:
        return "hi"
    if has_dev:
        return "hi"
    if mr >= 1 and mr >= en:
        return "mr"
    return "en"


# ------------------------------------------------------------------ Devanagari pass
def _devanagari_pass(text: str) -> str:
    text = text.translate(DEVANAGARI_DIGITS)
    for pattern, repl in DEVANAGARI_PHRASES:
        text = pattern.sub(repl, text)
    text = text.replace("%", " percent ").replace("₹", " rupaye ")
    text = _SEGMENT_PUNCT.sub(" , ", text)

    raw_tokens = text.split()
    # token: (value, kind)  kind: w=word, n=number-from-word, d=digit, m=multiplier, f=fraction, h=half-prefix
    tokens: list[tuple[str, str]] = []
    for tok in raw_tokens:
        bare = tok.strip(".?!\"'()")
        if not bare:
            continue
        if not _DEV.search(bare):
            kind = "d" if re.fullmatch(r"\d+(?:\.\d+)?", bare) else "w"
            tokens.append((bare, kind))
            continue
        # Marathi compound hundreds: दोनशे / पाचशे / तीनशे
        m = re.fullmatch(r"(\S+?)शे", bare)
        if m and m.group(1) in DEVANAGARI_NUMBERS and bare not in DEVANAGARI_NUMBERS:
            tokens.append((str(DEVANAGARI_NUMBERS[m.group(1)]), "n"))
            tokens.append(("100", "m"))
            continue
        if bare in DEVANAGARI_MULTIPLIERS:
            tokens.append((str(DEVANAGARI_MULTIPLIERS[bare]), "m"))
        elif bare in DEVANAGARI_FRACTIONS:
            tokens.append((str(DEVANAGARI_FRACTIONS[bare]), "f"))
        elif bare in DEVANAGARI_HALF_PREFIX:
            tokens.append(("0.5", "h"))
        elif bare == "दो":
            tokens.append(("do", "w"))  # ambiguous: resolved in Latin pass
        elif bare in DEVANAGARI_NUMBERS:
            tokens.append((str(DEVANAGARI_NUMBERS[bare]), "n"))
        elif bare in DEVANAGARI_COMMANDS:
            tokens.append((DEVANAGARI_COMMANDS[bare], "w"))
        else:
            tokens.append((to_invoice_english(bare).lower(), "w"))

    # combine number words: "2 100" -> 200, "200 50" -> 250, "साडे 3" -> 3.5, "1 1000" -> 1000
    out: list[str] = []
    i = 0
    while i < len(tokens):
        val, kind = tokens[i]
        if kind == "h" and i + 1 < len(tokens) and tokens[i + 1][1] in ("n", "d"):
            out.append(str(float(tokens[i + 1][0]) + 0.5).rstrip("0").rstrip("."))
            i += 2
            continue
        if kind in ("n", "d") and i + 1 < len(tokens) and tokens[i + 1][1] == "m":
            total = float(val) * float(tokens[i + 1][0])
            i += 2
            # trailing smaller number words: "दो सौ पचास" -> 250
            while i < len(tokens) and tokens[i][1] == "n" and float(tokens[i][0]) < 100 and total % 100 == 0:
                total += float(tokens[i][0])
                i += 1
            out.append(str(int(total)))
            continue
        if kind == "m":  # bare "सौ" / "हजार" => 100 / 1000
            out.append(val)
            i += 1
            continue
        out.append(val)
        i += 1
    return " ".join(out)


# ------------------------------------------------------------------ Latin pass
def _resolve_do(tokens: list[str]) -> list[str]:
    """'do' is 2 (Hindi number) or 'give' (दो). Decide from neighbours."""
    result: list[str] = []
    n = len(tokens)
    for idx, tok in enumerate(tokens):
        if tok not in ("do", "doo", "dho"):
            result.append(tok)
            continue
        prev = tokens[idx - 1] if idx > 0 else ""
        nxt = tokens[idx + 1] if idx + 1 < n else ""
        if nxt in _TWO_NEXT or prev in _TWO_PREV:
            result.append("2")
        elif prev in _NOT_TWO_BEFORE or prev in ("hata", "last"):
            continue  # "discount do" / "hata do": drop the giving verb
        elif prev == "" and nxt not in ("", ","):
            result.append("2")  # "do packet nexa"
        elif nxt in ("", ",", "karo", "kar", "banao"):
            continue  # trailing "do" => give
        else:
            result.append("2")
    return result


def normalize(raw: str) -> Normalized:
    original = (raw or "").strip()
    has_dev = bool(_DEV.search(original))
    lang = detect_language(original)
    text = unicodedata.normalize("NFKC", original)
    text = re.sub(r"\s+", " ", text)

    text = text.replace("%", " percent ")
    text = _devanagari_pass(text) if has_dev else _SEGMENT_PUNCT.sub(" , ", text.replace("₹", " ₹"))
    text = text.lower()

    # Latin spelling variants (also fixes STT mis-hearings)
    text = fix_stt_number_words(text)
    for pattern, repl in _ROMAN_VARIANTS:
        text = pattern.sub(repl, text)
    text = re.sub(r"(?<=\d),(?=\d{3}\b)", "", text)  # 1,180 -> 1180 (before comma = segment split)
    text = re.sub(r"\s*,\s*", " , ", text)

    # "sade teen" / "saade 3" => 3.5
    text = re.sub(r"\b(?:sade|saade|sadhe|saadhe|saarhe)\s+(\d+(?:\.\d+)?)\b", lambda m: _plus_half(m.group(1)), text)

    tokens = _resolve_do(text.split())
    text = " ".join(tokens)
    text = normalize_spoken_numbers(text)
    text = re.sub(r"\b(?:sade|saade)\s+(\d+(?:\.\d+)?)\b", lambda m: _plus_half(m.group(1)), text)
    # percent may precede/follow the number: "daha percent" already converted to "10 percent"
    text = re.sub(r"\s+", " ", text).strip(" ,")
    text = re.sub(r"\b(\d+)\s*(?:sau|she|shey)\b", lambda m: str(int(m.group(1)) * 100), text)
    return Normalized(raw=original, text=text, lang=lang, has_devanagari=has_dev)


def _plus_half(num: str) -> str:
    value = float(num) + 0.5
    return str(int(value)) if value == int(value) else str(value)
