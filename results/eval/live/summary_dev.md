# Results (dev)

Live run. Models per role are listed in configs/models.yaml.

| System | Stage | n | Err | Top-1 % [95% CI] | Top-5 % | Possible % | Tests helpful % | Tokens/case | Calls/case | Latency s |
|---|---|---|---|---|---|---|---|---|---|---|
| b0_single | initial | 10 | 0 | 30.0 [0.0, 60.0] | 50.0 | 50.0 | 50.0 | 1336 | 1.0 | 6.7 |
| b0_single | follow_up | 10 | 0 | 50.0 [20.0, 80.0] | 60.0 | 60.0 | - | 1401 | 1.0 | 10.5 |

| System | Stage | ECE | Brier | AURC | Sel. acc @80% | Escalation % | Accepted acc % | Flip-to-wrong % | Flip-to-right % | Error kappa |
|---|---|---|---|---|---|---|---|---|---|---|
| b0_single | initial | - | - | - | - | - | - | 0.0 | 0.0 | - |
| b0_single | follow_up | - | - | - | - | - | - | 0.0 | 0.0 | - |
