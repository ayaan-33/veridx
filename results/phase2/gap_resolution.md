**Gap-resolution table (first visit, fixed 20-case test set)**

| Gap | Method / component | Metric | Base paper result | Our result | Addressed? |
|---|---|---|---|---|---|
| Gap 1 | Isolated parallel verifiers from three model families | Error κ (vs. same-model); flip-to-wrong | Not reported (shared chat, one model) | κ 0.88 vs –; flip 0.0% vs – | Not |
| Gap 2 | Rule-based aggregator + dev-fitted Platt calibrator + accept / re-propose / escalate | ECE (calibrated vs raw); accepted-case accuracy | No confidence or abstention | ECE 0.44 vs 0.32; accepted 60.0% vs all 66.7% | Not |
| Gap 3 | Claim extractor + evidence checker (case search, Orphadata) | Planted-error F1; real-error detection vs false alarm | No claim-level check | F1 0.57 vs holistic 0.80; real 40.0% vs 25.0% | Partially |
