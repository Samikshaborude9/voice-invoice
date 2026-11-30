"""Transliterate Indic scripts to Latin for English-only invoice data."""

import re
import unicodedata

_DEVANAGARI = re.compile(r"[\u0900-\u097F]")

try:
    from indic_transliteration import sanscript
    from indic_transliteration.sanscript import transliterate as _indic_transliterate

    _HAS_INDIC = True
except ImportError:
    _HAS_INDIC = False


def _ascii_fold(text: str) -> str:
    normalized = unicodedata.normalize("NFKD", text)
    return "".join(ch for ch in normalized if not unicodedata.combining(ch))


# Common phonetic spellings after OPTITRANS → readable English invoice labels.
_WORD_POLISH: dict[str, str] = {
    "eksesa": "Access",
    "access": "Access",
    "agrovan": "Agrovan",
    "agrovana": "Agrovan",
    "grovana": "Agrovan",
    "grovan": "Agrovan",
    "agro": "Agro",
    "nexa": "Nexa",
    "vanita": "Vanita",
    "mahadhan": "Mahadhan",
    "ulala": "Ulala",
    "avinasha": "Avinash",
    "avinash": "Avinash",
}


def _polish_transliterated_word(word: str) -> str:
    if not word:
        return word

    lower = word.lower()
    if lower in _WORD_POLISH:
        return _WORD_POLISH[lower]

    if re.match(r"^rsh", lower):
        rest = lower[3:]
        if rest in {"ikesha", "ikesh"}:
            return "Rishikesh"
        return f"Rish{rest.capitalize()}" if rest else "Rish"

    # OPTITRANS uses internal capitals (avinAsha) — fold to one token, not "Avin Asha".
    if lower.endswith("asha") and len(lower) > 5:
        return f"{lower[:-1].capitalize()}"

    return lower.capitalize()


def _polish_transliterated_latin(text: str) -> str:
    if not text:
        return text
    return " ".join(_polish_transliterated_word(word) for word in text.split())


def transliterate_indic_to_latin(text: str) -> str:
    if not text or not _DEVANAGARI.search(text):
        return text

    if _HAS_INDIC:
        try:
            latin = _indic_transliterate(text, sanscript.DEVANAGARI, sanscript.OPTITRANS)
        except Exception:
            latin = text
    else:
        latin = text

    if _DEVANAGARI.search(latin):
        return text.strip()

    latin = latin.replace("~", "").replace("^", "").replace(".", " ")
    latin = _ascii_fold(latin)
    latin = re.sub(r"[^A-Za-z0-9\s'-]", " ", latin)
    latin = re.sub(r"\s+", " ", latin).strip()
    return _polish_transliterated_latin(latin)


def to_invoice_english(text: str) -> str:
    """Normalize any spoken transcript or entity hint to English/Latin for billing."""
    if not text or not text.strip():
        return text

    original = text.strip()
    value = unicodedata.normalize("NFKC", original)
    value = transliterate_indic_to_latin(value)
    value = _ascii_fold(value)
    value = re.sub(r"\s+", " ", value).strip()
    return value or original


def has_indic_transliteration() -> bool:
    return _HAS_INDIC
