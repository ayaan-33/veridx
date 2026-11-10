**E5: ablation study, removing one gap-specific component at a time (trial 0)**

| Variant | Scored | Top-1 | Top-5 | ECE | Escalated | Acc. accepted | Tokens/case |
|---|---|---|---|---|---|---|---|
| Full VeriDx | 7/20 | 42.9% | 42.9% | 0.252 | 28.6% | 60.0% | 7,778 |
| Gap 1: three copies of one verifier model | 1/20 | 0.0% | 0.0% | 0.345 | 100.0% | – | 6,660 |
| Gap 1: one verifier only | 4/20 | 25.0% | 25.0% | 0.249 | 50.0% | 50.0% | 5,126 |
| Gap 2: no calibrator (raw score) | 8/20 | 37.5% | 37.5% | 0.416 | 12.5% | 42.9% | 7,620 |
| Gap 3: no claim-level checking | 3/20 | 33.3% | 33.3% | 0.053 | 66.7% | 100.0% | 4,218 |
| No re-proposal loop | 8/20 | 37.5% | 37.5% | 0.118 | 50.0% | 75.0% | 6,894 |
