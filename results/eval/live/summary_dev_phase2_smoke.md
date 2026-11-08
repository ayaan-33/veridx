# Results (dev_phase2_smoke)

Live run. Models per role are listed in configs/models.yaml.

| System | Stage | n scored | Not run (quota) | Top-1 % [95% CI] | Top-5 % | Possible % | Tests helpful % | Tokens/case | Calls/case | Latency s |
|---|---|---|---|---|---|---|---|---|---|---|
| b0_single | initial | 5 | 0 | 20.0 [0.0, 60.0] | 40.0 | 40.0 | 40.0 | 1145 | 1.0 | 3.3 |
| b2_mac | initial | 5 | 0 | 20.0 [0.0, 60.0] | 40.0 | 40.0 | 40.0 | 31484 | 9.4 | 222.9 |
| veridx | initial | 5 | 0 | 40.0 [0.0, 80.0] | 40.0 | 40.0 | 40.0 | 16544 | 12.8 | 31.9 |

| System | Stage | ECE [95% CI] | Brier | AURC | Sel. acc @80% | Escalation % | Accepted acc % | Flip-to-wrong % | Flip-to-right % | Error kappa |
|---|---|---|---|---|---|---|---|---|---|---|
| b0_single | initial | - | - | - | - | - | - | 0.0 | 0.0 | - |
| veridx | initial | 0.549 [0.354, 0.682] | 0.340 | 0.503 | 25.0 | 40.0 | 33.3 | 0.0 | 0.0 | 1.000 |

McNemar (exact) vs. reference system:

- b2_mac|initial: ref-only correct 0, system-only correct 0, p = 1
- veridx|initial: ref-only correct 0, system-only correct 1, p = 1
