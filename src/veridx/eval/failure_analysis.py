"""Categorize evaluation failures and retain representative run trajectories."""
from __future__ import annotations

import json
from collections import Counter

from ..llm import LLMClient
from ..pipeline.runner import load_runs
from ..schemas import Stage
from .report import eval_dir


def _failure_category(row: dict, run) -> str | None:
    if row.get("top1_method") == "not_run":
        return "incomplete_run"
    if row.get("top1_correct") is None:
        return "unscored_judge_failure"
    if row["top1_correct"]:
        return None
    if row.get("initial_correct") is True:
        return "right_to_wrong_after_revision"
    if row.get("decision") == "ACCEPT":
        return "incorrect_diagnosis_accepted"
    checks = run.detail.get("claim_checks", [])
    if any(check.get("label") == "CONTRADICTED" for check in checks):
        return "wrong_with_contradicted_claims"
    return "incorrect_unresolved_or_escalated"


def _trajectory(run) -> dict:
    return {
        "llm_calls": run.detail.get("llm_calls", []),
        "trace": run.detail.get("trace", []),
        "tool_calls": run.detail.get("tool_calls", []),
        "proposals": run.detail.get("proposals", []),
        "claim_history": run.detail.get("claim_history", []),
        "verdict_history": run.detail.get("verdict_history", []),
        "decision": run.decision,
        "error": run.error,
    }


def failure_analysis(client: LLMClient, system: str, stages: list[Stage], *, repeat: int = 0,
                     split: str | None = None) -> dict:
    """Write failure counts and up to two successful/failed trajectories per stage."""
    out = eval_dir(client.mock, repeat)
    findings = {}
    for stage in stages:
        suffix = f"_{split}" if split else ""
        scores_path = out / f"scores_{system}_{stage}{suffix}.jsonl"
        if not scores_path.exists():
            raise FileNotFoundError(f"{scores_path} not found; run and evaluate {system} first")
        rows = [json.loads(line) for line in scores_path.read_text(encoding="utf-8").splitlines()
                if line.strip()]
        repeat_ids = sorted({int(row.get("repeat", 0)) for row in rows})
        runs = {}
        for repeat in repeat_ids:
            for record in load_runs(system, stage, client.mock, repeat=repeat):
                runs[(record.case_id, repeat)] = record

        categories = Counter()
        successes, failures = [], []
        for row in rows:
            repeat = int(row.get("repeat", 0))
            run = runs.get((row["case_id"], repeat))
            if run is None:
                raise RuntimeError(f"missing run record for {system}/{stage}/case {row['case_id']} "
                                   f"repeat {repeat}")
            category = _failure_category(row, run)
            if category:
                categories[category] += 1
            item = {
                "case_id": run.case_id,
                "stage": run.stage,
                "repeat": repeat,
                "gold": run.gold,
                "prediction": run.prediction,
                "decision": run.decision,
                "category": category,
                "error": run.error,
                "trajectory": _trajectory(run),
            }
            if row.get("top1_correct") is True:
                successes.append(item)
            elif row.get("top1_correct") is False:
                failures.append(item)

        failure_order = ("right_to_wrong_after_revision", "incorrect_diagnosis_accepted",
                         "wrong_with_contradicted_claims", "incorrect_unresolved_or_escalated")
        failures.sort(key=lambda item: (failure_order.index(item["category"])
                                        if item["category"] in failure_order else len(failure_order),
                                        item["case_id"], item["repeat"]))
        findings[stage] = {
            "category_rates": {k: v / len(rows) for k, v in sorted(categories.items())} if rows else {},
            "success_count": len(successes), "failure_count": len(failures),
            "representative_cases_complete": len(successes) >= 2 and len(failures) >= 2,
            "n_runs": len(rows),
            "n_scored": sum(row.get("top1_correct") is not None for row in rows),
            "categories": dict(sorted(categories.items())),
            "success_examples": successes[:2],
            "failure_examples": failures[:2],
        }

    result = {"system": system, "mock": client.mock, "repeat": repeat, "split": split,
              "stages": findings,
              "category_interpretations": {
                  "incomplete_run": ["Provider, budget or output failure", "Inspect errors and retry"],
                  "unscored_judge_failure": ["Judge could not score", "Retry and audit agreement"],
                  "right_to_wrong_after_revision": ["Incorrect critique displaced the proposal",
                                                    "Validate revision criteria on dev"],
                  "incorrect_diagnosis_accepted": ["Misleading agreement or confidence",
                                                 "Audit diversity and dev calibration"],
                  "wrong_with_contradicted_claims": ["Grounding did not correct the diagnosis",
                                                    "Review contradiction handling on dev"],
                  "incorrect_unresolved_or_escalated": ["Insufficient or ambiguous evidence",
                                                       "Review missing evidence with human labels"]}}
    out.mkdir(parents=True, exist_ok=True)
    (out / f"failure_analysis_{system}{'_' + split if split else ''}.json").write_text(json.dumps(result, indent=1, default=str),
                                                         encoding="utf-8")
    (out / f"failure_analysis_{system}{'_' + split if split else ''}.md").write_text(_markdown(result), encoding="utf-8")
    print(_markdown(result))
    return result


def _markdown(result: dict) -> str:
    lines = [f"# Failure analysis: {result['system']}", "",
             "Mock results exercise report generation only; they are not research findings."
             if result["mock"] else "Live evaluation records.", ""]
    for stage, summary in result["stages"].items():
        lines += [f"## {stage}", "",
                  f"Runs: {summary['n_runs']}; scored: {summary['n_scored']}.", "",
                  "| Failure category | Count |", "|---|---:|"]
        if summary["categories"]:
            lines.extend(f"| {category} | {count} |" for category, count in summary["categories"].items())
        else:
            lines.append("| None observed | 0 |")
        lines += ["", "Representative scored successes (full trajectories are in the JSON report):"]
        if summary["success_examples"]:
            lines.extend(f"- Case {item['case_id']} repeat {item['repeat']}: "
                         f"{item['prediction']} (gold: {item['gold']}, {item['decision']})."
                         for item in summary["success_examples"])
        else:
            lines.append("- No correct scored cases available.")
        lines += ["", "Representative scored failures (full trajectories are in the JSON report):"]
        if summary["failure_examples"]:
            lines.extend(f"- Case {item['case_id']} repeat {item['repeat']}: "
                         f"{item['prediction']} vs. gold {item['gold']} "
                         f"({item['category']}, {item['decision']})."
                         for item in summary["failure_examples"])
        else:
            lines.append("- No incorrect scored cases available.")
        lines.append("")
    return "\n".join(lines)
