# Results (test_paired_test)

Live run. Models per role are listed in configs/models.yaml.

| System | Stage | n scored | Not run (quota) | Top-1 % [95% CI] | Top-5 % | Possible % | Tests helpful % | Tokens/case | Calls/case | Latency s |
|---|---|---|---|---|---|---|---|---|---|---|
| b0_single | initial | 2 | 0 | 50.0 [0.0, 100.0] | 50.0 | 50.0 | 0.0 | 1042 | 1.0 | 5.0 |
| veridx | initial | 2 | 0 | 50.0 [0.0, 100.0] | 50.0 | 50.0 | 0.0 | 17879 | 15.0 | 73.4 |

| System | Stage | ECE [95% CI] | Brier | AURC | Sel. acc @80% | Escalation % | Accepted acc % | Flip-to-wrong % | Flip-to-right % | Error kappa |
|---|---|---|---|---|---|---|---|---|---|---|
| b0_single | initial | - | - | - | - | - | - | 0.0 | 0.0 | - |
| veridx | initial | 0.445 [0.313, 0.576] | 0.215 | 0.250 | 50.0 | 100.0 | - | 0.0 | 0.0 | 1.000 |

McNemar (exact) vs. reference system:

- veridx|initial: ref-only correct 0, system-only correct 0, p = 1
