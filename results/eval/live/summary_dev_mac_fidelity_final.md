# Results (dev_mac_fidelity_final)

Live run. Models per role are listed in configs/models.yaml.

| System | Stage | n scored | Not run (quota) | Top-1 % [95% CI] | Top-5 % | Possible % | Tests helpful % | Tokens/case | Calls/case | Latency s |
|---|---|---|---|---|---|---|---|---|---|---|
| b2_mac | initial | 5 | 0 | 20.0 [0.0, 60.0] | 40.0 | 40.0 | 40.0 | 31484 | 9.4 | 222.9 |
| b2_mac_llm_speaker | initial | 3 | 2 | 0.0 [0.0, 0.0] | 33.3 | 33.3 | 33.3 | 40043 | 15.3 | 86.9 |

McNemar (exact) vs. reference system:

- b2_mac_llm_speaker|initial: ref-only correct 0, system-only correct 0, p = 1
