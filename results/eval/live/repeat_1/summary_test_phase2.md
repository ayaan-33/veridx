# Results (test_phase2)

Live run. Models per role are listed in configs/models.yaml.

| System | Stage | n scored | Not run (quota) | Top-1 % [95% CI] | Top-5 % | Possible % | Tests helpful % | Tokens/case | Calls/case | Latency s |
|---|---|---|---|---|---|---|---|---|---|---|
| b0_single | initial | 20 | 0 | 35.0 [15.0, 55.0] | 45.0 | 45.0 | 78.9 | 1312 | 1.0 | 4.5 |

| System | Stage | ECE [95% CI] | Brier | AURC | Sel. acc @80% | Escalation % | Accepted acc % | Flip-to-wrong % | Flip-to-right % | Error kappa |
|---|---|---|---|---|---|---|---|---|---|---|
| b0_single | initial | - | - | - | - | - | - | 0.0 | 0.0 | - |
