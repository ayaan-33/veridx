"""Fit on all development outcomes per seed. Release test summaries only when complete."""
import argparse
import math
import random

from sklearn.isotonic import IsotonicRegression

from veridx import config
from veridx.agents.blind import ROLES, decision
from veridx.eval import metrics as M
from veridx.phase3 import SEEDS, SYSTEMS, digest, freeze, protocol, read, save
from veridx.tools.text import norm_name


def mentioned(case):
    return f" {norm_name(case.gold)} " in f" {norm_name(case.initial)} "


def load(root, mock, seed, cid, system):
    path = root / "private" / str(seed) / str(cid) / (system + ".json")
    if not path.exists():
        return None
    row = read(path)
    if (row["mock"], row["seed"], row["case_id"], row["system"]) != (mock, seed, cid, system):
        raise ValueError(f"Trial mismatch at {path}")
    if not row["calls"] or any(c["seed_sent"] == mock for c in row["calls"]):
        raise ValueError(f"Unexpected seed provenance at {path}")
    return row


def fit(plan, cases, rows):
    ids = plan["dev"]
    if set(ids) & set(plan["primary"] + plan["pilot"]) or len(set(ids)) != 60:
        raise ValueError("Invalid development set")
    x = [rows[i]["blind"]["raw_score"] for i in ids]
    y = [int(norm_name(rows[i]["blind"]["prediction"]) == norm_name(cases[i].gold)) for i in ids]
    model = IsotonicRegression(out_of_bounds="clip").fit(x, y)
    return model, dict(ids=ids, raw=x, correct=y, x=model.X_thresholds_.tolist(),
                       y=model.y_thresholds_.tolist(), threshold=plan["threshold"])


def summary(ids, cases, rows, model):
    ids = sorted(ids)
    random.Random(2026).shuffle(ids)  # fixed label-independent tie break
    gold = [norm_name(cases[i].gold) for i in ids]
    def score(pred):
        return [norm_name(p) == g for p, g in zip(pred, gold)]
    correct = {s: score([rows[i][s]["prediction"] for i in ids]) for s in SYSTEMS}
    panel = [rows[i]["blind"] for i in ids]
    agents = {r: score([a["panel"][r]["most_likely_diagnosis"] for a in panel]) for r in ROLES}
    raw = [a["raw_score"] for a in panel]
    cal = model.predict(raw)
    y = correct["blind"]
    def calibration(p):
        accepted = [b for a, b, v in zip(panel, y, p) if decision(a, v) == "ACCEPT"]
        return dict(ece=M.ece(p,y), brier=M.brier(p,y), aurc=M.aurc(p,y),
                    accuracy80=M.selective_accuracy(p,y), accepted=len(accepted),
                    coverage=len(accepted)/len(ids), accepted_accuracy=M.accuracy(accepted))
    return dict(n=len(ids), accuracy={s:M.accuracy(v) for s,v in correct.items()},
                paired_vs_blind={s:M.mcnemar_exact(correct[s],y) for s in ("b0","mac")},
                flips=M.flip_rates(correct["b0"],y), kappa=M.mean_pairwise_kappa(agents),
                raw=calibration(raw), calibrated=calibration(cal))


def clean(obj):
    if isinstance(obj, dict):
        return {k:clean(v) for k,v in obj.items()}
    return None if isinstance(obj,float) and not math.isfinite(obj) else obj


def report(root, mock):
    cases, plan = protocol(mock)
    if read(root / "manifest.json") != plan:
        raise ValueError("Study inputs changed")
    freeze(root / "analysis.json", dict(script=digest(config.ROOT / "experiments/phase3_report.py"),
                                        manifest=digest(root / "manifest.json")))
    groups = {g:plan[g] for g in ("dev","primary","pilot")}
    progress = dict(mock=mock, target_per_system=302*len(SEEDS), complete={}, fits=[],
                    literal_mentions={g:sum(mentioned(cases[i]) for i in ids) for g,ids in groups.items()})
    all_rows, models = {}, {}
    for seed in SEEDS:
        rows = {i:{s:load(root,mock,seed,i,s) for s in SYSTEMS} for i in cases}
        all_rows[seed] = rows
        progress["complete"][seed] = {g:{s:sum(rows[i][s] is not None for i in ids)
                                         for s in SYSTEMS} for g,ids in groups.items()}
        if all(rows[i]["blind"] for i in groups["dev"]):
            models[seed], params = fit(plan,cases,rows)
            freeze(root / "private" / f"fit-{seed}.json",params)
            progress["fits"].append(seed)
    save(root / "progress.json", progress)
    print(progress)
    if any(v is None for rows in all_rows.values() for row in rows.values() for v in row.values()):
        return False
    groups.pop("dev")
    groups["all_test"] = groups["primary"] + groups["pilot"]
    groups["primary_no_literal"] = [i for i in groups["primary"] if not mentioned(cases[i])]
    results = {}
    for group, ids in groups.items():
        by_seed = {seed:summary(ids,cases,rows,models[seed]) for seed,rows in all_rows.items()}
        differences = [sum(int(norm_name(rows[i]["blind"]["prediction"]) == norm_name(cases[i].gold))
                           - int(norm_name(rows[i]["b0"]["prediction"]) == norm_name(cases[i].gold))
                           for rows in all_rows.values()) / len(SEEDS) for i in ids]
        same = {s:sum(len({norm_name(rows[i][s]["prediction"]) for rows in all_rows.values()}) == 1
                      for i in ids)/len(ids) for s in SYSTEMS}
        results[group] = dict(by_seed=by_seed, delta_blind_b0=sum(differences)/len(ids),
                              case_bootstrap95=M.bootstrap_ci(differences,n=10000,seed=2026),
                              unanimous_across_seeds=same)
    save(root / "report.json",clean(dict(mock=mock,groups=results)))
    return True


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--mock", action="store_true")
    mock = parser.parse_args().mock
    report(config.RESULTS_DIR / "phase3" / ("mock" if mock else "live"),mock)
