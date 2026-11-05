# Judge audit

Judge model(s): gemini/gemini-3.5-flash-lite

## Automatic controls

| Control | n | Judge gives the expected answer |
|---|---|---|
| Positive (Orphanet matcher proved the prediction correct; judge should give 5) | 10 | 100% |
| Negative (prediction vs. another case's gold; judge should not give 5) | 0 | - |

Overall: n = 10, agreement 100%, kappa nan (both correct 10, both wrong 0, judge-only correct 0, other-only correct 0). Failed judge calls: 13.

## Human labels

Pairs decided by the judge: 22 (sheet: `results/judge_audit/live/labels.csv`).

- Judge vs. Ayaan: not labelled yet
- Judge vs. Gri: not labelled yet
- Ayaan vs. Gri: not labelled yet
- Judge vs. consensus (pairs where both annotators agree): not labelled yet
