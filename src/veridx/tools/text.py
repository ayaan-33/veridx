"""Shared text normalisation for matching disease names and searching cases."""
from __future__ import annotations

import re
import unicodedata

STOPWORDS = {
    "a", "an", "the", "of", "and", "or", "in", "on", "with", "without", "to", "for", "by",
    "is", "was", "were", "are", "be", "been", "has", "had", "have", "that", "this", "at",
    "as", "from", "patient", "patients", "no", "not", "which", "who", "her", "his", "she",
    "he", "it", "its", "their", "also", "there", "after", "before", "during",
}
# words that do not change which disease is meant
_FILLER = {"syndrome", "disease", "disorder", "type", "the", "of", "and", "with"}
_ROMAN = {"i": "1", "ii": "2", "iii": "3", "iv": "4", "v": "5", "vi": "6", "vii": "7"}


def strip_accents(s: str) -> str:
    return "".join(ch for ch in unicodedata.normalize("NFKD", s) if not unicodedata.combining(ch))


def norm_name(name: str) -> str:
    s = strip_accents(name or "").lower()
    s = re.sub(r"^obsolete:\s*", "", s)
    s = re.sub(r"\(.*?\)", " ", s)              # drop parenthetical acronyms
    s = s.replace("'s", "").replace("’s", "")
    s = re.sub(r"[^a-z0-9]+", " ", s)
    toks = [_ROMAN.get(t, t) for t in s.split()]
    return " ".join(toks)


def name_tokens(name: str) -> set[str]:
    return {t for t in norm_name(name).split() if t not in _FILLER}


def token_set_similarity(a: str, b: str) -> float:
    ta, tb = name_tokens(a), name_tokens(b)
    if not ta or not tb:
        return 0.0
    return len(ta & tb) / len(ta | tb)


def tokenize(text: str) -> list[str]:
    toks = re.findall(r"[a-z0-9]+(?:\.[0-9]+)?", strip_accents(text).lower())
    out = []
    for t in toks:
        if t in STOPWORDS or len(t) < 2:
            continue
        if len(t) > 4 and t.endswith("s") and not t.endswith("ss"):
            t = t[:-1]  # crude plural folding
        out.append(t)
    return out
