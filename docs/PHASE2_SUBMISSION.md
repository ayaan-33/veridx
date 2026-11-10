# Phase 2 submission guide

## What the repository contains

| Requirement (Phase 2 brief) | Where |
|---|---|
| Complete agentic pipeline with tools and logged trajectories | `src/veridx/pipeline/orchestrator.py`; full traces in run files; sample in `logs/sample/` |
| One switchable component per gap | README, "Each switchable gap component" table |
| Robustness and iterative improvement | retries, fallbacks, unfinished-run handling (`llm/client.py`, `pipeline/runner.py`); `docs/devlog.md` |
| E1-E6 scripts that save results | `experiments/run_all.sh` (sequential) or `experiments/run_parallel.sh` (same runs, sharded) |
| Results, tables, figure data | `results/phase2/`, `results/eval/live/`, `paper/generated/` (all from `python -m veridx phase2-report`) |
| Gap-resolution table | README "Results" and `results/phase2/gap_resolution.md` |
| Tests | `tests/` (`python -m pytest -q`) |
| `.env.example`, dependencies | repository root, `pyproject.toml`, `requirements.txt` |

## Base-paper comparison
E2 has two parts and they must be labelled differently in the paper:
* **Reproduced by us:** B2, our MAC re-implementation, run on the same 20 test
  cases with the same model as B0 and VeriDx.
* **Taken from the paper:** GPT-4 MAC 34.11% and GPT-4 single agent 19.65%
  top-1 (first visit, all 302 cases). Not reproduced.

## Manual steps (group members only)
1. Write the 8-10 page IEEE paper in `paper/main.tex` in your own words (the
   course forbids AI-generated writing). Every number must come from
   `docs/paper_facts.md` / `results/phase2/`.
2. Fill your own column of `results/judge_audit/live/labels.csv` (1 = same
   disease, 0 = not) without looking at the other column, then run
   `python -m veridx judge-audit`.
3. Run Turnitin (similarity and AI-writing) on the final PDF.
4. Commit, push, and create the `phase2-final` tag/release on GitHub.
5. Group head submits on Classroom: `Phase2_G1-05_23I-0601_Paper.pdf`,
   `Phase2_G1-05_23I-0601_Similarity.pdf`, `Phase2_G1-05_23I-0601_AIReport.pdf`,
   the Overleaf ZIP, the repository link and the release link.

**Clinical safety:** research only. ACCEPT is a benchmark decision, not a
clinical diagnosis.
