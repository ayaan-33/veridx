#!/usr/bin/env bash
# Run E1-E6 on the committed split. The runner is resumable and caches LLM calls.
set -euo pipefail
cd "$(dirname "$0")/.."

PY=${PY:-python}
SPLIT=${SPLIT:-test}
STAGE=${STAGE:-both}
SYSTEMS=(b0 b1 b2 b2_matched b3 veridx veridx_same_model veridx_1v veridx_no_claims veridx_no_loop)
ARGS=(--split "$SPLIT" --stage "$STAGE")
if [[ -n "${LIMIT:-}" ]]; then
  ARGS+=(--limit "$LIMIT")
fi

# E1-E5 runs; E6 usage and reliability measures are collected in the same records.
$PY -m veridx run --system "${SYSTEMS[@]}" "${ARGS[@]}"
$PY -m veridx evaluate --system "${SYSTEMS[@]}" "${ARGS[@]}" --tag "_phase2"

# Gap 3: compare claim-level checking with the holistic-check baseline.
$PY -m veridx planted-build --n 100
$PY -m veridx planted-eval

echo "Phase 2 run and evaluation complete for split=${SPLIT}; see results/eval/live/."
