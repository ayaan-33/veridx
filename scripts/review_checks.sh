#!/usr/bin/env bash
# Experiments added after the Phase 1 review (supervisor points 1-5), FREE APIs only.
# Safe to re-run: finished cases are skipped and every model call is cached, so
# if a free daily quota runs out, run the script again the next day.
# Order = priority under the free quotas (Groq: ~200k gpt-oss-120b tokens/day;
# Gemini: ~20 requests/day per Flash model). MAC is the most expensive, so last.
set -uo pipefail
cd "$(dirname "$0")/.."

PY=${PY:-python}
N=${N:-10}       # dev cases (the same first-10 dev cases as the initial B0/B2 table)
NMAC=${NMAC:-5}  # MAC is ~25x more expensive than one call

# VeriDx with the default proposer (gpt-oss-120b): needed for points 2 and 5
$PY -m veridx run --system veridx --split dev --stage both --limit "$N"
# point 1: B0 and VeriDx with a proposer from a different family (Qwen3.8-27B)
$PY -m veridx run --system b0_alt veridx_alt_proposer --split dev --stage both --limit "$N"
# point 4: finish B2 (round-robin) and run AutoGen-style speaker selection on the same cases
$PY -m veridx run --system b2 b2_llm_speaker --split dev --stage initial --limit "$NMAC"

# Score everything on the same cases
$PY -m veridx evaluate --system b0 b0_alt veridx veridx_alt_proposer --split dev --stage both --limit "$N"
$PY -m veridx evaluate --system b0 b2 b2_llm_speaker --split dev --stage initial --limit "$NMAC" --tag _mac

# 4. round-robin vs LLM speaker   5. calibration   2. real errors   3. judge audit
$PY -m veridx mac-fidelity
$PY -m veridx calibration-report
$PY -m veridx planted-build --n 20 && $PY -m veridx planted-eval
$PY -m veridx error-analysis
$PY -m veridx judge-audit
echo "Done. Reports are in results/eval/live/ and results/judge_audit/live/"
