# Evidence checker on real proposer mistakes

Detection = share of WRONG proposals that raise the flag; false alarm = share of RIGHT proposals that raise it.

| Source | Flag | Wrong proposals | Detection [95% CI] | Right proposals | False alarm |
|---|---|---|---|---|---|
| veridx | contradicted | 4 | 0% [0%, 0%] | 3 | 0% |
| veridx | unsupported | 4 | 100% [100%, 100%] | 3 | 100% |
| veridx | verifier | 4 | 25% [0%, 75%] | 3 | 33% |
| veridx | not_accepted | 4 | 75% [25%, 100%] | 3 | 0% |
| pooled | contradicted | 4 | 0% [0%, 0%] | 3 | 0% |
| pooled | unsupported | 4 | 100% [100%, 100%] | 3 | 100% |
| pooled | verifier | 4 | 25% [0%, 75%] | 3 | 33% |
| pooled | not_accepted | 4 | 75% [25%, 100%] | 3 | 0% |

Share of claims not supported by the record: wrong proposals 52%, right proposals 29%; AUROC for telling them apart 0.75 (0.5 = chance).

For comparison, planted errors: claim-level recall 100%, precision 27% on 6 planted claims.
