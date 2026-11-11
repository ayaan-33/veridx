"""Phase 2 report builder: E1-E6 tables, gap-resolution table, figure data and
trace samples, all computed from the saved score and run files.

Every number in these outputs is recomputed from `results/eval/live/**/scores_*.jsonl`
and `results/runs/live/**`, so the paper and README tables can always be traced
back to (and regenerated from) the repository:

    python -m veridx phase2-report

Outputs
  results/phase2/*.md|*.csv|*.json   tables used in the README and the paper
  paper/generated/*.tex              the same tables as LaTeX (IEEE two-column)
  logs/sample/*.json                 representative success / failure trajectories
"""
from __future__ import annotations

import csv
import json
import math
from pathlib import Path

import numpy as np

from .. import config
from ..pipeline.runner import load_runs, system_display_name
from . import metrics as M
from .report import eval_dir

TEST_IDS = config.ROOT / "data" / "splits" / "eval_test20_v1.json"
STAGE = "initial"
OUT = config.RESULTS_DIR / "phase2"
TEX = config.ROOT / "paper" / "generated"
TRACES = config.ROOT / "logs" / "sample"

# Published base-paper numbers (Chen et al., npj Digit. Med. 2025, GPT-4, 302 cases,
# first visit). TAKEN FROM THE PAPER, not reproduced by us.
PUBLISHED = {"gpt4_single_top1": 0.1965, "gpt4_mac_top1": 0.3411}

MAIN = [("E1", "b0", "B0: single LLM (gpt-oss-120b)"),
        ("E2", "b2", "B2: MAC re-implementation (gpt-oss-120b)"),
        ("E3", "veridx", "VeriDx (full system)")]
ABLATIONS = [("veridx", "Full VeriDx"),
             ("veridx_same_model", "Gap 1: three copies of one verifier model"),
             ("veridx_1v", "Gap 1: one verifier only"),
             ("veridx_no_calibration", "Gap 2: no calibrator (raw score)"),
             ("veridx_no_claims", "Gap 3: no claim-level checking"),
             ("veridx_no_loop", "No re-proposal loop")]


# ------------------------------------------------------------------ loading
def test_ids() -> set[int]:
    return set(json.loads(TEST_IDS.read_text(encoding="utf-8"))["case_ids"])


def rows_for(key: str, repeat: int = 0, ids: set[int] | None = None) -> list[dict]:
    name = system_display_name(key)
    p = eval_dir(False, repeat) / f"scores_{name}_{STAGE}.jsonl"
    if not p.exists():
        return []
    ids = test_ids() if ids is None else ids
    rows = [json.loads(l) for l in p.read_text(encoding="utf-8").splitlines() if l.strip()]
    return [r for r in rows if r["case_id"] in ids]


def _mean(xs):
    xs = [x for x in xs if x is not None and not (isinstance(x, float) and math.isnan(x))]
    return float(np.mean(xs)) if xs else float("nan")


def stats(rows: list[dict]) -> dict:
    done = [r for r in rows if r.get("top1_method") != "not_run"]
    scored = [r for r in done if r.get("top1_correct") is not None]
    top1 = [bool(r["top1_correct"]) for r in scored]
    s = {"n_planned": len(test_ids()), "n_rows": len(rows), "n_done": len(done), "n_scored": len(scored),
         "top1": M.accuracy(top1), "top1_ci": M.bootstrap_ci([float(x) for x in top1]),
         "top5": M.accuracy([bool(r["top5_correct"]) for r in scored if r.get("top5_correct") is not None]),
         "tokens": _mean([r.get("tokens") for r in done]), "calls": _mean([r.get("calls") for r in done]),
         "latency": _mean([r.get("latency_s") for r in done]),
         "tool_calls": _mean([r.get("tool_calls") for r in done]),
         "failed_runs": sum(1 for r in rows if r.get("top1_method") == "not_run"),
         "judge_failed": sum(1 for r in done if r.get("top1_correct") is None)}
    conf = [(r["confidence"], bool(r["top1_correct"])) for r in scored if r.get("confidence") is not None]
    raw = [(r["raw_score"], bool(r["top1_correct"])) for r in scored if r.get("raw_score") is not None]
    if conf:
        c, y = zip(*conf)
        s.update(ece=M.ece(c, y), ece_ci=M.bootstrap_metric_ci(M.ece, c, y), brier=M.brier(c, y),
                 aurc=M.aurc(c, y), sel80=M.selective_accuracy(c, y, 0.8))
    if raw:
        c, y = zip(*raw)
        s.update(ece_raw=M.ece(c, y), ece_raw_ci=M.bootstrap_metric_ci(M.ece, c, y), brier_raw=M.brier(c, y),
                 aurc_raw=M.aurc(c, y))
    dec = [r for r in scored if r.get("decision")]
    if dec:
        s["escalation"] = sum(r["decision"] == "ESCALATE" for r in dec) / len(dec)
        acc = [bool(r["top1_correct"]) for r in dec if r["decision"] == "ACCEPT"]
        s["accepted_acc"] = M.accuracy(acc)
        s["n_accepted"] = len(acc)
    fl = [r for r in scored if r.get("initial_correct") is not None]
    if fl:
        s.update(M.flip_rates([r["initial_correct"] for r in fl], [r["top1_correct"] for r in fl]))
    agents = sorted({a for r in scored for a in (r.get("agent_correct") or {})})
    if len(agents) >= 2:
        common = [r for r in scored if all((r.get("agent_correct") or {}).get(a) is not None for a in agents)]
        if common:
            s["error_kappa"] = M.mean_pairwise_kappa({a: [r["agent_correct"][a] for r in common] for a in agents})
    return s


PRIMARY = {"claim_extractor": "openai/gpt-oss-20b", "evidence_checker": "openai/gpt-oss-20b",
           "verifier_c": "openai/gpt-oss-20b", "verifier_b": "gemini-3.5-flash-lite"}


def fallback_share(key: str, repeat: int = 0) -> tuple[int, int]:
    """(runs in which some role was answered by a fallback model, runs checked),
    read from the per-call log saved in each run file."""
    ids = test_ids()
    runs = [r for r in load_runs(system_display_name(key), STAGE, False, repeat=repeat) if r.case_id in ids]
    used = 0
    for r in runs:
        calls = r.detail.get("llm_calls", [])
        if any(c.get("role") in PRIMARY and (c.get("response") or {}).get("model") not in (None, PRIMARY[c["role"]])
               for c in calls):
            used += 1
    return used, len(runs)


def trials(key: str, repeats=(0, 1, 2)) -> dict:
    """Mean and sample SD of top-1 across independent trials on the same cases."""
    per = []
    for rep in repeats:
        rows = rows_for(key, rep)
        st = stats(rows) if rows else None
        if st and st["n_scored"]:
            per.append({"repeat": rep, "n": st["n_scored"], "top1": st["top1"], "tokens": st["tokens"],
                        "latency": st["latency"]})
    vals = [p["top1"] for p in per]
    return {"trials": per, "n_trials": len(per), "top1_mean": _mean(vals),
            "top1_sd": float(np.std(vals, ddof=1)) if len(vals) > 1 else None}


# ------------------------------------------------------------------ formatting
def pct(v, d=1):
    return "–" if v is None or (isinstance(v, float) and math.isnan(v)) else f"{100 * v:.{d}f}%"


def num(v, d=3):
    return "–" if v is None or (isinstance(v, float) and math.isnan(v)) else f"{v:.{d}f}"


def ci(v):
    return "–" if not v or any(isinstance(x, float) and math.isnan(x) for x in v) else f"[{100*v[0]:.0f}, {100*v[1]:.0f}]"


def _write(name: str, header: list[str], rows: list[list], caption: str, label: str, colspec: str | None = None):
    OUT.mkdir(parents=True, exist_ok=True)
    TEX.mkdir(parents=True, exist_ok=True)
    with open(OUT / f"{name}.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(header)
        w.writerows(rows)
    md = ["| " + " | ".join(header) + " |", "|" + "---|" * len(header)]
    md += ["| " + " | ".join(str(c) for c in r) + " |" for r in rows]
    (OUT / f"{name}.md").write_text(f"**{caption}**\n\n" + "\n".join(md) + "\n", encoding="utf-8")
    esc = lambda x: (str(x).replace("%", r"\%").replace("&", r"\&").replace("_", r"\_")
                     .replace("±", r"$\pm$").replace("–", "--").replace("κ", r"$\kappa$"))
    spec = colspec or ("l" + "c" * (len(header) - 1))
    wide = len(header) >= 5          # wide tables span both IEEE columns and are scaled to fit
    env = "table*" if wide else "table"
    tex = [rf"\begin{{{env}}}[t]", r"\centering", r"\footnotesize", r"\setlength{\tabcolsep}{3pt}",
           rf"\caption{{{esc(caption)}}}", rf"\label{{{label}}}"]
    if wide:
        tex.append(r"\resizebox{\ifdim\width>\textwidth\textwidth\else\width\fi}{!}{%")  # shrink only
    tex += [rf"\begin{{tabular}}{{{spec}}}", r"\toprule",
            " & ".join(rf"\textbf{{{esc(h)}}}" for h in header) + r" \\", r"\midrule"]
    tex += [" & ".join(esc(c) for c in r) + r" \\" for r in rows]
    tex += [r"\bottomrule", r"\end{tabular}"] + (["}"] if wide else []) + [rf"\end{{{env}}}"]
    (TEX / f"{name}.tex").write_text("\n".join(tex) + "\n", encoding="utf-8")


# ------------------------------------------------------------------ build
def build() -> dict:
    res = {"stage": STAGE, "test_ids": sorted(test_ids()), "published": PUBLISHED, "systems": {}, "trials": {}}
    keys = ["b0", "b2", "veridx"] + [k for k, _ in ABLATIONS if k != "veridx"]
    for k in keys:
        res["systems"][k] = stats(rows_for(k))
    for k in ("b0", "veridx"):
        res["trials"][k] = trials(k)
    S, T = res["systems"], res["trials"]

    # E1-E3 main comparison
    main = []
    for exp, k, label in MAIN:
        s = S[k]
        tr = T.get(k)
        top1 = (f"{pct(tr['top1_mean'])} ± {pct(tr['top1_sd'])}" if tr and tr["top1_sd"] is not None
                else pct(s["top1"]))
        main.append([exp, label, f"{s['n_scored']}/{s['n_planned']}", tr["n_trials"] if tr else (1 if s["n_scored"] else 0),
                     top1, ci(s["top1_ci"]), pct(s["top5"]), f"{s['tokens']:,.0f}" if s["n_done"] else "–",
                     num(s["calls"], 1), num(s["latency"], 1)])
    main.append(["E2", "Base paper, GPT-4 MAC (published, 302 cases)", "302", "–", pct(PUBLISHED["gpt4_mac_top1"]),
                 "–", "–", "–", "–", "–"])
    main.append(["E2", "Base paper, GPT-4 single agent (published)", "302", "–", pct(PUBLISHED["gpt4_single_top1"]),
                 "–", "–", "–", "–", "–"])
    _write("e1_e3_main", ["Exp.", "System", "Scored", "Trials", "Top-1 (mean ± SD)", "95% CI (trial 0)", "Top-5",
                          "Tokens/case", "Calls/case", "Latency s"], main,
           "E1-E3: first-visit accuracy on the fixed 20-case test set (published base-paper numbers are not reproduced)",
           "tab:main", "llcccccccc")

    # E4 gap-wise
    v, b2, sm, one, nocal, nocl = (S["veridx"], S["b2"], S["veridx_same_model"], S["veridx_1v"],
                                    S["veridx_no_calibration"], S["veridx_no_claims"])
    planted = _load(eval_dir(False) / "planted_errors.json")
    real = _load(eval_dir(False) / "real_errors.json")
    g1 = [["Gap 1", "Flip-to-wrong rate (first vs. final answer)", pct(v.get("flip_to_wrong_rate")),
           pct(sm.get("flip_to_wrong_rate")), "–"],
          ["Gap 1", "Mean pairwise error κ between verifiers (lower = more independent)", num(v.get("error_kappa"), 2),
           num(sm.get("error_kappa"), 2), "–"],
          ["Gap 1", "Top-1 accuracy", pct(v["top1"]), pct(sm["top1"]), pct(b2["top1"])],
          ["Gap 2", "ECE, calibrated (dev-fitted Platt) [95% CI]",
           f"{num(v.get('ece'))} {ci2(v.get('ece_ci'))}", "–", "–"],
          ["Gap 2", "ECE, raw aggregator score [95% CI]", f"{num(v.get('ece_raw'))} {ci2(v.get('ece_raw_ci'))}", "–", "–"],
          ["Gap 2", "Brier (calibrated / raw)", f"{num(v.get('brier'))} / {num(v.get('brier_raw'))}", "–", "–"],
          ["Gap 2", "AURC (lower is better)", num(v.get("aurc")), "–", "–"],
          ["Gap 2", "Escalation rate; accuracy of accepted cases",
           f"{pct(v.get('escalation'))}; {pct(v.get('accepted_acc'))} (n={v.get('n_accepted', 0)})",
           f"{pct(nocal.get('escalation'))}; {pct(nocal.get('accepted_acc'))}", "no abstention"],
          ["Gap 3", "Planted errors: claim-level F1 (holistic F1)",
           f"{num(_g(planted, 'claim_level', 'f1'), 2)} ({num(_g(planted, 'holistic', 'f1'), 2)})", "–", "–"],
          ["Gap 3", "Real wrong proposals flagged (any contradicted claim)",
           pct(_g(real, "pooled", "flags", "contradicted", "detection")), "–", "–"],
          ["Gap 3", "Top-1 accuracy without claim checking", pct(v["top1"]), pct(nocl["top1"]), "–"]]
    _write("e4_gapwise", ["Gap", "Metric", "VeriDx", "Ablation / comparison", "B2 (MAC)"], g1,
           "E4: gap-wise metrics on the test set (comparison column: same-model, no-calibration or no-claims variant)",
           "tab:gapwise", "llccc")

    # E5 ablations
    abl = []
    for k, label in ABLATIONS:
        s = S[k]
        abl.append([label, f"{s['n_scored']}/{s['n_planned']}", pct(s["top1"]), pct(s["top5"]),
                    num(s.get("ece")), pct(s.get("escalation")), pct(s.get("accepted_acc")),
                    f"{s['tokens']:,.0f}" if s["n_done"] else "–"])
    _write("e5_ablation", ["Variant", "Scored", "Top-1", "Top-5", "ECE", "Escalated", "Acc. accepted", "Tokens/case"],
           abl, "E5: ablation study, removing one gap-specific component at a time (trial 0)", "tab:ablation",
           "lccccccc")

    # E6 efficiency and reliability
    eff = []
    for k, label in [("b0", "B0 single LLM"), ("b2", "B2 MAC"), ("veridx", "VeriDx")] + ABLATIONS[1:]:
        s = S[k]
        fb, nr = fallback_share(k) if k.startswith("veridx") else (0, 0)
        eff.append([label, f"{s['tokens']:,.0f}" if s["n_done"] else "–", num(s["calls"], 1), num(s["tool_calls"], 1),
                    num(s["latency"], 1), f"{s['failed_runs']}/{s['n_rows']}" if s["n_rows"] else "–",
                    str(s["judge_failed"]), f"{fb}/{nr}" if nr else "–"])
    _write("e6_efficiency", ["System", "Tokens/case", "LLM calls", "Tool calls", "Latency s", "Failed runs",
                             "Judge failures", "Runs with fallback model"], eff,
           "E6: cost, latency and reliability per case (trial 0; cached calls are excluded from latency only)",
           "tab:efficiency", "lccccccc")

    # gap-resolution table
    gap = gap_resolution(S, planted, real)
    _write("gap_resolution", ["Gap", "Method / component", "Metric", "Base paper result", "Our result", "Addressed?"],
           gap, "Gap-resolution table (first visit, fixed 20-case test set)", "tab:gaps", "p{1.0cm}p{4.2cm}p{3.6cm}p{3.0cm}p{4.6cm}p{1.6cm}")

    figures(res)
    paper_assets(res)
    traces = export_traces()
    res["trace_samples"] = traces
    (OUT / "phase2_summary.json").write_text(json.dumps(res, indent=1, default=str), encoding="utf-8")
    update_readme()
    write_facts(res)
    print((OUT / "gap_resolution.md").read_text(encoding="utf-8"))
    print((OUT / "e1_e3_main.md").read_text(encoding="utf-8"))
    return res


def write_facts(res: dict) -> None:
    """docs/paper_facts.md: every headline number with the file it comes from, so
    each number written in the paper can be traced to the repository."""
    S, T = res["systems"], res["trials"]
    src = "results/eval/live/scores_<system>_initial.jsonl (trial 0), repeat_N/ for trials 1-2"
    lines = ["# Facts for the paper (generated by `python -m veridx phase2-report`)", "",
             "Do not copy sentences from here into the paper; write the text yourselves.",
             f"Evaluation set: {len(res['test_ids'])} test cases, first visit "
             f"(`data/splits/eval_test20_v1.json`). Source of every per-system number: {src}.", "",
             "| Fact | Value | Source |", "|---|---|---|"]
    for k, label in [("b0", "B0"), ("b2", "B2 (MAC re-implementation)"), ("veridx", "VeriDx")] + ABLATIONS[1:]:
        s = S[k]
        lines.append(f"| {label}: top-1 (trial 0) | {pct(s['top1'])} on {s['n_scored']}/{s['n_planned']} cases, "
                     f"95% CI {ci(s['top1_ci'])} | scores_{system_display_name(k)}_initial.jsonl |")
        if s["n_done"]:
            lines.append(f"| {label}: tokens / calls / latency per case | {s['tokens']:,.0f} / {num(s['calls'], 1)} / "
                         f"{num(s['latency'], 1)} s | same |")
    for k in ("b0", "veridx"):
        t = T[k]
        lines.append(f"| {k}: top-1 over {t['n_trials']} trials | mean {pct(t['top1_mean'])}, SD "
                     f"{pct(t['top1_sd']) if t['top1_sd'] is not None else '–'} | results/phase2/phase2_summary.json |")
    v = S["veridx"]
    for key, label in (("ece", "VeriDx ECE (calibrated)"), ("ece_raw", "VeriDx ECE (raw)"), ("brier", "Brier"),
                       ("aurc", "AURC"), ("escalation", "escalation rate"), ("accepted_acc", "accuracy of accepted"),
                       ("flip_to_wrong_rate", "flip-to-wrong"), ("error_kappa", "verifier error kappa")):
        if key in v:
            val = pct(v[key]) if key in ("escalation", "accepted_acc", "flip_to_wrong_rate") else num(v[key])
            lines.append(f"| {label} | {val} | results/phase2/e4_gapwise.csv |")
    lines.append(f"| Published base paper, GPT-4 MAC, first visit | {pct(PUBLISHED['gpt4_mac_top1'])} | Chen et al. 2025 (taken, not reproduced) |")
    lines.append(f"| Published base paper, GPT-4 single agent, first visit | {pct(PUBLISHED['gpt4_single_top1'])} | Chen et al. 2025 |")
    (config.ROOT / "docs" / "paper_facts.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def update_readme() -> None:
    """Put the generated tables between the markers in README.md, so the README
    always shows exactly the numbers stored in results/phase2/."""
    readme = config.ROOT / "README.md"
    text = readme.read_text(encoding="utf-8")
    start, end = "<!-- PHASE2_RESULTS_START -->", "<!-- PHASE2_RESULTS_END -->"
    if start not in text or end not in text:
        return
    parts = [(OUT / f"{n}.md").read_text(encoding="utf-8") for n in
             ("gap_resolution", "e1_e3_main", "e4_gapwise", "e5_ablation", "e6_efficiency") if (OUT / f"{n}.md").exists()]
    body = "\n".join(parts)
    head, rest = text.split(start, 1)
    _, tail = rest.split(end, 1)
    readme.write_text(head + start + "\n" + body + "\n" + end + tail, encoding="utf-8")


def ci2(v):
    return "–" if not v else f"[{num(v[0], 2)}, {num(v[1], 2)}]"


def _load(p: Path) -> dict:
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}


def _g(d: dict, *keys):
    for k in keys:
        if not isinstance(d, dict) or k not in d:
            return None
        d = d[k]
    return d


def _verdict(ok: bool | None, partial: bool) -> str:
    if ok is None:
        return "Not evaluated"
    return "Fully" if ok else ("Partially" if partial else "Not")


def gap_resolution(S: dict, planted: dict, real: dict) -> list[list]:
    """Decision rules (stated in the README):
    Gap 1 Fully if VeriDx has lower error kappa than the same-model variant AND a
      flip-to-wrong rate no higher; Partially if only one holds.
    Gap 2 Fully if the calibrated ECE is below the raw ECE AND accepted cases are more
      accurate than all cases; Partially if only one holds. (The base paper has no
      confidence output at all.)
    Gap 3 Fully if claim-level F1 beats holistic F1 on planted errors AND real wrong
      proposals are flagged more often than right ones; Partially if only one holds."""
    v, sm = S["veridx"], S["veridx_same_model"]
    k1, k2 = v.get("error_kappa"), sm.get("error_kappa")
    a = (k1 is not None and k2 is not None and k1 < k2)
    b = (v.get("flip_to_wrong_rate") is not None and sm.get("flip_to_wrong_rate") is not None
         and v["flip_to_wrong_rate"] <= sm["flip_to_wrong_rate"])
    g1 = _verdict(a and b, a or b) if v["n_scored"] else _verdict(None, False)
    c = (v.get("ece") is not None and v.get("ece_raw") is not None and v["ece"] < v["ece_raw"])
    d = (v.get("accepted_acc") is not None and not math.isnan(v["accepted_acc"]) and v["accepted_acc"] > v["top1"])
    g2 = _verdict(c and d, c or d) if v["n_scored"] else _verdict(None, False)
    e = (_g(planted, "claim_level", "f1") is not None and _g(planted, "holistic", "f1") is not None
         and planted["claim_level"]["f1"] > planted["holistic"]["f1"])
    det, fa = _g(real, "pooled", "flags", "contradicted", "detection"), _g(real, "pooled", "flags", "contradicted", "false_alarm")
    f = det is not None and fa is not None and not math.isnan(det) and not math.isnan(fa) and det > fa
    g3 = _verdict(e and f, e or f) if (planted or real) else _verdict(None, False)
    return [
        ["Gap 1", "Isolated parallel verifiers from three model families", "Error κ (vs. same-model); flip-to-wrong",
         "Not reported (shared chat, one model)",
         f"κ {num(k1, 2)} vs {num(k2, 2)}; flip {pct(v.get('flip_to_wrong_rate'))} vs {pct(sm.get('flip_to_wrong_rate'))}", g1],
        ["Gap 2", "Rule-based aggregator + dev-fitted Platt calibrator + accept / re-propose / escalate",
         "ECE (calibrated vs raw); accepted-case accuracy", "No confidence or abstention",
         f"ECE {num(v.get('ece'), 2)} vs {num(v.get('ece_raw'), 2)}; accepted {pct(v.get('accepted_acc'))} vs all {pct(v['top1'])}", g2],
        ["Gap 3", "Claim extractor + evidence checker (case search, Orphadata)",
         "Planted-error F1; real-error detection vs false alarm", "No claim-level check",
         f"F1 {num(_g(planted, 'claim_level', 'f1'), 2)} vs holistic {num(_g(planted, 'holistic', 'f1'), 2)}; "
         f"real {pct(det)} vs {pct(fa)}", g3],
    ]


def figures(res: dict) -> None:
    """pgfplots data for two figures: risk-coverage curve (Gap 2) and accuracy vs. cost."""
    TEX.mkdir(parents=True, exist_ok=True)
    rows = [r for r in rows_for("veridx") if r.get("top1_correct") is not None and r.get("confidence") is not None]
    lines = []
    for field, name in (("confidence", "calibrated"), ("raw_score", "raw")):
        pts = [(r[field], r["top1_correct"]) for r in rows if r.get(field) is not None]
        if not pts:
            continue
        cov, risk = M.risk_coverage([p[0] for p in pts], [p[1] for p in pts])
        coords = " ".join(f"({c:.3f},{100 * k:.1f})" for c, k in zip(cov, risk))
        lines.append(rf"\addplot+[mark=none,thick] coordinates {{{coords}}}; \addlegendentry{{{name}}}")
    (TEX / "fig_risk_coverage.tex").write_text("\n".join([
        r"\begin{figure}[t]", r"\centering", r"\begin{tikzpicture}",
        r"\begin{axis}[width=\columnwidth,height=3.8cm,xlabel={Coverage},ylabel={Risk (\% wrong)},"
        r"legend pos=north west,legend style={font=\scriptsize},ymin=0,ymax=100]"] + lines + [
        r"\end{axis}", r"\end{tikzpicture}",
        r"\caption{Risk--coverage curve of VeriDx on the test set: answering the most confident cases first.}",
        r"\label{fig:riskcov}", r"\end{figure}"]) + "\n", encoding="utf-8")
    pts = []
    for k, label in [("b0", "B0"), ("b2", "B2"), ("veridx", "VeriDx"), ("veridx_1v", "1 verifier"),
                     ("veridx_same_model", "same model"), ("veridx_no_claims", "no claims"),
                     ("veridx_no_loop", "no loop")]:
        s = res["systems"][k]
        if s["n_scored"] and not math.isnan(s["tokens"]):
            pts.append(rf"\addplot+[only marks] coordinates {{({s['tokens'] / 1000:.1f},{100 * s['top1']:.1f})}}; "
                       rf"\addlegendentry{{{label}}}")
    (TEX / "fig_cost_accuracy.tex").write_text("\n".join([
        r"\begin{figure}[t]", r"\centering", r"\begin{tikzpicture}",
        r"\begin{axis}[width=\columnwidth,height=4.6cm,xlabel={Thousand tokens per case},ylabel={Top-1 (\%)},"
        r"legend pos=outer north east,legend style={font=\scriptsize},ymin=0,ymax=100]"] + pts + [
        r"\end{axis}", r"\end{tikzpicture}",
        r"\caption{Accuracy against cost per case for every system and ablation (trial 0).}",
        r"\label{fig:cost}", r"\end{figure}"]) + "\n", encoding="utf-8")


def export_traces(n_each: int = 2) -> list[str]:
    """Copy two correct and two wrong VeriDx trajectories (full trace, tool calls,
    LLM calls) to logs/sample/ so the repository holds representative traces."""
    rows = {r["case_id"]: r for r in rows_for("veridx")}
    runs = {r.case_id: r for r in load_runs("veridx", STAGE, False)}
    good = [i for i, r in sorted(rows.items()) if r.get("top1_correct") and i in runs][:n_each]
    bad = [i for i, r in sorted(rows.items()) if r.get("top1_correct") is False and i in runs][:n_each]
    TRACES.mkdir(parents=True, exist_ok=True)
    written = []
    for kind, ids in (("success", good), ("failure", bad)):
        for i in ids:
            p = TRACES / f"veridx_{STAGE}_case{i}_{kind}.json"
            p.write_text(runs[i].model_dump_json(indent=1), encoding="utf-8")
            written.append(str(p.relative_to(config.ROOT)))
    return written


# ------------------------------------------------------------------ paper assets
def _texfile(name: str, lines: list[str]) -> None:
    TEX.mkdir(parents=True, exist_ok=True)
    (TEX / f"{name}.tex").write_text("\n".join(lines) + "\n", encoding="utf-8")


def paper_assets(res: dict) -> None:
    """Extra tables and figures for the paper, all derived from repository files:
    dataset statistics, model/settings table, judge audit, reliability diagram,
    ablation bar chart and failure taxonomy."""
    import yaml
    from collections import Counter
    from ..data import load_cases

    # --- dataset table
    split = json.loads(config.SPLIT_PATH.read_text(encoding="utf-8"))
    cases = {c.case_id: c for c in load_cases()}
    calib = set(json.loads((config.ROOT / "data/splits/calib_dev15_v1.json").read_text())["case_ids"])
    rows = []
    for name, ids, use in (("All cases", list(cases), "--"), ("Dev split", split["dev"], "prompt design, calibration"),
                           ("Test split", split["test"], "held out"),
                           ("Calibration subset", sorted(calib), "Platt fitting only"),
                           ("Evaluation subset", sorted(test_ids()), "E1--E6 (never tuned on)")):
        cs = [cases[i] for i in ids]
        rows.append(rf"{name} & {len(cs)} & {len({c.category for c in cs})} & "
                    rf"{np.mean([len(c.initial.split()) for c in cs]):.0f} & "
                    rf"{np.mean([len(c.follow_up.split()) for c in cs]):.0f} & {use} \\")
    _texfile("tab_dataset", [r"\begin{table*}[t]", r"\centering", r"\footnotesize", r"\setlength{\tabcolsep}{3pt}",
        r"\caption{Dataset and fixed splits (MAC rare-disease set). Words = mean words per case text.}",
        r"\label{tab:dataset}", r"\begin{tabular}{lccccl}", r"\toprule",
        r"\textbf{Set} & \textbf{Cases} & \textbf{Categories} & \textbf{Words (first)} & \textbf{Words (follow-up)} & \textbf{Use} \\",
        r"\midrule"] + rows + [r"\bottomrule", r"\end{tabular}", r"\end{table*}"])

    # --- models and settings table (read from the frozen configs)
    roles = yaml.safe_load((config.CONFIG_DIR / "models.yaml").read_text())["roles"]
    exp = yaml.safe_load((config.CONFIG_DIR / "experiment.yaml").read_text())
    nice = [("proposer", "Proposer"), ("claim_extractor", "Claim extractor"), ("evidence_checker", "Evidence checker"),
            ("verifier_a", "Verifier A"), ("verifier_b", "Verifier B"), ("verifier_c", "Verifier C"),
            ("baseline", "Baselines B0/B2"), ("judge", "Judge")]
    trows = []
    for key, label in nice:
        chain = roles.get(key, [])
        primary = chain[0]["model"] if chain else "--"
        fb = ", ".join(t["model"] for t in chain[1:] if t["provider"] != "openrouter" and t["provider"] != "cerebras") or "--"
        trows.append(rf"{label} & {primary} & {fb} \\".replace("_", r"\_"))
    _texfile("tab_models", [r"\begin{table}[t]", r"\centering", r"\scriptsize", r"\setlength{\tabcolsep}{2pt}",
        r"\caption{Models per role (all free tiers), fallbacks, and run settings.}", r"\label{tab:models}",
        r"\begin{tabular}{@{}p{1.55cm}p{2.75cm}p{3.5cm}@{}}", r"\toprule",
        r"\textbf{Role} & \textbf{Primary model} & \textbf{Fallback(s)} \\", r"\midrule"] + trows + [r"\midrule",
        rf"\multicolumn{{3}}{{p{{7.9cm}}}}{{Temperature 0 (same-model ablation 0.7); seeds 42--44 for trials; "
        rf"tool calls per turn: proposer {exp['max_tool_calls']}, verifiers {exp.get('verifier_max_tool_calls', exp['max_tool_calls'])}; "
        rf"re-proposal loops $\le {exp['max_repropose_loops']}$; acceptance threshold $\tau={exp['tau_accept']}$; "
        rf"aggregator weights $w_v={exp['agg_weights']['verdict']}$, $w_c={exp['agg_weights']['claim_support']}$, "
        rf"$w_p={exp['agg_weights']['contradiction_penalty']}$; MAC: {exp['mac_num_doctors']} doctors, "
        rf"$\le {exp['mac_max_messages']}$ messages.}} \\", r"\bottomrule", r"\end{tabular}", r"\end{table}"])

    # --- judge audit table
    ja = _load(config.RESULTS_DIR / "judge_audit" / "live" / "judge_audit.json")
    c, h = ja.get("controls", {}), ja.get("human", {})
    def ag(a):
        return ("--", "--", "0") if not a or not a.get("n") else (pct(a["agreement"], 0), num(a["kappa"], 2), str(a["n"]))
    jrows = [("Positive controls (should score 5)", pct(c.get("positive_recall"), 0), "--", str(c.get("n_positive", 0))),
             ("Negative controls (should not score 5)", pct(c.get("negative_specificity"), 0), "--", str(c.get("n_negative", 0))),
             ("All controls", *ag(c.get("agreement")))]
    for k, label in (("judge_vs_label_ayaan", "Judge vs. annotator 1"), ("judge_vs_label_gri", "Judge vs. annotator 2"),
                     ("annotator_vs_annotator", "Annotator 1 vs. annotator 2"), ("judge_vs_consensus", "Judge vs. consensus")):
        jrows.append((label, *ag(h.get(k))))
    _texfile("tab_judge", [r"\begin{table}[t]", r"\centering", r"\footnotesize",
        r"\caption{Reliability of the LLM judge (" + ", ".join(ja.get("controls", {}).get("judge_models", [])).replace("_", r"\_") + r").}",
        r"\label{tab:judge}", r"\begin{tabular}{lccc}", r"\toprule",
        r"\textbf{Comparison} & \textbf{Agreement} & \textbf{$\kappa$} & \textbf{n} \\", r"\midrule"]
        + [" & ".join(c.replace("%", r"\%") for c in r) + r" \\" for r in jrows] + [r"\bottomrule", r"\end{tabular}", r"\end{table}"])

    # --- reliability diagram (10 bins) for calibrated and raw confidence
    vr = [r for r in rows_for("veridx") if r.get("top1_correct") is not None]
    plots = []
    for field, name, style in (("confidence", "calibrated", "blue"), ("raw_score", "raw", "red")):
        pts = [(r[field], float(r["top1_correct"])) for r in vr if r.get(field) is not None]
        if not pts:
            continue
        coords = []
        for b in range(10):
            inb = [y for x, y in pts if min(int(x * 10), 9) == b]
            if inb:
                coords.append(f"({(b + 0.5) / 10:.2f},{np.mean(inb):.3f})")
        plots.append(rf"\addplot+[{style},mark=*] coordinates {{{' '.join(coords)}}}; \addlegendentry{{{name}}}")
    _texfile("fig_reliability", [r"\begin{figure}[t]", r"\centering", r"\begin{tikzpicture}",
        r"\begin{axis}[width=0.72\columnwidth,height=3.8cm,xmin=0,xmax=1,ymin=0,ymax=1,"
        r"xlabel={Predicted confidence (bin centre)},ylabel={Observed accuracy},"
        r"legend style={font=\scriptsize,at={(1.03,1)},anchor=north west}]", r"\addplot[dashed,gray,domain=0:1] {x}; \addlegendentry{perfect}"] + plots + [
        r"\end{axis}", r"\end{tikzpicture}",
        r"\caption{Reliability diagram of VeriDx confidence on the evaluation set (10 bins).}",
        r"\label{fig:reliability}", r"\end{figure}"])

    # --- ablation bar chart (top-1 per variant)
    S = res["systems"]
    sym, coords = [], []
    for k, label in ABLATIONS:
        s_ = S[k]
        if s_["n_scored"]:
            short = label.split(":")[0] if ":" in label else label
            tag = {"veridx": "Full", "veridx_same_model": "Same model", "veridx_1v": "1 verifier",
                   "veridx_no_calibration": "No calib.", "veridx_no_claims": "No claims",
                   "veridx_no_loop": "No loop"}[k]
            sym.append(tag)
            coords.append(f"({tag},{100 * s_['top1']:.1f})")
    _texfile("fig_ablation", [r"\begin{figure}[t]", r"\centering", r"\begin{tikzpicture}",
        rf"\begin{{axis}}[ybar,width=\columnwidth,height=4.6cm,ymin=0,ymax=100,ylabel={{Top-1 (\%)}},"
        rf"symbolic x coords={{{','.join(sym) or 'Full'}}},xtick=data,x tick label style={{rotate=25,anchor=east,font=\scriptsize}},"
        r"nodes near coords,nodes near coords style={font=\tiny},bar width=10pt]",
        rf"\addplot coordinates {{{' '.join(coords)}}};", r"\end{axis}", r"\end{tikzpicture}",
        r"\caption{Ablation: top-1 accuracy when one component is removed (trial 0; see Table~\ref{tab:ablation} for n).}",
        r"\label{fig:ablation}", r"\end{figure}"])

    # --- failure taxonomy chart
    fa = _load(eval_dir(False) / "failure_analysis_veridx_test.json") or _load(eval_dir(False) / "failure_analysis_veridx.json")
    cats = (fa.get("stages", {}).get(STAGE, {}) or {}).get("categories", {})
    names = {"incomplete_run": "Incomplete run", "unscored_judge_failure": "Judge failure",
             "right_to_wrong_after_revision": "Right-to-wrong", "incorrect_diagnosis_accepted": "Wrong (accepted)",
             "wrong_with_contradicted_claims": "Wrong (contradicted)", "incorrect_unresolved_or_escalated": "Wrong (escalated)"}
    items = [(names.get(k, k), v) for k, v in sorted(cats.items(), key=lambda kv: -kv[1])]
    _texfile("fig_failures", [r"\begin{figure}[t]", r"\centering", r"\begin{tikzpicture}",
        rf"\begin{{axis}}[xbar,width=0.85\columnwidth,height=4.2cm,xmin=0,xlabel={{Cases}},"
        rf"symbolic y coords={{{','.join(n for n, _ in items) or 'none'}}},ytick=data,"
        r"y tick label style={font=\scriptsize},nodes near coords,nodes near coords style={font=\tiny},bar width=6pt]",
        rf"\addplot coordinates {{{' '.join(f'({v},{n})' for n, v in items)}}};", r"\end{axis}", r"\end{tikzpicture}",
        r"\caption{Failure categories of VeriDx on the evaluation set.}", r"\label{fig:failures}", r"\end{figure}"])
