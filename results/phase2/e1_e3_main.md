**E1-E3: first-visit accuracy on the fixed 20-case test set (published base-paper numbers are not reproduced)**

| Exp. | System | Scored | Trials | Top-1 (mean ± SD) | 95% CI (trial 0) | Top-5 | Tokens/case | Calls/case | Latency s |
|---|---|---|---|---|---|---|---|---|---|
| E1 | B0: single LLM (gpt-oss-120b) | 18/20 | 3 | 36.3% ± 2.2% | [17, 61] | 50.0% | 1,264 | 1.0 | 7.6 |
| E2 | B2: MAC re-implementation (gpt-oss-120b) | 0/20 | 0 | – | – | – | – | – | – |
| E3 | VeriDx (full system) | 12/20 | 1 | 66.7% | [42, 92] | 66.7% | 10,142 | 7.6 | 50.7 |
| E2 | Base paper, GPT-4 MAC (published, 302 cases) | 302 | – | 34.1% | – | – | – | – | – |
| E2 | Base paper, GPT-4 single agent (published) | 302 | – | 19.7% | – | – | – | – | – |
