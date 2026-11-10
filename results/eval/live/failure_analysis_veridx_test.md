# Failure analysis: veridx

Live evaluation records.

## initial

Runs: 20; scored: 7.

| Failure category | Count |
|---|---:|
| incomplete_run | 12 |
| incorrect_diagnosis_accepted | 2 |
| incorrect_unresolved_or_escalated | 2 |
| unscored_judge_failure | 1 |

Representative scored successes (full trajectories are in the JSON report):
- Case 107 repeat 0: Cystic partially differentiated nephroblastoma (CPDN) (gold: Nephroblastoma, ACCEPT).
- Case 175 repeat 0: Susac syndrome (gold: Susac syndrome, ACCEPT).

Representative scored failures (full trajectories are in the JSON report):
- Case 34 repeat 0: Congenital cataract vs. gold WAGR syndrome (incorrect_diagnosis_accepted, ACCEPT).
- Case 103 repeat 0: Mitochondrial myopathy (mitochondrial disease) vs. gold MELAS (incorrect_diagnosis_accepted, ACCEPT).
