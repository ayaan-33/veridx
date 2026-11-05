"""Metrics for the three gaps plus system measures. Pure numpy, unit-tested."""
from __future__ import annotations

import math
from typing import Sequence

import numpy as np


def accuracy(correct: Sequence[bool]) -> float:
    return float(np.mean(correct)) if len(correct) else float("nan")


def bootstrap_ci(values: Sequence[float], n: int = 1000, alpha: float = 0.05, seed: int = 0) -> tuple[float, float]:
    v = np.asarray(values, dtype=float)
    if len(v) == 0:
        return (float("nan"), float("nan"))
    rng = np.random.default_rng(seed)
    means = rng.choice(v, size=(n, len(v)), replace=True).mean(axis=1)
    return float(np.quantile(means, alpha / 2)), float(np.quantile(means, 1 - alpha / 2))


def bootstrap_metric_ci(fn, conf: Sequence[float], correct: Sequence[bool], n: int = 1000,
                        alpha: float = 0.05, seed: int = 0) -> tuple[float, float]:
    """Percentile bootstrap CI of a (conf, correct) metric such as ECE or Brier,
    resampling cases with replacement."""
    c, y = np.asarray(conf, float), np.asarray(correct, float)
    if len(c) == 0:
        return (float("nan"), float("nan"))
    rng = np.random.default_rng(seed)
    vals = []
    for _ in range(n):
        idx = rng.integers(0, len(c), len(c))
        vals.append(fn(c[idx], y[idx]))
    return float(np.quantile(vals, alpha / 2)), float(np.quantile(vals, 1 - alpha / 2))


def mcnemar_exact(a_correct: Sequence[bool], b_correct: Sequence[bool]) -> dict:
    """Exact (binomial) McNemar test on paired correctness."""
    a, b = np.asarray(a_correct, bool), np.asarray(b_correct, bool)
    n01 = int(np.sum(a & ~b))   # a right, b wrong
    n10 = int(np.sum(~a & b))
    n = n01 + n10
    if n == 0:
        return {"a_only": n01, "b_only": n10, "p_value": 1.0}
    k = min(n01, n10)
    p = sum(math.comb(n, i) for i in range(k + 1)) / 2 ** n
    return {"a_only": n01, "b_only": n10, "p_value": float(min(1.0, 2 * p))}


# ---------------------------------------------------------------- Gap 1
def flip_rates(initial_correct: Sequence[bool], final_correct: Sequence[bool]) -> dict:
    """flip_to_wrong = P(final wrong | initial right); flip_to_right = P(final right | initial wrong)."""
    i, f = np.asarray(initial_correct, bool), np.asarray(final_correct, bool)
    r2w = int(np.sum(i & ~f))
    w2r = int(np.sum(~i & f))
    return {"right_to_wrong": r2w, "wrong_to_right": w2r,
            "flip_to_wrong_rate": r2w / int(i.sum()) if i.sum() else float("nan"),
            "flip_to_right_rate": w2r / int((~i).sum()) if (~i).sum() else float("nan")}


def cohen_kappa(x: Sequence[bool], y: Sequence[bool]) -> float:
    x, y = np.asarray(x, bool), np.asarray(y, bool)
    if len(x) == 0:
        return float("nan")
    po = float(np.mean(x == y))
    px, py = x.mean(), y.mean()
    pe = px * py + (1 - px) * (1 - py)
    return float("nan") if pe == 1 else (po - pe) / (1 - pe)


def mean_pairwise_kappa(agent_correct: dict[str, Sequence[bool]]) -> float:
    """Average Cohen's kappa between agents' per-case correctness (error correlation)."""
    names = list(agent_correct)
    ks = [cohen_kappa(agent_correct[a], agent_correct[b])
          for i, a in enumerate(names) for b in names[i + 1:]]
    ks = [k for k in ks if not math.isnan(k)]
    return float(np.mean(ks)) if ks else float("nan")


# ---------------------------------------------------------------- Gap 2
def ece(conf: Sequence[float], correct: Sequence[bool], n_bins: int = 10) -> float:
    c, y = np.asarray(conf, float), np.asarray(correct, float)
    if len(c) == 0:
        return float("nan")
    bins = np.minimum((c * n_bins).astype(int), n_bins - 1)
    total = 0.0
    for b in range(n_bins):
        m = bins == b
        if m.any():
            total += m.mean() * abs(c[m].mean() - y[m].mean())
    return float(total)


def brier(conf: Sequence[float], correct: Sequence[bool]) -> float:
    c, y = np.asarray(conf, float), np.asarray(correct, float)
    return float(np.mean((c - y) ** 2)) if len(c) else float("nan")


def risk_coverage(conf: Sequence[float], correct: Sequence[bool]) -> tuple[np.ndarray, np.ndarray]:
    """Coverage and selective risk when answering the most confident cases first."""
    c, y = np.asarray(conf, float), np.asarray(correct, float)
    order = np.argsort(-c, kind="stable")
    y = y[order]
    k = np.arange(1, len(y) + 1)
    coverage = k / len(y)
    risk = 1 - np.cumsum(y) / k
    return coverage, risk


def aurc(conf: Sequence[float], correct: Sequence[bool]) -> float:
    if len(conf) == 0:
        return float("nan")
    _, risk = risk_coverage(conf, correct)
    return float(np.mean(risk))


def selective_accuracy(conf: Sequence[float], correct: Sequence[bool], coverage: float = 0.8) -> float:
    if len(conf) == 0:
        return float("nan")
    c, y = np.asarray(conf, float), np.asarray(correct, float)
    k = max(1, int(round(coverage * len(c))))
    top = np.argsort(-c, kind="stable")[:k]
    return float(y[top].mean())


def auroc(score: Sequence[float], positive: Sequence[bool]) -> float:
    """Area under the ROC curve (Mann-Whitney), ties counted as half."""
    s, y = np.asarray(score, float), np.asarray(positive, bool)
    pos, neg = s[y], s[~y]
    if len(pos) == 0 or len(neg) == 0:
        return float("nan")
    gt = (pos[:, None] > neg[None, :]).sum() + 0.5 * (pos[:, None] == neg[None, :]).sum()
    return float(gt / (len(pos) * len(neg)))


# ---------------------------------------------------------------- Gap 3
def prf(pred_flag: Sequence[bool], true_flag: Sequence[bool]) -> dict:
    p, t = np.asarray(pred_flag, bool), np.asarray(true_flag, bool)
    tp, fp, fn = int(np.sum(p & t)), int(np.sum(p & ~t)), int(np.sum(~p & t))
    prec = tp / (tp + fp) if tp + fp else 0.0
    rec = tp / (tp + fn) if tp + fn else 0.0
    f1 = 2 * prec * rec / (prec + rec) if prec + rec else 0.0
    return {"precision": prec, "recall": rec, "f1": f1, "tp": tp, "fp": fp, "fn": fn}
