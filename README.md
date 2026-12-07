# llm-eval-skill

A Claude Code skill plus a tiny Python library (`evalkit`) that adds a regression eval suite and a CI gate to any LLM feature.

## Problem

Teams ship prompt and model changes with no way to tell whether outputs got better or worse. Failures show up in production, and nobody can say which change caused them. Evals fix this, but setting them up from scratch is tedious, so they get skipped.

## What it does

- **Skill** (`skills/llm-eval/SKILL.md`): tells Claude how to find LLM calls in a repo, draft a golden dataset with you, wire a runnable suite, add a CI gate, and write the report. Rules built in: never fabricate expected outputs, deterministic checks before LLM judges, no keys in files, cost estimate before big judge runs.
- **Library** (`evalkit/`): YAML datasets, 8 check types, a runner with concurrency, per-tag breakdowns, results JSON and markdown reports, and `compare` against a committed baseline that exits 1 on regression. Python stdlib plus PyYAML. The `anthropic` SDK is an optional extra.

```mermaid
flowchart LR
    D[dataset.yaml] --> S[System under test]
    S --> C[Checks and LLM judge]
    C --> R[results.json + report.md]
    R --> B{Compare vs baseline.json}
    B -->|within budget| P[CI passes]
    B -->|score drop or pass-to-fail flip| F[CI fails]
```

## Quick start

```bash
pip install -e ".[dev]"            # add ".[anthropic]" for the real judge
pytest -q
python -m evalkit run --suite examples/support-classifier/suite.py --out results/results.json --report results/report.md
python -m evalkit compare results/results.json examples/support-classifier/baseline.json --max-drop 0.02
```

A suite is a Python file:

```python
from evalkit import FakeJudge          # or AnthropicJudge
from my_app import answer              # the real feature function

NAME = "my-feature"
DATASET = "dataset.yaml"               # relative to this file
system = answer                        # input -> output string (or JSON-able)
JUDGE = FakeJudge()                    # optional
```

CLI: `evalkit run --suite ... [--concurrency N] [--min-score S] [--dry-run]`, `evalkit compare results baseline [--max-drop 0.02] [--allow-flips]`, `evalkit report results.json [--out report.md]`. Also available as `python -m evalkit`.

## Example report

From `examples/support-classifier` (12 cases, offline fake model; one case fails on purpose and is recorded in the baseline):

```
# Eval report: support-classifier

- Score: **0.986**
- Passed: 11/12 (91.7%)
- Mean latency: 0.0 ms

## By tag

| Tag | Cases | Pass rate | Score |
|---|---|---|---|
| account | 2 | 100% | 1.000 |
| billing | 4 | 75% | 0.958 |
| bug | 2 | 100% | 1.000 |
| edge | 3 | 67% | 0.944 |
| other | 2 | 100% | 1.000 |
| shipping | 2 | 100% | 1.000 |

## Failures

- `edge-refund-phrase` (score 0.83)
  - contains: missing '"category": "billing"'
```

Compare output after deliberately breaking the model (see the example README):

```
baseline score: 0.9861
current score:  0.9722
drop: +0.0139 (allowed 0.02)
flipped pass -> fail: bill-refund
RESULT: REGRESSION
```

## Check reference

| Check | Argument | Passes when |
|---|---|---|
| `contains` | text, or `{value, ignore_case}` | output includes the text |
| `not_contains` | text, or `{value, ignore_case}` | output does not include the text |
| `equals` | text, or `{value, ignore_case}` | trimmed output equals the text |
| `regex` | pattern, or `{pattern, ignore_case}` | `re.search` matches (multiline) |
| `json_valid` | `true` | output parses as JSON |
| `json_schema` | `{required: [...], types: {key: type}}` | required keys present, types match (string, number, integer, boolean, array, object, null); JSON-Schema-style `type`/`properties` also read; no nesting, no external lib |
| `max_length` | integer | `len(output) <= n` |
| `llm_judge` | `{rubric, threshold}` | judge score >= threshold (default 0.7) |

A case passes when all its checks pass. Case score is the mean of its check scores. Judge errors and unparseable judge output count as failures, never crashes. Pass-to-fail flips fail `compare` even if the average stays inside the budget; use `--allow-flips` to opt out.

## LLM-as-judge notes

- **Bias**: judges favor longer answers, their own model family, and confident tone. Use a different family from the system under test when you can, write rubrics with observable criteria, and spot-check judge verdicts against human labels.
- **Cost**: one judge call per `llm_judge` check per case, every run. Run `--dry-run` for the count first, use a small model (default `claude-haiku-5-5`, override with `EVALKIT_JUDGE_MODEL`), and keep judge checks to the cases that need them.
- **When not to use**: anything a regex, schema, or length check can decide. Deterministic checks are free, fast, and stable. Judges add noise and cost.

## Install the skill

```bash
mkdir -p ~/.claude/skills && cp -r skills/llm-eval ~/.claude/skills/
```

Windows PowerShell: `Copy-Item -Recurse skills\llm-eval $HOME\.claude\skills\`.

## Use it from Claude Code

In the repo you want to cover, say "add evals to this repo" (or "eval this prompt", "set up a golden dataset"). Claude follows the workflow in SKILL.md and asks you to confirm expected outputs. Install the library in that repo from a clone with `pip install -e /path/to/llm-eval-skill`.

## Limitations

- `json_schema` is a minimal subset: top-level keys and types only.
- Single-turn inputs; no multi-turn or tool-use trajectory evals.
- Scores are check-fraction averages, not statistical estimates; small datasets are noisy and judge scores vary run to run.
- Baseline comparison is exact-id based; renamed cases show as new and missing.
- The example uses a keyword stand-in, not a model, so it shows the mechanics rather than model quality. The Anthropic judge path is unit-tested with a mocked SDK only.

## License

MIT, Copyright (c) 2026 mansur1634.
