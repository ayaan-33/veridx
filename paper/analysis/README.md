# Manuscript evidence and update notes

The manuscript is a completed narrative of the local 11 November 2026 execution snapshot. It does not fill unobserved clinical outcomes with invented values. The only illustrative numerical scenario is token cost at an explicitly hypothetical US$1 per million tokens. Extreme-case accuracy bounds are arithmetic sensitivity bounds, not forecasts.

## Evidence map

| Manuscript material | Repository evidence |
| --- | --- |
| Main results, gap metrics, ablations, efficiency | `results/phase2/*.md`, `paper/generated/*.tex` |
| Paired B0/VeriDx comparison, extreme-case bounds, selective accuracy | `results/eval/live/scores_{b0_single,veridx}_initial_test.jsonl` |
| Accepted-report claim support | Scored accepted case IDs and `results/runs/live/veridx/initial/*.json` |
| Calibration parameters | `results/calibration/live/veridx_calibrator.json` |
| Planted-error results and effective sample size | `results/eval/live/planted_errors.json` |
| Initial-proposal error detection | `results/eval/live/real_errors.json` |
| Judge controls and author-label agreement | `results/judge_audit/live/judge_audit.json` |
| Four case studies | `logs/sample/veridx_initial_case{107,170,103,152}_*.json` |
| Scheduler fidelity check | `results/eval/live/mac_fidelity_initial.md` |
| Method and safeguards | `src/veridx/agents/`, `src/veridx/pipeline/`, `src/veridx/eval/` |

Run `.venv/bin/python paper/analysis/analyze_saved_results.py` from the repository root to reproduce the secondary analyses. It makes no API calls, changes no experiment records, and writes only `derived_results.json` alongside itself. That file records SHA-256 hashes of its evidence inputs. The large run files are local, so accepted-claim analysis requires those files.

## Important distinctions preserved in the text

- Published MAC reference results use GPT-4; GPT-4o-mini was the initial project plan. The local experiments use different configured models.
- The calibration subset designates 15 cases. The saved calibrator does not carry a complete fitting manifest, so the paper does not assert that exactly 15 valid labels were fitted.
- Main trial 0: B0 7/18; VeriDx 8/12. Paired comparison: B0 7/12, VeriDx 8/12; exact McNemar p = 1.0.
- The planted evaluation lists 20 input rationales but evaluates eight claims, including two planted positives.
- Latest judge audit: 16 scored positive controls, zero scored negative controls, 23 failed calls, and 39 jointly human-labeled pairs. Earlier devlog statements describe a different snapshot.
- Accepted-report unsupported fraction is an automatic checker label rate, not clinically adjudicated hallucination prevalence.
- Shared-context VeriDx and five-verifier conditions are not represented by the current registered experiment matrix.
- An individual verifier exception is not an unconditional runtime escalation gate. Error-bearing records are excluded by evaluation.
- No external preregistration, clinical deployment, release tag, or measured invoice is asserted.

## Updating the manuscript

1. Refresh experimental artifacts only through the project's existing experiment workflow.
2. Regenerate the Phase 2 tables, then rerun this secondary-analysis script.
3. Update every numerical claim in the abstract, Results, Failure Analysis, and Conclusion together. A table refresh alone does not update prose.
4. Preserve explicit denominators and recompute the paired comparison by case ID.
5. Rebuild and visually inspect the PDF. The manuscript has no writing-guide boxes or fill-in markers.

The two small layout/caption adjustments in `generated/fig_cost_accuracy.tex` and `generated/fig_risk_coverage.tex` may be overwritten by the project report generator; recheck the legend and captions after regeneration.

## References

The existing 36-entry bibliography is cited in the text. Primary publisher/ACL/arXiv records were consulted for the literature discussion; DOI metadata was checked where accessible. DOI links are retained for published works, with official URLs for repositories, services, and preprints. Citation URLs are not claims that every source has a DOI. The bibliography's previous blanket claim of an earlier DOI-resolution audit was removed. The AMIE page range, MedLA author order, and LLM-as-judge author list were corrected against primary records.
