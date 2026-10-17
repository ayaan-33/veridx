"""orphadata_lookup(name): resolve a disease name to Orphanet (ORPHA code,
preferred term, synonyms, phenotypes) using the free Orphadata API (CC-BY-4.0).

The API's name endpoint is fuzzy and can return an unrelated disorder for an
unknown name, so every hit is accepted only if the returned preferred term or
one of its synonyms actually matches the query. A local index of all
preferred terms (downloaded once) is checked first, and every answer is cached
on disk so repeated runs make no network calls.
"""
from __future__ import annotations

import json
import threading
from pathlib import Path
from typing import Optional
from urllib.parse import quote

import requests
from pydantic import BaseModel, Field

from .. import config
from .text import norm_name, token_set_similarity

API = "https://api.orphadata.com"
ACCEPT_SIM = 0.85


class OrphaEntry(BaseModel):
    orpha: str
    name: str
    synonyms: list[str] = Field(default_factory=list)
    definition: str = ""
    phenotypes: list[str] = Field(default_factory=list)   # HPO terms (most frequent first)

    def all_names(self) -> list[str]:
        return [self.name, *self.synonyms]

    def brief(self, n_pheno: int = 15) -> dict:
        return {"orpha": self.orpha, "name": self.name, "synonyms": self.synonyms[:6],
                "definition": self.definition[:400], "phenotypes": self.phenotypes[:n_pheno]}


class Orphadata:
    def __init__(self, offline: bool = False, cache_path: Path | None = None):
        self.offline = offline
        self.cache_path = cache_path or (config.CACHE_DIR / "orphadata_cache.json")
        self._lock = threading.Lock()
        self._cache: dict = {}
        if self.cache_path.exists():
            self._cache = json.loads(self.cache_path.read_text())
        self._index: dict[str, str] = {}
        if config.ORPHA_INDEX_PATH.exists():
            for row in json.loads(config.ORPHA_INDEX_PATH.read_text()):
                self._index.setdefault(norm_name(row["name"]), row["orpha"])
        self._index_names = {v: k for k, v in self._index.items()}

    # ---------------------------------------------------------------- cache
    def _save(self) -> None:
        self.cache_path.parent.mkdir(parents=True, exist_ok=True)
        self.cache_path.write_text(json.dumps(self._cache, ensure_ascii=False))

    def _get(self, path: str) -> Optional[dict]:
        if path in self._cache:
            return self._cache[path]
        if self.offline:
            return None
        try:
            r = requests.get(API + path, timeout=30)
            data = r.json().get("data", {}).get("results") if r.status_code == 200 else None
        except (requests.RequestException, ValueError):
            return None  # network problems are not cached, so they are retried later
        with self._lock:
            self._cache[path] = data
            self._save()
        return data

    # ----------------------------------------------------------------- API
    def by_code(self, orpha: str, with_phenotypes: bool = True) -> Optional[OrphaEntry]:
        info = self._get(f"/rd-cross-referencing/orphacodes/{orpha}?lang=en")
        if not isinstance(info, dict):
            return None
        definition = ""
        for s in info.get("SummaryInformation") or []:
            definition = (s or {}).get("Definition") or definition
        entry = OrphaEntry(orpha=str(info.get("ORPHAcode", orpha)), name=info.get("Preferred term", ""),
                           synonyms=list(info.get("Synonym") or []),
                           definition=(definition or "").replace("&nbsp;", " "))
        if with_phenotypes:
            ph = self._get(f"/rd-phenotypes/orphacodes/{orpha}?lang=en")
            assoc = ((ph or {}).get("Disorder") or {}).get("HPODisorderAssociation") or []
            order = {"Obligate": 0, "Very frequent": 1, "Frequent": 2, "Occasional": 3, "Very rare": 4}
            assoc.sort(key=lambda a: order.get((a.get("HPOFrequency") or "").split(" (")[0], 9))
            entry.phenotypes = [a["HPO"]["HPOTerm"] for a in assoc if a.get("HPO")]
        return entry

    def resolve_code(self, name: str) -> Optional[str]:
        """Name -> ORPHA code, or None if we are not confident."""
        key = norm_name(name)
        if not key:
            return None
        if key in self._index:
            return self._index[key]
        hit = self._get(f"/rd-cross-referencing/orphacodes/names/{quote(name.strip())}?lang=en")
        if isinstance(hit, dict) and hit.get("ORPHAcode"):
            names = [hit.get("Preferred term", ""), *(hit.get("Synonym") or [])]
            if any(norm_name(n) == key or token_set_similarity(n, name) >= ACCEPT_SIM for n in names):
                return str(hit["ORPHAcode"])
        # last resort: best fuzzy match in the local index
        best, best_sim = None, 0.0
        for idx_name, code in self._index.items():
            sim = token_set_similarity(idx_name, name)
            if sim > best_sim:
                best, best_sim = code, sim
        return best if best_sim >= ACCEPT_SIM else None

    def lookup(self, name: str, with_phenotypes: bool = True) -> Optional[OrphaEntry]:
        code = self.resolve_code(name)
        if code is None:
            return None
        entry = self.by_code(code, with_phenotypes=with_phenotypes)
        if entry is None and code in self._index_names:   # offline: index only
            entry = OrphaEntry(orpha=code, name=self._index_names[code])
        return entry

    def tool_call(self, name: str) -> dict:
        """The JSON payload returned to an agent that calls orphadata_lookup."""
        entry = self.lookup(name)
        if entry is None:
            return {"found": False, "query": name}
        return {"found": True, **entry.brief()}
