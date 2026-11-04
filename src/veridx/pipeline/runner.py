"""Run any system over a set of cases and stages, saving one JSON per case.

Runs are resumable: an existing result file is skipped, so a run stopped by
a free-tier daily limit continues the next day where it left off.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Callable

from tqdm import tqdm

from .. import config
from ..baselines import MAC, SelfConsistency, SingleLLM
from ..llm import LLMClient
from ..schemas import Case, RunRecord, Stage
from .orchestrator import VeriDx

# name -> factory(client). Ablations from the proposal are registered here too.
SYSTEMS: dict[str, Callable[[LLMClient], object]] = {
    "b0": lambda c: SingleLLM(c, role="baseline"),
    "b1": lambda c: SelfConsistency(c, role="baseline"),
    "b2": lambda c: MAC(c, doctor_roles=["baseline"] * 4, supervisor_role="baseline"),
    "b2_matched": lambda c: MAC(c, max_messages=7, doctor_roles=["baseline"] * 4, supervisor_role="baseline",
                                name="b2_mac_matched"),
    "b3": lambda c: MAC(c, doctor_roles=["verifier_a", "verifier_b", "verifier_c", "verifier_a"],
                        supervisor_role="baseline", name="b3_mac_mixed"),
    "veridx": lambda c: VeriDx(c),
    # ablations (A2, A3, A4, A5)
    "veridx_same_model": lambda c: VeriDx(c, verifiers=["verifier_b", "verifier_b", "verifier_b"],
                                          name="veridx_same_model"),
    "veridx_1v": lambda c: VeriDx(c, verifiers=["verifier_a"], name="veridx_1v"),
    "veridx_no_claims": lambda c: VeriDx(c, use_claim_check=False, name="veridx_no_claims"),
    "veridx_no_loop": lambda c: VeriDx(c, max_loops=0, name="veridx_no_loop"),
}


def build_system(name: str, client: LLMClient):
    if name not in SYSTEMS:
        raise KeyError(f"unknown system {name!r}; choose from {sorted(SYSTEMS)}")
    return SYSTEMS[name](client)


def run_dir(system_name: str, stage: Stage, mock: bool) -> Path:
    base = config.RUNS_DIR / ("mock" if mock else "live")
    return base / system_name / stage


def run_system(name: str, cases: list[Case], stages: list[Stage], client: LLMClient,
               overwrite: bool = False) -> list[RunRecord]:
    system = build_system(name, client)
    records = []
    jobs = [(c, s) for s in stages for c in cases]
    for case, stage in tqdm(jobs, desc=f"{system.name}", unit="case"):
        out = run_dir(system.name, stage, client.mock) / f"{case.case_id}.json"
        if out.exists() and not overwrite:
            old = RunRecord.model_validate_json(out.read_text())
            if old.prediction is not None or not old.error:   # finished: skip
                records.append(old)
                continue
            # failed earlier (e.g. quota or no key): try again
        rec = system.run(case, stage)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(rec.model_dump_json(indent=1))
        records.append(rec)
    return records


def load_runs(system_name: str, stage: Stage, mock: bool, case_ids: set[int] | None = None) -> list[RunRecord]:
    d = run_dir(system_name, stage, mock)
    if not d.exists():
        return []
    recs = [RunRecord.model_validate_json(p.read_text()) for p in sorted(d.glob("*.json"))]
    return [r for r in recs if case_ids is None or r.case_id in case_ids]


def system_display_name(key: str) -> str:
    """CLI key (b0) -> stored name (b0_single)."""
    return build_system(key, LLMClient(mock=True, use_cache=False)).name


def dump_jsonl(records: list[RunRecord], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        for r in records:
            f.write(json.dumps(r.model_dump(), ensure_ascii=False) + "\n")
