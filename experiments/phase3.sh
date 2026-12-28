#!/usr/bin/env bash
# Bounded retries for short provider outages. Keep the pinned models and seeds.
set -eu
cd "$(dirname "$0")/.."
python_bin="${PYTHON_BIN:-.venv/bin/python}"
mode="${1:-all}"
for delay in 0 30 90 180; do
    sleep "$delay"
    status=0
    "$python_bin" -m veridx.phase3 --mode "$mode" || status=$?
    "$python_bin" experiments/phase3_report.py
    if [ "$status" -ne 2 ]; then exit "$status"; fi
done
exit 2
