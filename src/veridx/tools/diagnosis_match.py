"""diagnosis_match(pred, gold): are two disease names the same disease?

Used for scoring before any LLM judge is consulted, which removes most
judge leniency. Order of checks:
  1. normalised string equality
  2. same ORPHA code, or one name is a listed Orphanet synonym of the other
     (handles e.g. Edwards syndrome / Trisomy 18)
  3. high token-set similarity (spelling and word-order variants)
Anything else is "no_match" and is passed to the LLM judge.
"""
from __future__ import annotations

from typing import Literal, Optional

from pydantic import BaseModel

from .orphadata import Orphadata
from .text import norm_name, token_set_similarity


class MatchResult(BaseModel):
    match: bool
    method: Literal["exact", "orpha_code", "orpha_synonym", "token_similarity", "contains",
                    "no_match", "empty"]
    similarity: float = 0.0
    orpha_pred: Optional[str] = None
    orpha_gold: Optional[str] = None


def diagnosis_match(pred: str, gold: str, orpha: Orphadata | None = None,
                    sim_threshold: float = 0.85) -> MatchResult:
    if not pred or not gold:
        return MatchResult(match=False, method="empty")
    np_, ng = norm_name(pred), norm_name(gold)
    if np_ == ng:
        return MatchResult(match=True, method="exact", similarity=1.0)
    sim = token_set_similarity(pred, gold)
    op = og = None
    if orpha is not None:
        op, og = orpha.resolve_code(pred), orpha.resolve_code(gold)
        if op and og and op == og:
            return MatchResult(match=True, method="orpha_code", similarity=sim, orpha_pred=op, orpha_gold=og)
        # the name API is fuzzy, so also compare against the gold entry's own synonyms
        for code, other, other_norm in ((og, pred, np_), (op, gold, ng)):
            entry = orpha.by_code(code, with_phenotypes=False) if code else None
            if entry and any(norm_name(n) == other_norm or token_set_similarity(n, other) >= sim_threshold
                             for n in entry.all_names()):
                return MatchResult(match=True, method="orpha_synonym", similarity=sim,
                                   orpha_pred=op, orpha_gold=og)
    if sim >= sim_threshold:
        return MatchResult(match=True, method="token_similarity", similarity=sim, orpha_pred=op, orpha_gold=og)
    # e.g. gold "Trisomy 18" inside "Trisomy 18 (Edwards syndrome) with ..."
    if len(ng) >= 6 and f" {ng} " in f" {np_} " and len(np_.split()) <= len(ng.split()) + 3:
        return MatchResult(match=True, method="contains", similarity=sim, orpha_pred=op, orpha_gold=og)
    return MatchResult(match=False, method="no_match", similarity=sim, orpha_pred=op, orpha_gold=og)
