"""Fit the isotonic calibrator on dev-split VeriDx scores (Gap 2)."""
from __future__ import annotations

import json

from ..agents import Calibrator
from ..pipeline.orchestrator import calibrator_path
from .report import eval_dir


def fit_calibrator(mock: bool, system_name: str = "veridx") -> Calibrator:
    rows = []
    for stage in ("initial", "follow_up"):
        p = eval_dir(mock) / f"scores_{system_name}_{stage}.jsonl"
        if p.exists():
            rows += [json.loads(l) for l in p.read_text().splitlines() if l.strip()]
    rows = [r for r in rows if r.get("raw_score") is not None and r.get("top1_correct") is not None]
    if len(rows) < 20:
        raise RuntimeError(f"only {len(rows)} scored dev cases; evaluate the dev split first")
    cal = Calibrator().fit([r["raw_score"] for r in rows], [int(r["top1_correct"]) for r in rows])
    path = calibrator_path(mock)
    cal.save(path)
    print(f"calibrator fitted on {len(rows)} dev runs -> {path}")
    return cal
