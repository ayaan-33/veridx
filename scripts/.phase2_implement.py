
import json
from pathlib import Path
root = Path(r"C:\Users\mohit\OneDrive\Desktop\griraj\veridx")
def write(name, text):
    p = root / name
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text.lstrip("\n"), encoding="utf-8")
def edit(name, old, new):
    p = root / name
    text = p.read_text(encoding="utf-8")
    if old not in text:
        raise RuntimeError("Cannot find edit target in " + name + ": " + old[:80])
    p.write_text(text.replace(old, new), encoding="utf-8")

write("src/veridx/provenance.py", '''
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
''')
p = "src/veridx/llm/client.py"
edit(p, "import os\n", "import os\nimport copy\n")
edit(p, "models_cfg: dict | None = None):", "models_cfg: dict | None = None, *, repeat: int = 0, seed: int | None = None):")
edit(p, '        self.cfg = models_cfg or config.models_config()', '''        if repeat < 0:
            raise ValueError("repeat must be nonnegative")
        self.repeat, self.seed = repeat, seed
        self.events: list[dict] = []
        self._event_lock = threading.Lock()
        self.cfg = models_cfg or config.models_config()''')
edit(p, "    # ------------------------------------------------------------------ utils", '''    def _record(self, response, role, messages, task, temperature, max_tokens, sample_tag):
        self.usage.add(response)
        with self._event_lock:
            self.events.append({"role": role, "task": task, "messages": copy.deepcopy(messages),
                                "temperature": temperature, "max_tokens": max_tokens,
                                "sample_tag": sample_tag, "repeat": self.repeat,
                                "requested_seed": self.seed,
                                "provider_seed_sent": bool(not self.mock and self.seed is not None and
                                    self.cfg["providers"][response.provider].get("supports_seed", False)),
                                "response": response.to_dict()})

    # ------------------------------------------------------------------ utils''')
edit(p, '        if self.mock:\n            t0 = time.perf_counter()', '''        # Independent trials never reuse a different trial's cached response.
        if self.repeat or self.seed is not None:
            sample_tag = f"trial={self.repeat};seed={self.seed};{sample_tag}"
        if self.mock:
            t0 = time.perf_counter()''')
edit(p, "self.usage.add(r)", "self._record(r, role, messages, task, temperature, max_tokens, sample_tag)")
edit(p, '                resp = client.chat.completions.create', '''                if self.seed is not None and self.cfg["providers"][provider].get("supports_seed", False):
                    extra["seed"] = self.seed
                resp = client.chat.completions.create''')
edit(p, '                errors.append(f"{provider}/{model}: {e}")', '''                errors.append(f"{provider}/{model}: {e}")
                with self._event_lock:
                    self.events.append({"role": role, "task": task, "provider": provider, "model": model,
                                        "temperature": temperature, "max_tokens": max_tokens,
                                        "messages": copy.deepcopy(messages), "error": str(e),
                                        "repeat": self.repeat, "requested_seed": self.seed})''')
p = "src/veridx/pipeline/runner.py"
edit(p, "from ..schemas import Case, RunRecord, Stage", "from ..schemas import Case, RunRecord, Stage\nfrom ..provenance import environment, run_metadata\nfrom ..agents import Calibrator")
edit(p, '    "veridx_no_loop":', '''    "veridx_no_calibration": lambda c: VeriDx(c, calibrator=Calibrator(), name="veridx_no_calibration"),
    "veridx_no_loop":''')
edit(p, '    return rec.system.startswith("veridx") and bool(rec.error)', '    return bool(rec.error) or not bool(rec.prediction)')
edit(p, "def run_dir(system_name: str, stage: Stage, mock: bool) -> Path:", "def run_dir(system_name: str, stage: Stage, mock: bool, repeat: int = 0) -> Path:")
edit(p, '    return base / system_name / stage', '''    if repeat:
        base = base / "trials" / f"repeat_{repeat}"
    return base / system_name / stage''')
edit(p, '    records = []\n    jobs =', '    records = []\n    source = environment(client.mock)\n    jobs =')
edit(p, 'run_dir(system.name, stage, client.mock)', 'run_dir(system.name, stage, client.mock, client.repeat)')
edit(p, '            if old is not None and (old.prediction is not None or not old.error) and not _incomplete(old):', '''            if old is not None and client.repeat:
                previous = old.detail.get("reproducibility", {})
                current = run_metadata(client, case, stage, source)
                for field in ("source_sha256", "requested_seed", "case_sha256", "repeat"):
                    if previous.get(field) != current[field]:
                        raise RuntimeError(f"Refusing mixed configurations in {out}; {field} changed. "
                                           "Use a new --repeat or explicitly --overwrite.")
            if old is not None and not _incomplete(old):''')
edit(p, '        rec = system.run(case, stage)', '''        event_start = len(client.events)
        usage_start = client.usage.snapshot()
        rec = system.run(case, stage)
        rec.detail["reproducibility"] = run_metadata(client, case, stage, source)
        rec.detail["llm_calls"] = client.events[event_start:]
        rec.usage["cached_calls"] = client.usage.snapshot()["cached_calls"] - usage_start["cached_calls"]
        rec.usage["tool_calls"] = len(rec.detail.get("tool_calls", []))''')
edit(p, 'case_ids: set[int] | None = None) -> list[RunRecord]:', 'case_ids: set[int] | None = None, repeat: int = 0) -> list[RunRecord]:')
edit(p, '    d = run_dir(system_name, stage, mock)', '    d = run_dir(system_name, stage, mock, repeat)')
edit(p, '    if key in known:', '    known["veridx_no_calibration"] = "veridx_no_calibration"\n    if key in known:')
p = "src/veridx/eval/report.py"
edit(p, "def eval_dir(mock: bool) -> Path:\n    return config.RESULTS_DIR / \"eval\" / (\"mock\" if mock else \"live\")", '''def eval_dir(mock: bool, repeat: int = 0) -> Path:
    base = config.RESULTS_DIR / "eval" / ("mock" if mock else "live")
    return base / f"repeat_{repeat}" if repeat else base''')
edit(p, '"tokens": None, "calls": None, "latency_s": None,', '"tokens": r.usage.get("total_tokens", 0), "calls": r.usage.get("calls", 0), "latency_s": r.latency_s,')
edit(p, '"n_list": len(raw_list),', '''"n_list": len(raw_list), "cached_calls": r.usage.get("cached_calls", 0),
        "tool_calls": r.usage.get("tool_calls", len(r.detail.get("tool_calls", []))),
        "repeat": r.detail.get("reproducibility", {}).get("repeat", 0),''')
edit(p, '    s["n_scored"] = len(done)', '    s["n_scored"] = len(top1)')
edit(p, '    # Gap 2: confidence quality', '''    s["failure_rate"] = s["n_errors"] / len(rows) if rows else float("nan")
    s["judge_failure_rate"] = s["judge_failed"] / len(rows) if rows else float("nan")
    s["total_tokens_including_failures"] = sum(x.get("tokens") or 0 for x in rows)
    s["total_calls_including_failures"] = sum(x.get("calls") or 0 for x in rows)
    s["total_latency_s_including_failures"] = sum(x.get("latency_s") or 0 for x in rows)
    s["mean_tool_calls"] = float(np.mean([x.get("tool_calls", 0) for x in rows])) if rows else 0
    s["cached_call_fraction"] = (sum(x.get("cached_calls", 0) for x in rows) /
                               max(1, s["total_calls_including_failures"]))
    # Gap 2: confidence quality''')
edit(p, 'orpha: Orphadata | None = None, tag: str = "") -> dict:', 'orpha: Orphadata | None = None, tag: str = "", repeat: int = 0,\n             split: str | None = None) -> dict:')
edit(p, '    out_dir = eval_dir(client.mock)', '    out_dir = eval_dir(client.mock, repeat)')
edit(p, 'runs = load_runs(name, stage, client.mock, case_ids)', 'runs = load_runs(name, stage, client.mock, case_ids, repeat=repeat)')
edit(p, '            rows = [score_record(r, client, orpha) for r in runs]', '''            rows = [score_record(r, client, orpha) for r in runs]
            for row in rows:
                row["repeat"] = repeat
                row["split"] = split
            if split:
                (out_dir / f"scores_{name}_{stage}_{split}.jsonl").write_text(
                    "".join(json.dumps(row) + "\\n" for row in rows), encoding="utf-8")''')
edit(p, 'open(out_dir / f"scores_{name}_{stage}.jsonl", "w")', 'open(out_dir / f"scores_{name}_{stage}.jsonl", "w", encoding="utf-8")')
edit(p, '            results[f"{name}|{stage}"] = summarise(rows)', '''            summary = summarise(rows)
            summary["n_expected"] = len(case_ids)
            summary["n_missing"] = len(case_ids - {r.case_id for r in runs})
            summary["complete"] = (not summary["n_missing"] and not summary["n_errors"]
                                   and summary["n_scored"] == len(case_ids))
            results[f"{name}|{stage}"] = summary''')
p = "src/veridx/eval/calibrate.py"
edit(p, "from ..agents import Calibrator", "from ..agents import Calibrator\nfrom .. import config")
edit(p, '    rows = []\n    for stage', '''    # Fixed dev membership is mandatory even when the generic scores were overwritten.
    dev = set(json.loads(config.SPLIT_PATH.read_text(encoding="utf-8"))["dev"])
    rows = []
    for stage''')
edit(p, '        if p.exists():\n            rows +=', '''        dev_path = eval_dir(mock) / f"scores_{system_name}_{stage}_dev.jsonl"
        if dev_path.exists():
            p = dev_path
        if p.exists():
            rows +=''')
edit(p, '    return [r for r in rows if r.get("raw_score")', '    return [r for r in rows if r["case_id"] in dev and r.get("raw_score")')
p = "src/veridx/eval/failure_analysis.py"
edit(p, "def failure_analysis(client: LLMClient, system: str, stages: list[Stage]) -> dict:",
     "def failure_analysis(client: LLMClient, system: str, stages: list[Stage], *, repeat: int = 0,\n                     split: str | None = None) -> dict:")
edit(p, '    out = eval_dir(client.mock)', '    out = eval_dir(client.mock, repeat)')
edit(p, '        scores_path = out / f"scores_{system}_{stage}.jsonl"', '''        suffix = f"_{split}" if split else ""
        scores_path = out / f"scores_{system}_{stage}{suffix}.jsonl"''')
edit(p, '        findings[stage] = {', '''        findings[stage] = {
            "category_rates": {k: v / len(rows) for k, v in sorted(categories.items())} if rows else {},
            "success_count": len(successes), "failure_count": len(failures),
            "representative_cases_complete": len(successes) >= 2 and len(failures) >= 2,''')
edit(p, '    result = {"system": system, "mock": client.mock, "stages": findings}', '''    result = {"system": system, "mock": client.mock, "repeat": repeat, "split": split,
              "stages": findings,
              "category_interpretations": {
                  "incomplete_run": ["Provider, budget or output failure", "Inspect errors and retry"],
                  "unscored_judge_failure": ["Judge could not score", "Retry and audit agreement"],
                  "right_to_wrong_after_revision": ["Incorrect critique displaced the proposal",
                                                    "Validate revision criteria on dev"],
                  "incorrect_diagnosis_accepted": ["Misleading agreement or confidence",
                                                 "Audit diversity and dev calibration"],
                  "wrong_with_contradicted_claims": ["Grounding did not correct the diagnosis",
                                                    "Review contradiction handling on dev"],
                  "incorrect_unresolved_or_escalated": ["Insufficient or ambiguous evidence",
                                                       "Review missing evidence with human labels"]}}''')
edit(p, '        "trace": run.detail', '        "llm_calls": run.detail.get("llm_calls", []),\n        "trace": run.detail')
edit(p, 'f"failure_analysis_{system}.json"', 'f"failure_analysis_{system}{\'_\' + split if split else \'\'}.json"')
edit(p, 'f"failure_analysis_{system}.md"', 'f"failure_analysis_{system}{\'_\' + split if split else \'\'}.md"')
write("src/veridx/eval/repeated.py", '''
"""Aggregate independent trial summaries; bootstrap samples are not independent trials."""
from __future__ import annotations
import json
import math
from numbers import Real
from statistics import mean, stdev
from .report import eval_dir

def aggregate_trials(summaries: list[dict], expected: int = 3) -> dict:
    results = {}
    for key in sorted({key for trial in summaries for key in trial}):
        trials = [trial[key] for trial in summaries if key in trial]
        metrics = {}
        for metric in sorted({m for trial in trials for m in trial}):
            values = [t[metric] for t in trials if isinstance(t.get(metric), Real)
                      and not isinstance(t[metric], bool) and math.isfinite(t[metric])]
            if values:
                metrics[metric] = {"n": len(values), "mean": mean(values),
                                   "std": stdev(values) if len(values) > 1 else None}
        results[key] = {"n_trials": len(trials),
                        "complete": len(trials) == expected and all(t.get("complete") for t in trials),
                        "metrics": metrics}
    return {"expected_trials": expected, "observed_trials": len(summaries),
            "complete": bool(results) and all(x["complete"] for x in results.values()),
            "std_definition": "sample standard deviation across independent trial means (ddof=1)",
            "results": results}

def repeated_report(mock: bool, repeats: list[int], split: str, tag: str = "_phase2") -> dict:
    trials, missing = [], []
    for repeat in repeats:
        path = eval_dir(mock, repeat) / f"summary_{split}{tag}.json"
        if path.exists():
            trials.append(json.loads(path.read_text(encoding="utf-8")))
        else:
            missing.append(repeat)
    result = aggregate_trials(trials, len(repeats))
    result.update(mock=mock, split=split, repeats=repeats, missing_trials=missing)
    result["meets_three_trial_requirement"] = len(repeats) >= 3 and result["complete"] and not mock
    out = eval_dir(mock)
    out.mkdir(parents=True, exist_ok=True)
    (out / f"repeated_{split}{tag}.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    lines = ["# Independent trial summary", "",
             "MOCK: workflow validation only." if mock else "Live recorded trials.",
             "", f"Requested trials: {repeats}; missing summaries: {missing}.",
             f"Complete coverage and scoring: {result['complete']}.",
             "Standard deviation is computed across trials, not bootstrap resamples.", ""]
    for key, record in result["results"].items():
        lines.extend([f"## {key}", ""])
        for metric in ("top1_acc", "top5_acc", "ece", "brier", "failure_rate",
                       "mean_tokens", "mean_calls", "mean_latency_s"):
            if metric in record["metrics"]:
                stat = record["metrics"][metric]
                spread = f"{stat['std']:.6f}" if stat["std"] is not None else "unavailable"
                lines.append(f"- {metric}: mean {stat['mean']:.6f}, std {spread}, n={stat['n']}")
        lines.append("")
    (out / f"repeated_{split}{tag}.md").write_text("\\n".join(lines), encoding="utf-8")
    print("\\n".join(lines))
    return result
''')
p = "src/veridx/data/loader.py"
edit(p, '''        print(f"WARNING: dataset checksum {digest} differs from the pinned one; "
              "the upstream file may have changed.")''', '''        raise ValueError(f"Dataset checksum {digest} differs from the pinned one. "
                         "Restore the approved dataset before running experiments.")''')
print("Core implementation written")

