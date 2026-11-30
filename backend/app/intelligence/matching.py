"""Match spoken product / party names to the catalog (typos, accents, Hindi/Marathi aliases)."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from functools import lru_cache
from typing import Any, Literal

from app.intelligence.fuzzy_matching import fuzzy_ratio, score_name_match, score_token_match
from app.intelligence.transliteration import to_invoice_english

_DEV = re.compile(r"[ऀ-ॿ]")

# Generic words that name a whole category, not one product ("50 bag khad" = 50 bags of some fertilizer)
CATEGORY_WORDS: dict[str, str] = {
    "khad": "Fertilizer", "khat": "Fertilizer", "khaad": "Fertilizer", "fertilizer": "Fertilizer",
    "fertiliser": "Fertilizer", "fertilizers": "Fertilizer", "urvarak": "Fertilizer",
    "dawa": "Pesticide", "dawai": "Pesticide", "davai": "Pesticide", "aushadh": "Pesticide", "pesticide": "Pesticide",
    "pesticides": "Pesticide", "medicine": "Pesticide", "kitaknashak": "Pesticide", "spray": "Pesticide",
    "beej": "Seed", "biyane": "Seed", "biyana": "Seed", "bij": "Seed", "seed": "Seed", "seeds": "Seed",
}

HIGH = 0.80      # confident single match
MARGIN = 0.06    # best must beat the runner-up by this much, else ask
LOW = 0.58       # below this => not found
MAX_OPTIONS = 5


def phonetic_key(text: str) -> str:
    """Crude sound-alike key: Vanita/Wanita/Banita, Rahul/Rahula, Traders/Tredarsa share keys."""
    t = re.sub(r"[^a-z]", "", (text or "").lower())
    if not t:
        return ""
    t = t.replace("ph", "f").replace("ck", "k").replace("q", "k").replace("x", "ks")
    t = t.replace("w", "v").replace("b", "v").replace("z", "j").replace("c", "k")
    t = re.sub(r"[sj]h", "s", t).replace("th", "t").replace("dh", "d").replace("kh", "k").replace("gh", "g")
    first, rest = t[0], re.sub(r"[aeiouyh]", "", t[1:])
    key = first + rest
    return re.sub(r"(.)\1+", r"\1", key)


@lru_cache(maxsize=4096)
def _latin(text: str) -> str:
    text = (text or "").strip()
    if _DEV.search(text):
        text = to_invoice_english(text)
    return re.sub(r"\s+", " ", text.lower()).strip()


def _score_candidate(hint: str, candidate: str) -> float:
    hint, candidate = _latin(hint), _latin(candidate)
    if not hint or not candidate:
        return 0.0
    if hint == candidate:
        return 1.0
    score = score_name_match(hint, candidate, base_score_fn=fuzzy_ratio)
    hk = phonetic_key(hint)
    if hk and hk == phonetic_key(candidate):
        score = max(score, 0.92)
    # token-wise phonetic: "sharma tredarsa" ~ "sharma traders"
    h_tokens, c_tokens = hint.split(), candidate.split()
    if h_tokens and len(h_tokens) == len(c_tokens):
        per_token = [
            max(score_token_match(h, c), 0.9 if phonetic_key(h) and phonetic_key(h) == phonetic_key(c) else 0.0)
            for h, c in zip(h_tokens, c_tokens)
        ]
        score = max(score, sum(per_token) / len(per_token))
    elif len(h_tokens) < len(c_tokens):
        # "rahul" for "Rahul Patil": every spoken token must match some name token
        covered = [
            max(
                max(score_token_match(h, c), 0.9 if phonetic_key(h) and phonetic_key(h) == phonetic_key(c) else 0.0)
                for c in c_tokens
            )
            for h in h_tokens
        ]
        score = max(score, (sum(covered) / len(covered)) * 0.97)
    return min(score, 1.0)


def _names(entity: Any) -> list[str]:
    return [entity.name, *(entity.aliases or [])]


@dataclass(slots=True)
class Match:
    entity: Any
    score: float


@dataclass(slots=True)
class Decision:
    kind: Literal["match", "ambiguous", "suggest", "none"]
    matches: list[Match] = field(default_factory=list)

    @property
    def entity(self) -> Any:
        return self.matches[0].entity if self.matches else None


def _size_key(text: str) -> str:
    return re.sub(r"[^a-z0-9.]", "", text.lower())


def rank_products(products: list[Any], hint: str, size_hint: str | None = None) -> tuple[list[Match], bool]:
    """Return matches (best first) and whether size_hint matched any product name."""
    ranked: list[Match] = []
    hint_clean = _latin(hint)
    for product in products:
        score = max(_score_candidate(hint_clean, name) for name in _names(product))
        ranked.append(Match(product, score))
    ranked.sort(key=lambda m: m.score, reverse=True)

    size_matched = False
    if size_hint and ranked:
        key = _size_key(size_hint)
        top = ranked[0].score
        near = [m for m in ranked if m.score >= top - MARGIN]
        sized = [m for m in near if key in _size_key(m.entity.name)]
        if sized:
            size_matched = True
            for m in sized:
                m.score = m.score + 0.1
            ranked.sort(key=lambda m: m.score, reverse=True)
    return ranked, size_matched


def _natural_key(name: str) -> list:
    """'Nexa 5kg' sorts before 'Nexa 10kg'."""
    return [int(part) if part.isdigit() else part.lower() for part in re.split(r"(\d+)", name)]


def decide(ranked: list[Match]) -> Decision:
    if not ranked or ranked[0].score < LOW:
        return Decision("none")
    best = ranked[0]
    close = [m for m in ranked if m.score >= best.score - MARGIN and m.score >= LOW]
    close.sort(key=lambda m: (-round(m.score, 2), _natural_key(m.entity.name)))
    if best.score >= HIGH:
        if len(close) == 1:
            return Decision("match", [best])
        return Decision("ambiguous", close[:MAX_OPTIONS])
    return Decision("suggest", close[:MAX_OPTIONS] if len(close) > 1 else [best])


def match_product(products: list[Any], hint: str, size_hint: str | None = None) -> tuple[Decision, bool]:
    words = [w for w in _latin(hint).split() if w]
    category = next((CATEGORY_WORDS[w] for w in words if w in CATEGORY_WORDS), None)
    if category and all(w in CATEGORY_WORDS or w in ("ka", "ki", "ke") for w in words):
        in_cat = [Match(p, 0.8) for p in products if p.category == category]
        if in_cat:
            return Decision("ambiguous", in_cat[:MAX_OPTIONS]), False
    without_sizes = re.sub(r"\d+(?:\.\d+)?\s*(?:kg|gm|g|ml|l|m)\b", "", _latin(hint))
    if not re.search(r"[a-zऀ-ॿ]", without_sizes):
        return Decision("none"), False  # only a size/number was spoken, no product word
    ranked, size_matched = rank_products(products, hint, size_hint)
    return decide(ranked), size_matched


def match_party(parties: list[Any], hint: str) -> Decision:
    hint_clean = _latin(hint)
    ranked = [Match(p, max(_score_candidate(hint_clean, n) for n in _names(p))) for p in parties]
    ranked.sort(key=lambda m: m.score, reverse=True)
    return decide(ranked)


def match_option_by_text(options: list[dict], text: str) -> int | None:
    """When the user answers a question by saying the name ('Nexa 10kg'), find which option they meant."""
    text_l = _latin(text)
    if not text_l:
        return None
    scored = [(i + 1, _score_candidate(text_l, opt["label"])) for i, opt in enumerate(options)]
    scored.sort(key=lambda x: x[1], reverse=True)
    if scored and scored[0][1] >= 0.82 and (len(scored) == 1 or scored[0][1] - scored[1][1] >= 0.05):
        return scored[0][0]
    return None
