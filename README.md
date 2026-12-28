# VeriDx: Independent Multi-Agent Verification of AI-Generated Medical Diagnoses

[Read the paper](paper/main.pdf) · [Reproduce the analyses](docs/replication.md) · [Study protocol](docs/phase3.md)

The paper reports a 20-case pilot. The latest paired audit covers 17 cases, with eight correct diagnoses for VeriDx and seven for the baseline (exact McNemar p = 1.00). The [paired analysis](results/audit/paired.json) and [220-claim audit](results/audit/claim_audit.json) are separate from the ongoing 302-case study.

**AI4015 Agentic AI, Semester Project, G1-05**
Group head: Gri Raj (23I-0601) · Member: Ayaan Naveed (23I-0041) · Supervisor: Muhammad Sajjad

VeriDx checks an LLM's diagnosis with isolated verifier agents. Each
verifier runs on a **different model family** in its own isolated context. A
**claim-level evidence checker** tests the reasoning against the patient
record and Orphanet. A **calibrated confidence** decides whether to accept the
answer or escalate the case to a clinician. It is compared with the base paper,
MAC (Chen et al., *npj Digital Medicine* 8:159, 2025), on the paper's public
302-case rare-disease dataset.

> Research prototype. Not a medical device; never use it on real patients.

The original experiments used free tiers (Groq, Google AI Studio, Cerebras,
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
tests/                 43 unit + end-to-end tests (mock model, no keys needed)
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
python -m pytest -q                                  # offline tests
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

## Phase 2: final system, experiments and results

### Architecture

```mermaid
flowchart LR
    C[Patient case<br/>first visit] --> P[Proposer<br/>gpt-oss-120b<br/>+ Orphadata tool]
    P --> X[Claim extractor<br/>gpt-oss-20b]
    X --> E[Evidence checker<br/>gpt-oss-20b<br/>case_search + Orphadata]
    subgraph G1 [Gap 1: isolated verifiers, three families]
        VA[Verifier A<br/>Qwen3.8-27B]
        VB[Verifier B<br/>Gemini Flash-Lite]
        VC[Verifier C<br/>gpt-oss-20b]
    end
    P --> VA & VB & VC
    E -. claim summary .-> VA & VB & VC
    VA & VB & VC --> A[Aggregator + Platt calibrator<br/>Gap 2]
    E -- Gap 3 --> A
    A --> D{confidence >= 0.6?}
    D -- yes --> ACC[ACCEPT]
    D -- refuted, loops < 2 --> P
    D -- no --> ESC[ESCALATE to clinician]
```

Each switchable gap component and the system that removes it (E5):

| Gap | Component (code) | Switched off by |
|---|---|---|
| 1. Verifier independence | `agents/verifier.py` (`verify_independently`), roles `verifier_a/b/c` | `veridx_same_model` (3 copies of Qwen3.8), `veridx_1v` (one verifier) |
| 2. Calibrated escalation | `agents/aggregator.py` (`raw_score`, `Calibrator`, `decide`) | `veridx_no_calibration` (raw score) |
| 3. Claim-level grounding | `agents/claims.py` (`extract_claims`, `check_claims`) | `veridx_no_claims` |
| Re-proposal loop | `pipeline/orchestrator.py` | `veridx_no_loop` |

### Configuration and environment variables

| Variable / file | Purpose |
|---|---|
| `GROQ_API_KEY` | required for the Phase 2 configuration (all roles run on Groq's free tier) |
| `GEMINI_API_KEY`, `CEREBRAS_API_KEY`, `OPENROUTER_API_KEY` | optional fallbacks (see `.env.example`) |
| `VERIDX_LOG=1` | print every model call (role, model, tokens, latency) to stderr |
| `VERIDX_MOCK=1` or `--mock` | run offline with the deterministic mock model |
| `configs/models.yaml` | model per role (frozen for Phase 2 on 10 Nov 2026) |
| `configs/experiment.yaml` | caps: tool calls per turn, re-proposal loops, acceptance threshold 0.6, MAC limits |
| `data/splits/eval_test20_v1.json` | the fixed 20-case evaluation set (category-stratified sample of the test split) |
| `data/splits/calib_dev15_v1.json` | the 15 dev cases used only to fit the calibrator |

### Reproducing the experiments

```bash
python -m pip install -e '.[dev]'      # Python 3.11+
cp .env.example .env                   # add GROQ_API_KEY
python -m veridx download-data         # dataset (checksum-pinned) + Orphanet index
bash experiments/run_all.sh            # E1-E6, resumable; re-run after a free-quota stop
python -m veridx phase2-report         # rebuild every table below from the saved results
```

| Exp. | What it shows | Command (inside `experiments/run_all.sh`) | Output |
|---|---|---|---|
| E1 | Baseline B0, 3 trials | `run --system b0 --repeat 0/1/2` | `results/phase2/e1_e3_main.*` |
| E2 | Base paper: our MAC re-implementation on the same cases, plus the published GPT-4 numbers (not reproduced) | `run --system b2` | `results/phase2/e1_e3_main.*` |
| E3 | Full VeriDx, 3 trials | `run --system veridx --repeat 0/1/2` | `results/phase2/e1_e3_main.*`, `results/eval/live/repeated_test_phase2.md` |
| E4 | One experiment per gap | `evaluate`, `planted-eval`, `error-analysis` | `results/phase2/e4_gapwise.*` |
| E5 | Ablations | `run --system veridx_same_model veridx_1v veridx_no_calibration veridx_no_claims veridx_no_loop` | `results/phase2/e5_ablation.*` |
| E6 | Cost, latency, reliability | from the same run records | `results/phase2/e6_efficiency.*` |
| — | Failure analysis with trajectories | `failure-analysis` | `results/eval/live/failure_analysis_veridx.md`, `logs/sample/` |
| — | Judge reliability | `judge-audit` | `results/judge_audit/live/` |

Every run file (`results/runs/live/`, not committed because of size) holds the
full trajectory: each state transition with its inputs and outputs, every tool
call with arguments and results, and every LLM call with messages, model,
tokens and latency. A representative sample is committed in `logs/sample/`.

### Results

Generated by `python -m veridx phase2-report`; do not edit by hand.

<!-- PHASE2_RESULTS_START -->
**Gap-resolution table (first visit, fixed 20-case test set)**

| Gap | Method / component | Metric | Base paper result | Our result | Addressed? |
|---|---|---|---|---|---|
| Gap 1 | Isolated parallel verifiers from three model families | Error κ (vs. same-model); flip-to-wrong | Not reported (shared chat, one model) | κ 0.88 vs –; flip 0.0% vs – | Not |
| Gap 2 | Rule-based aggregator + dev-fitted Platt calibrator + accept / re-propose / escalate | ECE (calibrated vs raw); accepted-case accuracy | No confidence or abstention | ECE 0.44 vs 0.32; accepted 60.0% vs all 66.7% | Not |
| Gap 3 | Claim extractor + evidence checker (case search, Orphadata) | Planted-error F1; real-error detection vs false alarm | No claim-level check | F1 0.57 vs holistic 0.80; real 40.0% vs 25.0% | Partially |

**E1-E3: first-visit accuracy on the fixed 20-case test set (published base-paper numbers are not reproduced)**

| Exp. | System | Scored | Trials | Top-1 (mean ± SD) | 95% CI (trial 0) | Top-5 | Tokens/case | Calls/case | Latency s |
|---|---|---|---|---|---|---|---|---|---|
| E1 | B0: single LLM (gpt-oss-120b) | 18/20 | 3 | 36.3% ± 2.2% | [17, 61] | 50.0% | 1,264 | 1.0 | 7.6 |
| E2 | B2: MAC re-implementation (gpt-oss-120b) | 0/20 | 0 | – | – | – | – | – | – |
| E3 | VeriDx (full system) | 12/20 | 1 | 66.7% | [42, 92] | 66.7% | 10,142 | 7.6 | 50.7 |
| E2 | Base paper, GPT-4 MAC (published, 302 cases) | 302 | – | 34.1% | – | – | – | – | – |
| E2 | Base paper, GPT-4 single agent (published) | 302 | – | 19.7% | – | – | – | – | – |

**E4: gap-wise metrics on the test set (comparison column: same-model, no-calibration or no-claims variant)**

| Gap | Metric | VeriDx | Ablation / comparison | B2 (MAC) |
|---|---|---|---|---|
| Gap 1 | Flip-to-wrong rate (first vs. final answer) | 0.0% | – | – |
| Gap 1 | Mean pairwise error κ between verifiers (lower = more independent) | 0.88 | – | – |
| Gap 1 | Top-1 accuracy | 66.7% | – | – |
| Gap 2 | ECE, calibrated (dev-fitted Platt) [95% CI] | 0.440 [0.21, 0.72] | – | – |
| Gap 2 | ECE, raw aggregator score [95% CI] | 0.325 [0.14, 0.54] | – | – |
| Gap 2 | Brier (calibrated / raw) | 0.409 / 0.231 | – | – |
| Gap 2 | AURC (lower is better) | 0.208 | – | – |
| Gap 2 | Escalation rate; accuracy of accepted cases | 16.7%; 60.0% (n=10) | 0.0%; 100.0% | no abstention |
| Gap 3 | Planted errors: claim-level F1 (holistic F1) | 0.57 (0.80) | – | – |
| Gap 3 | Real wrong proposals flagged (any contradicted claim) | 40.0% | – | – |
| Gap 3 | Top-1 accuracy without claim checking | 66.7% | 100.0% | – |

**E5: ablation study, removing one gap-specific component at a time (trial 0)**

| Variant | Scored | Top-1 | Top-5 | ECE | Escalated | Acc. accepted | Tokens/case |
|---|---|---|---|---|---|---|---|
| Full VeriDx | 12/20 | 66.7% | 66.7% | 0.440 | 16.7% | 60.0% | 10,142 |
| Gap 1: three copies of one verifier model | 0/20 | – | – | – | – | – | 6,660 |
| Gap 1: one verifier only | 0/20 | – | – | – | – | – | 5,126 |
| Gap 2: no calibrator (raw score) | 6/20 | 100.0% | 100.0% | 0.255 | 0.0% | 100.0% | 8,832 |
| Gap 3: no claim-level checking | 3/20 | 100.0% | 100.0% | 0.044 | 0.0% | 100.0% | 5,089 |
| No re-proposal loop | 5/20 | 100.0% | 100.0% | 0.214 | 20.0% | 100.0% | 7,955 |

**E6: cost, latency and reliability per case (trial 0; cached calls are excluded from latency only)**

| System | Tokens/case | LLM calls | Tool calls | Latency s | Failed runs | Judge failures | Runs with fallback model |
|---|---|---|---|---|---|---|---|
| B0 single LLM | 1,264 | 1.0 | 0.0 | 7.6 | 0/20 | 2 | – |
| B2 MAC | – | – | – | – | 20/20 | 0 | – |
| VeriDx | 10,142 | 7.6 | 14.6 | 50.7 | 3/20 | 5 | 15/20 |
| Gap 1: three copies of one verifier model | 6,660 | 6.5 | 12.5 | 6.4 | 18/20 | 2 | 16/20 |
| Gap 1: one verifier only | 5,126 | 4.2 | 12.6 | 1.5 | 15/20 | 5 | 14/20 |
| Gap 2: no calibrator (raw score) | 8,832 | 6.9 | 13.1 | 1.1 | 1/20 | 13 | 16/20 |
| Gap 3: no claim-level checking | 5,089 | 5.2 | 0.0 | 26.0 | 12/20 | 5 | 7/20 |
| No re-proposal loop | 7,955 | 6.3 | 11.8 | 2.4 | 1/20 | 14 | 16/20 |

<!-- PHASE2_RESULTS_END -->

### Changes since Phase 1

| Change | Reason |
|---|---|
| Verifiers: A Qwen3.8-27B, B Gemini Flash-Lite (was Gemini Flash), C gpt-oss-20b (was Qwen); Gemma 4 and ALLaM-2-7B tried and dropped | Gemma returned HTTP 500 all evening on 10 Nov and ALLaM-2-7B could not keep to the JSON format; see `docs/devlog.md` |
| Claim extractor and evidence checker on gpt-oss-20b | keep gpt-oss-120b's free 200k tokens/day for the proposer and baselines |
| Judge: Gemini 3.5 Flash-Lite for every reported score (as in Phase 1) | Qwen3.8 judged briefly but ran out of daily quota on 10 Nov; all scores were recomputed with one judge; audited with `judge-audit` |
| Tool calls per turn: proposer 3 → 1, verifiers 3 → 0 (they still receive the evidence checker's summary) | free-tier quota |
| Calibrator: Platt instead of isotonic | cross-validated comparison on dev (supervisor's Phase 1 point 5) |
| Evaluation on a fixed 20-case stratified test subset, first visit only, instead of all 242 test cases x 2 stages | the full test set does not fit the free daily quotas; the subset is fixed in `data/splits/` and never used for tuning |
| B2 uses a round-robin speaker order; an AutoGen-style selector (`b2_llm_speaker`) is kept for the fidelity check | free-tier cost; supervisor's Phase 1 point 4 |

Development iterations and their measured effects are in
[`docs/devlog.md`](docs/devlog.md).

### First-visit replication study

See the [frozen study protocol](docs/phase3.md) for the blind panel, split, fixed calibration procedure and resumable three-seed runs. The [live progress snapshot](results/phase3/snapshot/progress.json) counts completed system trials. Phase 2 tables describe the earlier pilot.
