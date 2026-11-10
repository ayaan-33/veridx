"""Confidence calibration (Gap 2): fit the calibrator and check how stable it is.

Supervisor point 5: isotonic regression on ~60 dev cases can be unstable. So
`calibration-report` compares three mappings from the aggregator's raw score to
P(correct):

  raw       the uncalibrated score itself
  isotonic  isotonic regression (the proposal's default)
  platt     logistic (Platt) scaling, two parameters

Every number is OUT OF SAMPLE: each case is scored by a calibrator fitted on
other cases (stratified 5-fold cross-validation, repeated 20 times with
different splits and averaged), so a flexible method cannot look good simply by
memorising the dev set. (Leave-one-out is not used: holding out one positive
shifts the training base rate, which makes out-of-sample predictions
anti-correlated with the labels when the signal is weak.) ECE and Brier get 95% bootstrap confidence intervals
(1,000 resamples of cases). Stability is measured directly too: the calibrator
is refitted on 200 bootstrap resamples and we report how much its output at
fixed raw scores (0.3 / 0.5 / 0.7) moves.
"""
from __future__ import annotations

import json
import math

import numpy as np

from ..agents import Calibrator
from .. import config
from ..pipeline.orchestrator import calibrator_path
from . import metrics as M
from .report import eval_dir

METHODS = ("raw", "isotonic", "platt")


def _rows(mock: bool, system_name: str) -> list[dict]:
    # Fixed dev membership is mandatory even when the generic scores were overwritten.
    dev = set(json.loads(config.SPLIT_PATH.read_text(encoding="utf-8"))["dev"])
    rows = []
    for stage in ("initial", "follow_up"):
        p = eval_dir(mock) / f"scores_{system_name}_{stage}.jsonl"
        dev_path = eval_dir(mock) / f"scores_{system_name}_{stage}_dev.jsonl"
        if dev_path.exists():
            p = dev_path
        if p.exists():
            rows += [json.loads(l) for l in p.read_text().splitlines() if l.strip()]
    return [r for r in rows if r["case_id"] in dev and r.get("raw_score") is not None and r.get("top1_correct") is not None]


def fit_calibrator(mock: bool, system_name: str = "veridx", method: str = "isotonic",
                   min_rows: int = 20) -> Calibrator:
    rows = _rows(mock, system_name)
    if len(rows) < min_rows:
        raise RuntimeError(f"only {len(rows)} scored dev cases; evaluate the dev split first")
    cal = Calibrator(method=method).fit([r["raw_score"] for r in rows], [int(r["top1_correct"]) for r in rows])
    path = calibrator_path(mock)
    cal.save(path)
    print(f"{method} calibrator fitted on {len(rows)} dev runs -> {path}")
    return cal


def _cv(method: str, x: np.ndarray, y: np.ndarray, k: int = 5, repeats: int = 20) -> np.ndarray:
    """Cross-validated calibrated probabilities (repeated stratified k-fold, averaged)."""
    if method == "raw":
        return x.copy()
    from sklearn.model_selection import StratifiedKFold
    k = max(2, min(k, int(np.bincount(y).min()) if len(set(y.tolist())) > 1 else 2))
    acc = np.zeros_like(x)
    for rep in range(repeats):
        folds = (StratifiedKFold(n_splits=k, shuffle=True, random_state=rep).split(x, y)
                 if len(set(y.tolist())) > 1 else
                 [(np.setdiff1d(np.arange(len(x)), t), t) for t in np.array_split(np.arange(len(x)), k)])
        for tr, te in folds:
            cal = Calibrator(method=method).fit(x[tr].tolist(), y[tr].tolist())
            acc[te] += [cal(float(v)) for v in x[te]]
    return acc / repeats


def _stability(method: str, x: np.ndarray, y: np.ndarray, n: int = 200, seed: int = 1) -> dict:
    """Spread (std, and 95% range) of the calibrated value at fixed raw scores
    when the calibrator is refitted on bootstrap resamples of the dev set."""
    if method == "raw":
        return {f"at_{t}": {"std": 0.0, "range": [t, t]} for t in (0.3, 0.5, 0.7)}
    rng = np.random.default_rng(seed)
    vals = {t: [] for t in (0.3, 0.5, 0.7)}
    for _ in range(n):
        idx = rng.integers(0, len(x), len(x))
        cal = Calibrator(method=method).fit(x[idx].tolist(), y[idx].tolist())
        for t in vals:
            vals[t].append(cal(t))
    return {f"at_{t}": {"std": float(np.std(v)), "range": [float(np.quantile(v, 0.025)), float(np.quantile(v, 0.975))]}
            for t, v in vals.items()}


def calibration_report(mock: bool, system_name: str = "veridx", min_rows: int = 10) -> dict:
    rows = _rows(mock, system_name)
    if len(rows) < min_rows:
        raise RuntimeError(f"only {len(rows)} scored {system_name} runs; run and evaluate more cases first")
    x = np.asarray([r["raw_score"] for r in rows], float)
    y = np.asarray([int(r["top1_correct"]) for r in rows], int)
    res = {"system": system_name, "n": len(rows), "n_correct": int(y.sum()),
           "protocol": "stratified 5-fold cross-validation x 20 repeats; 95% bootstrap CI over cases (1000 resamples)", "methods": {}}
    for m in METHODS:
        p = _cv(m, x, y)
        res["methods"][m] = {
            "ece": M.ece(p, y), "ece_ci": M.bootstrap_metric_ci(M.ece, p, y),
            "brier": M.brier(p, y), "brier_ci": M.bootstrap_metric_ci(M.brier, p, y),
            "aurc": M.aurc(p, y), "stability": _stability(m, x, y),
        }
    # in-sample isotonic ECE: what you would report without cross-validation
    iso_in = Calibrator(method="isotonic").fit(x.tolist(), y.tolist())
    res["isotonic_in_sample_ece"] = M.ece([iso_in(v) for v in x], y)
    # recommendation: Platt unless isotonic is clearly better out of sample
    iso, pl = res["methods"]["isotonic"], res["methods"]["platt"]
    res["recommended"] = "isotonic" if iso["brier"] < pl["brier"] - 0.01 and iso["ece"] < pl["ece"] else "platt"
    out = eval_dir(mock)
    out.mkdir(parents=True, exist_ok=True)
    (out / f"calibration_{system_name}.json").write_text(json.dumps(res, indent=1))
    md = _markdown(res)
    (out / f"calibration_{system_name}.md").write_text(md)
    print(md)
    return res


def _f(v, d=3):
    return "-" if v is None or (isinstance(v, float) and math.isnan(v)) else f"{v:.{d}f}"


def _markdown(res: dict) -> str:
    lines = [f"# Calibration check: {res['system']} (n = {res['n']}, {res['n_correct']} correct)", "",
             f"Protocol: {res['protocol']}.", "",
             "| Method | ECE [95% CI] | Brier [95% CI] | AURC | Spread of output at raw 0.5 (std) |",
             "|---|---|---|---|---|"]
    for m, r in res["methods"].items():
        lines.append(f"| {m} | {_f(r['ece'])} [{_f(r['ece_ci'][0])}, {_f(r['ece_ci'][1])}] | "
                     f"{_f(r['brier'])} [{_f(r['brier_ci'][0])}, {_f(r['brier_ci'][1])}] | {_f(r['aurc'])} | "
                     f"{_f(r['stability']['at_0.5']['std'])} |")
    lines += ["", f"In-sample isotonic ECE (optimistic, for comparison): {_f(res['isotonic_in_sample_ece'])}.",
              f"Recommended calibrator: **{res['recommended']}**."]
    return "\n".join(lines) + "\n"
