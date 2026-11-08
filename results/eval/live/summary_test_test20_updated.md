# Results (test_test20_updated)

Live run. Models per role are listed in configs/models.yaml.

| System | Stage | n scored | Not run (quota) | Top-1 % [95% CI] | Top-5 % | Possible % | Tests helpful % | Tokens/case | Calls/case | Latency s |
|---|---|---|---|---|---|---|---|---|---|---|
| veridx | initial | 1 | 19 | 0.0 [0.0, 0.0] | 0.0 | 0.0 | 0.0 | 38777 | 27.0 | 72.3 |

| System | Stage | ECE [95% CI] | Brier | AURC | Sel. acc @80% | Escalation % | Accepted acc % | Flip-to-wrong % | Flip-to-right % | Error kappa |
|---|---|---|---|---|---|---|---|---|---|---|
| veridx | initial | 0.302 [0.302, 0.302] | 0.091 | 1.000 | 0.0 | 100.0 | - | - | 0.0 | - |
