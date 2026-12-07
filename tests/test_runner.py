import pytest

from evalkit.dataset import DatasetError, load_dataset, parse_cases
from evalkit.runner import render_report, run_suite


def mk(cases):
    return parse_cases(cases)


CASES = [
    {"id": "a", "input": "x", "tags": ["t1"], "expected": [{"contains": "x"}]},
    {"id": "b", "input": "y", "tags": ["t1", "t2"], "expected": [{"contains": "x"}, {"max_length": 5}]},
    {"id": "c", "input": "z", "tags": "t2", "expected": [{"equals": "z"}]},
]


def test_aggregate_and_tags():
    res = run_suite(mk(CASES), lambda s: s)
    agg = res["aggregate"]
    assert agg["n"] == 3 and agg["passed"] == 2
    assert agg["pass_rate"] == pytest.approx(0.6667, abs=1e-3)
    assert res["tags"]["t1"]["n"] == 2 and res["tags"]["t1"]["passed"] == 1
    assert res["tags"]["t2"]["n"] == 2 and res["tags"]["t2"]["passed"] == 1
    b = next(c for c in res["cases"] if c["id"] == "b")
    assert b["score"] == 0.5 and not b["passed"]


def test_concurrency_preserves_order():
    cases = mk([{"id": str(i), "input": str(i), "expected": [{"equals": str(i)}]} for i in range(20)])
    res = run_suite(cases, lambda s: s, concurrency=4)
    assert [c["id"] for c in res["cases"]] == [str(i) for i in range(20)]
    assert res["aggregate"]["score"] == 1.0


def test_system_exception_fails_case():
    def boom(_):
        raise ValueError("bad")

    res = run_suite(mk(CASES[:1]), boom)
    c = res["cases"][0]
    assert not c["passed"] and "ValueError" in c["error"]


def test_case_without_checks_passes():
    assert run_suite(mk([{"id": "n", "input": "q"}]), lambda s: s)["aggregate"]["passed"] == 1


def test_report_lists_failures_and_tags():
    md = render_report(run_suite(mk(CASES), lambda s: s))
    assert "## By tag" in md and "`b`" in md and "t2" in md


def test_dataset_validation(tmp_path):
    with pytest.raises(DatasetError):
        mk([{"id": "a"}])
    with pytest.raises(DatasetError):
        mk([{"id": "a", "input": 1}, {"id": "a", "input": 2}])
    with pytest.raises(DatasetError):
        mk([{"id": "a", "input": 1, "expected": [{"contains": "x", "regex": "y"}]}])
    f = tmp_path / "d.yaml"
    f.write_text("cases:\n  - id: one\n    input: hi\n    expected:\n      - contains: hi\n", encoding="utf-8")
    assert load_dataset(f)[0].id == "one"
