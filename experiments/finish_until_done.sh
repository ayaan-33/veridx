#!/usr/bin/env bash
# Repeat experiments/finish_runs.sh every hour until every planned test run is complete
# (free daily quotas free up gradually). Each round also re-scores and rebuilds the tables.
set -uo pipefail
cd "$(dirname "$0")/.."
PY=${PY:-python}
while pgrep -f "experiments/finish_runs.sh" >/dev/null; do sleep 60; done   # let a running round end
for i in $(seq 1 ${MAX:-30}); do
  echo "=== round $i $(date)"
  bash experiments/finish_runs.sh
  if $PY - <<'PYEOF'
import json, sys
from veridx.pipeline.runner import load_runs
ids = set(json.load(open("data/splits/eval_test20_v1.json"))["case_ids"])
plan = [("veridx", 0), ("veridx", 1), ("veridx", 2), ("veridx_same_model", 0), ("veridx_1v", 0),
        ("veridx_no_calibration", 0), ("veridx_no_claims", 0), ("veridx_no_loop", 0), ("b2_mac", 0)]
missing = 0
for name, rep in plan:
    done = {r.case_id for r in load_runs(name, "initial", False, repeat=rep) if r.prediction and not r.error}
    missing += len(ids - done)
print("runs still missing:", missing)
sys.exit(0 if missing == 0 else 1)
PYEOF
  then echo "=== all runs complete $(date)"; exit 0; fi
  sleep 3600
done
