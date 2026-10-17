# Data

| Path | What | In git? |
|---|---|---|
| `raw/rare_disease_302.json` | MAC dataset (302 rare-disease cases, Chen et al. 2025, MIT). Downloaded by `python -m veridx download-data`; SHA-256 is pinned in `configs/experiment.yaml`. | no |
| `raw/orphadata_index.json` | All 11,645 Orphanet preferred terms + ORPHA codes (CC BY 4.0), for offline name resolution. | no |
| `cache/orphadata_cache.json` | Cached Orphadata API answers (synonyms, phenotypes). | no |
| `splits/split_v1.json` | Category-stratified split: 60 dev / 242 test case ids (seed 42). | **yes** |
| `planted/live_planted_v1.jsonl` | Planted-error claim set for Gap 3 (built from live runs with `planted-build`). | yes, once built |

Each case has `Initial Presentation` (first visit), `Follow-up Presentation`
(full work-up), `Final Name` (gold diagnosis), a category label and the PubMed
ID of the source case report. Presentations are JSON objects stored as
strings; `veridx.data.loader` decodes them (five records contain raw control
characters and need lenient parsing) and renders them as `Section: text` lines.
