"""case_search(query, case_text): find the case sentences that best match a claim.

A small BM25 over the sentences of one case. It is used by the evidence
checker to decide whether a reasoning claim is grounded in the record.
"""
from __future__ import annotations

import math
import re
from collections import Counter

from pydantic import BaseModel

from .text import tokenize


class SearchHit(BaseModel):
    sentence: str
    score: float
    section: str = ""


def split_sentences(case_text: str) -> list[tuple[str, str]]:
    """Return (section, sentence) pairs. Sections are the 'Label:' prefixes."""
    out = []
    for line in case_text.splitlines():
        section, body = "", line
        m = re.match(r"^([A-Z][A-Za-z ]{2,40}):\s*(.*)$", line)
        if m:
            section, body = m.group(1), m.group(2)
        for s in re.split(r"(?<=[.;!?])\s+(?=[A-Z0-9(])", body):
            s = s.strip()
            if len(s) > 3:
                out.append((section, s))
    return out


def case_search(query: str, case_text: str, k: int = 3, k1: float = 1.4, b: float = 0.75) -> list[SearchHit]:
    sents = split_sentences(case_text)
    if not sents:
        return []
    docs = [tokenize(s) for _, s in sents]
    avgdl = sum(map(len, docs)) / len(docs) or 1.0
    df = Counter(t for d in docs for t in set(d))
    n = len(docs)
    q = tokenize(query)
    scored = []
    for (section, sent), d in zip(sents, docs):
        tf = Counter(d)
        score = 0.0
        for t in set(q):
            if t not in tf:
                continue
            idf = math.log(1 + (n - df[t] + 0.5) / (df[t] + 0.5))
            score += idf * tf[t] * (k1 + 1) / (tf[t] + k1 * (1 - b + b * len(d) / avgdl))
        if score > 0:
            scored.append(SearchHit(sentence=sent, score=round(score, 3), section=section))
    scored.sort(key=lambda h: h.score, reverse=True)
    return scored[:k]
