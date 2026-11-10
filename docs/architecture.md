# VeriDx architecture

Phase 2 configuration (frozen 10 Nov 2026). Model choices and the reasons they changed since Phase 1 are in the README ("Changes since Phase 1") and `docs/devlog.md`.

```mermaid
flowchart LR
    D[(MAC-302 dataset<br/>+ planted-error set)] --> C[Patient case<br/>initial / follow-up]
    C --> P[Proposer<br/>gpt-oss-120b]
    O[(Orphadata API)] -. tool .-> P
    P --> X[Claim extractor<br/>gpt-oss-20b]
    X --> E[Evidence checker<br/>gpt-oss-20b<br/>case_search + Orphadata]
    subgraph G1 [G1: isolated verifiers, mixed families]
        VA[Verifier A<br/>Qwen3.8-27B]
        VB[Verifier B<br/>Gemini Flash-Lite]
        VC[Verifier C<br/>gpt-oss-20b]
    end
    P --> VA & VB & VC
    E -. claim summary .-> VA & VB & VC
    VA & VB & VC --> A[Aggregator + calibration<br/>isotonic or Platt, G2]
    E --> A
    A --> DEC{confidence >= tau?}
    DEC -- yes --> ACC[ACCEPT: report]
    DEC -- refuted, loops < 2 --> P
    DEC -- no --> ESC[ESCALATE to clinician]
    C -.-> B2[[Baseline B2: base-paper MAC<br/>shared chat, same model]]
```

## State machine

`pipeline/orchestrator.py` runs one case/stage:

| Step | Agent / component | Input it is given | Output contract |
|---|---|---|---|
| PROPOSE | proposer (tool loop, max 3 `orphadata_lookup`) | case text, stage, anonymised critiques on re-proposal | `Proposal` |
| EXTRACT | claim extractor | proposed diagnosis + rationale | list of `Claim` |
| CHECK | evidence checker (tools: `case_search`, `orphadata_lookup`) | each claim + retrieved case sentences + Orphanet phenotypes | list of `ClaimCheck` |
| VERIFY | verifiers A/B/C, **parallel, fresh contexts** | case, diagnosis, differential, claim summary | `Verdict` each |
| AGGREGATE | rule-based score + calibrator, isotonic or Platt (no LLM) | verdicts + claim checks | confidence in [0, 1] |
| DECIDE | rule | confidence, verdicts, loop count | `ACCEPT` / `REPROPOSE` / `ESCALATE` |

`CaseState` (in `schemas.py`) is the only shared state and only the
orchestrator writes it. Every agent gets a minimal view built from it.

## How independence (Gap 1) is enforced in code

* Each verifier call starts from a new message list (system + one user message).
* The verifier user message contains the case, the proposal and the claim
  summary only. It never contains the proposer's rationale or any other
  verifier's output. `tests/test_pipeline.py::test_verifiers_do_not_see_each_other`
  checks this.
* Verifiers run in parallel threads and are combined only by the aggregator.
* The three verifier roles map to three different model families in
  `configs/models.yaml`. The `veridx_same_model` ablation maps all three to one model
  and samples at temperature 0.7, so each copy is an independent draw.

## Structured contracts (`schemas.py`)

| Model | Fields |
|---|---|
| `Case` | case_id, pmid, category, gold, initial, follow_up |
| `Proposal` | most_likely_diagnosis, differential[], recommended_tests[], rationale |
| `Claim` | claim_id, text, kind (finding / test_result / history / disease_knowledge / inference) |
| `ClaimCheck` | claim_id, label (SUPPORTED / CONTRADICTED / NOT_FOUND), evidence, source |
| `Verdict` | verifier, model, verdict (SUPPORT / REFUTE / UNSURE), confidence, alternative_diagnosis, reason |
| `CaseState` | case, stage, proposals, claims, claim_checks, claim_history, verdicts, verdict_history, raw_score, confidence, decision, loops, tool_calls, trace, usage, errors |
| `RunRecord` | what every system saves per case, used by the evaluator |

All LLM outputs are parsed with `jsonparse.extract_json` and validated with
pydantic. An invalid answer gets a repair message and up to two retries
(`agents/base.py`). If it still fails, the case is escalated and the error is
recorded, never dropped silently.

## Tools (`tools/`)

| Tool | Purpose |
|---|---|
| `orphadata_lookup(name)` | ORPHA code, synonyms, definition and HPO phenotypes from the free Orphadata API. The API's fuzzy name search can return the wrong disorder, so a hit is accepted only if a returned name actually matches the query. Answers are cached on disk. |
| `case_search(query, case_text)` | BM25 over the case sentences; gives the evidence checker the sentences that match a claim. |
| `diagnosis_match(pred, gold)` | exact / Orphanet code / Orphanet synonym / spelling match. Used for scoring before the LLM judge. |

## LLM layer (`llm/`)

* `client.py` is one OpenAI-compatible client for Groq, Gemini, Cerebras, OpenRouter
  and Ollama. It provides per-provider request pacing and retry with back-off on 429/5xx.
  When a daily free quota runs out, the role falls back to the next provider in the list.
  It also does token and latency accounting.
* `cache.py` is a SQLite response cache keyed by (provider, model, messages,
  temperature, max_tokens, sample tag). Re-runs cost nothing and are reproducible.
* `mock.py` is a deterministic offline model used by the tests and by `--mock`.
