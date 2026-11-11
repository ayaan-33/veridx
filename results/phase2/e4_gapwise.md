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
