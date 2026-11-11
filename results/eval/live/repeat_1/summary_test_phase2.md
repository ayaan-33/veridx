# Results (test_phase2)

Live run. Models per role are listed in configs/models.yaml.

| System | Stage | n scored | Not run (quota) | Top-1 % [95% CI] | Top-5 % | Possible % | Tests helpful % | Tokens/case | Calls/case | Latency s |
|---|---|---|---|---|---|---|---|---|---|---|
| b0_single | initial | 20 | 0 | 35.0 [15.0, 55.0] | 45.0 | 45.0 | 78.9 | 1312 | 1.0 | 4.5 |
| veridx | initial | 3 | 17 | 0.0 [0.0, 0.0] | 33.3 | 33.3 | 33.3 | 7260 | 6.3 | 48.6 |

| System | Stage | ECE [95% CI] | Brier | AURC | Sel. acc @80% | Escalation % | Accepted acc % | Flip-to-wrong % | Flip-to-right % | Error kappa |
|---|---|---|---|---|---|---|---|---|---|---|
| b0_single | initial | - | - | - | - | - | - | 0.0 | 0.0 | - |
| veridx | initial | 0.335 [0.000, 1.000] | 0.333 | 1.000 | 0.0 | 66.7 | 0.0 | - | 0.0 | - |

McNemar (exact) vs. reference system:

- veridx|initial: ref-only correct 0, system-only correct 0, p = 1
