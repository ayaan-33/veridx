# Evidence checker on real proposer mistakes

Detection = share of WRONG proposals that raise the flag; false alarm = share of RIGHT proposals that raise it.

| Source | Flag | Wrong proposals | Detection [95% CI] | Right proposals | False alarm |
|---|---|---|---|---|---|
| veridx | contradicted | 3 | 0% [0%, 0%] | 2 | 100% |
| veridx | unsupported | 3 | 100% [100%, 100%] | 2 | 100% |
| veridx | verifier | 3 | 67% [0%, 100%] | 2 | 50% |
| veridx | not_accepted | 3 | 33% [0%, 100%] | 2 | 50% |
| b0 | contradicted | 7 | 29% [0%, 71%] | 1 | 100% |
| b0 | unsupported | 7 | 100% [100%, 100%] | 1 | 100% |
| pooled | contradicted | 10 | 20% [0%, 50%] | 3 | 100% |
| pooled | unsupported | 10 | 100% [100%, 100%] | 3 | 100% |
| pooled | verifier | 3 | 67% [0%, 100%] | 2 | 50% |
| pooled | not_accepted | 3 | 33% [0%, 100%] | 2 | 50% |

Share of claims not supported by the record: wrong proposals 51%, right proposals 42%; AUROC for telling them apart 0.58 (0.5 = chance).

For comparison, planted errors: claim-level recall 100%, precision 34% on 16 planted claims.

Examples of contradicted claims in wrong proposals:

- case 11 (initial), proposed *Physeal stress fracture (Salter‑Harris type I) of the proximal phalanx with non‑union*, gold *Osteochondritis dissecans*: "Radiographs show a non‑union of the proximal phalangeal epiphysis"
- case 8 (follow_up), proposed *Gollop-Wolfgang complex (split hand/foot malformation with tibial/fibular hemimelia)*, gold *fibular aplasia, tibial campomelia, and oligosyndactyly (FATCO syndrome)*: "Roberts syndrome typically includes craniofacial anomalies and growth retardation"
