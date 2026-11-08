# Judge audit

Judge model(s): groq/openai/gpt-oss-120b

## Automatic controls

| Control | n | Judge gives the expected answer |
|---|---|---|
| Positive (Orphanet matcher proved the prediction correct; judge should give 5) | 10 | 100% |
| Negative (prediction vs. another case's gold; judge should not give 5) | 10 | 100% |

Overall: n = 20, agreement 100%, kappa 1.00 (both correct 10, both wrong 10, judge-only correct 0, other-only correct 0). Failed judge calls: 0.

## Human labels

Pairs decided by the judge: 29 (sheet: `results\judge_audit\live\labels.csv`).

- Judge vs. Ayaan: not labelled yet
- Judge vs. Gri: not labelled yet
- Ayaan vs. Gri: not labelled yet
- Judge vs. consensus (pairs where both annotators agree): not labelled yet
