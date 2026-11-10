#!/usr/bin/env bash
# Reproduce every Phase 2 experiment (E1-E6) on the fixed splits, free APIs only.
# Resumable: finished cases are skipped and every model call is cached, so after a
# free-quota stop simply run it again. Results: results/eval/live/, results/phase2/.
set -uo pipefail
cd "$(dirname "$0")/.."
PY=${PY:-python}
TEST=data/splits/eval_test20_v1.json      # E1-E6 evaluation set (never used for tuning)
DEV=data/splits/calib_dev15_v1.json       # calibrator fitting only
T=(--split test --stage initial --ids-file $TEST)

# Dev only: VeriDx on the calibration cases, then fit the Platt calibrator (Gap 2)
$PY -m veridx run --system veridx --split dev --stage initial --ids-file $DEV
$PY -m veridx evaluate --system veridx --split dev --stage initial --ids-file $DEV --tag _calib
$PY -m veridx calibration-report
$PY -m veridx calibrate --method platt --min-rows 10

# E1 baseline (3 trials) and E3 proposed system (trial 0)
for r in 0 1 2; do $PY -m veridx run --system b0 "${T[@]}" --repeat $r --seed $((42+r)); done
$PY -m veridx run --system veridx "${T[@]}"
# E5 ablations (one gap component removed at a time)
$PY -m veridx run --system veridx_same_model veridx_1v veridx_no_calibration veridx_no_claims veridx_no_loop "${T[@]}"
# E3 trials 2 and 3 (independent: no cache reuse across trials)
for r in 1 2; do $PY -m veridx run --system veridx "${T[@]}" --repeat $r --seed $((42+r)); done
# E2 base paper: MAC re-implementation on the same cases (most expensive, last)
$PY -m veridx run --system b2 "${T[@]}"

# Scoring (one judge for everything)
$PY -m veridx evaluate --system b0 b2 veridx veridx_same_model veridx_1v veridx_no_calibration veridx_no_claims veridx_no_loop "${T[@]}" --tag _phase2
for r in 1 2; do $PY -m veridx evaluate --system b0 veridx "${T[@]}" --repeat $r --tag _phase2; done
$PY -m veridx repeated-report --repeats 0 1 2 --split test --tag _phase2

# E4 Gap 3 (planted and real errors), judge audit, failure analysis, final tables
$PY -m veridx planted-build --n 20 && $PY -m veridx planted-eval
$PY -m veridx error-analysis --source veridx b0
$PY -m veridx judge-audit
$PY -m veridx failure-analysis --system-name veridx --stage initial
$PY -m veridx phase2-report
echo "Done: see results/phase2/ and results/eval/live/"
