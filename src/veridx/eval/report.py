"""Score saved runs and write results tables (markdown + JSON)."""
from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np

from .. import config
from ..llm import LLMClient
from ..pipeline.runner import _incomplete, load_runs, system_display_name
from ..schemas import RunRecord, Stage
from ..tools import Orphadata
from . import metrics as M
from .judge import score_list, score_most_likely, score_tests


def eval_dir(mock: bool, repeat: int = 0) -> Path:
    base = config.RESULTS_DIR / "eval" / ("mock" if mock else "live")
    return base / f"repeat_{repeat}" if repeat else base


def score_record(r: RunRecord, client: LLMClient, orpha: Orphadata) -> dict:
    if (not r.prediction and r.error) or _incomplete(r):
        # the run did not finish (e.g. a free quota ran out): counted in the error
        # column only, never as a wrong answer, and not used for accuracy or cost
        return {"case_id": r.case_id, "stage": r.stage, "gold": r.gold, "prediction": None,
                "top1_score": None, "top1_method": "not_run", "top1_correct": None, "top1_judge_model": "",
                "top5_correct": None, "possible_correct": None, "initial_correct": None, "tests_score": None,
                "confidence": None, "raw_score": None, "decision": None, "agent_correct": {},
                "tokens": r.usage.get("total_tokens", 0), "calls": r.usage.get("calls", 0), "latency_s": r.latency_s, "error": r.error, "n_list": None}
    top1 = score_most_likely(r.prediction, r.gold, client, orpha)
    top5 = score_list(r.top5, r.gold, client, orpha)
    raw_list = [r.prediction] + r.differential_raw if r.prediction else r.differential_raw
    possible = score_list(raw_list, r.gold, client, orpha)
    init = (score_most_likely(r.initial_prediction, r.gold, client, orpha)
            if r.initial_prediction and r.initial_prediction != r.prediction else top1)
    tests = score_tests(r.recommended_tests, r.gold, client) if r.stage == "initial" else None
    agents = {name: score_most_likely(p, r.gold, client, orpha).correct
              for name, p in r.agent_predictions.items()}
    return {
        "case_id": r.case_id, "stage": r.stage, "gold": r.gold, "prediction": r.prediction,
        "top1_score": top1.score, "top1_method": top1.method, "top1_correct": top1.correct,
        "top1_judge_model": top1.model,
        "top5_correct": top5.correct, "possible_correct": possible.correct,
        "initial_correct": init.correct if r.initial_prediction else None,
        "tests_score": tests.score if tests else None,
        "confidence": r.confidence, "raw_score": r.detail.get("raw_score"), "decision": r.decision,
        "agent_correct": agents, "tokens": r.usage.get("total_tokens", 0),
        "calls": r.usage.get("calls", 0), "latency_s": r.latency_s, "error": r.error,
        "n_list": len(raw_list), "cached_calls": r.usage.get("cached_calls", 0),
        "tool_calls": r.usage.get("tool_calls", len(r.detail.get("tool_calls", []))),
        "repeat": r.detail.get("reproducibility", {}).get("repeat", 0),
    }


def _ok(rows, key):
    return [x[key] for x in rows if x.get(key) is not None]


def summarise(rows: list[dict]) -> dict:
    s = {"n": len(rows), "n_errors": sum(1 for x in rows if x["error"])}
    top1 = _ok(rows, "top1_correct")
    s["top1_acc"] = M.accuracy(top1)
    s["top1_ci"] = M.bootstrap_ci(top1)
    s["top5_acc"] = M.accuracy(_ok(rows, "top5_correct"))
    s["possible_acc"] = M.accuracy(_ok(rows, "possible_correct"))
    done = [x for x in rows if x["top1_method"] != "not_run"]
    s["n_scored"] = len(top1)
    s["mean_list_len"] = float(np.mean([x["n_list"] for x in done])) if done else float("nan")
    tests = _ok(rows, "tests_score")
    s["tests_helpful_rate"] = float(np.mean([t >= 4 for t in tests])) if tests else float("nan")
    s["judge_failed"] = sum(1 for x in rows if x["top1_method"] == "judge_failed")
    s["mean_tokens"] = float(np.mean([x["tokens"] for x in done])) if done else 0.0
    s["mean_calls"] = float(np.mean([x["calls"] for x in done])) if done else 0.0
    s["mean_latency_s"] = float(np.mean([x["latency_s"] for x in done])) if done else 0.0
    s["failure_rate"] = s["n_errors"] / len(rows) if rows else float("nan")
    s["judge_failure_rate"] = s["judge_failed"] / len(rows) if rows else float("nan")
    s["total_tokens_including_failures"] = sum(x.get("tokens") or 0 for x in rows)
    s["total_calls_including_failures"] = sum(x.get("calls") or 0 for x in rows)
    s["total_latency_s_including_failures"] = sum(x.get("latency_s") or 0 for x in rows)
    s["mean_tool_calls"] = float(np.mean([x.get("tool_calls", 0) for x in rows])) if rows else 0
    s["cached_call_fraction"] = (sum(x.get("cached_calls", 0) for x in rows) /
                               max(1, s["total_calls_including_failures"]))
    # Gap 2: confidence quality (only systems that output a confidence)
    conf_rows = [x for x in rows if x["confidence"] is not None and x["top1_correct"] is not None]
    if conf_rows:
        c = [x["confidence"] for x in conf_rows]
        y = [x["top1_correct"] for x in conf_rows]
        s.update(ece=M.ece(c, y), brier=M.brier(c, y), aurc=M.aurc(c, y),
                 sel_acc_80=M.selective_accuracy(c, y, 0.8))
        s["ece_ci"] = M.bootstrap_metric_ci(M.ece, c, y)
        s["brier_ci"] = M.bootstrap_metric_ci(M.brier, c, y)
    dec = [x["decision"] for x in rows if x["decision"]]
    if dec:
        s["escalation_rate"] = sum(d == "ESCALATE" for d in dec) / len(dec)
        acc_rows = [x["top1_correct"] for x in rows if x["decision"] == "ACCEPT" and x["top1_correct"] is not None]
        s["accepted_acc"] = M.accuracy(acc_rows)
    # Gap 1: flips and error correlation
    fl = [x for x in rows if x["initial_correct"] is not None and x["top1_correct"] is not None]
    if fl:
        s.update(M.flip_rates([x["initial_correct"] for x in fl], [x["top1_correct"] for x in fl]))
    agent_names = sorted({a for x in rows for a in x["agent_correct"]})
    if len(agent_names) >= 2:
        common = [x for x in rows if all(x["agent_correct"].get(a) is not None for a in agent_names)]
        if common:
            s["mean_pairwise_error_kappa"] = M.mean_pairwise_kappa(
                {a: [x["agent_correct"][a] for x in common] for a in agent_names})
    return s


def evaluate(system_keys: list[str], case_ids: set[int], stages: list[Stage], client: LLMClient,
             orpha: Orphadata | None = None, tag: str = "", repeat: int = 0,
             split: str | None = None) -> dict:
    orpha = orpha or Orphadata(offline=client.mock)
    out_dir = eval_dir(client.mock, repeat)
    out_dir.mkdir(parents=True, exist_ok=True)
    results, per_case = {}, {}
    for key in system_keys:
        name = system_display_name(key)
        for stage in stages:
            runs = load_runs(name, stage, client.mock, case_ids, repeat=repeat)
            if not runs:
                print(f"  (no runs for {name}/{stage}; run them first)")
                continue
            rows = [score_record(r, client, orpha) for r in runs]
            for row in rows:
                row["repeat"] = repeat
                row["split"] = split
            if split:
                (out_dir / f"scores_{name}_{stage}_{split}.jsonl").write_text(
                    "".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")
            per_case[(name, stage)] = rows
            with open(out_dir / f"scores_{name}_{stage}.jsonl", "w", encoding="utf-8") as f:
                for row in rows:
                    f.write(json.dumps(row) + "\n")
            summary = summarise(rows)
            summary["n_expected"] = len(case_ids)
            summary["n_missing"] = len(case_ids - {r.case_id for r in runs})
            summary["complete"] = (not summary["n_missing"] and not summary["n_errors"]
                                   and summary["n_scored"] == len(case_ids))
            results[f"{name}|{stage}"] = summary
    # paired McNemar test of every system against the first one listed (usually b0)
    names = [system_display_name(k) for k in system_keys]
    for stage in stages:
        ref = per_case.get((names[0], stage))
        if not ref:
            continue
        ref_map = {x["case_id"]: x["top1_correct"] for x in ref}
        for name in names[1:]:
            rows = per_case.get((name, stage))
            if not rows:
                continue
            pairs = [(ref_map[x["case_id"]], x["top1_correct"]) for x in rows
                     if x["case_id"] in ref_map and ref_map[x["case_id"]] is not None and x["top1_correct"] is not None]
            if pairs:
                a, b = zip(*pairs)
                results[f"{name}|{stage}"]["mcnemar_vs_" + names[0]] = M.mcnemar_exact(a, b)
    write_summary(results, out_dir, tag, client)
    return results


def _fmt(v, pct=False):
    if v is None or (isinstance(v, float) and math.isnan(v)):
        return "-"
    if isinstance(v, (tuple, list)):
        return "[" + ", ".join(_fmt(x, pct) for x in v) + "]"
    return f"{100 * v:.1f}" if pct else (f"{v:.3f}" if isinstance(v, float) else str(v))


def write_summary(results: dict, out_dir: Path, tag: str, client: LLMClient) -> None:
    (out_dir / f"summary{tag}.json").write_text(json.dumps(results, indent=1, default=str))
    lines = [f"# Results{(' (' + tag.strip('_') + ')') if tag else ''}",
             "", "MOCK MODE - numbers only test the plumbing, they are not research results." if client.mock else
             "Live run. Models per role are listed in configs/models.yaml.", "",
             "| System | Stage | n scored | Not run (quota) | Top-1 % [95% CI] | Top-5 % | Possible % | Tests helpful % | "
             "Tokens/case | Calls/case | Latency s |",
             "|---|---|---|---|---|---|---|---|---|---|---|"]
    for key, s in results.items():
        name, stage = key.split("|")
        lines.append(f"| {name} | {stage} | {s['n_scored']} | {s['n'] - s['n_scored']} | {_fmt(s['top1_acc'], True)} "
                     f"{_fmt(s['top1_ci'], True)} | {_fmt(s['top5_acc'], True)} | {_fmt(s['possible_acc'], True)} | "
                     f"{_fmt(s['tests_helpful_rate'], True)} | {s['mean_tokens']:.0f} | {s['mean_calls']:.1f} | "
                     f"{s['mean_latency_s']:.1f} |")
    gap_rows = [(k, s) for k, s in results.items() if "ece" in s or "flip_to_wrong_rate" in s]
    if gap_rows:
        lines += ["", "| System | Stage | ECE [95% CI] | Brier | AURC | Sel. acc @80% | Escalation % | Accepted acc % | "
                      "Flip-to-wrong % | Flip-to-right % | Error kappa |",
                  "|---|---|---|---|---|---|---|---|---|---|---|"]
        for key, s in gap_rows:
            name, stage = key.split("|")
            ece_txt = _fmt(s.get('ece')) + (f" {_fmt(s['ece_ci'])}" if s.get('ece_ci') else "")
            lines.append(f"| {name} | {stage} | {ece_txt} | {_fmt(s.get('brier'))} | "
                         f"{_fmt(s.get('aurc'))} | {_fmt(s.get('sel_acc_80'), True)} | "
                         f"{_fmt(s.get('escalation_rate'), True)} | {_fmt(s.get('accepted_acc'), True)} | "
                         f"{_fmt(s.get('flip_to_wrong_rate'), True)} | {_fmt(s.get('flip_to_right_rate'), True)} | "
                         f"{_fmt(s.get('mean_pairwise_error_kappa'))} |")
    mc = [(k, s[m]) for k, s in results.items() for m in s if m.startswith("mcnemar_vs_")]
    if mc:
        lines += ["", "McNemar (exact) vs. reference system:", ""]
        for key, r in mc:
            lines.append(f"- {key}: ref-only correct {r['a_only']}, system-only correct {r['b_only']}, "
                         f"p = {r['p_value']:.3g}")
    (out_dir / f"summary{tag}.md").write_text("\n".join(lines) + "\n")
    print("\n".join(lines))
