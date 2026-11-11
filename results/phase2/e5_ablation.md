**E5: ablation study, removing one gap-specific component at a time (trial 0)**

| Variant | Scored | Top-1 | Top-5 | ECE | Escalated | Acc. accepted | Tokens/case |
|---|---|---|---|---|---|---|---|
| Full VeriDx | 12/20 | 66.7% | 66.7% | 0.440 | 16.7% | 60.0% | 10,142 |
| Gap 1: three copies of one verifier model | 0/20 | – | – | – | – | – | 6,660 |
| Gap 1: one verifier only | 0/20 | – | – | – | – | – | 5,126 |
| Gap 2: no calibrator (raw score) | 6/20 | 100.0% | 100.0% | 0.255 | 0.0% | 100.0% | 8,832 |
| Gap 3: no claim-level checking | 3/20 | 100.0% | 100.0% | 0.044 | 0.0% | 100.0% | 5,089 |
| No re-proposal loop | 5/20 | 100.0% | 100.0% | 0.214 | 20.0% | 100.0% | 7,955 |
