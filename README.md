# VeriDx: Independent Multi-Agent Verification of AI-Generated Medical Diagnoses

**AI4015 Agentic AI, Semester Project, G1-05**
Group head: Gri Raj (23I-0601) · Member: Ayaan Naveed (23I-0041) · Supervisor: Muhammad Sajjad

VeriDx checks an LLM's diagnosis with **independent** verifier agents. Each
verifier runs on a **different model family** in its own isolated context. A
**claim-level evidence checker** tests the reasoning against the patient
record and Orphanet. A **calibrated confidence** decides whether to accept the
answer or escalate the case to a clinician. It is compared with the base paper,
MAC (Chen et al., *npj Digital Medicine* 8:159, 2025), on the paper's public
302-case rare-disease dataset.

> Research prototype. Not a medical device; never use it on real patients.

**Everything runs on free tiers** (Groq, Google AI Studio, Cerebras,
OpenRouter, or a local Ollama). It needs no GPU and no paid API. A `--mock`
mode runs the whole pipeline offline with no keys.

---

## Repository structure

```
configs/
  models.yaml          providers (free, OpenAI-compatible) and role -> model mapping with fallbacks
  experiment.yaml      dataset URL + checksum, split, thresholds, baseline settings
src/veridx/
  __main__.py          command line interface (python -m veridx ...)
  config.py            paths and config loading
  schemas.py           structured contracts: Case, Proposal, Claim, ClaimCheck, Verdict, CaseState, RunRecord
  jsonparse.py         robust JSON extraction from model output
  llm/                 client.py (providers, rate limits, fallback, accounting), cache.py, mock.py
  data/loader.py       download, decode and split the dataset
  tools/               orphadata.py, case_search.py, diagnosis_match.py, text.py
  agents/              prompts, proposer, claims (extractor + evidence checker), verifier, aggregator
  pipeline/            orchestrator.py (VeriDx state machine), runner.py (resumable batch runs)
  baselines/           single.py (B0 single LLM, B1 self-consistency), mac.py (B2/B3 MAC)
  eval/                judge.py, metrics.py, report.py, calibrate.py, planted.py
tests/                 21 unit + end-to-end tests (mock model, no keys needed)
data/                  splits (committed); raw data and caches are downloaded (see data/README.md)
docs/architecture.md   state machine, contracts, how independence is enforced
results/               evaluation summaries (results/eval/live/*.md)
scripts/phase1_baseline.sh   one command for the Phase 1 initial results
```

## Setup

Python 3.10 or newer.

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
python -m veridx download-data      # 302 cases + Orphanet index
python -m veridx make-splits        # 60 dev / 242 test (already committed)
```

### Free API keys

Copy `.env.example` to `.env` and add the keys you have. One provider is
enough to start; more providers mean more free quota.

| Provider | Free key | Used for (default) |
|---|---|---|
| Groq | https://console.groq.com/keys | proposer, claim extractor and baselines B0–B3 (gpt-oss-120b), verifier C and the alternative proposer (Qwen3.8-27B) |
| Google AI Studio | https://aistudio.google.com/apikey | verifier A (Gemini Flash, several versions), verifier B and evidence checker (Gemma-4-31B), judge (Gemini Flash-Lite) |
| Cerebras | https://cloud.cerebras.ai | fallback for gpt-oss-120b |
| OpenRouter | https://openrouter.ai/keys | fallback `:free` models |
| Ollama (local) | https://ollama.com | optional fully local fallback |

```bash
python -m veridx providers          # checks keys, lists model IDs, shows which model each role will use
```

Groq's free tier limits one request to 8,000 tokens, which the MAC baseline's
growing shared chat exceeds, so the baselines run on Gemini instead.
Providers rename models from time to time. If a role shows `unavailable`,
pick a current ID from the `providers` listing and edit `configs/models.yaml`.

## Quick start

```bash
pytest -q                                            # 21 tests, offline
python -m veridx demo --case-id 0 --mock             # full pipeline offline (mock model)
python -m veridx demo --case-id 0 --stage initial    # same with the real free models
```

The demo prints the proposal, every claim with its evidence label, each
verifier's verdict and model, the confidence and the decision (ACCEPT or ESCALATE).

## Systems

| Key | System | Proposal ref. |
|---|---|---|
| `b0` | Single LLM, one call (non-agentic baseline) | B0 |
| `b1` | Self-Consistency, 10 samples, majority vote | B1 |
| `b2` | Base-paper MAC: 4 doctors + supervisor, shared chat, same model, max 13 messages | B2 |
| `b2_matched` | MAC capped at 7 messages (token-matched comparison) | B2 |
| `b3` | MAC with doctors on the three verifier models (mixed, still shared) | B3 |
| `veridx` | Full system | proposed |
| `veridx_same_model` | three copies of one verifier model | ablation A2 |
| `veridx_1v` | one verifier | ablation A3 |
| `veridx_no_claims` | without claim-level checking | ablation A4 |
| `veridx_no_loop` | without re-proposal | ablation A5 |
| `b2_llm_speaker` | MAC with AutoGen-style LLM speaker selection instead of round-robin | review point 4 |
| `b0_alt` | B0 with a different proposer family (Qwen3.8-27B) | review point 1 |
| `veridx_alt_proposer` | VeriDx with the Qwen proposer, same verifiers | review point 1 |

```bash
python -m veridx run --system b0 b2 veridx --split dev --stage both --limit 20
python -m veridx evaluate --system b0 b2 veridx --split dev --stage both --limit 20
```

`run` saves one JSON per case in `results/runs/live/<system>/<stage>/`.
Finished cases are skipped and every model call is cached, so if a free
quota runs out you can run the same command again later and it continues.
`evaluate` writes `results/eval/live/summary_<split>.md` and per-case score files.

Gap-specific steps:

```bash
python -m veridx calibrate --method platt      # fit the calibrator (isotonic or platt) on dev VeriDx scores (Gap 2)
python -m veridx planted-build --n 100         # planted-error claim set from VeriDx runs (Gap 3)
python -m veridx planted-eval                  # claim-level checker vs one holistic check
```

Checks added after the Phase 1 review (all in `scripts/review_checks.sh`):

```bash
python -m veridx calibration-report   # raw vs isotonic vs Platt, cross-validated ECE/Brier with bootstrap CIs
python -m veridx error-analysis       # evidence checker on REAL proposer mistakes (VeriDx + B0 proposals)
python -m veridx judge-audit          # judge vs Orphanet positive/negative controls and vs our hand labels
python -m veridx mac-fidelity         # B2 round-robin vs AutoGen-style speaker selection, case by case
```

`judge-audit` writes `results/judge_audit/live/labels.csv`. Each annotator fills
their own column (`label_ayaan`, `label_gri`: 1 = the prediction names the gold
disease, 0 = it does not) without looking at the other column, then re-runs
`judge-audit` to get judge-vs-human agreement and Cohen's kappa. Labels
already in the sheet are kept when it is regenerated.

Recommended order: run dev, evaluate dev, calibrate, then run test.

## Evaluation

* **Scoring:** `diagnosis_match` first (exact, Orphanet code, Orphanet synonym,
  spelling). Only unmatched answers go to the LLM judge (Gemini Flash-Lite
  only, never another family), which uses the base paper's 5-point rubric. A
  score of 5 counts as correct. The judge model differs from the proposer and
  is audited with `judge-audit`.
* **Accuracy:** top-1, top-5, and the base paper's unconstrained "possible
  diagnosis" accuracy (with mean list length, since longer lists score
  higher). Test-helpfulness rate on first visits.
* **Gap 1:** flip-to-wrong and flip-to-right rates (first proposal vs. final
  answer); mean pairwise Cohen's kappa of verifier errors.
* **Gap 2:** ECE, Brier score, AURC, selective accuracy at 80% coverage,
  escalation rate, accuracy of accepted cases.
* **Gap 3:** precision, recall and F1 on planted errors (claim-level vs. holistic).
* **System:** tokens, calls and latency per case; errors per system.
  McNemar exact test against the first listed system.

## Phase 1 status (Deliverable C)

| Requirement | Where |
|---|---|
| Finalised architecture | `docs/architecture.md`, `pipeline/orchestrator.py` |
| Data pipeline | `data/loader.py`, `download-data`, `make-splits`, checksum-pinned |
| Baseline with initial results | B0 and B2 in `baselines/`; run `scripts/phase1_baseline.sh`; results in `results/` |
| Model integration and provider setup | `llm/client.py`, `configs/models.yaml` (5 free providers, fallbacks) |
| Tool interfaces | `tools/` (Orphadata, case search, diagnosis match) |
| State and structured contracts | `schemas.py` (`CaseState` + pydantic contracts) |
| Initial evaluation set / test suite | split file, planted-error builder, `eval/`, `tests/` |
| End-to-end workflow | `python -m veridx demo` (propose, check, verify, aggregate, decide) |
| README and commits | this file; see the commit history |

Still to come in later phases (see proposal milestones): the Streamlit review
interface, the 2025–2026 recency set, full test-split runs and all ablations.

## Initial results

See [`results/README.md`](results/README.md).

## Data and licences

* MAC dataset and prompts © 2024 geteff1 (Chen et al.), MIT licence.
* Orphanet data via Orphadata, CC BY 4.0.
* Our code: MIT (see `LICENSE`).

## Team

| Member | Main parts |
|---|---|
| Gri Raj | orchestrator and state, LLM client and providers, verifiers and aggregator, calibration, evaluation metrics |
| Ayaan Naveed | data pipeline, tools, claim extractor and evidence checker, baselines (B0–B3), planted-error set, judge |

## Phase 2 execution and observability

The per-case run JSON records the state-machine inputs and outputs, proposals,
claims, checks, verifier decisions, and tool interactions. Each tool event
includes its arguments, returned result, and whether it was executed; orchestration
trace events include the relevant inputs and outputs. These files are written
under `results/runs/` (ignored by Git because full trajectories can be large).
`python -m veridx demo --case-id 0 --mock --json` prints a complete trace for an
offline example.

Run the same systems on the fixed test split and save a combined E1–E6 summary:

```bash
# First fit/select calibration using only the dev split. Review the report and
# use its recommended method; this example shows Platt scaling.
python -m veridx run --system b0 b1 veridx --split dev --stage both
python -m veridx evaluate --system b0 b1 veridx --split dev --stage both
python -m veridx calibration-report
python -m veridx calibrate --method platt

# Then run the fixed test split.
bash scripts/phase2_reproduce.sh
```

Set `LIMIT=5` for a small workflow check. Use the fixed dev split for any
calibrator selection or threshold changes; do not use test results for tuning.
The evaluation summary and per-case scores are written to
`results/eval/live/summary_<split>_phase2.{md,json}` and
`results/eval/live/scores_*.jsonl`.

| Experiment | Implemented comparison |
|---|---|
| E1: baseline | B0 single LLM and B1 self-consistency |
| E2: base paper | B2 MAC, token-matched B2, and mixed-model shared-chat B3 |
| E3: proposed system | Full VeriDx |
| E4: gap-wise | Gap 1: B2/B3 vs. isolated VeriDx; Gap 2: B1 vs. VeriDx confidence metrics; Gap 3: claim-level vs. holistic planted-error evaluation |
| E5: ablation | Same-model, one-verifier, no-claim-check, and no-reproposal VeriDx variants |
| E6: efficiency & reliability | Tokens, calls, latency, and failed/incomplete runs in the saved summary |

### Gap-resolution status

The following are implementation status only; experimental outcomes remain
pending the reproducible runs above. The base-paper values must be reported
from the paper rather than described as reproduced unless the repository run
actually reproduces them.

| Gap | Method / component | Metric | Base paper result | Our result | Addressed? |
|---|---|---|---|---|---|
| 1: verifier independence | Isolated parallel verifiers; mixed model roles | Flip-to-wrong rate; mean pairwise error kappa | Not reported for these metrics | Pilot: 0% flip-to-wrong and kappa 0.40 (n=4 completed cases); full evaluation pending | Partially (implemented; hypothesis unverified) |
| 2: calibrated escalation | Rule-based aggregation, dev-fitted calibrator, accept/repropose/escalate | ECE, Brier, AURC, selective accuracy, escalation rate | Not reported for these metrics | Pilot: ECE 0.073, Brier 0.171, selective accuracy 100% (n=4); full evaluation pending | Partially (implemented; hypothesis unverified) |
| 3: claim-level grounding | Claim extractor, case/Orphanet evidence retrieval, evidence checker | Precision, recall, and F1 on planted errors | Not directly comparable; evaluated against holistic checking | Pilot: claim-level F1 0.50 vs. holistic F1 0.89 (46 claims, 8 planted errors); larger evaluation pending | Partially (implemented; hypothesis unverified) |

Development iterations and measured effects are tracked in
[`docs/devlog.md`](docs/devlog.md). The Phase 2 implementation is still in
progress; no full-split result is claimed by this status table.

The reproduction script currently makes one pass per system. The Phase 2
requirement for at least three stochastic repetitions and reporting their
mean/standard deviation still needs a repetition-aware runner and aggregation;
do not treat bootstrap confidence intervals as a substitute for repeated runs.

## Phase 2 final-day reproducibility and audit

See [Phase 2 submission guide](docs/PHASE2_SUBMISSION.md) for an explicit E1–E6 mapping, honest limitations, and the one-day execution order. The new `scripts/phase2_one_day.sh` resumes all required main and ablation runs; `python scripts/phase2_audit.py --split test` generates machine-readable run coverage in `results/phase2_audit/`. An audit showing missing runs is **not** an experimental result.

### Changes since Phase 1

Added a resumable Phase 2 orchestration script, offline experiment-coverage auditing, and an evidence-based submission checklist. These changes do not alter the fixed research gaps, original dataset split, or the baseline model definitions. Full test-set evaluation, independent judge validation, and three stochastic trials still require live API access and must be reported only after execution.
