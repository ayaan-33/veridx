#!/usr/bin/env bash
# Resumable Phase 2 evaluation. Never mixes mock data into live reports.
set -euo pipefail
cd "$(dirname "$0")/.."
export PYTHONPATH="$PWD/src${PYTHONPATH:+:$PYTHONPATH}"
PY=${PY:-python}
SPLIT=${SPLIT:-test}
STAGE=${STAGE:-initial}
LIMIT=${LIMIT:-}
MODE=${MODE:-live}
SYSTEMS=${SYSTEMS:-"b0 b2 veridx veridx_same_model veridx_1v veridx_no_claims veridx_no_loop"}
if [[ "$MODE" == live && -z "${GROQ_API_KEY:-}" && -z "${GEMINI_API_KEY:-}" && -z "${CEREBRAS_API_KEY:-}" && -z "${OPENROUTER_API_KEY:-}" ]]; then
  echo 'No API key detected in shell; check .env (the Python app loads .env automatically).'
fi
$PY -m veridx providers
args=(--split "$SPLIT" --stage "$STAGE")
if [[ -n "$LIMIT" ]]; then args+=(--limit "$LIMIT"); fi
for system in $SYSTEMS; do
  echo "Running $system (resumable)"
  if [[ "$MODE" == mock ]]; then
    $PY -m veridx run --mock --system "$system" "${args[@]}"
  else
    $PY -m veridx run --system "$system" "${args[@]}"
  fi
done
$PY scripts/phase2_audit.py --split "$SPLIT" --stage "$STAGE" $([[ "$MODE" == mock ]] && echo --mock)
echo 'Run evaluation only after verifying completed coverage. Missing judge quotas can yield unscored records.'
