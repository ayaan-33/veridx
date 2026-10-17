"""Paths and config loading."""
from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path

import yaml
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[2]
CONFIG_DIR = ROOT / "configs"
DATA_DIR = ROOT / "data"
RAW_DIR = DATA_DIR / "raw"
CACHE_DIR = DATA_DIR / "cache"
SPLITS_DIR = DATA_DIR / "splits"
RESULTS_DIR = ROOT / "results"
RUNS_DIR = RESULTS_DIR / "runs"

DATASET_PATH = RAW_DIR / "rare_disease_302.json"
ORPHA_INDEX_PATH = RAW_DIR / "orphadata_index.json"
SPLIT_PATH = SPLITS_DIR / "split_v1.json"

load_dotenv(ROOT / ".env")


def _load_yaml(name: str) -> dict:
    with open(CONFIG_DIR / name, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)


@lru_cache(maxsize=1)
def models_config() -> dict:
    return _load_yaml("models.yaml")


@lru_cache(maxsize=1)
def experiment_config() -> dict:
    return _load_yaml("experiment.yaml")


def mock_enabled() -> bool:
    return os.getenv("VERIDX_MOCK", "0") == "1"
