# Evidence checker on real proposer mistakes

Detection = share of WRONG proposals that raise the flag; false alarm = share of RIGHT proposals that raise it.

| Source | Flag | Wrong proposals | Detection [95% CI] | Right proposals | False alarm |
|---|---|---|---|---|---|
| veridx | contradicted | 5 | 40% [0%, 80%] | 7 | 29% |
| veridx | unsupported | 5 | 80% [40%, 100%] | 7 | 100% |
| veridx | verifier | 5 | 60% [20%, 100%] | 7 | 29% |
| veridx | not_accepted | 5 | 20% [0%, 60%] | 7 | 29% |
| b0 | contradicted | 0 | - [-, -] | 1 | 0% |
| b0 | unsupported | 0 | - [-, -] | 1 | 100% |
| pooled | contradicted | 5 | 40% [0%, 80%] | 8 | 25% |
| pooled | unsupported | 5 | 80% [40%, 100%] | 8 | 100% |
| pooled | verifier | 5 | 60% [20%, 100%] | 7 | 29% |
| pooled | not_accepted | 5 | 20% [0%, 60%] | 7 | 29% |

Share of claims not supported by the record: wrong proposals 27%, right proposals 38%; AUROC for telling them apart 0.38 (0.5 = chance).

For comparison, planted errors: claim-level recall 100%, precision 40% on 2 planted claims.

Examples of contradicted claims in wrong proposals:

- case 208 (initial), proposed *Small lymphocytic lymphoma (SLL) with gastrointestinal involvement*, gold *Composite lymphoma*: "Patient has a jejunal mass with ulceration."
- case 238 (initial), proposed *Subcortical band heterotopia*, gold *Periventricular nodular heterotopia*: "The patient has normal development"
