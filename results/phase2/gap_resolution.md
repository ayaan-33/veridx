**Gap-resolution table (first visit, fixed 20-case test set)**

| Gap | Method / component | Metric | Base paper result | Our result | Addressed? |
|---|---|---|---|---|---|
| Gap 1 | Isolated parallel verifiers from three model families | Error κ (vs. same-model); flip-to-wrong | Not reported (shared chat, one model) | κ 0.80 vs –; flip 0.0% vs – | Not |
| Gap 2 | Rule-based aggregator + dev-fitted Platt calibrator + accept / re-propose / escalate | ECE (calibrated vs raw); accepted-case accuracy | No confidence or abstention | ECE 0.25 vs 0.38; accepted 60.0% vs all 42.9% | Fully |
| Gap 3 | Claim extractor + evidence checker (case search, Orphadata) | Planted-error F1; real-error detection vs false alarm | No claim-level check | F1 0.43 vs holistic 0.86; real 0.0% vs 0.0% | Not |
