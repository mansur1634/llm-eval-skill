"""Command line: run / compare / report."""
from __future__ import annotations

import argparse
import importlib.util
import json
import sys
from pathlib import Path

from .compare import compare_results
from .dataset import load_dataset
from .runner import render_report, run_suite


def load_suite(path: str):
    """A suite file defines DATASET (path, relative to the file), system(input), and optionally
    JUDGE (object with .judge(rubric, input, output)) and CONCURRENCY."""
    p = Path(path).resolve()
    spec = importlib.util.spec_from_file_location("evalkit_suite", p)
    if spec is None or spec.loader is None:
        raise SystemExit(f"cannot load suite: {path}")
    sys.path.insert(0, str(p.parent))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    for attr in ("DATASET", "system"):
        if not hasattr(mod, attr):
            raise SystemExit(f"suite {path} must define {attr}")
    dataset = Path(mod.DATASET)
    if not dataset.is_absolute():
        dataset = p.parent / dataset
    return mod, dataset, p


def _write(path: str, text: str) -> None:
    out = Path(path)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(text, encoding="utf-8")


def cmd_run(args) -> int:
    mod, dataset, p = load_suite(args.suite)
    cases = load_dataset(dataset)
    judge = getattr(mod, "JUDGE", None)
    if args.dry_run:
        n_judge = sum(1 for c in cases for e in c.expected if "llm_judge" in e)
        print(f"cases: {len(cases)}; judge calls: {n_judge}; judge: {type(judge).__name__ if judge else 'none'}")
        print(f"rough judge cost: ~{n_judge * 500} input tokens + ~{n_judge * 60} output tokens (check your model's pricing)")
        return 0
    res = run_suite(cases, mod.system, judge, args.concurrency or getattr(mod, "CONCURRENCY", 1), name=getattr(mod, "NAME", p.stem))
    _write(args.out, json.dumps(res, indent=2) + "\n")
    report = render_report(res)
    if args.report:
        _write(args.report, report)
    print(report)
    if args.min_score is not None and res["aggregate"]["score"] < args.min_score:
        print(f"score {res['aggregate']['score']} below --min-score {args.min_score}", file=sys.stderr)
        return 1
    return 0


def cmd_compare(args) -> int:
    cur = json.loads(Path(args.results).read_text(encoding="utf-8"))
    base = json.loads(Path(args.baseline).read_text(encoding="utf-8"))
    comp = compare_results(cur, base, args.max_drop, args.allow_flips)
    print(comp.render())
    return 1 if comp.regressed else 0


def cmd_report(args) -> int:
    res = json.loads(Path(args.results).read_text(encoding="utf-8"))
    text = render_report(res)
    if args.out:
        _write(args.out, text)
    print(text)
    return 0


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(prog="evalkit", description="Regression evals for LLM features")
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run", help="run a suite")
    r.add_argument("--suite", required=True)
    r.add_argument("--out", default="results/results.json")
    r.add_argument("--report", default="results/report.md")
    r.add_argument("--concurrency", type=int, default=0)
    r.add_argument("--min-score", type=float, default=None)
    r.add_argument("--dry-run", action="store_true", help="count cases and judge calls, run nothing")
    r.set_defaults(fn=cmd_run)
    c = sub.add_parser("compare", help="fail on regression vs baseline")
    c.add_argument("results")
    c.add_argument("baseline")
    c.add_argument("--max-drop", type=float, default=0.02)
    c.add_argument("--allow-flips", action="store_true", help="do not fail on individual pass->fail flips")
    c.set_defaults(fn=cmd_compare)
    rp = sub.add_parser("report", help="render markdown from results.json")
    rp.add_argument("results")
    rp.add_argument("--out", default=None)
    rp.set_defaults(fn=cmd_report)
    return ap


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    return args.fn(args)
