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
    """Maps the raw score to P(correct), fitted on the dev split.

    method="isotonic" (default in the proposal): isotonic regression, stored as
    breakpoints so it loads without scikit-learn pickles.
    method="platt": logistic regression on the raw score, two parameters
    (a, b). Much more stable on small dev sets (supervisor point 5).
    Unfitted, it returns the raw score unchanged."""

    def __init__(self, xs: list[float] | None = None, ys: list[float] | None = None, *,
                 method: str = "isotonic", a: float | None = None, b: float | None = None):
        self.xs, self.ys = xs, ys
        self.method, self.a, self.b = method, a, b

    @property
    def fitted(self) -> bool:
        return bool(self.xs) if self.method == "isotonic" else self.a is not None

    def fit(self, scores: list[float], correct: list[int]) -> "Calibrator":
        x = np.asarray(scores, float)
        y = np.asarray(correct, int)
        if self.method == "platt":
            if len(set(y.tolist())) < 2:          # one class only: constant probability
                self.a, self.b = 0.0, float(np.log((y.mean() + 1e-3) / (1 - y.mean() + 1e-3)))
                return self
            from sklearn.linear_model import LogisticRegression
            lr = LogisticRegression(C=1e4).fit(x.reshape(-1, 1), y)   # ~unregularised Platt
            self.a, self.b = float(lr.coef_[0][0]), float(lr.intercept_[0])
            return self
        from sklearn.isotonic import IsotonicRegression
        iso = IsotonicRegression(y_min=0.0, y_max=1.0, out_of_bounds="clip").fit(x, y)
        self.xs = [float(v) for v in iso.X_thresholds_]
        self.ys = [float(v) for v in iso.y_thresholds_]
        return self

    def __call__(self, score: float) -> float:
        if not self.fitted:
            return score
        if self.method == "platt":
            return float(1.0 / (1.0 + np.exp(-(self.a * score + self.b))))
        return float(np.interp(score, self.xs, self.ys))

    def save(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps({"method": self.method, "xs": self.xs, "ys": self.ys, "a": self.a, "b": self.b}))

    @classmethod
    def load(cls, path: Path) -> "Calibrator":
        if not path.exists():
            return cls()
        d = json.loads(path.read_text())
        return cls(d.get("xs"), d.get("ys"), method=d.get("method", "isotonic"), a=d.get("a"), b=d.get("b"))


def decide(confidence: float, verdicts: list[Verdict], loops: int, *, tau_accept: float,
           max_loops: int) -> Decision:
    if confidence >= tau_accept:
        return "ACCEPT"
    has_alternative = any(v.verdict == "REFUTE" and v.alternative_diagnosis for v in verdicts)
    if has_alternative and loops < max_loops:
        return "REPROPOSE"
    return "ESCALATE"
