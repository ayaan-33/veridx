**E4: gap-wise metrics on the test set (comparison column: same-model, no-calibration or no-claims variant)**

| Gap | Metric | VeriDx | Ablation / comparison | B2 (MAC) |
|---|---|---|---|---|
| Gap 1 | Flip-to-wrong rate (first vs. final answer) | 0.0% | – | – |
| Gap 1 | Mean pairwise error κ between verifiers (lower = more independent) | 0.80 | – | – |
| Gap 1 | Top-1 accuracy | 42.9% | 0.0% | – |
| Gap 2 | ECE, calibrated (dev-fitted Platt) [95% CI] | 0.252 [0.01, 0.53] | – | – |
| Gap 2 | ECE, raw aggregator score [95% CI] | 0.382 [0.17, 0.61] | – | – |
| Gap 2 | Brier (calibrated / raw) | 0.235 / 0.261 | – | – |
| Gap 2 | AURC (lower is better) | 0.246 | – | – |
| Gap 2 | Escalation rate; accuracy of accepted cases | 28.6%; 60.0% (n=5) | 12.5%; 42.9% | no abstention |
| Gap 3 | Planted errors: claim-level F1 (holistic F1) | 0.43 (0.86) | – | – |
| Gap 3 | Real wrong proposals flagged (any contradicted claim) | 0.0% | – | – |
| Gap 3 | Top-1 accuracy without claim checking | 42.9% | 33.3% | – |
