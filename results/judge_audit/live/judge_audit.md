# Judge audit

Judge model(s): gemini/gemini-3.5-flash-lite

## Automatic controls

| Control | n | Judge gives the expected answer |
|---|---|---|
| Positive (Orphanet matcher proved the prediction correct; judge should give 5) | 23 | 96% |
| Negative (prediction vs. another case's gold; judge should not give 5) | 12 | 100% |

Overall: n = 35, agreement 97%, kappa 0.94 (both correct 22, both wrong 12, judge-only correct 0, other-only correct 1). Failed judge calls: 0.

## Human labels

Pairs decided by the judge: 47 (sheet: `results/judge_audit/live/labels.csv`).

- Judge vs. Ayaan: not labelled yet
- Judge vs. Gri: not labelled yet
- Ayaan vs. Gri: not labelled yet
- Judge vs. consensus (pairs where both annotators agree): not labelled yet
