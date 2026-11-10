"""Download, parse and split the MAC rare-disease dataset (302 cases).

Source: Chen et al., npj Digital Medicine 8:159 (2025), MIT-licensed repo
github.com/geteff1/Multi-agent-conversation-for-disease-diagnosis.
Each presentation field is a JSON object stored as a (sometimes doubly)
encoded string; we decode it and render it as labelled plain text.
"""
from __future__ import annotations

import hashlib
import json
import random
from collections import defaultdict
from pathlib import Path

import requests

from .. import config
from ..schemas import Case

# typos / case variants in the released category labels
_CATEGORY_FIX = {"rheumatologicaxxxildhood": "rheumatologicalchildhood"}


def download_dataset(force: bool = False) -> Path:
    """Fetch the dataset JSON and the Orphadata disorder index into data/raw/."""
    exp = config.experiment_config()
    config.RAW_DIR.mkdir(parents=True, exist_ok=True)
    if force or not config.DATASET_PATH.exists():
        r = requests.get(exp["dataset_url"], timeout=60)
        r.raise_for_status()
        config.DATASET_PATH.write_bytes(r.content)
    digest = hashlib.sha256(config.DATASET_PATH.read_bytes()).hexdigest()
    if digest != exp["dataset_sha256"]:
        raise ValueError(f"Dataset checksum {digest} differs from the pinned one. "
                         "Restore the approved dataset before running experiments.")
    if force or not config.ORPHA_INDEX_PATH.exists():
        r = requests.get(exp["orphadata_index_url"], timeout=180)
        r.raise_for_status()
        rows = r.json()["data"]["results"]
        index = [{"orpha": str(x["ORPHAcode"]), "name": x["Preferred term"]} for x in rows]
        config.ORPHA_INDEX_PATH.write_text(json.dumps(index, ensure_ascii=False))
    return config.DATASET_PATH


def _decode(value) -> object:
    for _ in range(3):
        if isinstance(value, str) and value.strip()[:1] in ("{", '"'):
            try:
                value = json.loads(value, strict=False)
                continue
            except json.JSONDecodeError:
                break
        break
    return value


def render_presentation(value) -> str:
    """Turn the decoded presentation into 'Section: text' lines."""
    value = _decode(value)
    if isinstance(value, dict):
        lines = []
        for k, v in value.items():
            if isinstance(v, (dict, list)):
                v = json.dumps(v, ensure_ascii=False)
            v = str(v).strip()
            if v:
                lines.append(f"{k}: {v}")
        return "\n".join(lines)
    return str(value).strip().strip('"').replace("\\n", "\n").replace('\\"', '"')


def _category(raw: str) -> str:
    c = raw.strip().lower().replace(" ", "")
    return _CATEGORY_FIX.get(c, c)


def load_cases(path: Path | None = None) -> list[Case]:
    path = path or config.DATASET_PATH
    if not Path(path).exists():
        raise FileNotFoundError(f"{path} not found. Run: python -m veridx download-data")
    with open(path, "r", encoding="utf-8") as f:
        raw = json.load(f)["Cases"]
    cases = []
    for c in raw:
        cases.append(Case(
            case_id=int(c["Number"]),
            pmid=str(c["Case URL"]),
            category=_category(c["Type"]),
            gold=c["Final Name"].strip(),
            initial=render_presentation(c["Initial Presentation"]),
            follow_up=render_presentation(c["Follow-up Presentation"]),
        ))
    return cases


def make_split(cases: list[Case], n_dev: int, seed: int) -> dict:
    """Category-stratified dev/test split with exactly ``n_dev`` dev cases
    (largest-remainder allocation so every category keeps its share)."""
    rng = random.Random(seed)
    by_cat: dict[str, list[int]] = defaultdict(list)
    for c in cases:
        by_cat[c.category].append(c.case_id)
    total = len(cases)
    quotas = {k: n_dev * len(v) / total for k, v in by_cat.items()}
    alloc = {k: int(q) for k, q in quotas.items()}
    leftover = n_dev - sum(alloc.values())
    for k in sorted(quotas, key=lambda k: (quotas[k] - alloc[k], k), reverse=True)[:leftover]:
        alloc[k] += 1
    dev, test = [], []
    for k in sorted(by_cat):
        ids = sorted(by_cat[k])
        rng.shuffle(ids)
        dev += ids[: alloc[k]]
        test += ids[alloc[k]:]
    return {"seed": seed, "n_dev": len(dev), "n_test": len(test),
            "dev": sorted(dev), "test": sorted(test)}


def load_split(name: str, cases: list[Case] | None = None) -> list[Case]:
    """name in {'dev', 'test', 'all'}."""
    cases = cases or load_cases()
    if name == "all":
        return cases
    if not config.SPLIT_PATH.exists():
        raise FileNotFoundError("split file missing. Run: python -m veridx make-splits")
    ids = set(json.loads(config.SPLIT_PATH.read_text())[name])
    return [c for c in cases if c.case_id in ids]
