# Judge audit

Judge model(s): gemini/gemini-3.5-flash-lite

## Automatic controls

| Control | n | Judge gives the expected answer |
|---|---|---|
| Positive (Orphanet matcher proved the prediction correct; judge should give 5) | 16 | 94% |
| Negative (prediction vs. another case's gold; judge should not give 5) | 0 | - |

Overall: n = 16, agreement 94%, kappa 0.00 (both correct 15, both wrong 0, judge-only correct 0, other-only correct 1). Failed judge calls: 23.

## Human labels

Pairs decided by the judge: 42 (sheet: `results/judge_audit/live/labels.csv`).

- Judge vs. Ayaan: n = 39, agreement 100%, kappa 1.00 (both correct 9, both wrong 30, judge-only correct 0, other-only correct 0)
- Judge vs. Gri: n = 39, agreement 100%, kappa 1.00 (both correct 9, both wrong 30, judge-only correct 0, other-only correct 0)
- Ayaan vs. Gri: n = 39, agreement 100%, kappa 1.00 (both correct 9, both wrong 30, judge-only correct 0, other-only correct 0)
- Judge vs. consensus (pairs where both annotators agree): n = 39, agreement 100%, kappa 1.00 (both correct 9, both wrong 30, judge-only correct 0, other-only correct 0)
