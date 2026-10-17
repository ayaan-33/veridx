"""Aggregator (Gap 2): combine independent verdicts + claim checks into one
score, calibrate it, and decide ACCEPT / REPROPOSE / ESCALATE. No LLM here."""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np

from ..schemas import ClaimCheck, Decision, Verdict


def raw_score(verdicts: list[Verdict], checks: list[ClaimCheck], weights: dict) -> float:
    """Raw confidence in [0, 1] that the proposal is correct.

    verdict part: mean of each verifier's P(correct), where an UNSURE verdict is
    pulled toward 0.5 and a REFUTE caps the probability at 0.5.
    claim part:   share of claims SUPPORTED by the record.
    penalty:      share of claims CONTRADICTED by the record.
    """
    if verdicts:
        ps = []
        for v in verdicts:
            p = v.confidence
            if v.verdict == "REFUTE":
                p = min(p, 0.5)
            elif v.verdict == "UNSURE":
                p = 0.5 * p + 0.25
            ps.append(p)
        verdict_part = float(np.mean(ps))
    else:
        verdict_part = 0.0
    if checks:
        support = sum(c.label == "SUPPORTED" for c in checks) / len(checks)
        contra = sum(c.label == "CONTRADICTED" for c in checks) / len(checks)
    else:
        support, contra = 0.5, 0.0
    wv, wc, wp = weights["verdict"], weights["claim_support"], weights["contradiction_penalty"]
    score = (wv * verdict_part + wc * support) / (wv + wc) - wp * contra
    return float(min(max(score, 0.0), 1.0))


class Calibrator:
    """Isotonic regression from raw score to P(correct), fitted on the dev split.
    Stored as breakpoints so it loads without scikit-learn pickles."""

    def __init__(self, xs: list[float] | None = None, ys: list[float] | None = None):
        self.xs, self.ys = xs, ys

    @property
    def fitted(self) -> bool:
        return bool(self.xs)

    def fit(self, scores: list[float], correct: list[int]) -> "Calibrator":
        from sklearn.isotonic import IsotonicRegression
        iso = IsotonicRegression(y_min=0.0, y_max=1.0, out_of_bounds="clip").fit(scores, correct)
        self.xs = [float(x) for x in iso.X_thresholds_]
        self.ys = [float(y) for y in iso.y_thresholds_]
        return self

    def __call__(self, score: float) -> float:
        if not self.fitted:
            return score
        return float(np.interp(score, self.xs, self.ys))

    def save(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps({"xs": self.xs, "ys": self.ys}))

    @classmethod
    def load(cls, path: Path) -> "Calibrator":
        if not path.exists():
            return cls()
        d = json.loads(path.read_text())
        return cls(d["xs"], d["ys"])


def decide(confidence: float, verdicts: list[Verdict], loops: int, *, tau_accept: float,
           max_loops: int) -> Decision:
    if confidence >= tau_accept:
        return "ACCEPT"
    has_alternative = any(v.verdict == "REFUTE" and v.alternative_diagnosis for v in verdicts)
    if has_alternative and loops < max_loops:
        return "REPROPOSE"
    return "ESCALATE"
