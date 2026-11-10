# Results (dev_calib)

Live run. Models per role are listed in configs/models.yaml.

| System | Stage | n scored | Not run (quota) | Top-1 % [95% CI] | Top-5 % | Possible % | Tests helpful % | Tokens/case | Calls/case | Latency s |
|---|---|---|---|---|---|---|---|---|---|---|
| veridx | initial | 14 | 1 | 78.6 [57.1, 100.0] | 78.6 | 78.6 | 71.4 | 8076 | 6.1 | 14.8 |

| System | Stage | ECE [95% CI] | Brier | AURC | Sel. acc @80% | Escalation % | Accepted acc % | Flip-to-wrong % | Flip-to-right % | Error kappa |
|---|---|---|---|---|---|---|---|---|---|---|
| veridx | initial | 0.108 [0.054, 0.297] | 0.118 | 0.046 | 90.9 | 0.0 | 78.6 | 0.0 | 0.0 | 0.767 |
