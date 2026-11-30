import re
from difflib import SequenceMatcher


def collapse_repeated_chars(value: str) -> str:
    """Collapse consecutive duplicate letters (AAKASH → AKASH)."""
    return re.sub(r"(.)\1+", r"\1", value)


def fuzzy_ratio(left: str, right: str) -> float:
    if not left or not right:
        return 0.0
    return SequenceMatcher(None, left, right).ratio()


def score_token_match(hint: str, token: str) -> float:
    """Score a hint against a single name token using multiple fuzzy strategies."""
    if not hint or not token:
        return 0.0

    hint_norm = hint.upper()
    token_norm = token.upper()
    hint_collapsed = collapse_repeated_chars(hint_norm)
    token_collapsed = collapse_repeated_chars(token_norm)

    scores = [
        fuzzy_ratio(hint_norm, token_norm),
        fuzzy_ratio(hint_collapsed, token_norm),
        fuzzy_ratio(hint_norm, token_collapsed),
        fuzzy_ratio(hint_collapsed, token_collapsed),
    ]

    # Common speech-to-text confusions at word start (Vanita / Wanita / Banita)
    for hint_variant, token_variant in (
        (hint_norm, token_norm),
        (hint_collapsed, token_collapsed),
    ):
        if len(hint_variant) >= 3 and len(token_variant) >= 3:
            if hint_variant[0] in "VWB" and token_variant[0] in "VWB":
                scores.append(fuzzy_ratio("V" + hint_variant[1:], "V" + token_variant[1:]))
            if hint_variant[1:] == token_variant[1:] and hint_variant[0] in "VWB" and token_variant[0] in "VWB":
                scores.append(0.88)

    if token_norm.startswith(hint_norm) or hint_norm.startswith(token_norm):
        scores.append(0.9)
    if hint_collapsed == token_collapsed:
        scores.append(0.98)
    if hint_norm == token_norm:
        scores.append(1.0)

    return max(scores)


def score_name_match(hint: str, full_name: str, *, base_score_fn) -> float:
    """Combine full-name and per-token fuzzy scores."""
    hint_norm = " ".join(hint.upper().split())
    name_norm = " ".join(full_name.upper().split())
    if not hint_norm or not name_norm:
        return 0.0

    scores = [base_score_fn(hint_norm, name_norm)]

    if hint_norm in name_norm:
        scores.append(0.82)

    hint_collapsed = collapse_repeated_chars(hint_norm.replace(" ", ""))
    for token in name_norm.split():
        scores.append(score_token_match(hint_norm, token))
        scores.append(score_token_match(hint_collapsed, token))

    # First name is often what users speak ("Akash" for "AKASH BORHADE")
    first_token = name_norm.split()[0]
    scores.append(score_token_match(hint_norm, first_token))
    scores.append(score_token_match(hint_collapsed, collapse_repeated_chars(first_token)))

    return max(scores)


def significant_product_tokens(product_name: str) -> list[str]:
    """Extract meaningful tokens from ERP product names like '0 0 50 MAHADHAN 1KG'."""
    tokens: list[str] = []
    for token in product_name.upper().split():
        if len(token) < 3:
            continue
        if token.isdigit():
            continue
        if token in {"KG", "GM", "ML", "LT", "PCS"}:
            continue
        tokens.append(token)
    return tokens


def score_product_match(hint: str, product_name: str, *, base_score_fn) -> float:
    hint_clean = " ".join(hint.upper().split())
    if not hint_clean:
        return 0.0

    scores = [score_name_match(hint, product_name, base_score_fn=base_score_fn)]
    hint_collapsed = collapse_repeated_chars(hint_clean.replace(" ", ""))

    for token in significant_product_tokens(product_name):
        scores.append(score_token_match(hint_clean, token))
        scores.append(score_token_match(hint_collapsed, token))
        scores.append(score_token_match(hint_collapsed, collapse_repeated_chars(token)))

    return max(scores)
