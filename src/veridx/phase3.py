"""Frozen first-visit experiment. Run with python -m veridx.phase3."""
import argparse
import hashlib
import json
import time

from . import config
from .agents.blind import diagnose, verify
from .agents.base import AgentError
from .baselines.mac import MAC
from .data import load_cases
from .llm.client import ProviderUnavailable
from .llm.study import StudyClient, settings
from .schemas import Proposal
from .tools import Orphadata
from .tools.text import norm_name

SEEDS = (42, 43, 44)
SYSTEMS = ("b0", "blind", "mac")
PILOT = config.SPLITS_DIR / "eval_test20_v1.json"


def read(path):
    return json.loads(path.read_text())


def save(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, indent=2, sort_keys=True, allow_nan=False) + "\n")
    tmp.replace(path)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def protocol(mock):
    cases = {c.case_id: c for c in load_cases()}
    split = read(config.SPLIT_PATH)
    dev, test, pilot = split["dev"], split["test"], read(PILOT)["case_ids"]
    if (len(dev), len(test), len(pilot), len(set(pilot)), len({c.pmid for c in cases.values()})) != (60,242,20,20,302):
        raise ValueError("Unexpected cohort size or duplicate publication")
    if set(dev + test) != set(cases) or len(cases) != 302 or not set(pilot) <= set(test):
        raise ValueError("Invalid partition")
    if digest(config.DATASET_PATH) != config.experiment_config()["dataset_sha256"]:
        raise ValueError("Changed source data")
    files = [config.DATASET_PATH, config.SPLIT_PATH, PILOT, config.ORPHA_INDEX_PATH,
             config.CACHE_DIR / "orphadata_cache.json", *config.CONFIG_DIR.glob("*.yaml"),
             *(config.ROOT / "src/veridx").rglob("*.py")]
    return cases, dict(mock=mock, stage="initial", seeds=list(SEEDS), systems=list(SYSTEMS),
                       dev=dev, primary=sorted(set(test)-set(pilot)), pilot=pilot,
                       endpoint="norm_name equality", calibration="per seed isotonic dev only",
                       threshold=0.6, roles=settings()["roles"],
                       sha256={str(p.relative_to(config.ROOT)): digest(p) for p in files})


def freeze(path, data):
    if path.exists():
        if read(path) != data:
            raise ValueError(f"Protocol or inputs changed: {path}")
    else:
        save(path, data)


def masked(case):
    return case.model_copy(update=dict(gold="", category="", pmid="", follow_up=""))


def execute(system, client, case, orpha, folder):
    if system == "b0":
        p = diagnose(client, case, "baseline")
        return dict(prediction=p.most_likely_diagnosis, proposal=p.model_dump())
    if system == "blind":
        p = Proposal.model_validate(read(folder / "b0.json")["proposal"])
        return verify(client, case, p, orpha)
    rec = MAC(client, doctor_roles=["baseline"]*4, supervisor_role="baseline").run(case, "initial")
    if rec.error or not norm_name(rec.prediction) or rec.detail.get("stopped_early"):
        raise AgentError("Incomplete MAC")
    return dict(prediction=rec.prediction, detail=rec.detail)


def run(root, mock, mode):
    cases, plan = protocol(mock)
    freeze(root / "manifest.json", plan)
    client = StudyClient(root, mock)
    orpha = Orphadata(offline=True)
    systems = {"all": SYSTEMS, "panel": SYSTEMS[:2], "b0": ("b0",), "mac": ("mac",)}[mode]
    failures = 0
    for group in ("dev", "primary", "pilot"):
        for cid in plan[group]:
            for repeat, seed in enumerate(SEEDS):
                client.seed, client.repeat = seed, repeat
                folder = root / "private" / str(seed) / str(cid)
                for system in systems:
                    path = folder / (system + ".json")
                    if path.exists():
                        continue
                    client.events.clear()
                    start = time.monotonic()
                    key = dict(system=system, seed=seed, case_id=cid, mock=mock)
                    try:
                        row = execute(system, client, masked(cases[cid]), orpha, folder)
                    except (AgentError, ProviderUnavailable, ValueError) as exc:
                        failures += 1
                        failure = dict(**key, kind=type(exc).__name__,
                                       unavailable=sorted(client._exhausted),
                                       failed_roles=[e["role"] for e in client.events if "error" in e])
                        with (root / "failures.jsonl").open("a") as f:
                            print(json.dumps(failure), file=f)
                        print(failure, flush=True)
                        if client._exhausted or failures >= 3:
                            return 2
                        break
                    calls = [{k:v for k,v in e["response"].items() if k != "text"}
                             | {"seed_sent": e["provider_seed_sent"]} for e in client.events if "response" in e]
                    save(path, dict(**key, **row, calls=calls, seconds=time.monotonic()-start))
                    if not mock:
                        print(group, cid, seed, system, len(calls), flush=True)
    return 2 if failures else 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--mock", action="store_true")
    parser.add_argument("--mode", choices=["all","panel","b0","mac"], default="all")
    args = parser.parse_args()
    root = config.RESULTS_DIR / "phase3" / ("mock" if args.mock else "live")
    raise SystemExit(run(root, args.mock, args.mode))
