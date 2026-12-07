import json
import shutil
from pathlib import Path

from evalkit.cli import main
from evalkit.compare import compare_results
from evalkit.dataset import parse_cases
from evalkit.runner import run_suite

CASES = parse_cases([
    {"id": f"c{i}", "input": str(i), "expected": [{"equals": str(i)}]} for i in range(10)
])


def run(broken=()):
    return run_suite(CASES, lambda s: "bad" if s in broken else s)


def test_no_regression():
    comp = compare_results(run(), run())
    assert not comp.regressed and comp.drop == 0


def test_regression_by_drop_and_flips_listed():
    comp = compare_results(run(broken={"1", "2"}), run(), max_drop=0.02)
    assert comp.regressed and comp.flipped == ["c1", "c2"]
    assert "c1" in comp.render() and "REGRESSION" in comp.render()


def test_small_drop_within_budget_but_flip_still_fails():
    comp = compare_results(run(broken={"1"}), run(), max_drop=0.5)
    assert comp.regressed
    assert not compare_results(run(broken={"1"}), run(), max_drop=0.5, allow_flips=True).regressed


def test_improvement_reports_fixed():
    comp = compare_results(run(), run(broken={"3"}))
    assert not comp.regressed and comp.fixed == ["c3"]


def test_new_and_missing_cases():
    cur = run()
    base = run()
    base["cases"] = base["cases"][:-1]
    assert compare_results(cur, base).new_cases == ["c9"]
    assert compare_results(base, cur).missing_cases == ["c9"]


def test_cli_compare_exit_codes(tmp_path, capsys):
    good, bad, base = tmp_path / "g.json", tmp_path / "b.json", tmp_path / "base.json"
    base.write_text(json.dumps(run()))
    good.write_text(json.dumps(run()))
    bad.write_text(json.dumps(run(broken={"0", "1", "2"})))
    assert main(["compare", str(good), str(base)]) == 0
    assert main(["compare", str(bad), str(base), "--max-drop", "0.02"]) == 1
    assert "flipped pass -> fail" in capsys.readouterr().out


def test_cli_run_and_report(tmp_path):
    ex = Path(__file__).parent.parent / "examples" / "support-classifier"
    dst = tmp_path / "ex"
    shutil.copytree(ex, dst, ignore=shutil.ignore_patterns("results", "__pycache__"))
    out, rep = tmp_path / "r.json", tmp_path / "r.md"
    assert main(["run", "--suite", str(dst / "suite.py"), "--out", str(out), "--report", str(rep)]) == 0
    assert json.loads(out.read_text())["aggregate"]["n"] == 12
    assert main(["compare", str(out), str(dst / "baseline.json")]) == 0
    assert main(["report", str(out)]) == 0
    assert main(["run", "--suite", str(dst / "suite.py"), "--out", str(out), "--min-score", "1.0"]) == 1
    assert main(["run", "--suite", str(dst / "suite.py"), "--dry-run"]) == 0


def test_example_baseline_is_current():
    ex = Path(__file__).parent.parent / "examples" / "support-classifier" / "baseline.json"
    assert json.loads(ex.read_text())["aggregate"]["n"] == 12
