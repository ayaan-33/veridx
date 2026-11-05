# Results

Live results are written by `python -m veridx evaluate` to `results/eval/live/`:

* `summary_dev.md` / `summary_dev.json`: main tables (accuracy, cost, Gap 1 and Gap 2 metrics, McNemar)
* `scores_<system>_<stage>.jsonl`: per-case scores (how each answer was judged)
* `b0_b2_paired_initial.json`: B0 and B2 scored on the same cases
* `planted_errors.json`: Gap 3 claim-level vs. holistic detection (later phase)

`results/runs/` (raw per-case outputs, including full MAC transcripts) and the
LLM cache are not committed because they are large. Re-running the commands
rebuilds them from the cache.

## Phase 1 initial results (live, free tiers, 4 Nov 2026)

**Setup.** First 10 cases of the dev split (case ids 3, 8, 11, 15, 20, 22, 24,
36, 40, 46). Both baselines use **gpt-oss-120b** (Groq free tier, low
reasoning effort). Scoring: Orphanet name/code/synonym matching first, then an
LLM judge (Gemini 3.5 Flash-Lite, a different model family) on the base
paper's 5-point scale. A prediction counts as correct only with score 5.

### Table 1: B0 (single LLM), 10 cases × 2 stages

| Stage | n | Top-1 accuracy | Top-5 accuracy | Tests helpful | Tokens / case | Calls / case | Latency / case |
|---|---|---|---|---|---|---|---|
| First visit (initial) | 10 | **30%** (3/10) | 50% | 50% | 1,336 | 1 | 6.7 s |
| Follow-up | 10 | **50%** (5/10) | 60% | – | 1,401 | 1 | 10.5 s |

95% bootstrap CI for top-1: initial [0%, 60%], follow-up [20%, 80%].

### Table 2: B0 vs. B2 (base-paper MAC) on the same cases, first visit

| System | Cases | Top-1 correct | Top-5 correct | Tokens / case | Calls / case | Latency / case |
|---|---|---|---|---|---|---|
| B0 single LLM | 2 (ids 3, 8) | 0 / 2 | 0 / 2 | 1,347 | 1 | 2.4 s |
| B2 MAC (4 doctors + supervisor) | 2 (ids 3, 8) | 0 / 2 | 0 / 2 | 34,008 | 10 | 254 s |

### What these numbers do and do not show

* **They are a working-baseline check, not a comparison.** With n = 10 (B0)
  and n = 2 (B2) the confidence intervals are very wide.
* **B2 is incomplete.** MAC uses about 25× more tokens than B0 per case.
  Groq's free tier allows 200,000 tokens per day for gpt-oss-120b, which ran
  out after 2 of the 5 planned MAC cases (cases 11, 15 and 20 are still to
  run). Re-running the same command continues from there once the daily
  window resets. We did not switch B2 to another model, because B0 and B2
  must use the same model.
* **Free-tier deviation from the base paper.** Groq's free tier rejects any
  single request over 8,000 tokens. Our MAC re-implementation therefore caps
  each agent message (500 tokens, 1,000 for the supervisor) and ends the
  discussion early if the shared chat outgrows that limit (case 8 stopped
  after 8 messages, keeping the supervisor's last summary).
* **Different model from the base paper** (gpt-oss-120b, not GPT-4), so these
  numbers are not directly comparable with its 19.65% / 34.11% (first visit).

### Reproduce

```bash
python -m veridx run --system b0 --split dev --stage both --limit 10
python -m veridx run --system b2 --split dev --stage initial --limit 5
python -m veridx evaluate --system b0 --split dev --stage both --limit 10
```

## Checks added after the Phase 1 review (5 Nov 2026)

All five review points are implemented as commands and run together by
`scripts/review_checks.sh`. `scripts/run_until_done.sh` repeats it every hour
until every planned run has finished, because the live runs need more free
quota than one day gives (Groq: 200,000 gpt-oss-120b tokens per day; one VeriDx
case uses about 16,000 tokens and 11 calls). Runs that stopped on a quota are
shown as "not run" and are never counted as wrong answers.

| Review point | Command | Output | Status |
|---|---|---|---|
| 1. Proposer always gpt-oss-120b | `run --system b0_alt veridx_alt_proposer` | `eval/live/summary_dev.md` | B0 done (below); VeriDx running |
| 2. Real vs. planted errors | `error-analysis` | `eval/live/real_errors.md` | needs the VeriDx runs |
| 3. Judge agreement | `judge-audit` | `judge_audit/live/judge_audit.md`, `labels.csv` | positive controls 10/10; negative controls retrying; hand labels to fill |
| 4. Round-robin vs. AutoGen speaker | `run --system b2_llm_speaker`, `mac-fidelity` | `eval/live/mac_fidelity_initial.md` | running |
| 5. Calibration stability | `calibration-report` | `eval/live/calibration_veridx.md` | needs at least 10 finished VeriDx runs |

### First result for point 1: a different proposer (B0, same 10 dev cases)

| Proposer | First visit top-1 | Follow-up top-1 | Top-5 (first / follow-up) |
|---|---|---|---|
| gpt-oss-120b | 30% (3/10) | 50% (5/10) | 50% / 60% |
| Qwen3.8-27B | **60%** (6/10) | 50% (5/10) | 60% / 60% |

On first visits Qwen was right on 3 cases where gpt-oss-120b was wrong and
never the reverse (McNemar exact p = 0.25, not significant with n = 10). The
choice of proposer can matter, so it is now part of the evaluation.

### Judge labels (point 3): what each of us does

Open `results/judge_audit/live/labels.csv`. For each row, decide on your own
whether `prediction` names the same disease as `gold` (1 = yes, 0 = no) and
write it in your column (`label_ayaan` or `label_gri`). Do not look at the
other person's column or at `judge_correct` first. Then run
`python -m veridx judge-audit` to get the agreement and Cohen's kappa.
