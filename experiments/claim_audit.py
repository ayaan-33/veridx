"""Offline, post-hoc audit. No patient labels, edit metadata or live API calls at prediction time."""
import json
import re
from collections import Counter
from pathlib import Path

import numpy as np

from veridx import config
from veridx.data import load_cases
from veridx.phase3 import digest, read, save
from veridx.tools.case_search import case_search
from veridx.tools.text import tokenize

OUT = config.RESULTS_DIR / "audit"
PAIRS = (("left","right"), ("positive","negative"), ("male","female"), ("present","absent"),
         ("elevated","low"), ("increased","decreased"), ("bilateral","unilateral"))
NUM = re.compile(r"\b\d+(?:\.\d+)?\b")
PATIENT = {"history","test_result","finding"}


def inspect_claim(text, kind, case, threshold=.30, local=True):
    if kind not in PATIENT:
        return {"status":"external_review", "flag":False}
    query = set(tokenize(text))
    hits = case_search(text, case, k=3)
    passages = [h.sentence for h in hits] if local else [case]
    def overlap(sentence):
        return len(query.intersection(tokenize(sentence))) / max(1, len(query))
    evidence = max(passages, key=overlap, default="")
    score = overlap(evidence)
    reason = "lexical_match"
    if score < threshold:
        reason = "weak_evidence"
    elif local:
        words, source = set(tokenize(evidence)), set(tokenize(case))
        if set(NUM.findall(text)) - set(NUM.findall(case)):
            reason = "unmatched_number"
        elif any(x in query and x not in source and y in words
                 for a,b in PAIRS for x,y in ((a,b),(b,a))):
            reason = "opposing_attribute"
        elif bool({"no","without","denies","denied","not"} & set(text.lower().split())) != bool(
                {"no","without","denies","denied","not"} & set(evidence.lower().split())):
            reason = "check_negation"
    return dict(status=reason, flag=reason!="lexical_match", overlap=score,
                offset=case.find(evidence) if evidence else None, length=len(evidence))


def counts(rows):
    return [sum(a and b for a,b in rows),sum(a and not b for a,b in rows),
            sum(not a and b for a,b in rows)]


def metrics(c):
    tp,fp,fn = map(int,c)
    return dict(tp=tp,fp=fp,fn=fn,precision=tp/max(1,tp+fp),recall=tp/max(1,tp+fn),
                f1=2*tp/max(1,2*tp+fp+fn))


def bootstrap(groups):
    data = np.array(groups)
    idx = np.random.default_rng(2026).integers(len(data),size=(10000,len(data)))
    tp,fp,fn = data[idx].sum(axis=1).transpose(2,1,0)
    f = 2*tp/np.maximum(1,2*tp+fp+fn)
    return {k:np.quantile(v,[.025,.975]).tolist() for k,v in
            (("local",f[0]),("whole_record",f[1]),("difference",f[0]-f[1]))}


def main():
    cases = {c.case_id:c for c in load_cases()}
    if digest(config.DATASET_PATH) != config.experiment_config()["dataset_sha256"]:
        raise ValueError("Unexpected dataset")
    path = config.DATA_DIR / "planted/live_planted_v1.jsonl"
    rows = [json.loads(line) for line in path.read_text().splitlines()]
    allowed = set(read(config.SPLIT_PATH)["dev"] + read(config.SPLITS_DIR/"eval_test20_v1.json")["case_ids"])
    if len({r["case_id"] for r in rows}) != len(rows) or any(r["case_id"] not in allowed for r in rows):
        raise ValueError("Expected one rationale per development or pilot case")
    results, trace, edits = {}, [], Counter()
    for threshold in (.2,.3,.4):
        groups = []
        for row in rows:
            cid = row["case_id"]
            case = cases[cid].text(row["stage"])
            pairs = [[],[]]
            for claim in row["claims"]:
                predictions = [inspect_claim(claim["text"],claim["kind"],case,threshold,local)
                               for local in (True,False)]
                for group,pred in zip(pairs,predictions):
                    group.append((pred["flag"],claim["planted"]))
                if threshold == .3:
                    trace.append(dict(case_id=cid,claim_id=claim["claim_id"],**predictions[0]))
                    if claim["planted"]:
                        edits[claim["perturbation"]] += 1
                        edits[claim["perturbation"]+"_detected"] += int(predictions[0]["flag"])
            groups.append([counts(p) for p in pairs])
        local,whole = np.sum(groups,axis=0)
        results[str(threshold)] = dict(local=metrics(local),whole_record=metrics(whole),
                                       case_bootstrap95=bootstrap(groups))
    save(OUT/"claim_trace.json",trace)
    save(OUT/"claim_audit.json",dict(cases=len(rows),claims=len(trace),edits=dict(edits),
         status=dict(Counter(r["status"] for r in trace)),thresholds=results,source=digest(path)))
    print(results["0.3"],edits)


if __name__ == "__main__":
    main()
