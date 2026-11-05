"""Evidence checker on REAL proposer mistakes (supervisor point 2).

Planted errors (eval/planted.py) are edits we made ourselves, so they are easier
to catch than the mistakes a model actually makes. Here we look only at real
proposals and ask: when the proposed diagnosis is wrong (judged against the
gold label), does the evidence checker raise a flag, and how often does it raise
one when the proposal is right (false alarm)?

Two sources of real proposals:
  veridx  the first proposal of each VeriDx run, with the claim checks and
          verdicts made on it (claim_history[0], verdict_history[0]);
  b0      the B0 single-LLM answers: their rationales are sent through the same
          claim extractor + evidence checker (live calls, cached).

Flags:
  contradicted  at least one claim CONTRADICTED by the case record
  unsupported   at least one claim CONTRADICTED or NOT_FOUND
  verifier      at least one verifier says REFUTE (VeriDx only)
  not_accepted  VeriDx did not accept the first proposal (re-proposed or escalated)
Detection rate = P(flag | proposal wrong); false-alarm rate = P(flag | proposal right).
The share of non-supported claims is also scored as a continuous signal (AUROC).
"""
from __future__ import annotations

import json

import numpy as np

from .. import config
from ..agents import AgentError, check_claims, extract_claims
from ..data import load_cases
from ..llm import LLMClient
from ..llm.client import ProviderUnavailable
from ..pipeline.runner import load_runs
from ..schemas import Proposal
from ..tools import Orphadata
from . import metrics as M
from .report import eval_dir

FLAGS = ("contradicted", "unsupported", "verifier", "not_accepted")


def _scores(mock: bool, system: str) -> dict:
    out = {}
    for stage in ("initial", "follow_up"):
        p = eval_dir(mock) / f"scores_{system}_{stage}.jsonl"
        if p.exists():
            for line in p.read_text().splitlines():
                if line.strip():
                    r = json.loads(line)
                    out[(r["case_id"], r["stage"])] = r
    return out


def _check_flags(checks: list[dict]) -> dict:
    labels = [c["label"] for c in checks]
    n = len(labels)
    return {"n_claims": n, "contradicted": any(l == "CONTRADICTED" for l in labels),
            "unsupported": any(l != "SUPPORTED" for l in labels),
            "unsupported_share": (sum(l != "SUPPORTED" for l in labels) / n) if n else None,
            "n_contradicted": sum(l == "CONTRADICTED" for l in labels),
            "n_not_found": sum(l == "NOT_FOUND" for l in labels)}


def _veridx_items(mock: bool, system: str) -> list[dict]:
    scores = _scores(mock, system)
    items = []
    for stage in ("initial", "follow_up"):
        for r in load_runs(system, stage, mock):
            s = scores.get((r.case_id, stage))
            if not s:
                continue
            first_correct = s["initial_correct"] if s.get("initial_correct") is not None else s["top1_correct"]
            hist = r.detail.get("claim_history") or (
                [{"diagnosis": r.initial_prediction, "checks": r.detail.get("claim_checks", []),
                  "claims": r.detail.get("claims", [])}] if r.detail.get("loops", 0) == 0 else [])
            if first_correct is None or not hist or not hist[0]["checks"]:
                continue
            vh = r.detail.get("verdict_history") or [[]]
            item = {"source": "veridx", "case_id": r.case_id, "stage": stage, "gold": r.gold,
                    "proposal": hist[0]["diagnosis"], "wrong": not first_correct,
                    **_check_flags(hist[0]["checks"]),
                    "verifier": any(v["verdict"] == "REFUTE" for v in vh[0]),
                    "not_accepted": r.detail.get("loops", 0) > 0 or r.decision != "ACCEPT",
                    "flagged_claims": [c["text"] for c, k in zip(hist[0]["claims"], hist[0]["checks"])
                                       if k["label"] == "CONTRADICTED"][:3]}
            items.append(item)
    return items


def _b0_items(client: LLMClient, max_claims: int) -> list[dict]:
    scores = _scores(client.mock, "b0_single")
    cases = {c.case_id: c for c in load_cases()}
    orpha = Orphadata(offline=client.mock)
    items = []
    for stage in ("initial", "follow_up"):
        for r in load_runs("b0_single", stage, client.mock):
            s = scores.get((r.case_id, stage))
            rationale = r.detail.get("rationale", "")
            if not s or s.get("top1_correct") is None or not r.prediction or not rationale:
                continue
            prop = Proposal(most_likely_diagnosis=r.prediction, differential=r.differential_raw, rationale=rationale)
            try:
                claims = extract_claims(client, prop, max_claims)
                checks = check_claims(client, claims, cases[r.case_id].text(stage), prop, orpha)
            except (AgentError, ProviderUnavailable) as e:
                print(f"  b0 case {r.case_id}/{stage}: skipped ({str(e)[:80]})")
                continue
            if not checks:
                continue
            cd = [c.model_dump() for c in checks]
            items.append({"source": "b0", "case_id": r.case_id, "stage": stage, "gold": r.gold,
                          "proposal": r.prediction, "wrong": not s["top1_correct"], **_check_flags(cd),
                          "flagged_claims": [c.text for c, k in zip(claims, checks) if k.label == "CONTRADICTED"][:3]})
    return items


def _rates(items: list[dict], flag: str) -> dict:
    wrong = [i[flag] for i in items if i["wrong"] and flag in i]
    right = [i[flag] for i in items if not i["wrong"] and flag in i]
    return {"detection": M.accuracy(wrong), "detection_ci": M.bootstrap_ci([float(x) for x in wrong]),
            "false_alarm": M.accuracy(right), "n_wrong": len(wrong), "n_right": len(right)}


def summarise(items: list[dict]) -> dict:
    res = {"n": len(items), "n_wrong": sum(i["wrong"] for i in items),
           "n_right": sum(not i["wrong"] for i in items), "flags": {}}
    for f in FLAGS:
        if any(f in i for i in items):
            res["flags"][f] = _rates(items, f)
    sh = [(i["unsupported_share"], i["wrong"]) for i in items if i["unsupported_share"] is not None]
    if sh:
        res["unsupported_share_auroc"] = M.auroc([s for s, _ in sh], [w for _, w in sh])
        res["mean_unsupported_share_wrong"] = float(np.mean([s for s, w in sh if w])) if any(w for _, w in sh) else None
        res["mean_unsupported_share_right"] = float(np.mean([s for s, w in sh if not w])) if any(not w for _, w in sh) else None
    return res


def error_analysis(client: LLMClient, sources: list[str], system: str = "veridx", max_claims: int = 12) -> dict:
    items = []
    if "veridx" in sources:
        items += _veridx_items(client.mock, system)
    if "b0" in sources:
        items += _b0_items(client, max_claims)
    if not items:
        raise RuntimeError("no scored runs with claim checks found; run and evaluate the systems first")
    res = {"by_source": {s: summarise([i for i in items if i["source"] == s]) for s in sources
                         if any(i["source"] == s for i in items)},
           "pooled": summarise(items)}
    planted = eval_dir(client.mock) / "planted_errors.json"
    if planted.exists():
        res["planted"] = json.loads(planted.read_text())
    out = eval_dir(client.mock)
    out.mkdir(parents=True, exist_ok=True)
    (out / "real_errors.json").write_text(json.dumps(res, indent=1, default=str))
    (out / "real_errors_items.jsonl").write_text("".join(json.dumps(i, default=str) + "\n" for i in items))
    md = _markdown(res, items)
    (out / "real_errors.md").write_text(md)
    print(md)
    return res


def _p(v):
    return "-" if v is None or v != v else f"{100 * v:.0f}%"


def _markdown(res: dict, items: list[dict]) -> str:
    lines = ["# Evidence checker on real proposer mistakes", "",
             "Detection = share of WRONG proposals that raise the flag; false alarm = share of RIGHT proposals "
             "that raise it.", "",
             "| Source | Flag | Wrong proposals | Detection [95% CI] | Right proposals | False alarm |",
             "|---|---|---|---|---|---|"]
    for src, s in list(res["by_source"].items()) + [("pooled", res["pooled"])]:
        for f, r in s["flags"].items():
            ci = r["detection_ci"]
            lines.append(f"| {src} | {f} | {r['n_wrong']} | {_p(r['detection'])} [{_p(ci[0])}, {_p(ci[1])}] | "
                         f"{r['n_right']} | {_p(r['false_alarm'])} |")
    p = res["pooled"]
    if "unsupported_share_auroc" in p:
        lines += ["", f"Share of claims not supported by the record: wrong proposals "
                      f"{_p(p['mean_unsupported_share_wrong'])}, right proposals {_p(p['mean_unsupported_share_right'])}; "
                      f"AUROC for telling them apart {p['unsupported_share_auroc']:.2f} (0.5 = chance)."]
    if "planted" in res:
        cl = res["planted"]["claim_level"]
        lines += ["", f"For comparison, planted errors: claim-level recall {_p(cl['recall'])}, "
                      f"precision {_p(cl['precision'])} on {res['planted']['n_planted']} planted claims."]
    ex = [i for i in items if i["wrong"] and i.get("flagged_claims")][:5]
    if ex:
        lines += ["", "Examples of contradicted claims in wrong proposals:", ""]
        for i in ex:
            lines.append(f"- case {i['case_id']} ({i['stage']}), proposed *{i['proposal']}*, gold *{i['gold']}*: "
                         f"\"{i['flagged_claims'][0][:140]}\"")
    return "\n".join(lines) + "\n"
