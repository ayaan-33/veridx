"""Command line interface:  python -m veridx <command> [options]

  download-data            fetch the 302-case dataset + Orphadata index
  make-splits              create the category-stratified dev/test split
  providers                check API keys and list model IDs per provider
  demo                     run VeriDx end to end on one case and print the report
  run                      run a system (b0, b1, b2, b3, veridx, ablations) on a split
  evaluate                 score saved runs and write results/eval/.../summary.md
  calibrate                fit the confidence calibrator on dev-split VeriDx scores (--method isotonic|platt)
  calibration-report       out-of-sample ECE/Brier with bootstrap CIs: raw vs isotonic vs Platt
  judge-audit              judge vs. Orphanet controls and vs. our hand labels (results/judge_audit)
  error-analysis           evidence checker on REAL proposer mistakes (VeriDx and B0 proposals)
  failure-analysis         failure categories and representative trajectories of one system
  repeated-report          mean and SD over independent trials (--repeat 0 1 2)
  phase2-report            E1-E6 tables, gap-resolution table, figure data, trace samples
  mac-fidelity             B2 round-robin vs. AutoGen-style LLM speaker selection, case by case
  planted-build            build the planted-error claim set (Gap 3)
  planted-eval             evaluate claim-level vs holistic error detection
Add --mock to any command to run offline with the deterministic mock model.
"""
from __future__ import annotations

import argparse
import json
import os
import sys

from . import config


def _client(args):
    from .llm import LLMClient
    return LLMClient(mock=args.mock or config.mock_enabled(), repeat=getattr(args, "repeat", 0) or 0,
                     seed=getattr(args, "seed", None))


def _stages(s: str) -> list[str]:
    return ["initial", "follow_up"] if s == "both" else [s]


def _cases(args):
    from .data import load_split
    cases = load_split(args.split)
    if getattr(args, "ids_file", ""):
        wanted = set(json.loads(open(args.ids_file, encoding="utf-8").read())["case_ids"])
        cases = [c for c in cases if c.case_id in wanted]
    if args.ids:
        wanted = {int(x) for x in args.ids.split(",")}
        cases = [c for c in cases if c.case_id in wanted]
    return cases[: args.limit] if args.limit else cases


def cmd_download(args):
    from .data import download_dataset
    p = download_dataset(force=args.force)
    print(f"dataset at {p}\norphadata index at {config.ORPHA_INDEX_PATH}")


def cmd_splits(args):
    from .data import load_cases, make_split
    exp = config.experiment_config()
    split = make_split(load_cases(), exp["n_dev"], exp["split_seed"])
    config.SPLITS_DIR.mkdir(parents=True, exist_ok=True)
    config.SPLIT_PATH.write_text(json.dumps(split, indent=1))
    print(f"dev={split['n_dev']} test={split['n_test']} -> {config.SPLIT_PATH}")


def cmd_providers(args):
    from .llm import LLMClient
    client = LLMClient(mock=False, use_cache=False)
    for name, p in client.cfg["providers"].items():
        env = p.get("api_key_env")
        if env and not os.getenv(env):
            print(f"[{name}] no key ({env} not set in .env)")
            continue
        try:
            models = client.list_models(name)
            print(f"[{name}] OK, {len(models)} models: " + ", ".join(models[:40]))
        except Exception as e:  # noqa: BLE001 - report anything to the user
            print(f"[{name}] error: {str(e)[:200]}")
    print("\nRole assignment (first available target):")
    for role in client.cfg["roles"]:
        print(f"  {role:17s} -> {client.describe_role(role)}")


def cmd_demo(args):
    from .data import load_cases
    from .pipeline import VeriDx
    client = _client(args)
    case = next(c for c in load_cases() if c.case_id == args.case_id)
    st = VeriDx(client).run_case(case, args.stage)
    print(f"Case {case.case_id} ({args.stage})  gold: {case.gold}")
    print(f"Proposals: {[p.most_likely_diagnosis for p in st.proposals]}")
    print(f"Claims checked: {len(st.claims)}")
    for c, ch in zip(st.claims, st.claim_checks):
        print(f"  [{ch.label:12s}] {c.text}")
    for v in st.verdicts:
        print(f"Verifier {v.verifier} ({v.model}): {v.verdict} p={v.confidence:.2f} alt={v.alternative_diagnosis}")
    if st.raw_score is not None:
        print(f"Raw score {st.raw_score:.3f} -> confidence {st.confidence:.3f}")
    print(f"DECISION: {st.decision}  (re-propose loops: {st.loops})")
    print(f"Tool calls: {len(st.tool_calls)}  Usage: {st.usage}")
    if st.errors:
        print("Errors:", st.errors)
    if args.json:
        print(st.model_dump_json(indent=1))


def cmd_run(args):
    from .pipeline import run_system
    client = _client(args)
    cases = _cases(args)
    for key in args.system:
        recs = run_system(key, cases, _stages(args.stage), client, overwrite=args.overwrite)
        errs = sum(1 for r in recs if r.error)
        print(f"{key}: {len(recs)} records ({errs} with errors)")
    print("usage this run:", client.usage.snapshot())


def cmd_evaluate(args):
    from .eval.report import evaluate
    client = _client(args)
    ids = {c.case_id for c in _cases(args)}
    evaluate(args.system, ids, _stages(args.stage), client, tag=f"_{args.split}{args.tag}", repeat=args.repeat,
             split=args.split)


def cmd_calibrate(args):
    from .eval.calibrate import fit_calibrator
    fit_calibrator(mock=args.mock or config.mock_enabled(), system_name=args.system_name, method=args.method,
                   min_rows=args.min_rows)


def cmd_calibration_report(args):
    from .eval.calibrate import calibration_report
    calibration_report(mock=args.mock or config.mock_enabled(), system_name=args.system_name)


def cmd_judge_audit(args):
    from .eval.judge_audit import judge_audit
    judge_audit(_client(args), n_negative=args.negatives)


def cmd_error_analysis(args):
    from .eval.error_analysis import error_analysis
    error_analysis(_client(args), sources=args.source, system=args.system_name)


def cmd_failure_analysis(args):
    from .eval.failure_analysis import failure_analysis
    failure_analysis(_client(args), args.system_name, _stages(args.stage), repeat=args.repeat, split=args.split_tag)


def cmd_repeated_report(args):
    from .eval.repeated import repeated_report
    repeated_report(mock=args.mock or config.mock_enabled(), repeats=args.repeats, split=args.split, tag=args.tag)


def cmd_phase2_report(args):
    from .eval.phase2_report import build
    build()


def cmd_mac_fidelity(args):
    from .eval.mac_fidelity import mac_fidelity
    mac_fidelity(mock=args.mock or config.mock_enabled(), stage=args.stage)


def cmd_planted_build(args):
    from .eval.planted import build_planted
    build_planted(mock=args.mock or config.mock_enabled(), n_records=args.n)


def cmd_planted_eval(args):
    from .eval.planted import evaluate_planted
    evaluate_planted(_client(args), limit=args.limit)


def main(argv=None):
    from .pipeline.runner import SYSTEMS
    ap = argparse.ArgumentParser(prog="python -m veridx", description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--mock", action="store_true", help="offline deterministic mock model")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("download-data"); p.add_argument("--force", action="store_true"); p.set_defaults(fn=cmd_download)
    sub.add_parser("make-splits").set_defaults(fn=cmd_splits)
    sub.add_parser("providers").set_defaults(fn=cmd_providers)

    p = sub.add_parser("demo")
    p.add_argument("--case-id", type=int, default=0)
    p.add_argument("--stage", choices=["initial", "follow_up"], default="initial")
    p.add_argument("--json", action="store_true", help="also print the full CaseState")
    p.set_defaults(fn=cmd_demo)

    for name, fn in (("run", cmd_run), ("evaluate", cmd_evaluate)):
        p = sub.add_parser(name)
        p.add_argument("--system", nargs="+", default=["b0"], choices=sorted(SYSTEMS))
        p.add_argument("--split", choices=["dev", "test", "all"], default="dev")
        p.add_argument("--stage", choices=["initial", "follow_up", "both"], default="both")
        p.add_argument("--limit", type=int, default=None, help="only the first N cases of the split")
        p.add_argument("--ids", default="", help="comma-separated case ids")
        p.add_argument("--ids-file", default="", help="JSON file with a fixed case_ids list (e.g. data/splits/eval_test20_v1.json)")
        p.add_argument("--repeat", type=int, default=0, help="independent trial number (0 = main run; 1, 2 = extra trials)")
        p.add_argument("--seed", type=int, default=None, help="seed sent to providers that support it")
        if name == "run":
            p.add_argument("--overwrite", action="store_true")
        else:
            p.add_argument("--tag", default="", help="suffix for the summary file, e.g. _mac")
        p.set_defaults(fn=fn)

    p = sub.add_parser("calibrate")
    p.add_argument("--method", choices=["isotonic", "platt"], default="isotonic")
    p.add_argument("--system-name", default="veridx")
    p.add_argument("--min-rows", type=int, default=20)
    p.set_defaults(fn=cmd_calibrate)
    p = sub.add_parser("calibration-report"); p.add_argument("--system-name", default="veridx")
    p.set_defaults(fn=cmd_calibration_report)
    p = sub.add_parser("judge-audit"); p.add_argument("--negatives", type=int, default=12)
    p.set_defaults(fn=cmd_judge_audit)
    p = sub.add_parser("error-analysis")
    p.add_argument("--source", nargs="+", choices=["veridx", "b0"], default=["veridx", "b0"])
    p.add_argument("--system-name", default="veridx")
    p.set_defaults(fn=cmd_error_analysis)
    p = sub.add_parser("failure-analysis")
    p.add_argument("--system-name", default="veridx")
    p.add_argument("--stage", choices=["initial", "follow_up", "both"], default="initial")
    p.add_argument("--repeat", type=int, default=0)
    p.add_argument("--split-tag", default=None, help="read scores_<system>_<stage>_<split-tag>.jsonl")
    p.set_defaults(fn=cmd_failure_analysis)
    p = sub.add_parser("repeated-report")
    p.add_argument("--repeats", type=int, nargs="+", default=[0, 1, 2])
    p.add_argument("--split", default="test")
    p.add_argument("--tag", default="_phase2")
    p.set_defaults(fn=cmd_repeated_report)
    sub.add_parser("phase2-report").set_defaults(fn=cmd_phase2_report)
    p = sub.add_parser("mac-fidelity"); p.add_argument("--stage", choices=["initial", "follow_up"], default="initial")
    p.set_defaults(fn=cmd_mac_fidelity)
    p = sub.add_parser("planted-build"); p.add_argument("--n", type=int, default=100); p.set_defaults(fn=cmd_planted_build)
    p = sub.add_parser("planted-eval"); p.add_argument("--limit", type=int, default=None); p.set_defaults(fn=cmd_planted_eval)

    # allow --mock after the sub-command too
    argv = list(sys.argv[1:] if argv is None else argv)
    mock = "--mock" in argv
    argv = [a for a in argv if a != "--mock"]
    args = ap.parse_args(argv)
    args.mock = mock
    args.fn(args)


if __name__ == "__main__":
    main()
