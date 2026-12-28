# VeriDx replication package

[Read the 10-page paper](../paper/main.pdf) · [Paired results](../results/audit/paired.json) · [Claim audit](../results/audit/claim_audit.json)

VeriDx is a rare-disease research prototype by Gri Raj and Ayaan Naveed. It has not been validated for patient care. This release separates the exploratory pilot from a new first-visit replication protocol. No simulated or ongoing replication outcomes are used in the paper.

## Reproduce the retrospective analyses

Use Python 3.11 or newer. The original audit used Python 3.13.5. No model credentials are required. Run from the repository root.

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e '.[dev]'
python -m pytest -q
python experiments/paired_audit.py
python experiments/prepare_audit.py
python experiments/claim_audit.py
git diff --exit-code -- results/audit
```

The paired analysis runs offline. The claim audit needs a single download of the public MAC dataset, verified against the SHA-256 in configs/experiment.yaml. It uses only development and previously examined pilot cases. This repository retains the original pilot score files. The statistical audit reads only the fields needed for its comparisons. Private caches, credentials and individual Phase 3 responses are excluded. The file environment.txt records original installed versions for reference. Use bash paper/build.sh with Tectonic or latexmk to build the manuscript.

## What changed with the evidence

The original report used 12 matched cases. Its VeriDx source checksum differs from the later score file. The archived 12 IDs reproduce eight versus seven correct labels, but the old verifier agreement of 0.876 cannot be reconstructed from the current labels. The current 17 pairs give eight versus seven, exact McNemar p = 1.00. Case bootstrap intervals and alternative scoring rules are in results/audit/paired.json. Historical LaTeX tables and results/phase2 are preserved snapshots. Rebuilding them from incomplete original traces is outside this release.

| Research gap | Measured finding | Interpretation |
| --- | --- | --- |
| Reviewer dependence | Current mean pairwise kappa 0.846 on 18 cases | Strong dependence persists |
| Calibration | Brier error increased by 0.141 on 17 pairs | No demonstrated benefit |
| Claim grounding | 28 of 39 edits detected with 25 unedited flags | Review aid only |

The offline sentence screen compares patient statements with local evidence, routes knowledge and inference to external review and records character offsets into the rendered visit. Its whole-record comparator uses lexical overlap, distinct from the historical holistic LLM. Planted edits overrepresent fabricated findings. Unedited claims are not verified clinical truths. Results are post hoc. The main threshold is 0.30 with sensitivity at 0.20 and 0.40. Both audits use 10,000 case bootstrap draws with seed 2026.

## Separate first-visit replication

[Study protocol](phase3.md) describes the blind panel and seeded experiment. The historical Orphadata cache is private. To start a new independent run use `python -m veridx download-data`, then `mkdir -p data/cache` and create data/cache/orphadata_cache.json containing {} only if absent. This changes available phenotype evidence and produces a different study manifest. Live runs require Groq and Gemini credentials, send published case text to those providers and can consume quota. Never submit real patient data.

## Attribution

The code is MIT licensed. The [MAC dataset and upstream project](https://github.com/geteff1/Multi-agent-conversation-for-disease-diagnosis) are credited to Chen et al. See [upstream license](MAC-LICENSE.txt) for the dataset, fixtures and derived examples. Orphadata terms are credited in the manuscript. No Orphadata cache is redistributed.
