#!/usr/bin/env bash
# Finish the evaluation runs that stopped on free-tier quotas, without refitting the
# calibrator (so already-finished runs and new ones use the same calibrator), then
# re-score everything and rebuild all tables. Resumable; no git actions.
set -uo pipefail
cd "$(dirname "$0")/.."
PY=${PY:-python}
TEST=data/splits/eval_test20_v1.json
SHARDS=${SHARDS:-4}
shards() { $PY -c "import json; ids=json.load(open('$1'))['case_ids']; n=$SHARDS
print('\n'.join(','.join(map(str,ids[i::n])) for i in range(n)))"; }
par() { local file=$1; shift; for ids in $(shards "$file"); do $PY -m veridx run --split test --stage initial --ids "$ids" "$@" & done; wait; }

par $TEST --system veridx                                   # E3 trial 0 (re-runs unfinished cases)
for s in veridx_no_calibration veridx_no_loop veridx_1v veridx_same_model veridx_no_claims; do par $TEST --system $s & done; wait
par $TEST --system veridx --repeat 1 --seed 43 &
par $TEST --system veridx --repeat 2 --seed 44 &
wait
$PY -m veridx run --system b2 --split test --stage initial --ids-file $TEST    # E2 (most expensive, last)
bash experiments/score_all.sh
