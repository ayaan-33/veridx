"""Offline, non-fabricating audit of Phase 2 run coverage and experiment readiness."""
from __future__ import annotations
import argparse
import csv
import json
import sys
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
from veridx.pipeline.runner import SYSTEMS, system_display_name

GROUPS = {
    'E1_single_baseline': ['b0'],
    'E2_base_paper_reimplementation': ['b2'],
    'E3_proposed': ['veridx'],
    'E4_gap_independence': ['veridx', 'veridx_same_model', 'veridx_1v'],
    'E4_gap_confidence': ['veridx'],
    'E4_gap_grounding': ['veridx', 'veridx_no_claims'],
    'E5_ablations': ['veridx', 'veridx_same_model', 'veridx_1v', 'veridx_no_claims', 'veridx_no_loop'],
    'E6_efficiency_reliability': ['b0', 'b2', 'veridx'],
}

def audit(split='test', stage='both', mock=False, out=None):
    split_data = json.loads((ROOT / 'data/splits/split_v1.json').read_text(encoding='utf-8'))
    print('Split keys:', list(split_data))
    if split == 'all':
        expected = set(split_data['dev']) | set(split_data['test'])
    else:
        expected = set(split_data[split])
    stages = ['initial', 'follow_up'] if stage == 'both' else [stage]
    rows = []
    for system in sorted({s for group in GROUPS.values() for s in group}):
        name = system_display_name(system)
        for st in stages:
            folder = ROOT / 'results/runs' / ('mock' if mock else 'live') / name / st
            present, complete, failed, tokens, calls = set(), set(), set(), 0, 0
            for path in folder.glob('*.json') if folder.exists() else []:
                try:
                    record = json.loads(path.read_text(encoding="utf-8"))
                    case_id = int(record['case_id'])
                    if case_id not in expected: continue
                    present.add(case_id)
                    if record.get('error') or record.get('prediction') is None:
                        failed.add(case_id)
                    else:
                        complete.add(case_id)
                        usage = record.get('usage') or {}
                        tokens += usage.get('total_tokens', 0) or 0
                        calls += usage.get('calls', 0) or 0
                except (ValueError, KeyError, json.JSONDecodeError):
                    continue
            rows.append(dict(system=system, stored_name=name, stage=st, expected=len(expected),
                             complete=len(complete), failed=len(failed), missing=len(expected-present),
                             total_tokens=tokens, total_calls=calls, coverage=round(len(complete)/len(expected), 4) if expected else 0))
    destination = Path(out) if out else ROOT / 'results' / 'phase2_audit'
    destination.mkdir(parents=True, exist_ok=True)
    with (destination / f'coverage_{split}_{"mock" if mock else "live"}.csv').open('w', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=rows[0]); writer.writeheader(); writer.writerows(rows)
    readiness = {}
    for group, systems in GROUPS.items():
        matching = [r for r in rows if r['system'] in systems]
        readiness[group] = {'runs_complete': bool(matching) and all(r['missing'] == 0 and r['failed'] == 0 and r['complete'] == r['expected'] for r in matching), 'systems': systems}
    result = {'generated_utc': datetime.now(timezone.utc).isoformat(), 'split': split, 'stages': stages,
              'mode': 'mock' if mock else 'live', 'coverage': rows, 'experiment_run_readiness': readiness,
              'caution': 'Run coverage is not evidence of valid accuracy or a reproduced base-paper result. E4 calibration, planted errors, repeated stochastic trials, human audit, and E6 must be independently verified.'}
    (destination / f'audit_{split}_{"mock" if mock else "live"}.json').write_text(json.dumps(result, indent=2), encoding='utf-8')
    for row in rows:
        print(f"{row['system']:23s} {row['stage']:10s} {row['complete']:3d}/{row['expected']:3d} complete; {row['failed']} failed; {row['missing']} missing; {row['total_tokens']} tokens")
    return result

if __name__ == '__main__':
    p = argparse.ArgumentParser(); p.add_argument('--split', choices=['dev','test','all'], default='test'); p.add_argument('--stage', choices=['initial','follow_up','both'], default='both'); p.add_argument('--mock', action='store_true'); p.add_argument('--out'); a=p.parse_args()
    audit(a.split,a.stage,a.mock,a.out)
