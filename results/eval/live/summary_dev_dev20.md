# Results (dev_dev20)

Live run. Models per role are listed in configs/models.yaml.

| System | Stage | n scored | Not run (quota) | Top-1 % [95% CI] | Top-5 % | Possible % | Tests helpful % | Tokens/case | Calls/case | Latency s |
|---|---|---|---|---|---|---|---|---|---|---|
| veridx | initial | 20 | 0 | 45.0 [25.0, 70.0] | 70.0 | 70.0 | 50.0 | 11729 | 8.5 | 26.4 |

| System | Stage | ECE [95% CI] | Brier | AURC | Sel. acc @80% | Escalation % | Accepted acc % | Flip-to-wrong % | Flip-to-right % | Error kappa |
|---|---|---|---|---|---|---|---|---|---|---|
| veridx | initial | 0.388 [0.197, 0.573] | 0.347 | 0.420 | 50.0 | 10.0 | 44.4 | 0.0 | 0.0 | 0.932 |
