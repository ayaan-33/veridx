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
