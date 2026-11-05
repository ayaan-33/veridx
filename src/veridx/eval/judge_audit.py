"""Judge audit (supervisor point 3): how far can the LLM judge be trusted?

Every accuracy number depends on the judge, so we measure it three ways:

1. Positive controls: predictions that the deterministic Orphanet matcher already
   proved correct (exact name, ORPHA code, synonym, spelling). The judge is asked
   about them WITHOUT the matcher; it should give 5.
2. Negative controls: a system's prediction paired with the gold diagnosis of a
   DIFFERENT case (checked not to match by the Orphanet matcher). It should not
   give 5.
3. Human labels: every (gold, prediction) pair the judge actually decided is
   written to results/judge_audit/labels.csv. Each of us labels it on our own
   (1 = same disease / correct, 0 = not correct). `judge-audit` then reports
   judge-vs-human agreement, Cohen's kappa and a confusion table, plus the
   agreement between the two annotators. Labels already in the file are kept
   when the sheet is regenerated.
"""
from __future__ import annotations

import csv
import json
import random
from pathlib import Path

from .. import config
from ..llm import LLMClient
from ..tools import Orphadata, diagnosis_match
from . import metrics as M
from .judge import judge_most_likely
from .report import eval_dir

MATCH_METHODS = {"exact", "orpha_code", "orpha_synonym", "spelling", "contains"}
LABEL_COLS = ("label_ayaan", "label_gri")


def audit_dir(mock: bool) -> Path:
    return config.RESULTS_DIR / "judge_audit" / ("mock" if mock else "live")


def _scored_rows(mock: bool) -> list[dict]:
    rows = []
    for p in sorted(eval_dir(mock).glob("scores_*.jsonl")):
        system = p.stem.replace("scores_", "").rsplit("_initial", 1)[0].rsplit("_follow_up", 1)[0]
        for line in p.read_text().splitlines():
            if line.strip():
                r = json.loads(line)
                r["system"] = system
                rows.append(r)
    return [r for r in rows if r.get("prediction")]


def _label(v: str) -> int | None:
    v = (v or "").strip().lower()
    if v in ("1", "y", "yes", "correct", "true", "5"):
        return 1
    if v in ("0", "n", "no", "wrong", "incorrect", "false"):
        return 0
    return None


def _agreement(a: list[int], b: list[int]) -> dict:
    if not a:
        return {"n": 0}
    tp = sum(1 for x, y in zip(a, b) if x and y)
    tn = sum(1 for x, y in zip(a, b) if not x and not y)
    fp = sum(1 for x, y in zip(a, b) if x and not y)    # a says correct, b says wrong
    fn = sum(1 for x, y in zip(a, b) if not x and y)
    return {"n": len(a), "agreement": (tp + tn) / len(a), "kappa": M.cohen_kappa(a, b),
            "both_correct": tp, "both_wrong": tn, "first_only_correct": fp, "second_only_correct": fn}


def judge_audit(client: LLMClient, n_negative: int = 12, seed: int = 11) -> dict:
    orpha = Orphadata(offline=client.mock)
    rows = _scored_rows(client.mock)
    if not rows:
        raise RuntimeError("no scored runs found; run `evaluate` first")
    out = audit_dir(client.mock)
    out.mkdir(parents=True, exist_ok=True)

    # 1. positive controls (unique pairs proven correct by the matcher)
    pos, seen = [], set()
    for r in rows:
        key = (r["gold"].lower(), r["prediction"].lower())
        if r.get("top1_method") in MATCH_METHODS and key not in seen:
            seen.add(key)
            pos.append(r)
    # 2. negative controls: prediction vs. another case's gold
    rng = random.Random(seed)
    golds = sorted({r["gold"] for r in rows})
    neg, tries = [], 0
    pool = rows[:]
    rng.shuffle(pool)
    for r in pool:
        if len(neg) >= n_negative or tries > 500:
            break
        tries += 1
        other = rng.choice([g for g in golds if g != r["gold"]])
        if diagnosis_match(r["prediction"], other, orpha).match:
            continue
        neg.append({**r, "gold": other, "true_gold": r["gold"]})
    controls = []
    for kind, items, expected in (("positive", pos, 1), ("negative", neg, 0)):
        for r in items:
            s = judge_most_likely(r["prediction"], r["gold"], client)
            controls.append({"kind": kind, "gold": r["gold"], "prediction": r["prediction"],
                             "expected": expected, "judge_score": s.score, "judge_model": s.model,
                             "judge_correct": None if s.score is None else int(s.score >= 5)})
    done = [c for c in controls if c["judge_correct"] is not None]
    res = {"controls": {
        "n_positive": sum(c["kind"] == "positive" for c in done),
        "n_negative": sum(c["kind"] == "negative" for c in done),
        "n_failed": len(controls) - len(done),
        "positive_recall": M.accuracy([c["judge_correct"] == 1 for c in done if c["kind"] == "positive"]),
        "negative_specificity": M.accuracy([c["judge_correct"] == 0 for c in done if c["kind"] == "negative"]),
        "agreement": _agreement([c["judge_correct"] for c in done], [c["expected"] for c in done]),
        "judge_models": sorted({c["judge_model"] for c in done if c["judge_model"]}),
    }}
    (out / "controls.jsonl").write_text("".join(json.dumps(c) + "\n" for c in controls))

    # 3. human-label sheet: every pair the judge decided (unique gold/prediction)
    sheet = out / "labels.csv"
    old = {}
    if sheet.exists():
        with open(sheet, newline="", encoding="utf-8") as f:
            for row in csv.DictReader(f):
                old[(row["gold"], row["prediction"])] = row
    items, seen = [], set()
    for r in rows:
        if r.get("top1_method") != "llm_judge":
            continue
        key = (r["gold"], r["prediction"])
        if key in seen:
            continue
        seen.add(key)
        prev = old.get(key, {})
        items.append({"item": len(items) + 1, "system": r["system"], "case_id": r["case_id"], "stage": r["stage"],
                      "gold": r["gold"], "prediction": r["prediction"], "judge_score": r.get("top1_score"),
                      "judge_correct": int(bool(r.get("top1_correct"))),
                      **{c: prev.get(c, "") for c in LABEL_COLS}, "notes": prev.get("notes", "")})
    fields = ["item", "system", "case_id", "stage", "gold", "prediction", "judge_score", "judge_correct",
              *LABEL_COLS, "notes"]
    with open(sheet, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(items)
    human = {"n_items": len(items), "sheet": str(sheet.relative_to(config.ROOT))}
    for col in LABEL_COLS:
        pairs = [(it["judge_correct"], _label(it[col])) for it in items if _label(it[col]) is not None]
        human[f"judge_vs_{col}"] = _agreement([a for a, _ in pairs], [b for _, b in pairs])
    both = [(_label(it[LABEL_COLS[0]]), _label(it[LABEL_COLS[1]]), it["judge_correct"]) for it in items]
    both = [b for b in both if b[0] is not None and b[1] is not None]
    human["annotator_vs_annotator"] = _agreement([a for a, _, _ in both], [b for _, b, _ in both])
    agreed = [(j, a) for a, b, j in both if a == b]
    human["judge_vs_consensus"] = _agreement([j for j, _ in agreed], [a for _, a in agreed])
    res["human"] = human
    (out / "judge_audit.json").write_text(json.dumps(res, indent=1, default=str))
    md = _markdown(res)
    (out / "judge_audit.md").write_text(md)
    print(md)
    return res


def _pct(v):
    return "-" if v is None or v != v else f"{100 * v:.0f}%"


def _ag(a: dict) -> str:
    if not a.get("n"):
        return "not labelled yet"
    kappa = "-" if a["kappa"] != a["kappa"] else f"{a['kappa']:.2f}"   # nan when one class only
    return (f"n = {a['n']}, agreement {_pct(a['agreement'])}, kappa {kappa} "
            f"(both correct {a['both_correct']}, both wrong {a['both_wrong']}, "
            f"judge-only correct {a['first_only_correct']}, other-only correct {a['second_only_correct']})")


def _markdown(res: dict) -> str:
    c, h = res["controls"], res["human"]
    return "\n".join([
        "# Judge audit", "",
        f"Judge model(s): {', '.join(c['judge_models']) or '-'}", "",
        "## Automatic controls", "",
        "| Control | n | Judge gives the expected answer |", "|---|---|---|",
        f"| Positive (Orphanet matcher proved the prediction correct; judge should give 5) | {c['n_positive']} | "
        f"{_pct(c['positive_recall'])} |",
        f"| Negative (prediction vs. another case's gold; judge should not give 5) | {c['n_negative']} | "
        f"{_pct(c['negative_specificity'])} |",
        "", f"Overall: {_ag(c['agreement'])}. Failed judge calls: {c['n_failed']}.", "",
        "## Human labels", "",
        f"Pairs decided by the judge: {h['n_items']} (sheet: `{h['sheet']}`).", "",
        f"- Judge vs. Ayaan: {_ag(h['judge_vs_label_ayaan'])}",
        f"- Judge vs. Gri: {_ag(h['judge_vs_label_gri'])}",
        f"- Ayaan vs. Gri: {_ag(h['annotator_vs_annotator'])}",
        f"- Judge vs. consensus (pairs where both annotators agree): {_ag(h['judge_vs_consensus'])}", ""])
