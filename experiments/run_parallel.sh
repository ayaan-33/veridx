#!/usr/bin/env bash
# Same experiments as run_all.sh, but each step is split into parallel shards of
# cases (separate processes) so a run finishes within one evening on free tiers.
# Results are identical to run_all.sh: every case is still run once per trial.
set -uo pipefail
cd "$(dirname "$0")/.."
PY=${PY:-python}
TEST=data/splits/eval_test20_v1.json
DEV=data/splits/calib_dev15_v1.json
SHARDS=${SHARDS:-4}

shards() {  # print SHARDS comma-separated id lists from an ids file
  $PY -c "import json,sys; ids=json.load(open('$1'))['case_ids']; n=$SHARDS
print('\n'.join(','.join(map(str,ids[i::n])) for i in range(n)))"
}
par() {     # par <split> <ids-file> <run args...>: run the same command on every shard
  local split=$1 file=$2; shift 2
  for ids in $(shards "$file"); do $PY -m veridx run --split "$split" --stage initial --ids "$ids" "$@" & done
  wait
}

par dev $DEV --system veridx
$PY -m veridx evaluate --system veridx --split dev --stage initial --ids-file $DEV --tag _calib
$PY -m veridx calibration-report
$PY -m veridx calibrate --method platt --min-rows 10

( for r in 0 1 2; do $PY -m veridx run --system b0 --split test --stage initial --ids-file $TEST --repeat $r --seed $((42+r)); done ) &
par test $TEST --system veridx
for s in veridx_no_calibration veridx_no_loop veridx_1v veridx_same_model veridx_no_claims; do par test $TEST --system $s & done
wait
par test $TEST --system veridx --repeat 1 --seed 43 &
par test $TEST --system veridx --repeat 2 --seed 44 &
wait
NMAC=${NMAC:-20}
$PY -m veridx run --system b2 --split test --stage initial --ids-file $TEST --limit "$NMAC"

T=(--split test --stage initial --ids-file $TEST)
$PY -m veridx evaluate --system b0 b2 veridx veridx_same_model veridx_1v veridx_no_calibration veridx_no_claims veridx_no_loop "${T[@]}" --tag _phase2
for r in 1 2; do $PY -m veridx evaluate --system b0 veridx "${T[@]}" --repeat $r --tag _phase2; done
$PY -m veridx repeated-report --repeats 0 1 2 --split test --tag _phase2
$PY -m veridx planted-build --n 20 && $PY -m veridx planted-eval
$PY -m veridx error-analysis --source veridx b0
$PY -m veridx judge-audit
$PY -m veridx failure-analysis --system-name veridx --stage initial
$PY -m veridx phase2-report
echo "Done: see results/phase2/ and results/eval/live/"
