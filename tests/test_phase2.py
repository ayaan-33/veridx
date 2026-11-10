"""Deterministic parts of the Phase 2 tooling: trial aggregation, fixed case lists,
report statistics, gap-resolution rules and the new CLI options."""
import json
from pathlib import Path

from veridx import config
from veridx.__main__ import main
from veridx.eval.phase2_report import gap_resolution, stats
from veridx.eval.repeated import aggregate_trials

ROOT = Path(__file__).resolve().parents[1]


def _row(cid, correct, conf=0.7, raw=0.6, decision="ACCEPT", initial=None, agents=None, method="exact"):
    return {"case_id": cid, "top1_correct": correct, "top5_correct": correct, "top1_method": method,
            "confidence": conf, "raw_score": raw, "decision": decision, "initial_correct": initial,
            "agent_correct": agents or {}, "tokens": 1000, "calls": 5, "latency_s": 2.0, "tool_calls": 1}


def test_fixed_case_lists_are_disjoint_and_inside_their_splits():
    split = json.loads(config.SPLIT_PATH.read_text())
    test = json.loads((ROOT / "data/splits/eval_test20_v1.json").read_text())
    dev = json.loads((ROOT / "data/splits/calib_dev15_v1.json").read_text())
    assert len(test["case_ids"]) == 20 and len(dev["case_ids"]) == 15
    assert set(test["case_ids"]) <= set(split["test"])
    assert set(dev["case_ids"]) <= set(split["dev"])
    assert not set(test["case_ids"]) & set(dev["case_ids"])      # never tune on test


def test_trial_aggregation_uses_sample_sd_across_trials():
    trials = [{"veridx|initial": {"top1_acc": a, "complete": True}} for a in (0.4, 0.5, 0.6)]
    out = aggregate_trials(trials, expected=3)
    m = out["results"]["veridx|initial"]["metrics"]["top1_acc"]
    assert abs(m["mean"] - 0.5) < 1e-9 and abs(m["std"] - 0.1) < 1e-9 and out["complete"]


def test_stats_excludes_unfinished_runs():
    rows = [_row(1, True), _row(2, False, decision="ESCALATE"), _row(3, None, method="not_run")]
    s = stats(rows)
    assert s["n_scored"] == 2 and s["failed_runs"] == 1
    assert s["top1"] == 0.5 and s["accepted_acc"] == 1.0 and s["escalation"] == 0.5


def test_gap_rules_are_conservative():
    good = stats([_row(1, True, conf=0.9, raw=0.3, agents={"a": True, "b": True}),
                  _row(2, False, conf=0.1, raw=0.7, decision="ESCALATE", agents={"a": False, "b": True})])
    same = stats([_row(1, True, agents={"a": True, "b": True}), _row(2, False, agents={"a": False, "b": False})])
    planted = {"claim_level": {"f1": 0.4}, "holistic": {"f1": 0.8}}
    real = {"pooled": {"flags": {"contradicted": {"detection": 0.5, "false_alarm": 0.2}}}}
    table = gap_resolution({"veridx": good, "veridx_same_model": same}, planted, real)
    verdicts = {row[0]: row[-1] for row in table}
    assert verdicts["Gap 2"] == "Fully"          # calibrated beats raw AND accepted beats all
    assert verdicts["Gap 3"] == "Partially"      # real errors flagged, but holistic F1 is higher
    empty = gap_resolution({"veridx": stats([]), "veridx_same_model": stats([])}, {}, {})
    assert all(row[-1] == "Not evaluated" for row in empty)


def test_cli_accepts_ids_file_and_repeat(tmp_path, monkeypatch):
    ids = tmp_path / "ids.json"
    ids.write_text(json.dumps({"case_ids": [0, 1]}))
    seen = {}

    def fake_run(name, cases, stages, client, overwrite=False):
        seen.update(name=name, ids=[c.case_id for c in cases], repeat=client.repeat, seed=client.seed)
        return []

    monkeypatch.setattr("veridx.pipeline.run_system", fake_run)
    monkeypatch.setattr("veridx.data.load_split", lambda split: __import__("veridx.data", fromlist=["load_cases"])
                        .load_cases(ROOT / "tests/fixtures/sample_cases.json"))
    main(["--mock", "run", "--system", "b0", "--ids-file", str(ids), "--repeat", "2", "--seed", "44",
          "--stage", "initial"])
    assert seen["repeat"] == 2 and seen["seed"] == 44 and set(seen["ids"]) <= {0, 1}
