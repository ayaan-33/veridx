# Calibration check: veridx (n = 20, 9 correct)

Protocol: stratified 5-fold cross-validation x 20 repeats; 95% bootstrap CI over cases (1000 resamples).

| Method | ECE [95% CI] | Brier [95% CI] | AURC | Spread of output at raw 0.5 (std) |
|---|---|---|---|---|
| raw | 0.388 [0.197, 0.573] | 0.347 [0.218, 0.477] | 0.420 | 0.000 |
| isotonic | 0.305 [0.196, 0.508] | 0.277 [0.187, 0.391] | 0.531 | 0.146 |
| platt | 0.188 [0.077, 0.410] | 0.282 [0.225, 0.374] | 0.630 | 0.228 |

In-sample isotonic ECE (optimistic, for comparison): 0.000.
Recommended calibrator: **platt**.
