"""Check types. Each check takes the case input, the system output, and its argument."""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, asdict
from typing import Any

JSON_TYPES = {
    "string": lambda v: isinstance(v, str),
    "number": lambda v: isinstance(v, (int, float)) and not isinstance(v, bool),
    "integer": lambda v: isinstance(v, int) and not isinstance(v, bool),
    "boolean": lambda v: isinstance(v, bool),
    "array": lambda v: isinstance(v, list),
    "object": lambda v: isinstance(v, dict),
    "null": lambda v: v is None,
}


@dataclass
class CheckResult:
    check: str
    passed: bool
    score: float
    detail: str = ""

    def to_dict(self) -> dict:
        return asdict(self)


def _res(name: str, ok: bool, detail: str = "") -> CheckResult:
    return CheckResult(name, ok, 1.0 if ok else 0.0, detail)


def _opts(arg: Any, key: str = "value") -> tuple[Any, bool]:
    """Support `contains: text` and `contains: {value: text, ignore_case: true}`."""
    if isinstance(arg, dict):
        return arg.get(key), bool(arg.get("ignore_case", False))
    return arg, False


def check_contains(output: str, arg: Any) -> CheckResult:
    value, ic = _opts(arg)
    value = str(value)
    hay, needle = (output.lower(), value.lower()) if ic else (output, value)
    ok = needle in hay
    return _res("contains", ok, "" if ok else f"missing {value!r}")


def check_not_contains(output: str, arg: Any) -> CheckResult:
    value, ic = _opts(arg)
    value = str(value)
    hay, needle = (output.lower(), value.lower()) if ic else (output, value)
    ok = needle not in hay
    return _res("not_contains", ok, "" if ok else f"found forbidden {value!r}")


def check_equals(output: str, arg: Any) -> CheckResult:
    value, ic = _opts(arg)
    a, b = output.strip(), str(value).strip()
    if ic:
        a, b = a.lower(), b.lower()
    ok = a == b
    return _res("equals", ok, "" if ok else f"expected {b!r}, got {a[:80]!r}")


def check_regex(output: str, arg: Any) -> CheckResult:
    pattern, ic = _opts(arg, "pattern")
    try:
        ok = re.search(str(pattern), output, re.MULTILINE | (re.IGNORECASE if ic else 0)) is not None
    except re.error as exc:
        return _res("regex", False, f"invalid pattern: {exc}")
    return _res("regex", ok, "" if ok else f"no match for /{pattern}/")


def check_json_valid(output: str, arg: Any = True) -> CheckResult:
    try:
        json.loads(output)
    except (ValueError, TypeError) as exc:
        return _res("json_valid", False, f"invalid JSON: {exc}")
    return _res("json_valid", True)


def check_json_schema(output: str, schema: Any) -> CheckResult:
    """Minimal subset: top-level `required` keys and `types` (or JSON-Schema style `properties`)."""
    try:
        doc = json.loads(output)
    except (ValueError, TypeError) as exc:
        return _res("json_schema", False, f"invalid JSON: {exc}")
    if not isinstance(schema, dict):
        return _res("json_schema", False, "schema must be a mapping")
    types = dict(schema.get("types") or {})
    for key, spec in (schema.get("properties") or {}).items():
        if isinstance(spec, dict) and "type" in spec:
            types.setdefault(key, spec["type"])
    top = schema.get("type")
    if top and (top not in JSON_TYPES or not JSON_TYPES[top](doc)):
        return _res("json_schema", False, f"top-level value is not {top}")
    problems: list[str] = []
    if schema.get("required") or types:
        if not isinstance(doc, dict):
            return _res("json_schema", False, "top-level value is not an object")
    for key in schema.get("required") or []:
        if key not in doc:
            problems.append(f"missing key {key!r}")
    for key, t in types.items():
        if t not in JSON_TYPES:
            problems.append(f"unknown type {t!r} for {key!r}")
        elif key in doc and not JSON_TYPES[t](doc[key]):
            problems.append(f"{key!r} is not {t}")
    return _res("json_schema", not problems, "; ".join(problems))


def check_max_length(output: str, arg: Any) -> CheckResult:
    limit = int(arg)
    ok = len(output) <= limit
    return _res("max_length", ok, "" if ok else f"length {len(output)} > {limit}")


DETERMINISTIC = {
    "contains": check_contains,
    "not_contains": check_not_contains,
    "equals": check_equals,
    "regex": check_regex,
    "json_valid": check_json_valid,
    "json_schema": check_json_schema,
    "max_length": check_max_length,
}


def check_llm_judge(case_input: Any, output: str, arg: Any, judge: Any) -> CheckResult:
    if not isinstance(arg, dict) or not arg.get("rubric"):
        return _res("llm_judge", False, "llm_judge needs {rubric: ..., threshold: ...}")
    if judge is None:
        return _res("llm_judge", False, "no judge configured for this suite")
    threshold = float(arg.get("threshold", 0.7))
    try:
        verdict = judge.judge(str(arg["rubric"]), case_input, output)
    except Exception as exc:  # network/SDK errors count as failures, not crashes
        return _res("llm_judge", False, f"judge error: {exc}")
    ok = verdict.score >= threshold
    return CheckResult("llm_judge", ok, verdict.score, f"score {verdict.score:.2f} (>= {threshold}) {verdict.reason}".strip())


def run_check(spec: dict[str, Any], case_input: Any, output: Any, judge: Any = None) -> CheckResult:
    (name, arg), = spec.items()
    text = output if isinstance(output, str) else json.dumps(output)
    if name == "llm_judge":
        return check_llm_judge(case_input, text, arg, judge)
    fn = DETERMINISTIC.get(name)
    if fn is None:
        return _res(name, False, f"unknown check type {name!r}")
    try:
        return fn(text, arg)
    except Exception as exc:
        return _res(name, False, f"check error: {exc}")
