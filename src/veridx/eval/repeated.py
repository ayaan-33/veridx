"""Aggregate independent trial summaries; bootstrap samples are not independent trials."""
from __future__ import annotations
import json
import math
from numbers import Real
from statistics import mean, stdev
from .report import eval_dir

def aggregate_trials(summaries: list[dict], expected: int = 3) -> dict:
    results = {}
    for key in sorted({key for trial in summaries for key in trial}):
        trials = [trial[key] for trial in summaries if key in trial]
        metrics = {}
        for metric in sorted({m for trial in trials for m in trial}):
            values = [t[metric] for t in trials if isinstance(t.get(metric), Real)
                      and not isinstance(t[metric], bool) and math.isfinite(t[metric])]
            if values:
                metrics[metric] = {"n": len(values), "mean": mean(values),
                                   "std": stdev(values) if len(values) > 1 else None}
        results[key] = {"n_trials": len(trials),
                        "complete": len(trials) == expected and all(t.get("complete") for t in trials),
                        "metrics": metrics}
    return {"expected_trials": expected, "observed_trials": len(summaries),
            "complete": bool(results) and all(x["complete"] for x in results.values()),
            "std_definition": "sample standard deviation across independent trial means (ddof=1)",
            "results": results}

def repeated_report(mock: bool, repeats: list[int], split: str, tag: str = "_phase2") -> dict:
    trials, missing = [], []
    for repeat in repeats:
        path = eval_dir(mock, repeat) / f"summary_{split}{tag}.json"
        if path.exists():
            trials.append(json.loads(path.read_text(encoding="utf-8")))
        else:
            missing.append(repeat)
    result = aggregate_trials(trials, len(repeats))
    result.update(mock=mock, split=split, repeats=repeats, missing_trials=missing)
    result["meets_three_trial_requirement"] = len(repeats) >= 3 and result["complete"] and not mock
    out = eval_dir(mock)
    out.mkdir(parents=True, exist_ok=True)
    (out / f"repeated_{split}{tag}.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    lines = ["# Independent trial summary", "",
             "MOCK: workflow validation only." if mock else "Live recorded trials.",
             "", f"Requested trials: {repeats}; missing summaries: {missing}.",
             f"Complete coverage and scoring: {result['complete']}.",
             "Standard deviation is computed across trials, not bootstrap resamples.", ""]
    for key, record in result["results"].items():
        lines.extend([f"## {key}", ""])
        for metric in ("top1_acc", "top5_acc", "ece", "brier", "failure_rate",
                       "mean_tokens", "mean_calls", "mean_latency_s"):
            if metric in record["metrics"]:
                stat = record["metrics"][metric]
                spread = f"{stat['std']:.6f}" if stat["std"] is not None else "unavailable"
                lines.append(f"- {metric}: mean {stat['mean']:.6f}, std {spread}, n={stat['n']}")
        lines.append("")
    (out / f"repeated_{split}{tag}.md").write_text("\n".join(lines), encoding="utf-8")
    print("\n".join(lines))
    return result
