"""MAC fidelity check (supervisor point 4).

Our B2 replaces AutoGen's LLM-picked speaker ("auto") with a fixed round-robin
order. To show this does not change MAC's results much, the same cases are run
with both speaker modes (b2 and b2_llm_speaker, same model, same prompts, same
caps) and compared case by case: accuracy, whether the two modes reach the
same final diagnosis, conversation length, cost, and how the LLM selector
actually ordered the speakers.
"""
from __future__ import annotations

import json
from collections import Counter

import numpy as np

from ..pipeline.runner import load_runs
from ..tools import Orphadata, diagnosis_match
from . import metrics as M
from .report import eval_dir

RR, LLM = "b2_mac", "b2_mac_llm_speaker"


def _scores(mock: bool, system: str, stage: str) -> dict:
    p = eval_dir(mock) / f"scores_{system}_{stage}.jsonl"
    if not p.exists():
        return {}
    return {r["case_id"]: r for r in (json.loads(l) for l in p.read_text().splitlines() if l.strip())}


def mac_fidelity(mock: bool, stage: str = "initial") -> dict:
    orpha = Orphadata(offline=mock)
    rr = {r.case_id: r for r in load_runs(RR, stage, mock) if r.prediction}
    llm = {r.case_id: r for r in load_runs(LLM, stage, mock) if r.prediction}
    s_rr, s_llm = _scores(mock, RR, stage), _scores(mock, LLM, stage)
 
    ids = sorted(
        i for i in (set(rr) & set(llm) & set(s_rr) & set(s_llm))
        if s_rr[i].get("top1_correct") is not None
        and s_llm[i].get("top1_correct") is not None
    )

    if not ids:
        raise RuntimeError(
            "No cases have valid Top-1 scores in both speaker modes. "
            "Complete and evaluate b2 and b2_llm_speaker on matching cases."
        )
    per_case, sel = [], Counter()
    fallback = []
    for i in ids:
        a, b = rr[i], llm[i]
        same = diagnosis_match(a.prediction, b.prediction, orpha).match
        seq = b.detail.get("speaker_sequence", [])[1:]
        sel.update(x for x in seq if x != "Admin")
        fallback += [x.get("fallback", False) for x in b.detail.get("selections", [])]
        per_case.append({"case_id": i, "gold": a.gold, "round_robin": a.prediction, "llm_speaker": b.prediction,
                         "rr_correct": s_rr[i]["top1_correct"], "llm_correct": s_llm[i]["top1_correct"],
                         "same_final_diagnosis": bool(same),
                         "rr_messages": a.detail.get("n_messages"), "llm_messages": b.detail.get("n_messages"),
                         "rr_tokens": a.usage.get("total_tokens", 0), "llm_tokens": b.usage.get("total_tokens", 0),
                         "llm_speaker_order": seq})
    rrc = [c["rr_correct"] for c in per_case]
    llc = [c["llm_correct"] for c in per_case]
    res = {"stage": stage, "n": len(ids),
           "top1_round_robin": M.accuracy(rrc), "top1_llm_speaker": M.accuracy(llc),
           "same_correctness": M.accuracy([x == y for x, y in zip(rrc, llc)]),
           "same_final_diagnosis": M.accuracy([c["same_final_diagnosis"] for c in per_case]),
           "mcnemar": M.mcnemar_exact(rrc, llc),
           "mean_messages_rr": float(np.mean([c["rr_messages"] for c in per_case])),
           "mean_messages_llm": float(np.mean([c["llm_messages"] for c in per_case])),
           "mean_tokens_rr": float(np.mean([c["rr_tokens"] for c in per_case])),
           "mean_tokens_llm": float(np.mean([c["llm_tokens"] for c in per_case])),
           "llm_speaker_turns": dict(sel), "selector_fallback_rate": M.accuracy(fallback) if fallback else None,
           "cases": per_case}
    out = eval_dir(mock)
    (out / f"mac_fidelity_{stage}.json").write_text(json.dumps(res, indent=1, default=str))
    md = _markdown(res)
    (out / f"mac_fidelity_{stage}.md").write_text(md)
    print(md)
    return res


def _p(v):
    return "-" if v is None or v != v else f"{100 * v:.0f}%"


def _markdown(r: dict) -> str:
    lines = [f"# MAC fidelity: round-robin vs. AutoGen-style LLM speaker selection ({r['stage']}, n = {r['n']})", "",
             "| Speaker order | Top-1 | Messages / case | Tokens / case |", "|---|---|---|---|",
             f"| Round-robin (our B2) | {_p(r['top1_round_robin'])} | {r['mean_messages_rr']:.1f} | {r['mean_tokens_rr']:,.0f} |",
             f"| LLM-selected (AutoGen 'auto') | {_p(r['top1_llm_speaker'])} | {r['mean_messages_llm']:.1f} | "
             f"{r['mean_tokens_llm']:,.0f} |", "",
             f"- Same correct/wrong outcome on {_p(r['same_correctness'])} of cases; same final diagnosis on "
             f"{_p(r['same_final_diagnosis'])}.",
             f"- McNemar exact p = {r['mcnemar']['p_value']:.2f} (round-robin only correct {r['mcnemar']['a_only']}, "
             f"LLM-selected only correct {r['mcnemar']['b_only']}).",
             f"- Turns given by the LLM selector: {', '.join(f'{k} {v}' for k, v in sorted(r['llm_speaker_turns'].items()))}"
             + (f"; selector answer unusable (round-robin fallback) on {_p(r['selector_fallback_rate'])} of turns."
                if r['selector_fallback_rate'] is not None else "."), "",
             "| Case | Gold | Round-robin | LLM-selected |", "|---|---|---|---|"]
    for c in r["cases"]:
        mark = lambda ok: "correct" if ok else "wrong"
        lines.append(f"| {c['case_id']} | {c['gold']} | {c['round_robin']} ({mark(c['rr_correct'])}) | "
                     f"{c['llm_speaker']} ({mark(c['llm_correct'])}) |")
    return "\n".join(lines) + "\n"
