# MAC fidelity: round-robin vs. AutoGen-style LLM speaker selection (initial, n = 3)

| Speaker order | Top-1 | Messages / case | Tokens / case |
|---|---|---|---|
| Round-robin (our B2) | 0% | 10.0 | 29,478 |
| LLM-selected (AutoGen 'auto') | 0% | 8.7 | 40,043 |

- Same correct/wrong outcome on 100% of cases; same final diagnosis on 100%.
- McNemar exact p = 1.00 (round-robin only correct 0, LLM-selected only correct 0).
- Turns given by the LLM selector: Doctor0 5, Doctor1 4, Doctor2 4, Doctor3 4, Supervisor 6; selector answer unusable (round-robin fallback) on 0% of turns.

| Case | Gold | Round-robin | LLM-selected |
|---|---|---|---|
| 3 | Johanson-Blizzard Syndrome | Pendred syndrome (autosomal‑recessive SLC26A4 loss‑of‑function) (wrong) | Pendred syndrome (autosomal‑recessive SLC26A4 loss‑of‑function) (wrong) |
| 8 | fibular aplasia, tibial campomelia, and oligosyndactyly (FATCO syndrome) | Autosomal‑recessive split‑hand/foot malformation (SHFM) – likely SHFM 1 (7q21.3) or SHFM 3 (10q24) with pathogenic variants/deletions in TP63, DLX5/DLX6, or BHLHA9 (wrong) | Autosomal‑recessive split‑hand/foot malformation (SHFM) – likely SHFM 1 (7q21.3) or SHFM 3 (10q24) with pathogenic variants/deletions in TP63, DLX5/DLX6, or BHLHA9 (wrong) |
| 11 | Osteochondritis dissecans | Salter‑Harris I/II physeal stress fracture of the proximal epiphysis of the middle phalanx with delayed healing/partial growth‑plate arrest (over‑use injury from indoor climbing) (wrong) | Salter‑Harris I/II physeal stress fracture of the proximal epiphysis of the middle phalanx with delayed healing/partial growth‑plate arrest (wrong) |
