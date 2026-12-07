"""Compare a results file to a committed baseline."""
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class Comparison:
    baseline_score: float
    current_score: float
    drop: float
    max_drop: float
    flipped: list[str] = field(default_factory=list)
    fixed: list[str] = field(default_factory=list)
    new_cases: list[str] = field(default_factory=list)
    missing_cases: list[str] = field(default_factory=list)
    allow_flips: bool = False

    @property
    def regressed(self) -> bool:
        return self.drop > self.max_drop + 1e-9 or (bool(self.flipped) and not self.allow_flips)

    def render(self) -> str:
        out = [
            f"baseline score: {self.baseline_score:.4f}",
            f"current score:  {self.current_score:.4f}",
            f"drop: {self.drop:+.4f} (allowed {self.max_drop})",
        ]
        if self.flipped:
            out.append("flipped pass -> fail: " + ", ".join(self.flipped))
        if self.fixed:
            out.append("flipped fail -> pass: " + ", ".join(self.fixed))
        if self.new_cases:
            out.append("new cases (not in baseline): " + ", ".join(self.new_cases))
        if self.missing_cases:
            out.append("cases missing from current run: " + ", ".join(self.missing_cases))
        out.append("RESULT: REGRESSION" if self.regressed else "RESULT: OK")
        return "\n".join(out)


def compare_results(current: dict, baseline: dict, max_drop: float = 0.02, allow_flips: bool = False) -> Comparison:
    cur = {c["id"]: c for c in current["cases"]}
    base = {c["id"]: c for c in baseline["cases"]}
    flipped = sorted(i for i in cur if i in base and base[i]["passed"] and not cur[i]["passed"])
    fixed = sorted(i for i in cur if i in base and not base[i]["passed"] and cur[i]["passed"])
    b, c = baseline["aggregate"]["score"], current["aggregate"]["score"]
    return Comparison(
        baseline_score=b,
        current_score=c,
        drop=round(b - c, 6),
        max_drop=max_drop,
        flipped=flipped,
        fixed=fixed,
        new_cases=sorted(set(cur) - set(base)),
        missing_cases=sorted(set(base) - set(cur)),
        allow_flips=allow_flips,
    )
