# Results (test_phase2)

Live run. Models per role are listed in configs/models.yaml.

| System | Stage | n scored | Not run (quota) | Top-1 % [95% CI] | Top-5 % | Possible % | Tests helpful % | Tokens/case | Calls/case | Latency s |
|---|---|---|---|---|---|---|---|---|---|---|
| b0_single | initial | 18 | 2 | 38.9 [16.7, 61.1] | 50.0 | 50.0 | 70.0 | 1264 | 1.0 | 7.6 |
| b2_mac | initial | 1 | 19 | 0.0 [0.0, 0.0] | 0.0 | - | 100.0 | 12082 | 5.0 | 34.7 |
| veridx | initial | 18 | 2 | 44.4 [22.2, 66.7] | 52.6 | 52.6 | 68.4 | 10497 | 8.2 | 46.0 |
| veridx_same_model | initial | 9 | 11 | 22.2 [0.0, 55.6] | 44.4 | 44.4 | 55.6 | 11672 | 10.6 | 64.6 |
| veridx_1v | initial | 11 | 9 | 36.4 [9.1, 63.6] | 50.0 | 50.0 | 63.6 | 6116 | 4.8 | 14.4 |
| veridx_no_calibration | initial | 18 | 2 | 38.9 [16.7, 61.1] | 47.4 | 47.4 | 66.7 | 8832 | 6.9 | 1.1 |
| veridx_no_claims | initial | 13 | 7 | 46.2 [23.1, 69.2] | 57.1 | 57.1 | 50.0 | 6860 | 6.5 | 22.3 |
| veridx_no_loop | initial | 18 | 2 | 33.3 [11.1, 55.6] | 47.4 | 47.4 | 66.7 | 7955 | 6.3 | 2.4 |

| System | Stage | ECE [95% CI] | Brier | AURC | Sel. acc @80% | Escalation % | Accepted acc % | Flip-to-wrong % | Flip-to-right % | Error kappa |
|---|---|---|---|---|---|---|---|---|---|---|
| b0_single | initial | - | - | - | - | - | - | 0.0 | 0.0 | - |
| veridx | initial | 0.453 [0.245, 0.670] | 0.428 | 0.357 | 50.0 | 26.3 | 46.2 | 0.0 | 16.7 | 0.846 |
| veridx_same_model | initial | 0.421 [0.174, 0.688] | 0.352 | 0.538 | 28.6 | 30.0 | 33.3 | 0.0 | 0.0 | 1.000 |
| veridx_1v | initial | 0.357 [0.085, 0.630] | 0.357 | 0.365 | 44.4 | 25.0 | 50.0 | 0.0 | 0.0 | - |
| veridx_no_calibration | initial | 0.334 [0.190, 0.559] | 0.335 | 0.437 | 35.7 | 5.3 | 41.2 | 0.0 | 8.3 | 0.763 |
| veridx_no_claims | initial | 0.185 [0.043, 0.389] | 0.168 | 0.333 | 60.0 | 42.9 | 71.4 | 0.0 | 12.5 | 0.896 |
| veridx_no_loop | initial | 0.355 [0.178, 0.579] | 0.356 | 0.440 | 35.7 | 36.8 | 45.5 | 0.0 | 0.0 | 0.763 |

McNemar (exact) vs. reference system:

- b2_mac|initial: ref-only correct 0, system-only correct 0, p = 1
- veridx|initial: ref-only correct 1, system-only correct 2, p = 1
- veridx_same_model|initial: ref-only correct 1, system-only correct 0, p = 1
- veridx_1v|initial: ref-only correct 2, system-only correct 1, p = 1
- veridx_no_calibration|initial: ref-only correct 2, system-only correct 2, p = 1
- veridx_no_claims|initial: ref-only correct 1, system-only correct 1, p = 1
- veridx_no_loop|initial: ref-only correct 2, system-only correct 1, p = 1
