# Results (dev)

Live run. Models per role are listed in configs/models.yaml.

| System | Stage | n scored | Not run (quota) | Top-1 % [95% CI] | Top-5 % | Possible % | Tests helpful % | Tokens/case | Calls/case | Latency s |
|---|---|---|---|---|---|---|---|---|---|---|
| b0_single | initial | 10 | 0 | 30.0 [0.0, 60.0] | 50.0 | 50.0 | 50.0 | 1336 | 1.0 | 6.7 |
| b0_single | follow_up | 10 | 0 | 50.0 [20.0, 80.0] | 60.0 | 60.0 | - | 1401 | 1.0 | 10.5 |
| b0_single_alt | initial | 10 | 0 | 60.0 [30.0, 90.0] | 60.0 | 60.0 | 70.0 | 1163 | 1.1 | 7.8 |
| b0_single_alt | follow_up | 10 | 0 | 50.0 [20.0, 80.0] | 60.0 | 60.0 | - | 1115 | 1.0 | 17.9 |
| veridx | initial | 4 | 6 | 75.0 [25.0, 100.0] | 75.0 | 75.0 | 100.0 | 19223 | 13.2 | 288.4 |
| veridx | follow_up | 0 | 10 | - [-, -] | - | - | - | 0 | 0.0 | 0.0 |
| veridx_alt_proposer | initial | 1 | 9 | 0.0 [0.0, 0.0] | 0.0 | 0.0 | 0.0 | 42494 | 23.0 | 771.7 |
| veridx_alt_proposer | follow_up | 0 | 10 | - [-, -] | - | - | - | 0 | 0.0 | 0.0 |

| System | Stage | ECE [95% CI] | Brier | AURC | Sel. acc @80% | Escalation % | Accepted acc % | Flip-to-wrong % | Flip-to-right % | Error kappa |
|---|---|---|---|---|---|---|---|---|---|---|
| b0_single | initial | - | - | - | - | - | - | 0.0 | 0.0 | - |
| b0_single | follow_up | - | - | - | - | - | - | 0.0 | 0.0 | - |
| b0_single_alt | initial | - | - | - | - | - | - | 0.0 | 0.0 | - |
| b0_single_alt | follow_up | - | - | - | - | - | - | 0.0 | 0.0 | - |
| veridx | initial | 0.073 [0.068, 0.430] | 0.171 | 0.062 | 100.0 | 0.0 | 75.0 | 0.0 | 50.0 | 0.400 |
| veridx_alt_proposer | initial | 0.628 [0.628, 0.628] | 0.394 | 1.000 | 0.0 | 0.0 | 0.0 | - | 0.0 | - |

McNemar (exact) vs. reference system:

- b0_single_alt|initial: ref-only correct 0, system-only correct 3, p = 0.25
- b0_single_alt|follow_up: ref-only correct 0, system-only correct 0, p = 1
- veridx|initial: ref-only correct 0, system-only correct 2, p = 0.5
- veridx_alt_proposer|initial: ref-only correct 0, system-only correct 0, p = 1
