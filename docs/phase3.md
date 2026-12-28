# First-visit replication protocol

This study uses the public 302-case dataset only. Phase 2 remains a separate pilot. The manifest records the exact case IDs, pinned targets and SHA-256 digests of the dataset, splits, configuration, source, Orphadata index and local lookup cache. The analysis script is locked separately. These local checks detect changes on resume. They do not constitute external preregistration.

## Partition and endpoints

- Keep the original 60 development cases. Reserve the 20 previously examined test cases for descriptive replication. The primary comparison uses the other 222 test cases. All 242 are also summarized separately. Each publication occurs once. Seeds 42, 43 and 44 repeat the same cases. The sampling unit is a case.
- Strip reference label, category, publication URL and follow-up from agent inputs. Only the first visit is supplied. Models may have encountered published cases in training. Six development and 14 primary presentations contain the normalized reference name. Repeat the comparison on the remaining 208 primary cases. The string screen misses paraphrases and can remove parenthetical information.
- Primary outcome is normalized top-1 name equality before escalation. This endpoint can penalize synonyms and conflate subtypes. It avoids using a verifier as judge and differs from the earlier adjudicated accuracy. The primary contrast is blind panel minus B0, averaged over seeds within each case. Use a 10,000-draw case bootstrap percentile interval. Exact paired McNemar tests by seed and comparisons with MAC are descriptive.
- B0 and the proposal are the same GPT-OSS-120B draw. MAC uses the same model for four doctors and the supervisor in the local round-robin implementation. It is an architectural replication. The three blinded reviewers use Qwen, Gemini and GPT-OSS-20B. The last shares a model family with the proposer and performs both claim tasks. Separate contexts cannot establish independent errors. Measure mean pairwise Cohen's kappa on the reviewers' own binary correctness.
- Reviewers receive identical case prompts with no prior proposals, verdicts or scores. Two matching normalized diagnoses select a candidate. Preserve the proposal when it matches the majority, otherwise use the first winning rationale in A/B/C order. Without a majority preserve B0 for forced scoring and escalate. For V matching votes and C contradicted and U missing claims among N checks, score (V/3)(1 − (C + U/4)/N). Require a majority, at least one supported claim, zero contradictions and confidence at least 0.60. No revision loop. Missing proposals or empty claim lists fail the trial. The frozen offline lookup can have incomplete phenotype coverage.
- Fit one monotone isotonic mapping per seed on exactly 60 development scores and binary outcomes, clipping outside the fitted range. Freeze the development inputs and fitted knots. No thresholds are selected from test labels. Compare raw and calibrated 10-bin ECE, Brier score, AURC and accuracy at 80% ranked coverage. Ties use a fixed shuffle with seed 2026. Actual gated coverage and accepted accuracy are separate. Undefined metrics are null. Record cross-seed unanimity. No test performance is released until all 2,718 system records exist.
- Claim flags are an audit aid. The pilot's eight scored claims out of 220 cannot establish an advantage over holistic review. Its evaluator skipped failed atomic checks and could treat failed holistic calls as empty lists. Preserve the pilot as recorded. Any new detector comparison needs paired successful calls and explicit failure counts.

## Local execution

Use the project editable install and existing data. A copy of data/cache/orphadata_cache.json is preserved locally as results/phase3/live/private/frozen_orphadata.json. Restore that exact version before resuming if the working cache changes. It is excluded from git and an empty or regenerated cache cannot reproduce this run. Use the two keys in .env for Groq and Gemini. Seed submission does not guarantee deterministic provider responses.

```sh
.venv/bin/python -m pytest -q
.venv/bin/python -m veridx.phase3 --mock
.venv/bin/python experiments/phase3_report.py --mock
bash experiments/phase3.sh all
.venv/bin/python experiments/phase3_report.py
```

Use panel and mac as separate modes to run independently, or b0 alone if the panel is blocked. Do not run overlapping modes concurrently. Reuse the same command after a stop. Three failed jobs or an exhausted target interrupt a pass. The shell wrapper retries after 30, 90 and 180 seconds. Completed trials and successful calls are cached by seed. Persistent invalid cached generations require investigation. Never replace failed trials with mock data. The report command updates progress and fits available complete development sets even on partial runs. Failure records are attempts, including recovered ones.

Live and mock trees are separate under results/phase3. The private directory contains model outputs, fit data and SQLite responses. Keep these files local for review. The counts in progress.json reflect the last report invocation. The mock backend uses the answer key to exercise the software. Its scores have no empirical meaning.

The [published snapshot](../results/phase3/snapshot/progress.json) records collection counts at publication. The corresponding manifest and analysis hashes preserve the original study settings. A fresh clone writes to a separate local live directory so the published snapshot cannot block a new run. See the [replication guide](replication.md) for data preparation.
