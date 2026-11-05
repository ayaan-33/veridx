# Results (dev_mac)

Live run. Models per role are listed in configs/models.yaml.

| System | Stage | n | Err | Top-1 % [95% CI] | Top-5 % | Possible % | Tests helpful % | Tokens/case | Calls/case | Latency s |
|---|---|---|---|---|---|---|---|---|---|---|
| b0_single | initial | 5 | 0 | 20.0 [0.0, 60.0] | 40.0 | 40.0 | 60.0 | 1172 | 1.0 | 2.3 |
| b2_mac | initial | 5 | 3 | 0.0 [0.0, 0.0] | 0.0 | 0.0 | 0.0 | 14123 | 4.4 | 102.0 |
| b2_mac_llm_speaker | initial | 5 | 5 | 0.0 [0.0, 0.0] | 0.0 | 0.0 | - | 0 | 0.0 | 0.0 |

| System | Stage | ECE [95% CI] | Brier | AURC | Sel. acc @80% | Escalation % | Accepted acc % | Flip-to-wrong % | Flip-to-right % | Error kappa |
|---|---|---|---|---|---|---|---|---|---|---|
| b0_single | initial | - | - | - | - | - | - | 0.0 | 0.0 | - |

McNemar (exact) vs. reference system:

- b2_mac|initial: ref-only correct 1, system-only correct 0, p = 1
- b2_mac_llm_speaker|initial: ref-only correct 1, system-only correct 0, p = 1
