# Phase 2 submission / reproducibility guide

## What is actually implemented

The repository includes B0, B1, B2 (MAC approximation), B3, VeriDx, and the independent-verifier, single-verifier, no-claim-check and no-reproposal ablations. The source implements claim extraction/checking, confidence calibration, retryable model access, saved run records, scoring, planted-error evaluation, and judge auditing. This does **not** imply that the base paper's original code or its GPT-4 results have been reproduced.

## Run order for one remaining day

1. `python -m pip install -e '.[dev]'` and set provider keys in `.env` (never commit this file).
2. `PYTHONPATH=src pytest -q` and `python -m veridx providers`.
3. `python -m veridx download-data`. Keep the committed `data/splits/split_v1.json` fixed.
4. Run development experiments before fitting thresholds: `SPLIT=dev STAGE=initial LIMIT=60 bash scripts/phase2_one_day.sh`.
5. `python -m veridx evaluate --system b0 b2 veridx veridx_same_model veridx_1v veridx_no_claims veridx_no_loop --split dev --stage initial`.
6. `python -m veridx calibrate --method platt` (development only). `python -m veridx planted-build --n 100` then `python -m veridx planted-eval` when the required records exist.
7. Run test without tuning: `SPLIT=test STAGE=initial bash scripts/phase2_one_day.sh`; repeat the same command after transient failures (cached successful calls and complete runs are reused).
8. `python -m veridx evaluate --system b0 b2 veridx veridx_same_model veridx_1v veridx_no_claims veridx_no_loop --split test --stage initial --tag _phase2`.
9. `python scripts/phase2_audit.py --split test --stage initial`. Inspect incomplete cases and failed judge calls. Run follow-up stage and repeat runs with separately recorded seeds/configurations if quota allows. The required **three stochastic repetitions** are not automatically supplied by rerunning cached outputs; use separately preserved trial directories/caches and disclose if not achieved.
10. Run `python -m veridx calibration-report`, `python -m veridx error-analysis`, `python -m veridx judge-audit`, and `python -m veridx mac-fidelity` when prerequisites exist. Fill independent human labels for judge audit.

## Evidence and interpretation

| Required experiment | Available approach | Important qualification |
|---|---|---|
| E1 | `b0` single LLM | Record model and prompt |
| E2 | `b2` shared-conversation MAC | Reimplementation, **not** original paper's published GPT-4 run |
| E3 | `veridx` | Requires all configured verifier families; Groq alone cannot demonstrate heterogeneous providers/families unless suitable distinct Groq models are configured and validated |
| E4 gap 1 | `veridx` vs `veridx_same_model`, `veridx_1v` | Verify actual resolved model IDs, not role names |
| E4 gap 2 | calibration, selective accuracy and escalation | Fit only on dev; do not tune on test |
| E4 gap 3 | planted-error and real-error checks | Distinguish synthetic planted errors from natural hallucinations |
| E5 | component removal variants | Evaluate on identical fixed case IDs |
| E6 | tokens/calls/latency/error rates in saved records | Include judge costs separately when relevant; cached calls distort live latency |

The base-paper primary-consultation GPT-4 MAC top-1 accuracy of 34.11% and follow-up 53.86% are **published numbers**, not directly comparable to Groq runs without matching evaluation/model settings. Do not label them as reproduced.

## Mandatory manual deliverables

- Write the 8–10 page IEEE/ACM research paper yourselves: the course prohibits AI-generated paper writing. All reported results must be reproducible from saved files. Provide 25–30 verifiable citations and the required gap-resolution table.
- Obtain Turnitin similarity and AI-writing reports for the **same final paper**.
- Obtain and document Phase 1 supervisor feedback and any approved changes.
- Commit work with genuine authorship and create the `phase2-final` GitHub release/tag before 11:55 PM PKT, 8 November 2026. Neither the tag nor the Classroom submission can be performed by this local package.

**Clinical safety:** research-only. The app's automatic ACCEPT is a benchmark decision, not a clinically approved diagnosis. Never use it for patient care.
