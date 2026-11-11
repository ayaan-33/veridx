# Failure analysis: veridx

Live evaluation records.

## initial

Runs: 20; scored: 12.

| Failure category | Count |
|---|---:|
| incomplete_run | 3 |
| incorrect_diagnosis_accepted | 4 |
| unscored_judge_failure | 5 |

Representative scored successes (full trajectories are in the JSON report):
- Case 107 repeat 0: Cystic partially differentiated nephroblastoma (CPDN) (gold: Nephroblastoma, ACCEPT).
- Case 170 repeat 0: Coronary artery fistula (gold: Coronary arterial fistula, ACCEPT).

Representative scored failures (full trajectories are in the JSON report):
- Case 103 repeat 0: Mitochondrial myopathy (mitochondrial disease) vs. gold MELAS (incorrect_diagnosis_accepted, ACCEPT).
- Case 152 repeat 0: Cerebro-facio-thoracic dysplasia vs. gold Wolf-Hirschhorn syndrome (incorrect_diagnosis_accepted, ACCEPT).
