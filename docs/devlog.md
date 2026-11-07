# Development log

## 2026-11-07 — Persist complete agent/tool trace details

- **Observed limitation:** Saved VeriDx runs included high-level state steps,
  but tool calls recorded only whether a result was found; tool outputs and
  several transition inputs were missing. This made trajectories incomplete
  for the Phase 2 observability requirement.
- **Change:** Record tool arguments, results, and execution status; record
  inputs and outputs for proposal, claim-check, verification, decision,
  reproposal, and error trace events. Add a reproducible E1–E6 command script
  and document the gap-resolution status without asserting unmeasured outcomes.
- **Measured effect:** All 32 offline tests pass; the end-to-end pipeline test
  verifies that state transitions and tool calls persist their inputs and
  outputs in the run record. The full live evaluation has not been run.
- **Remaining limitation:** The experiment script makes one pass per system;
  repeated-run execution and mean/standard-deviation aggregation remain to be
  implemented.
