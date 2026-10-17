#!/usr/bin/env bash
# Phase 1 initial results on FREE APIs (Deliverable C).
# Safe to re-run: finished cases are skipped and every model call is cached,
# so if a free daily quota runs out, just run the script again tomorrow.
set -euo pipefail
cd "$(dirname "$0")/.."

PY=${PY:-python}
N=${N:-20}          # dev cases for the expensive systems (MAC, VeriDx)

$PY -m veridx download-data
$PY -m veridx make-splits
$PY -m veridx providers

# B0: single LLM, full dev split (60 cases x 2 stages = 120 calls)
$PY -m veridx run --system b0 --split dev --stage both

# B2: base-paper MAC and the VeriDx end-to-end workflow on the first N dev cases
$PY -m veridx run --system b2 veridx --split dev --stage both --limit "$N"

# Score everything on the same N cases and write results/eval/live/summary_dev.md
$PY -m veridx evaluate --system b0 b2 veridx --split dev --stage both --limit "$N"
echo "Done. See results/eval/live/summary_dev.md"
