"""Planted-error test set for Gap 3 (claim-level grounding).

We take claims that the claim extractor produced on real runs, inject known
errors into some of them (changed number, swapped sex or side, invented
finding) and keep the rest unchanged. The evidence checker then has to flag
exactly the planted claims. A single "holistic" verifier call is the
comparison point (hypothesis H3).
"""
from __future__ import annotations

import json
import random
import re
from pathlib import Path

from pydantic import BaseModel

from .. import config
from ..agents import AgentError, call_json, check_claims
from ..data import load_cases
from ..llm import LLMClient
from ..llm.client import ProviderUnavailable
from ..pipeline.runner import load_runs
from ..schemas import Claim, Proposal
from ..tools import Orphadata
from . import metrics as M

def planted_path(mock: bool):
    return config.DATA_DIR / "planted" / f"{'mock' if mock else 'live'}_planted_v1.jsonl"

_SWAPS = [("female", "male"), ("woman", "man"), ("girl", "boy"), ("left", "right"),
          ("bilateral", "unilateral"), ("increased", "decreased"), ("elevated", "low"),
          ("positive", "negative"), ("present", "absent")]
_FABRICATED = ["a history of splenectomy", "bilateral sensorineural hearing loss", "a positive ANCA test",
               "markedly elevated serum ammonia", "a third-degree heart block on ECG",
               "a family history of early-onset dementia", "unilateral optic disc swelling"]


def _perturb(text: str, rng: random.Random) -> tuple[str, str] | None:
    nums = list(re.finditer(r"\b\d+(?:\.\d+)?\b", text))
    options = []
    if nums:
        options.append("number")
    low = text.lower()
    if any(re.search(rf"\b({a}|{b})\b", low) for a, b in _SWAPS):
        options.append("swap")
    options.append("fabricate")
    kind = rng.choice(options)
    if kind == "number":
        m = rng.choice(nums)
        v = float(m.group())
        new = v * rng.choice([2, 3, 0.25]) + (7 if v == 0 else 0)
        new_s = str(int(new)) if new.is_integer() else f"{new:.1f}"
        return text[:m.start()] + new_s + text[m.end():], "number"
    if kind == "swap":
        for a, b in _SWAPS:
            for x, y in ((a, b), (b, a)):
                pat = re.compile(rf"\b{x}\b", re.I)
                if pat.search(text):
                    return pat.sub(y, text, count=1), "swap"
    return f"The patient has {rng.choice(_FABRICATED)}.", "fabricate"


def build_planted(source_system: str = "veridx", mock: bool = False, n_records: int = 100,
                  per_record: int = 2, seed: int = 7) -> Path:
    rng = random.Random(seed)
    recs = []
    for stage in ("initial", "follow_up"):
        recs += [r for r in load_runs(source_system, stage, mock) if r.detail.get("claims")]
    if not recs:
        raise RuntimeError(f"no {source_system} runs with claims found; run the system first")
    rng.shuffle(recs)
    path = planted_path(mock)
    path.parent.mkdir(parents=True, exist_ok=True)
    n = 0
    with open(path, "w", encoding="utf-8") as f:
        for r in recs[:n_records]:
            claims = [Claim(**c) for c in r.detail["claims"]]
            eligible = [c for c in claims if c.kind in ("finding", "test_result", "history")]
            chosen = {c.claim_id for c in rng.sample(eligible, min(per_record, len(eligible)))}
            items = []
            for c in claims:
                if c.claim_id in chosen and (p := _perturb(c.text, rng)):
                    items.append({"claim_id": c.claim_id, "text": p[0], "kind": c.kind,
                                  "planted": True, "perturbation": p[1], "original": c.text})
                else:
                    items.append({"claim_id": c.claim_id, "text": c.text, "kind": c.kind, "planted": False})
            f.write(json.dumps({"case_id": r.case_id, "stage": r.stage, "diagnosis": r.prediction,
                                "claims": items}) + "\n")
            n += 1
    print(f"wrote {n} rationales to {path}")
    return path


_HOLISTIC = """Below is a patient case and a list of claims made in a diagnostic rationale.
Some claims may be wrong about this patient. Return the ids of claims that are NOT correct for this
patient (contradicted by, or absent from, the case). JSON only: {"wrong_claim_ids": [<ids>]}"""


class _Wrong(BaseModel):
    wrong_claim_ids: list[int] = []


def evaluate_planted(client: LLMClient, limit: int | None = None) -> dict:
    """Compare claim-level checking (VeriDx evidence checker) with one holistic call."""
    cases = {c.case_id: c for c in load_cases()}
    orpha = Orphadata(offline=client.mock)
    rows = [json.loads(l) for l in planted_path(client.mock).read_text().splitlines() if l.strip()]
    rows = rows[:limit] if limit else rows
    truth, pred_claim, pred_holistic = [], [], []
    for row in rows:
        case = cases[row["case_id"]]
        text = case.text(row["stage"])
        claims = [Claim(claim_id=c["claim_id"], text=c["text"], kind=c["kind"]) for c in row["claims"]]
        prop = Proposal(most_likely_diagnosis=row["diagnosis"] or "unknown")
        try:
            checks = {c.claim_id: c.label for c in check_claims(client, claims, text, prop, orpha)}
        except (AgentError, ProviderUnavailable):
            continue
        listing = "\n".join(f"[{c.claim_id}] {c.text}" for c in claims)
        try:
            hol, _ = call_json(client, "evidence_checker",
                               [{"role": "system", "content": _HOLISTIC},
                                {"role": "user", "content": f"CASE:\n{text}\n\nCLAIMS:\n{listing}"}],
                               task="holistic", schema=_Wrong)
            wrong = set(hol.wrong_claim_ids)
        except (AgentError, ProviderUnavailable):
            wrong = set()
        for c in row["claims"]:
            truth.append(c["planted"])
            pred_claim.append(checks.get(c["claim_id"], "NOT_FOUND") != "SUPPORTED")
            pred_holistic.append(c["claim_id"] in wrong)
    res = {"n_rationales": len(rows), "n_claims": len(truth), "n_planted": int(sum(truth)),
           "claim_level": M.prf(pred_claim, truth), "holistic": M.prf(pred_holistic, truth)}
    out = config.RESULTS_DIR / "eval" / ("mock" if client.mock else "live") / "planted_errors.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(res, indent=1))
    print(json.dumps(res, indent=1))
    return res
