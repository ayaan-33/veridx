# Results (test_phase2)

Live run. Models per role are listed in configs/models.yaml.

| System | Stage | n scored | Not run (quota) | Top-1 % [95% CI] | Top-5 % | Possible % | Tests helpful % | Tokens/case | Calls/case | Latency s |
|---|---|---|---|---|---|---|---|---|---|---|
| b0_single | initial | 18 | 2 | 38.9 [16.7, 61.1] | 50.0 | 50.0 | 70.0 | 1264 | 1.0 | 7.6 |
| veridx | initial | 7 | 13 | 42.9 [14.3, 71.4] | 50.0 | 50.0 | 62.5 | 7778 | 7.0 | 59.6 |
| veridx_same_model | initial | 1 | 19 | 0.0 [0.0, 0.0] | 50.0 | 50.0 | 50.0 | 6660 | 6.5 | 6.4 |
| veridx_1v | initial | 4 | 16 | 25.0 [0.0, 75.0] | 40.0 | 40.0 | 60.0 | 5126 | 4.2 | 1.5 |
| veridx_no_calibration | initial | 8 | 7 | 37.5 [12.5, 75.0] | 44.4 | 44.4 | 55.6 | 7620 | 6.9 | 1.5 |
| veridx_no_claims | initial | 3 | 5 | 33.3 [0.0, 100.0] | 50.0 | 50.0 | 50.0 | 4218 | 4.5 | 33.0 |
| veridx_no_loop | initial | 8 | 9 | 37.5 [12.5, 75.0] | 44.4 | 44.4 | 55.6 | 6894 | 6.2 | 1.4 |

| System | Stage | ECE [95% CI] | Brier | AURC | Sel. acc @80% | Escalation % | Accepted acc % | Flip-to-wrong % | Flip-to-right % | Error kappa |
|---|---|---|---|---|---|---|---|---|---|---|
| b0_single | initial | - | - | - | - | - | - | 0.0 | 0.0 | - |
| veridx | initial | 0.252 [0.015, 0.531] | 0.235 | 0.246 | 50.0 | 25.0 | 60.0 | 0.0 | 0.0 | 0.797 |
| veridx_same_model | initial | 0.345 [0.345, 0.345] | 0.119 | 1.000 | 0.0 | 50.0 | - | - | 0.0 | - |
| veridx_1v | initial | 0.249 [0.000, 0.747] | 0.248 | 0.479 | 33.3 | 40.0 | 50.0 | 0.0 | 0.0 | - |
| veridx_no_calibration | initial | 0.416 [0.213, 0.620] | 0.282 | 0.293 | 50.0 | 11.1 | 42.9 | 0.0 | 0.0 | 0.810 |
| veridx_no_claims | initial | 0.053 [0.002, 0.127] | 0.006 | 0.389 | 50.0 | 50.0 | 100.0 | 0.0 | 0.0 | 1.000 |
| veridx_no_loop | initial | 0.118 [0.009, 0.350] | 0.104 | 0.293 | 50.0 | 44.4 | 75.0 | 0.0 | 0.0 | 0.810 |

McNemar (exact) vs. reference system:

- veridx|initial: ref-only correct 1, system-only correct 1, p = 1
- veridx_same_model|initial: ref-only correct 0, system-only correct 0, p = 1
- veridx_1v|initial: ref-only correct 1, system-only correct 0, p = 1
- veridx_no_calibration|initial: ref-only correct 1, system-only correct 1, p = 1
- veridx_no_claims|initial: ref-only correct 0, system-only correct 0, p = 1
- veridx_no_loop|initial: ref-only correct 1, system-only correct 1, p = 1
