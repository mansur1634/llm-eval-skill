"""Golden dataset loading from YAML."""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml


@dataclass
class Case:
    id: str
    input: Any
    expected: list[dict[str, Any]] = field(default_factory=list)
    tags: list[str] = field(default_factory=list)


class DatasetError(ValueError):
    pass


def parse_cases(data: Any) -> list[Case]:
    raw = data.get("cases") if isinstance(data, dict) else data
    if not isinstance(raw, list) or not raw:
        raise DatasetError("dataset must be a list of cases (or a mapping with a 'cases' list)")
    cases: list[Case] = []
    seen: set[str] = set()
    for i, item in enumerate(raw):
        if not isinstance(item, dict):
            raise DatasetError(f"case #{i} is not a mapping")
        for key in ("id", "input"):
            if key not in item:
                raise DatasetError(f"case #{i} is missing '{key}'")
        cid = str(item["id"])
        if cid in seen:
            raise DatasetError(f"duplicate case id: {cid}")
        seen.add(cid)
        expected = item.get("expected") or []
        if not isinstance(expected, list) or not all(isinstance(e, dict) and len(e) == 1 for e in expected):
            raise DatasetError(f"case {cid}: 'expected' must be a list of single-key mappings")
        tags = item.get("tags") or []
        if isinstance(tags, str):
            tags = [tags]
        cases.append(Case(id=cid, input=item["input"], expected=expected, tags=[str(t) for t in tags]))
    return cases


def load_dataset(path: str | Path) -> list[Case]:
    with open(path, "r", encoding="utf-8") as fh:
        return parse_cases(yaml.safe_load(fh))
