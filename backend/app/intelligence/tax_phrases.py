"""Fix STT mishearings for Marathi/Hindi tax phrases (takke → attacks, cha/ka tax)."""

import re

# en-IN STT commonly mishears Marathi तक्के (percent) as "attacks" or "take".
_TAX_STT_FIXES: list[tuple[re.Pattern[str], str]] = [
    (re.compile(r"\bgold\s+attacks?\b", re.I), "tax"),
    (re.compile(r"\bgoals?\s+attacks?\b", re.I), "tax"),
    (re.compile(r"\bgoal\s+attack\b", re.I), "tax"),
    (re.compile(r"\b(\w[\w\s]*?)\s+attacks?\s+(\d+(?:\.\d+)?)\s*%?", re.I), r"\1 tax \2"),
    (re.compile(r"\b(\d+(?:\.\d+)?)\s+ke\s+add\s+karo\b", re.I), r"\1 percent tax"),
    (re.compile(r"\b(\d+(?:\.\d+)?)\s+ke\s+tax\b", re.I), r"\1 tax"),
    (re.compile(r"\b(\d+(?:\.\d+)?)\s+ke\s+karo\b", re.I), r"\1 percent tax"),
    (re.compile(r"\b(\d+(?:\.\d+)?)\s+ke\s+percent\b", re.I), r"\1 percent"),
    (re.compile(r"\bathara\s+takke\s+tax\b", re.I), "18 percent tax"),
    (re.compile(r"\bathra\s+takke\s+tax\b", re.I), "18 percent tax"),
    (re.compile(r"\bdaha\s+takke\s+tax\b", re.I), "10 percent tax"),
    (re.compile(r"\b(\d+(?:\.\d+)?)\s+takke\s+tax\b", re.I), r"\1 percent tax"),
    (re.compile(r"\btakke\s+tax\b", re.I), "percent tax"),
    (re.compile(r"\bpercent\s+tax\b", re.I), "percent tax"),
    (re.compile(r"\btakka\b", re.I), "percent"),
    (re.compile(r"\btakke\b", re.I), "percent"),
    (re.compile(r"\btakki\b", re.I), "percent"),
    (re.compile(r"\btaki\b", re.I), "percent"),
    (re.compile(r"\btakky\b", re.I), "percent"),
    (re.compile(r"\btaka\b", re.I), "percent"),
    (re.compile(r"\b(tax\s+\S+(?:\s+\S+)?)\s+take\b", re.I), r"\1 percent"),
    (re.compile(r"\b(athra|athara|aathra|daha|dha|\d+)\s+take\b", re.I), r"\1 percent"),
    (re.compile(r"\battacks?\b", re.I), "percent"),
    (re.compile(r"\battacking\b", re.I), "percent"),
    (re.compile(r"\bटक्के\b"), "percent"),
    (re.compile(r"\bटक्का\b"), "percent"),
    (re.compile(r"\bathara\b", re.I), "18"),
    (re.compile(r"\baathara\b", re.I), "18"),
    (re.compile(r"\bathra\b", re.I), "18"),
    (re.compile(r"\baathra\b", re.I), "18"),
    (re.compile(r"\batharah\b", re.I), "18"),
    (re.compile(r"\bchhabbis\b", re.I), "26"),
    (re.compile(r"\bchhattis\b", re.I), "36"),
    (re.compile(r"(\d+(?:\.\d+)?)\s*tak\.?$", re.I), r"\1"),
    (re.compile(r"(\d+(?:\.\d+)?)\s+tak\.?$", re.I), r"\1"),
    (re.compile(r"\s+la\s+tax\b", re.I), " tax"),
]

_TAX_PRODUCT_NOISE = re.compile(
    r"\s+(?:cha|ka|che|ki|la|gold|goals?|goal)\s+",
    re.I,
)


def fix_stt_tax_phrases(text: str) -> str:
    if not text:
        return text
    normalized = text
    for pattern, replacement in _TAX_STT_FIXES:
        normalized = pattern.sub(replacement, normalized)
    return re.sub(r"\s+", " ", normalized).strip()


def clean_tax_product_hint(name: str) -> str:
    cleaned = _TAX_PRODUCT_NOISE.sub(" ", f" {name.strip()} ")
    return re.sub(r"\s+", " ", cleaned).strip(" ,.-")
