# Development log

Each entry: date, the failure or limitation we observed, what we changed, and
the measured effect. Entries are in date order.

## 2026-11-04 — Free Gemini quota too small for the baselines

- **Observed:** 11 of 12 B0 runs on Gemini 2.5/3.5 Flash failed with
  "repeated transient errors". The free key allows about 20 requests per day
  per Gemini Flash model, and Gemini 2.5 Flash is closed to new users.
- **Change:** baselines and the proposer moved to gpt-oss-120b on Groq (1,000
  requests and 200k tokens per day). A daily-quota 429 now marks the model as
  exhausted for the run instead of being retried.
- **Effect:** B0 completed 20/20 runs (10 dev cases x 2 stages).

## 2026-11-04 — Empty answers from gpt-oss and oversized MAC requests

- **Observed:** (1) gpt-oss returned empty messages because hidden reasoning
  used the whole `max_tokens` budget; (2) MAC crashed with HTTP 413 once the
  shared chat passed Groq's 8k-token per-request limit.
- **Change:** `reasoning_effort="low"` for gpt-oss; one retry with a larger
  budget on an empty reply; MAC messages capped (500 tokens, 1,000 for the
  supervisor); MAC ends early, keeping the last supervisor summary, if the
  chat outgrows the limit; HTTP 413 handled as "unavailable", not a crash.
- **Effect:** B2 finished cases 3 and 8 (34,008 tokens and 10 calls per case);
  no further 413 crashes.

## 2026-11-05 — Verifier answers cut off; slow failover

- **Observed:** Gemini 3 Flash spent its token budget on thinking, so the
  verifier JSON was truncated (3 failed attempts); Gemma returned HTTP 500;
  one transient-error loop waited up to 24 minutes on one call.
- **Change:** `reasoning_effort="low"` for Gemini 3.x; verifier budget raised
  to 3,000 tokens; a model is skipped after 3 transient errors (back-off capped
  at 20 s) so the role moves to its next fallback.
- **Effect:** the case-3 probe went from 3 failed verifier calls and an
  incomplete run to a complete run with 3 verdicts, which corrected the B0
  error (Pendred syndrome) to the gold diagnosis (Johanson-Blizzard syndrome).

## 2026-11-05 — Unfinished runs counted as wrong answers

- **Observed:** after a Groq daily-quota stop, runs with no prediction were
  scored as wrong: VeriDx showed 30% top-1 with 6 of 10 runs not finished.
- **Change:** unfinished or partial runs are reported as "not run", excluded
  from accuracy and cost, and re-run automatically on the next invocation.
- **Effect:** the same files then gave 75% on the 4 completed VeriDx runs; no
  reported number mixes complete and partial pipeline runs.

## 2026-11-05 — Leave-one-out calibration artifact

- **Observed:** leave-one-out Platt scaling gave ECE 0.51 on mock data although
  in-sample Platt was well calibrated. Holding out one positive shifts the
  training base rate, so out-of-sample predictions become anti-correlated with
  the labels when the signal is weak.
- **Change:** stratified 5-fold cross-validation repeated 20 times; ECE and
  Brier with 95% bootstrap intervals; Platt added next to isotonic.
- **Effect:** Platt ECE on the same data fell from 0.514 to 0.210, and the
  report now shows how unstable isotonic is (spread 0.146 at raw score 0.5 on
  the 20 live dev runs).

## 2026-11-07 — Persist complete agent/tool trace details

- **Observed limitation:** Saved VeriDx runs included high-level state steps,
  but tool calls recorded only whether a result was found; tool outputs and
  several transition inputs were missing. This made trajectories incomplete
  for the Phase 2 observability requirement.
- **Change:** Record tool arguments, results, and execution status; record
  inputs and outputs for proposal, claim-check, verification, decision,
  reproposal, and error trace events. Add a reproducible E1–E6 command script
  and document the gap-resolution status without asserting unmeasured outcomes.
- **Measured effect:** All 32 offline tests pass; the end-to-end pipeline test
  verifies that state transitions and tool calls persist their inputs and
  outputs in the run record. The full live evaluation has not been run.
- **Remaining limitation:** The experiment script makes one pass per system;
  repeated-run execution and mean/standard-deviation aggregation remain to be
  implemented.

## 2026-11-10 — Independent trials, provenance and a fixed evaluation set

- **Observed:** results so far covered 1–5 cases per system, one run each,
  produced under different model settings on two machines, and the repetition
  code was not reachable from the command line.
- **Change:** `--repeat/--seed` on `run` and `evaluate` (each trial in its own
  folder, never reusing another trial's cached answers); `repeated-report`,
  `failure-analysis` and `phase2-report` commands; fixed, committed case lists
  (`data/splits/eval_test20_v1.json` for evaluation, `calib_dev15_v1.json` for
  calibration only); every run records the source hash, seed and model IDs.
- **Effect:** all E1–E6 numbers now come from one frozen configuration and one
  script (`experiments/run_all.sh`) and are regenerated by `phase2-report`.

## 2026-11-10 — Free Google API unavailable; verifiers moved to Groq

- **Observed:** on 10 Nov every Gemini Flash request returned 503 ("high
  demand") or timed out after 40 s, and Gemma 4 returned HTTP 500 or empty
  output (6 of 6 test calls failed); the first dev case waited more than 4
  minutes on these two verifiers.
- **Change:** verifiers A and B moved to Qwen3.8-27B and ALLaM-2-7B on Groq
  (both answered in under 1 s with valid JSON); verifier C is gpt-oss-20b. The
  claim extractor and evidence checker moved to gpt-oss-20b, and tool calls per
  agent turn were reduced from 3 to 1, to keep gpt-oss-120b's 200k-token daily
  budget for the proposer and baselines. The judge is Qwen3.8-27B for every
  system.
- **Effect / cost:** VeriDx runs complete again; the price is that verifier C
  shares the proposer's model family, and the judge is the same model as
  verifier A (both reported as threats to validity).

## 2026-11-10 (evening) — Verifier B output cut off; one bad sample disabled a model

- **Observed (first pass: 15 dev and 3 test runs):** 9 runs had a verifier B (ALLaM-2-7B)
  error: its "reason" field ran past its 512-token output limit, so the JSON was
  cut off ("no JSON object found"), or it kept asking for tools ("no final
  answer within the step budget"). Five more runs failed elsewhere: the proposer
  returned an HTTP 400 "Tool choice is none, but model called a tool" (treated
  as a broken model), an empty output, or "repeated transient errors" (which
  disabled gpt-oss-120b for the rest of that process), and the evidence checker
  hit "repeated transient errors" twice. Only 3 of 15 dev cases
  could be scored, too few to fit the calibrator.
- **Change:** verifier answers are limited to one JSON object with a reason of
  at most 40 words; an API-rejected tool call is re-sampled instead of failing;
  a transient error no longer disables a model for the rest of the run; the
  shared response cache uses WAL mode and waits for other writers, so parallel
  shards (`experiments/run_parallel.sh`) do not fail on a locked database.
- **Effect:** a direct check on case 218 gave valid verdicts from all three
  verifiers; the dev pass was re-run from scratch (see the next entry for the
  completion rate).

## 2026-11-10 (late evening) — Verifier B replaced; verifier tool calls removed

- **Observed:** after the prompt fix ALLaM-2-7B still filled its 512-token
  output limit on most calls and returned repeated transient errors, so one
  dev case took several minutes. A re-check showed Gemini 3.5 Flash-Lite and
  Gemini 3 Flash Preview answering again (Gemini 3.6 Flash: 503; Gemma 4: 500
  or timeout).
- **Change:** verifier B is Gemini (3.5 Flash-Lite first, then other Flash
  versions); verifiers make no tool calls (they still get the claim-check
  summary), halving their requests; the same-model ablation uses three copies
  of Qwen3.8 so that it does not use the small Gemini quota.
- **Effect:** see the completion counts in `results/phase2/e6_efficiency.md`
  (failed runs per system).

## 2026-11-10 (22:20) — gpt-oss-20b daily quota used up

- **Observed:** with four parallel shards, gpt-oss-20b (claim extractor,
  evidence checker, verifier C) reached Groq's free limit of 200,000 tokens per
  day (18 calls refused with "tokens per day (TPD)") after the 15 dev runs, the
  20 main test runs and about two thirds of the ablation runs.
- **Change:** recorded fallbacks: gpt-oss-safeguard-20b (a fine-tune of the same
  20B model, separate quota) for the claim extractor and verifier C; Qwen3.8 for
  the evidence checker, because safeguard-20b rejects its larger requests (HTTP
  413). Runs that stopped on the quota are re-run, never scored as wrong.
- **Effect:** the remaining ablation and repeat-trial runs could continue the
  same evening. Each run's `detail.llm_calls` names the model of every call, so
  the runs that used a fallback can be identified (`results/phase2/` reports
  the share).

## 2026-11-10 (22:35) — Qwen3.8 daily quota used up; one judge for all scores

- **Observed:** Qwen3.8 (verifier A, the same-model ablation, the evidence
  checker fallback and the judge) reached Groq's 200,000 tokens/day limit. At
  that point B0 (3 trials), the main VeriDx test pass and the dev calibration
  pass were complete, but the VeriDx repeat trials, part of the ablations and
  B2 on the test set were not.
- **Change:** the judge moved to Gemini 3.5 Flash-Lite and every saved run was
  re-scored with it (`experiments/score_all.sh`), so all reported numbers come
  from one judge. The calibrator was not refitted: it was fitted on the dev
  runs before the switch (labels from the Qwen judge), and the test runs used
  it at run time. Unfinished runs are reported as "not run".
- **Effect / remaining work:** the missing runs need the next free-quota
  window (Groq's limit is a rolling 24 hours); `bash experiments/run_parallel.sh`
  resumes them and `bash experiments/score_all.sh` rebuilds every table.

## 2026-11-11 — Human labels for the judge; resumable trials across code edits

- **Observed:** both authors labelled all 47 judge-decided pairs independently
  (`results/judge_audit/live/labels.csv`, copy in `labels_human_2026-11-11.csv`).
  Separately, the trial runner refused to resume a trial when any source file
  had changed, even report-only code, which would block finishing the repeat
  trials across quota windows.
- **Change:** `judge-audit` re-run with the labels; the runner now refuses a
  changed seed, case or trial number, but records (instead of refusing) a
  changed source hash. Between the resumed rounds only report code
  (`eval/phase2_report.py`, LaTeX escaping) and this guard changed.
- **Effect:** judge vs. each annotator: 100% agreement, kappa 1.00 on the 44
  pairs still judge-decided after re-scoring; controls 97%, kappa 0.94 (35
  pairs). The repeat trials can resume in later rounds.

### 2026-12-28 — First-visit replication

Replaced proposal-conditioned review in a separate experiment with three blinded diagnoses and a deterministic majority rule. Isolated 20 pilot cases from the primary 222 and locked the original development IDs. The literal-name audit flagged 6/60 development and 14/222 primary visits. Rechecked the historical planted set and found only 8/220 claims in the saved aggregate. Narrowed the paper to an exploratory audit. Verified all 2,718 offline records and three mock fits. Live Gemini 503 responses and Groq limits interrupted collection. Added bounded retries, preserved failures and kept model assignments fixed. See docs/phase3.md for the analysis rules.

### 2026-12-28 — Retrospective audits and release

The score file differs from its archived digest. The 17 current pairs include five additional joint misses. Exact McNemar p = 1.00, paired bootstrap interval −11.8 to 23.5 percentage points. Recomputed verifier kappa differed from the original summary even on the original IDs. Preserved the discrepancy. A separate offline sentence screen found 28 of 39 edits with 25 unedited flags across 220 claims. Its F1 difference against whole-record overlap had an interval crossing zero. The screen does not change the ongoing study. Verified 43 tests and both analyses in a clean release copy. Published the paper and code at https://github.com/ayaan-33/veridx-replication and verified an anonymous download against the local PDF checksum.
