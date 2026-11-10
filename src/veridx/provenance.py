"""Reproducibility metadata without environment values or credentials."""
from __future__ import annotations
import hashlib
import json
import platform
import subprocess
from datetime import datetime, timezone
from importlib.metadata import PackageNotFoundError, version
from . import config

def digest(value) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False,
                                     default=str).encode("utf-8")).hexdigest()

def environment(mock: bool) -> dict:
    paths = sorted((config.ROOT / "src/veridx").rglob("*.py"))
    paths += sorted(config.CONFIG_DIR.glob("*.yaml"))
    paths += [config.SPLIT_PATH, config.DATASET_PATH]
    paths += [config.RESULTS_DIR / "calibration" / ("mock" if mock else "live") /
              "veridx_calibrator.json"]
    files = {p.relative_to(config.ROOT).as_posix():
             hashlib.sha256(p.read_bytes()).hexdigest() for p in paths if p.exists()}
    packages = {}
    for name in ("veridx", "openai", "pydantic", "numpy", "scikit-learn", "pyyaml", "requests"):
        try:
            packages[name] = version(name)
        except PackageNotFoundError:
            packages[name] = "unavailable"
    try:
        commit = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=config.ROOT,
                                         stderr=subprocess.DEVNULL, text=True).strip()
    except (OSError, subprocess.CalledProcessError):
        commit = "unknown"
    return {"source_sha256": digest(files), "files": files, "git_commit": commit,
            "python": platform.python_version(), "packages": packages, "mock": mock}

def run_metadata(client, case, stage, source: dict) -> dict:
    return {**source, "repeat": client.repeat, "requested_seed": client.seed,
            "seed_policy": "Sent only to providers explicitly configured with supports_seed; "
                           "other providers are sampled independently, without a seed guarantee.",
            "case_sha256": digest(case.model_dump()), "stage": stage,
            "created_utc": datetime.now(timezone.utc).isoformat()}
