"""Paired pilot analyses. One observation per case, never per seed."""
import json
import numpy as np
from veridx import config
from veridx.eval import metrics as M
from veridx.phase3 import save, read
from veridx.tools.text import norm_name


def paired(a,b):
    diff = np.asarray(b,int)-np.asarray(a,int)
    loo = (diff.sum()-diff)/(len(diff)-1)
    return dict(n=len(diff),b0=sum(a),veridx=sum(b),delta=float(diff.mean()),
                ci95=M.bootstrap_ci(diff,n=10000,seed=2026), **M.mcnemar_exact(a,b),
                leave_one_out=[float(loo.min()),float(loo.max())])


def main():
    ids = read(config.SPLITS_DIR/"eval_test20_v1.json")["case_ids"]
    def load(system):
        file = config.RESULTS_DIR/f"eval/live/scores_{system}_initial_test.jsonl"
        rows = [json.loads(line) for line in file.read_text().splitlines()]
        return {r["case_id"]:r for r in rows if r["case_id"] in ids and r["top1_correct"] is not None}
    a,b = load("b0_single"),load("veridx")
    common = sorted(a.keys() & b.keys())
    def labels(rows,lexical=False):
        return [norm_name(rows[i]["prediction"]) == norm_name(rows[i]["gold"]) if lexical
                else rows[i]["top1_correct"] for i in common]
    y = np.array(labels(b),int)
    raw,cal = [np.array([b[i][k] for i in common]) for k in ("raw_score","confidence")]
    loss = (cal-y)**2-(raw-y)**2
    bounds = [(sum(r["top1_correct"] for r in rows.values()),len(ids)-len(rows)) for rows in (a,b)]
    (ca,ma),(cb,mb) = bounds
    old = read(config.ROOT/"paper/analysis/derived_results.json")["paired_b0_veridx"]["case_ids"]
    oldrows = [b[i] for i in old]
    def kappa(rows):
        return M.mean_pairwise_kappa({k:[r["agent_correct"][k] for r in rows]
                                      for k in rows[0]["agent_correct"]})
    results = dict(ids=common,original_subset=paired([a[i]["top1_correct"] for i in old],
                                                     [b[i]["top1_correct"] for i in old]),
                   original_subset_kappa_on_current_rows=kappa(oldrows),
                   current_kappa=kappa(list(b.values())),
                   available={s:dict(n=len(data),correct=sum(r["top1_correct"] for r in data.values()))
                              for s,data in (("b0",a),("veridx",b))}, adjudicated=paired(labels(a),labels(b)),
                   lexical=paired(labels(a,True),labels(b,True)),
                   missing_delta_bounds=[(cb-ca-ma)/len(ids),(cb+mb-ca)/len(ids)],
                   brier_delta=float(loss.mean()),brier_ci95=M.bootstrap_ci(loss,n=10000,seed=2026),
                   ece_by_bins={k:[M.ece(p,y,k) for p in (raw,cal)] for k in (3,5,10,15)})
    save(config.RESULTS_DIR/"audit/paired.json",results)
    print(results)


if __name__ == "__main__":
    main()
