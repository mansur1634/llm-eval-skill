"""Run a dataset against a system and aggregate results."""
from __future__ import annotations

import json
import time
from concurrent.futures import ThreadPoolExecutor
from typing import Any, Callable, Sequence

from .checks import CheckResult, run_check
from .dataset import Case


def _run_case(case: Case, system: Callable[[Any], Any], judge: Any) -> dict:
    t0 = time.perf_counter()
    error = None
    output = ""
    try:
        out = system(case.input)
        output = out if isinstance(out, str) else json.dumps(out)
    except Exception as exc:
        error = f"{type(exc).__name__}: {exc}"
    latency = (time.perf_counter() - t0) * 1000
    if error:
        checks = [CheckResult("system_error", False, 0.0, error)]
    else:
        checks = [run_check(spec, case.input, output, judge) for spec in case.expected]
    score = sum(c.score for c in checks) / len(checks) if checks else 1.0
    passed = all(c.passed for c in checks)
    return {
        "id": case.id,
        "tags": case.tags,
        "passed": passed,
        "score": round(score, 4),
        "latency_ms": round(latency, 2),
        "output": output,
        "error": error,
        "checks": [c.to_dict() for c in checks],
    }


def aggregate(cases: Sequence[dict]) -> dict:
    n = len(cases)
    passed = sum(1 for c in cases if c["passed"])
    return {
        "n": n,
        "passed": passed,
        "pass_rate": round(passed / n, 4) if n else 0.0,
        "score": round(sum(c["score"] for c in cases) / n, 4) if n else 0.0,
        "mean_latency_ms": round(sum(c["latency_ms"] for c in cases) / n, 2) if n else 0.0,
    }


def run_suite(
    cases: Sequence[Case],
    system: Callable[[Any], Any],
    judge: Any = None,
    concurrency: int = 1,
    name: str = "suite",
) -> dict:
    if concurrency > 1:
        with ThreadPoolExecutor(max_workers=concurrency) as pool:
            results = list(pool.map(lambda c: _run_case(c, system, judge), cases))
    else:
        results = [_run_case(c, system, judge) for c in cases]
    tags: dict[str, list[dict]] = {}
    for r in results:
        for t in r["tags"]:
            tags.setdefault(t, []).append(r)
    return {
        "suite": name,
        "aggregate": aggregate(results),
        "tags": {t: aggregate(rs) for t, rs in sorted(tags.items())},
        "cases": results,
    }


def render_report(res: dict) -> str:
    a = res["aggregate"]
    lines = [
        f"# Eval report: {res.get('suite', 'suite')}",
        "",
        f"- Score: **{a['score']:.3f}**",
        f"- Passed: {a['passed']}/{a['n']} ({a['pass_rate']:.1%})",
        f"- Mean latency: {a['mean_latency_ms']:.1f} ms",
        "",
    ]
    if res.get("tags"):
        lines += ["## By tag", "", "| Tag | Cases | Pass rate | Score |", "|---|---|---|---|"]
        for t, v in res["tags"].items():
            lines.append(f"| {t} | {v['n']} | {v['pass_rate']:.0%} | {v['score']:.3f} |")
        lines.append("")
    failed = [c for c in res["cases"] if not c["passed"]]
    lines += ["## Failures", ""]
    if not failed:
        lines.append("None.")
    for c in failed:
        lines.append(f"- `{c['id']}` (score {c['score']:.2f})")
        for ch in c["checks"]:
            if not ch["passed"]:
                lines.append(f"  - {ch['check']}: {ch['detail']}")
    lines.append("")
    return "\n".join(lines)
