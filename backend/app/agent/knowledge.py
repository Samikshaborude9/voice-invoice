"""Application knowledge for the agent: one Markdown file per module in ./knowledge.

Each file starts with a tiny front-matter block (``key: value``; lists are comma separated) and is split
into sections at ``## `` headings. ``retrieve()`` ranks sections with BM25 over words, boosted by the
module's keywords and aliases, so a new module is added by dropping in a new file; no prompt edits.
"""

from __future__ import annotations

import math
import re
from collections import Counter
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path

KNOWLEDGE_DIR = Path(__file__).parent / "knowledge"
_WORD = re.compile(r"[\wऀ-ॿ]+", re.U)
_STOP = {
    "a", "an", "the", "is", "are", "to", "of", "in", "on", "for", "and", "or", "i", "me", "my", "we", "our", "you", "your",
    "how", "do", "does", "can", "what", "where", "which", "show", "take", "open", "go", "please", "it", "this", "that", "with",
    "from", "be", "at", "by", "about", "want", "need", "help", "tell",
}


def tokens(text: str) -> list[str]:
    out = []
    for w in _WORD.findall(text.lower()):
        if w in _STOP:
            continue
        # crude plural folding: invoices -> invoice, bills -> bill (keeps "ss" words such as "business")
        if len(w) > 4 and w.endswith("s") and not w.endswith("ss"):
            w = w[:-1]
        out.append(w)
    return out


@dataclass
class Module:
    id: str
    title: str
    route: str
    keywords: list[str]
    aliases: list[str]
    sections: list["Section"] = field(default_factory=list)

    @property
    def terms(self) -> list[str]:
        return self.keywords + self.aliases


@dataclass
class Section:
    module: Module
    heading: str
    text: str
    toks: list[str] = field(default_factory=list)

    def as_dict(self) -> dict:
        return {"module": self.module.id, "title": self.module.title, "route": self.module.route, "heading": self.heading, "text": self.text}


def _front_matter(raw: str) -> tuple[dict[str, str], str]:
    if not raw.startswith("---"):
        return {}, raw
    _, head, body = raw.split("---", 2)
    meta = {}
    for line in head.strip().splitlines():
        if ":" in line:
            k, v = line.split(":", 1)
            meta[k.strip()] = v.strip()
    return meta, body


def _split(v: str) -> list[str]:
    return [x.strip().lower() for x in v.split(",") if x.strip()]


@lru_cache(maxsize=1)
def load() -> tuple[Module, ...]:
    modules = []
    for path in sorted(KNOWLEDGE_DIR.glob("*.md")):
        meta, body = _front_matter(path.read_text(encoding="utf-8"))
        mod = Module(
            id=meta.get("id", path.stem),
            title=meta.get("title", path.stem),
            route=meta.get("route", ""),
            keywords=_split(meta.get("keywords", "")),
            aliases=_split(meta.get("aliases", "")),
        )
        for chunk in re.split(r"^## ", body, flags=re.M):
            chunk = chunk.strip()
            if not chunk:
                continue
            heading, _, text = chunk.partition("\n")
            sec = Section(mod, heading.strip(), text.strip())
            sec.toks = tokens(f"{mod.title} {heading} {text} {' '.join(mod.terms)}")
            mod.sections.append(sec)
        modules.append(mod)
    return tuple(modules)


def modules() -> tuple[Module, ...]:
    return load()


def module(module_id: str) -> Module | None:
    return next((m for m in load() if m.id == module_id), None)


def module_scores(query: str) -> list[tuple[Module, float]]:
    """How strongly the query names each module (keyword / alias phrase hits; longer phrases count more)."""
    low = f" {query.lower()} "
    q = set(tokens(query))
    out = []
    for m in load():
        score = 0.0
        for term in m.terms:
            if " " in term or not term.isascii():
                if term in low:
                    score += 1.0 + term.count(" ")
            elif term in q or (len(term) > 4 and term + "s" in low):
                score += 1.0
        if score:
            out.append((m, score))
    return sorted(out, key=lambda r: r[1], reverse=True)


def retrieve(query: str, k: int = 4) -> list[Section]:
    """BM25 over all sections, plus a boost for modules the query names."""
    sections = [s for m in load() for s in m.sections]
    if not sections:
        return []
    q = tokens(query)
    if not q:
        return []
    n = len(sections)
    avg = sum(len(s.toks) for s in sections) / n
    df = Counter(t for s in sections for t in set(s.toks))
    boost = {m.id: sc for m, sc in module_scores(query)}
    scored = []
    for s in sections:
        tf = Counter(s.toks)
        score = 0.0
        for t in q:
            if t not in tf:
                continue
            idf = math.log(1 + (n - df[t] + 0.5) / (df[t] + 0.5))
            score += idf * tf[t] * 2.2 / (tf[t] + 1.2 * (0.25 + 0.75 * len(s.toks) / avg))
        score += boost.get(s.module.id, 0) * 1.5
        if score > 0:
            scored.append((score, s))
    scored.sort(key=lambda r: r[0], reverse=True)
    return [s for _, s in scored[:k]]
