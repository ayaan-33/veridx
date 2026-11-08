# Results (dev_all_ablations_final)

Live run. Models per role are listed in configs/models.yaml.

| System | Stage | n scored | Not run (quota) | Top-1 % [95% CI] | Top-5 % | Possible % | Tests helpful % | Tokens/case | Calls/case | Latency s |
|---|---|---|---|---|---|---|---|---|---|---|
| b0_single | initial | 5 | 0 | 20.0 [0.0, 60.0] | 40.0 | 40.0 | 40.0 | 1145 | 1.0 | 3.3 |
| b2_mac | initial | 5 | 0 | 20.0 [0.0, 60.0] | 40.0 | 40.0 | 40.0 | 31484 | 9.4 | 222.9 |
| veridx | initial | 5 | 0 | 40.0 [0.0, 80.0] | 40.0 | 40.0 | 40.0 | 16544 | 12.8 | 31.9 |
| veridx_1v | initial | 5 | 0 | 20.0 [0.0, 60.0] | 40.0 | 40.0 | 60.0 | 7993 | 5.8 | 6.1 |
| veridx_no_claims | initial | 5 | 0 | 20.0 [0.0, 60.0] | 40.0 | 40.0 | 40.0 | 7964 | 7.4 | 16.0 |
| veridx_no_loop | initial | 5 | 0 | 40.0 [0.0, 80.0] | 40.0 | 40.0 | 40.0 | 9258 | 7.2 | 11.5 |
| veridx_same_model | initial | 5 | 0 | 20.0 [0.0, 60.0] | 40.0 | 40.0 | 60.0 | 14198 | 11.0 | 38.2 |

| System | Stage | ECE [95% CI] | Brier | AURC | Sel. acc @80% | Escalation % | Accepted acc % | Flip-to-wrong % | Flip-to-right % | Error kappa |
|---|---|---|---|---|---|---|---|---|---|---|
| b0_single | initial | - | - | - | - | - | - | 0.0 | 0.0 | - |
| veridx | initial | 0.549 [0.354, 0.682] | 0.340 | 0.503 | 25.0 | 40.0 | 33.3 | 0.0 | 0.0 | 1.000 |
| veridx_1v | initial | 0.511 [0.227, 0.747] | 0.377 | 0.543 | 25.0 | 40.0 | 33.3 | 50.0 | 0.0 | - |
| veridx_no_claims | initial | 0.538 [0.399, 0.630] | 0.309 | 0.543 | 25.0 | 20.0 | 25.0 | 0.0 | 0.0 | 1.000 |
| veridx_no_loop | initial | 0.534 [0.340, 0.675] | 0.326 | 0.503 | 25.0 | 40.0 | 33.3 | 0.0 | 0.0 | 1.000 |
| veridx_same_model | initial | 0.446 [0.140, 0.687] | 0.324 | 0.543 | 25.0 | 20.0 | 25.0 | 50.0 | 0.0 | 0.697 |

McNemar (exact) vs. reference system:

- b2_mac|initial: ref-only correct 0, system-only correct 0, p = 1
- veridx|initial: ref-only correct 0, system-only correct 1, p = 1
- veridx_1v|initial: ref-only correct 0, system-only correct 0, p = 1
- veridx_no_claims|initial: ref-only correct 0, system-only correct 0, p = 1
- veridx_no_loop|initial: ref-only correct 0, system-only correct 1, p = 1
- veridx_same_model|initial: ref-only correct 0, system-only correct 0, p = 1
