# Calibration check: veridx (n = 14, 11 correct)

Protocol: stratified 5-fold cross-validation x 20 repeats; 95% bootstrap CI over cases (1000 resamples).

| Method | ECE [95% CI] | Brier [95% CI] | AURC | Spread of output at raw 0.5 (std) |
|---|---|---|---|---|
| raw | 0.108 [0.054, 0.297] | 0.118 [0.036, 0.211] | 0.046 | 0.000 |
| isotonic | 0.165 [0.045, 0.326] | 0.105 [0.012, 0.252] | 0.054 | 0.200 |
| platt | 0.151 [0.031, 0.296] | 0.088 [0.005, 0.211] | 0.046 | 0.140 |

In-sample isotonic ECE (optimistic, for comparison): 0.000.
Recommended calibrator: **platt**.
