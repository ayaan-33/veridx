# Results (test_test_progress)

Live run. Models per role are listed in configs/models.yaml.

| System | Stage | n scored | Not run (quota) | Top-1 % [95% CI] | Top-5 % | Possible % | Tests helpful % | Tokens/case | Calls/case | Latency s |
|---|---|---|---|---|---|---|---|---|---|---|
| veridx | initial | 3 | 17 | 33.3 [0.0, 100.0] | 33.3 | 33.3 | 0.0 | 24845 | 19.0 | 73.0 |

| System | Stage | ECE [95% CI] | Brier | AURC | Sel. acc @80% | Escalation % | Accepted acc % | Flip-to-wrong % | Flip-to-right % | Error kappa |
|---|---|---|---|---|---|---|---|---|---|---|
| veridx | initial | 0.397 [0.302, 0.576] | 0.174 | 0.389 | 50.0 | 100.0 | - | 0.0 | 0.0 | 1.000 |
