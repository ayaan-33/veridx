#!/usr/bin/env bash
# Stage A: (1) VeriDx on the 15 dev calibration cases, then fit the Platt calibrator
# on dev only; (2) in parallel, B0 on the fixed 20 test cases, 3 independent trials.
set -uo pipefail
cd "$(dirname "$0")/.."
PY=${PY:-python}
TEST=data/splits/eval_test20_v1.json
DEV=data/splits/calib_dev15_v1.json
( for r in 0 1 2; do $PY -m veridx run --system b0 --split test --stage initial --ids-file $TEST --repeat $r --seed $((42+r)); done ) &
$PY -m veridx run --system veridx --split dev --stage initial --ids-file $DEV
$PY -m veridx evaluate --system veridx --split dev --stage initial --ids-file $DEV --tag _calib
$PY -m veridx calibration-report
$PY -m veridx calibrate --method platt --min-rows 10
wait
