#!/usr/bin/env bash
# Re-run scripts/review_checks.sh every hour until every planned run has finished
# (free daily quotas reset on a rolling window). Runs are resumable and cached,
# so each round only does the work that is still missing. Stops after MAX rounds.
set -uo pipefail
cd "$(dirname "$0")/.."
PY=${PY:-python}
MAX=${MAX:-30}
for i in $(seq 1 "$MAX"); do
  echo "=== round $i: $(date)"
  bash scripts/review_checks.sh
  if $PY - <<'EOF'
import sys
from veridx.data import load_split
from veridx.pipeline.runner import load_runs, _incomplete
ids = [c.case_id for c in load_split("dev")]
plan = [("veridx", 10, ("initial", "follow_up")), ("veridx_alt_proposer", 10, ("initial", "follow_up")),
        ("b0_single_alt", 10, ("initial", "follow_up")), ("b2_mac", 5, ("initial",)),
        ("b2_mac_llm_speaker", 5, ("initial",))]
missing = 0
for name, n, stages in plan:
    for st in stages:
        done = {r.case_id for r in load_runs(name, st, False) if r.prediction and not _incomplete(r)}
        missing += len(set(ids[:n]) - done)
print(f"runs still missing: {missing}")
sys.exit(0 if missing == 0 else 1)
EOF
  then echo "=== all runs finished: $(date)"; exit 0; fi
  sleep 3600
done
