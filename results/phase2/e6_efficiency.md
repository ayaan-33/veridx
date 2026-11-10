**E6: cost, latency and reliability per case (trial 0; cached calls are excluded from latency only)**

| System | Tokens/case | LLM calls | Tool calls | Latency s | Failed runs | Judge failures | Runs with fallback model |
|---|---|---|---|---|---|---|---|
| B0 single LLM | 1,264 | 1.0 | 0.0 | 7.6 | 0/20 | 2 | – |
| B2 MAC | – | – | – | – | – | 0 | – |
| VeriDx | 7,778 | 7.0 | 12.9 | 59.6 | 12/20 | 1 | 17/20 |
| Gap 1: three copies of one verifier model | 6,660 | 6.5 | 12.5 | 6.4 | 18/20 | 1 | 16/20 |
| Gap 1: one verifier only | 5,126 | 4.2 | 12.6 | 1.5 | 15/20 | 1 | 13/20 |
| Gap 2: no calibrator (raw score) | 7,620 | 6.9 | 12.8 | 1.5 | 6/15 | 1 | 12/15 |
| Gap 3: no claim-level checking | 4,218 | 4.5 | 0.0 | 33.0 | 4/8 | 1 | 3/8 |
| No re-proposal loop | 6,894 | 6.2 | 11.6 | 1.4 | 8/17 | 1 | 12/17 |
