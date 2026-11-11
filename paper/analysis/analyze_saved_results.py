"""Recompute manuscript-only secondary analyses; no model calls or result edits.
Run from repository root: .venv/bin/python paper/analysis/analyze_saved_results.py
"""
from pathlib import Path
import collections
import hashlib
import json
import math
import itertools
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'src'))
from veridx.eval.metrics import mcnemar_exact, selective_accuracy
from veridx.tools.text import norm_name

inputs = {}
def read(relative):
    path = ROOT / relative
    raw = path.read_bytes()
    inputs[relative] = hashlib.sha256(raw).hexdigest()
    return raw.decode('utf-8')

def obj(relative):
    return json.loads(read(relative))

ids = set(obj('data/splits/eval_test20_v1.json')['case_ids'])
rows = {}
for name in ('b0_single', 'veridx'):
    rows[name] = {r['case_id']: r for r in (
        json.loads(line) for line in read(f'results/eval/live/scores_{name}_initial_test.jsonl').splitlines()
        if line.strip()) if r['case_id'] in ids and r.get('top1_correct') is not None}
a, b = rows['b0_single'], rows['veridx']
common = sorted(a.keys() & b.keys())
paired = {'case_ids': common, 'n': len(common),
          'b0_correct': sum(a[i]['top1_correct'] for i in common),
          'veridx_correct': sum(b[i]['top1_correct'] for i in common),
          **mcnemar_exact([a[i]['top1_correct'] for i in common], [b[i]['top1_correct'] for i in common])}
bounds = {}
for name, records in rows.items():
    c = sum(r['top1_correct'] for r in records.values())
    missing = len(ids) - len(records)
    bounds[name] = {'correct': c, 'scored': len(records), 'unscored': missing,
                    'lower': c / len(ids), 'upper': (c + missing) / len(ids)}
accepted = [r for r in b.values() if r['decision'] == 'ACCEPT']
labels = collections.Counter()
case_rates = []
for row in accepted:
    rec = obj(f"results/runs/live/veridx/initial/{row['case_id']}.json")
    checks = rec['detail'].get('claim_checks', [])
    labels.update(c['label'] for c in checks)
    if checks:
        case_rates.append(sum(c['label'] != 'SUPPORTED' for c in checks)/len(checks))
cal = obj('results/calibration/live/veridx_calibrator.json')
trial_predictions = []
for repeat in range(3):
    folder = f"repeat_{repeat}/" if repeat else ""
    records = [json.loads(line) for line in read(
        f"results/eval/live/{folder}scores_b0_single_initial_test.jsonl").splitlines() if line.strip()]
    trial_predictions.append({r['case_id']: r['prediction'] for r in records
                              if r['case_id'] in ids and r.get('prediction')
                              and r.get('top1_method') != 'not_run'})
agreement = []
for i, j in itertools.combinations(range(3), 2):
    common_ids = sorted(trial_predictions[i].keys() & trial_predictions[j].keys())
    count = sum(norm_name(trial_predictions[i][c]) == norm_name(trial_predictions[j][c])
                for c in common_ids)
    agreement.append({'trials': [i, j], 'same': count, 'n': len(common_ids),
                      'agreement': count/len(common_ids) if common_ids else None})
result = {
    'description': 'Derived from saved artifacts; no generated clinical outcomes or new API calls.',
    'paired_b0_veridx': paired,
    'b0_normalized_exact_repeat_agreement': agreement,
    'extreme_case_accuracy_bounds': bounds,
    'selective_accuracy_80': selective_accuracy([r['confidence'] for r in b.values()],
                                               [r['top1_correct'] for r in b.values()]),
    'accepted_scored_reports': {'n': len(accepted), 'correct': sum(r['top1_correct'] for r in accepted),
        'claim_labels': dict(labels),
        'micro_unsupported_fraction': (sum(v for k,v in labels.items() if k != 'SUPPORTED') / sum(labels.values()) if labels else None),
        'macro_unsupported_fraction': sum(case_rates)/len(case_rates) if case_rates else None,
        'qualification': 'Checker-assigned support labels, not human-adjudicated hallucination prevalence.'},
    'calibration': {**cal, 'raw_threshold_at_p_0_6': (math.log(.6/.4)-cal['b'])/cal['a']},
    'hypothetical_cost_usd_at_1_per_million_tokens': {'veridx': 10142/1e6, 'b0':1264/1e6,
        'qualification': 'Illustrative planning calculation from rounded table averages; not actual prices or bills.'},
}
# Hash the remaining evidence used in the narrative, without modifying those files.
for rel in ('results/eval/live/planted_errors.json', 'results/eval/live/real_errors.json',
            'results/judge_audit/live/judge_audit.json', 'results/eval/live/failure_analysis_veridx_test.json',
            'results/phase2/phase2_summary.json', 'configs/models.yaml', 'configs/experiment.yaml'):
    read(rel)
result['source_sha256'] = inputs
out = Path(__file__).with_name('derived_results.json')
out.write_text(json.dumps(result, indent=2) + '\n')
print(json.dumps({k:v for k,v in result.items() if k != 'source_sha256'}, indent=2))
