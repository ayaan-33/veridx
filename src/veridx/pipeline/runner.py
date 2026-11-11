"""Run any system over a set of cases and stages, saving one JSON per case.

Runs are resumable: an existing result file is skipped, so a run stopped by
a free-tier daily limit continues the next day where it left off.
"""
from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path
from typing import Callable

from tqdm import tqdm

from .. import config
from ..baselines import MAC, SelfConsistency, SingleLLM
from ..llm import LLMClient
from ..schemas import Case, RunRecord, Stage
from ..provenance import environment, run_metadata
from ..agents import Calibrator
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
    # supervisor point 4: B2 with AutoGen-style LLM speaker selection instead of round-robin
    "b2_llm_speaker": lambda c: MAC(c, doctor_roles=["baseline"] * 4, supervisor_role="baseline",
                                    speaker="llm", name="b2_mac_llm_speaker"),
    # supervisor point 1: the same systems with a different proposer family (Qwen)
    "b0_alt": lambda c: SingleLLM(c, role="proposer_alt", name="b0_single_alt"),
    "veridx_alt_proposer": lambda c: VeriDx(c, proposer_role="proposer_alt", name="veridx_alt_proposer"),
    "veridx": lambda c: VeriDx(c),
    # ablations (A2, A3, A4, A5)
    "veridx_same_model": lambda c: VeriDx(c, verifiers=["verifier_a", "verifier_a", "verifier_a"],
                                          name="veridx_same_model"),
    "veridx_1v": lambda c: VeriDx(c, verifiers=["verifier_a"], name="veridx_1v"),
    "veridx_no_claims": lambda c: VeriDx(c, use_claim_check=False, name="veridx_no_claims"),
    "veridx_no_calibration": lambda c: VeriDx(c, calibrator=Calibrator(), name="veridx_no_calibration"),
    "veridx_no_loop": lambda c: VeriDx(c, max_loops=0, name="veridx_no_loop"),
}


def _incomplete(rec: RunRecord) -> bool:
    """A VeriDx run where any step could not answer (free quota used up) is re-run
    later, so results never silently mix complete and partial pipeline runs."""
    return bool(rec.error) or not bool(rec.prediction)


def build_system(name: str, client: LLMClient):
    if name not in SYSTEMS:
        raise KeyError(f"unknown system {name!r}; choose from {sorted(SYSTEMS)}")
    return SYSTEMS[name](client)


def run_dir(system_name: str, stage: Stage, mock: bool, repeat: int = 0) -> Path:
    base = config.RUNS_DIR / ("mock" if mock else "live")
    if repeat:
        base = base / "trials" / f"repeat_{repeat}"
    return base / system_name / stage


def run_system(name: str, cases: list[Case], stages: list[Stage], client: LLMClient,
               overwrite: bool = False) -> list[RunRecord]:
    system = build_system(name, client)
    records = []
    source = environment(client.mock)
    jobs = [(c, s) for s in stages for c in cases]
    for case, stage in tqdm(jobs, desc=f"{system.name}", unit="case"):
        out = run_dir(system.name, stage, client.mock, client.repeat) / f"{case.case_id}.json"
        if out.exists() and not overwrite:
            try:
                old = RunRecord.model_validate_json(out.read_text(encoding="utf-8"))
            except (ValueError, UnicodeError, OSError):
                old = None  # Empty, truncated or invalid result: rerun this case.
            if old is not None and client.repeat:
                previous = old.detail.get("reproducibility", {})
                current = run_metadata(client, case, stage, source)
                # the trial identity must not change; a changed source hash (e.g. an edit
                # to report-only code between resumed rounds) is recorded, not fatal
                for field in ("requested_seed", "case_sha256", "repeat"):
                    if previous.get(field) != current[field]:
                        raise RuntimeError(f"Refusing mixed configurations in {out}; {field} changed. "
                                           "Use a new --repeat or explicitly --overwrite.")
                if previous.get("source_sha256") != current["source_sha256"]:
                    old.detail.setdefault("source_changed_since", current["source_sha256"])
            if old is not None and not _incomplete(old):
                records.append(old)
                continue
            # failed earlier (e.g. quota or no key) or ran with a verifier missing: try again
        event_start = len(client.events)
        usage_start = client.usage.snapshot()
        rec = system.run(case, stage)
        rec.detail["reproducibility"] = run_metadata(client, case, stage, source)
        rec.detail["llm_calls"] = client.events[event_start:]
        rec.usage["cached_calls"] = client.usage.snapshot()["cached_calls"] - usage_start["cached_calls"]
        rec.usage["tool_calls"] = len(rec.detail.get("tool_calls", []))
        out.parent.mkdir(parents=True, exist_ok=True)
        # Atomic UTF-8 write prevents interrupted runs leaving empty JSON files.
        fd, temporary = tempfile.mkstemp(prefix=".run-", suffix=".tmp", dir=out.parent)
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                f.write(rec.model_dump_json(indent=1))
            os.replace(temporary, out)
        finally:
            if os.path.exists(temporary):
                os.unlink(temporary)
        records.append(rec)
    return records


def load_runs(system_name: str, stage: Stage, mock: bool, case_ids: set[int] | None = None, repeat: int = 0) -> list[RunRecord]:
    d = run_dir(system_name, stage, mock, repeat)
    if not d.exists():
        return []
    recs = []
    for p in sorted(d.glob("*.json")):
        try:
            recs.append(RunRecord.model_validate_json(p.read_text(encoding="utf-8")))
        except (ValueError, UnicodeError, OSError):
            continue  # Incomplete result is not a valid completed run.
    return [r for r in recs if case_ids is None or r.case_id in case_ids]


def system_display_name(key: str) -> str:
    """CLI key (b0) -> stored name (b0_single)."""
    known = {"b0": "b0_single", "b0_alt": "b0_single_alt", "b1": "b1_self_consistency",
             "b2": "b2_mac", "b2_matched": "b2_mac_matched", "b2_llm_speaker": "b2_mac_llm_speaker",
             "b3": "b3_mac_mixed", "veridx": "veridx", "veridx_alt_proposer": "veridx_alt_proposer",
             "veridx_same_model": "veridx_same_model", "veridx_1v": "veridx_1v",
             "veridx_no_claims": "veridx_no_claims", "veridx_no_loop": "veridx_no_loop"}
    known["veridx_no_calibration"] = "veridx_no_calibration"
    if key in known:
        return known[key]
    return build_system(key, LLMClient(mock=True, use_cache=False)).name


def dump_jsonl(records: list[RunRecord], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        for r in records:
            f.write(json.dumps(r.model_dump(), ensure_ascii=False) + "\n")
