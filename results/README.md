# Results

Live results are written by `python -m veridx evaluate` to `results/eval/live/`:

* `summary_dev.md`: main tables (accuracy, cost, Gap 1 and Gap 2 metrics, McNemar)
* `summary_dev.json`: the same numbers in machine-readable form
* `scores_<system>_<stage>.jsonl`: per-case scores
* `planted_errors.json`: Gap 3 claim-level vs holistic detection

`results/runs/` (raw per-case outputs) and the LLM cache are not committed
because they are large. Re-running the commands rebuilds them from the cache.

## Phase 1 initial results

Run `scripts/phase1_baseline.sh` (free APIs) and paste
`results/eval/live/summary_dev.md` here.

_Not yet run with live models._
