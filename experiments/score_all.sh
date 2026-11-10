#!/usr/bin/env bash
# Score every saved run with the single judge and rebuild all reports (no system runs).
set -uo pipefail
cd "$(dirname "$0")/.."
PY=${PY:-python}
TEST=data/splits/eval_test20_v1.json
DEV=data/splits/calib_dev15_v1.json
T=(--split test --stage initial --ids-file $TEST)
$PY -m veridx evaluate --system veridx --split dev --stage initial --ids-file $DEV --tag _calib
$PY -m veridx calibration-report
$PY -m veridx evaluate --system b0 b2 veridx veridx_same_model veridx_1v veridx_no_calibration veridx_no_claims veridx_no_loop "${T[@]}" --tag _phase2
for r in 1 2; do $PY -m veridx evaluate --system b0 veridx "${T[@]}" --repeat $r --tag _phase2; done
$PY -m veridx repeated-report --repeats 0 1 2 --split test --tag _phase2
$PY -m veridx planted-build --n 20 && $PY -m veridx planted-eval
$PY -m veridx error-analysis --source veridx b0
$PY -m veridx judge-audit
$PY -m veridx failure-analysis --system-name veridx --stage initial --split-tag test
$PY -m veridx phase2-report
echo "Scoring done"
