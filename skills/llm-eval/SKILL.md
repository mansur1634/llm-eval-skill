---
name: llm-eval
description: Add a regression eval suite to an LLM feature. Use when the user says "add evals", "eval this prompt", "regression test my LLM feature", "LLM-as-judge", "golden dataset", or wants a CI gate that fails when prompt or model changes make outputs worse.
license: MIT
metadata:
  author: mansur1634
  version: 1.0.0
---

# llm-eval

Adds a golden-dataset regression suite, a baseline, and a CI gate to any LLM-powered feature, using the `evalkit` library (stdlib + PyYAML).

## Rules

1. Never fabricate expected outputs. Ask the user, or derive expectations from real logs, tickets, or documented policy. If neither exists, propose cases and mark them clearly as drafts for the user to confirm.
2. Deterministic checks first (`contains`, `regex`, `json_schema`, `max_length`, ...). Add `llm_judge` only for qualities code cannot check (tone, faithfulness, helpfulness).
3. Judge rubrics must be explicit, with observable criteria and a pass threshold. Never "is this good?".
4. Never write API keys into files, configs, or CI YAML. Use environment variables and CI secrets.
5. Before running a real judge over more than ~50 cases, show the cost estimate (`evalkit run --dry-run`) and get a yes.
6. Do not edit the system under test just to make evals pass. Report failures.
7. Update `baseline.json` only when the user accepts the new behavior, and say so in the commit.

## Workflow

1. **Find the LLM calls.** Search the repo for SDK usage (`anthropic`, `openai`, `messages.create`, `chat.completions`, prompt templates, LangChain/LlamaIndex chains). List each call site, its input, and what a correct output looks like. Pick one feature to start; do not boil the ocean.
2. **Draft the golden dataset** with the user: `evals/dataset.yaml`. 15-50 cases to start, covering typical inputs, edge cases, and known past failures. Tag them (`edge`, `safety`, category names) for the per-tag breakdown.
3. **Wire the suite.** Install with `pip install evalkit` (or vendor the `evalkit/` folder). Create `evals/suite.py` that exposes `DATASET`, `system(input) -> output`, and optionally `JUDGE` and `NAME`. `system` should call the real feature function, not a copy of it.
4. **Run and baseline.**
   ```
   python -m evalkit run --suite evals/suite.py --out evals/results/results.json --report evals/results/report.md
   cp evals/results/results.json evals/baseline.json
   ```
   Review failures with the user. Fix bad expectations or real bugs before committing a baseline.
5. **Add the CI gate.** Run the suite then compare to the committed baseline:
   ```
   python -m evalkit compare evals/results/results.json evals/baseline.json --max-drop 0.02
   ```
   Exit code 1 on regression. Add it as a CI step (see `.github/workflows/ci.yml` in this repo). Offline CI should use a fake or recorded system; real-model runs belong in a scheduled or manual job with a secret.
6. **Write the report.** `evalkit report results.json --out report.md`, then summarize for the user: score, pass rate, weakest tags, failing cases.

## Dataset format

```yaml
cases:
  - id: refund-double-charge
    input: "I was charged twice"
    tags: [billing, edge]
    expected:
      - json_valid: true
      - json_schema: {required: [category], types: {category: string}}
      - contains: '"category": "billing"'
      - max_length: 300
      - llm_judge: {rubric: "Polite; promises no refund amount.", threshold: 0.7}
```

Checks: `contains`, `not_contains`, `equals`, `regex` (scalar, or `{value|pattern, ignore_case: true}`), `json_valid`, `json_schema` (`required` keys + `types`), `max_length`, `llm_judge`.

## Judge setup

- Real: `JUDGE = evalkit.AnthropicJudge()` (needs `pip install "evalkit[anthropic]"` and `ANTHROPIC_API_KEY`). Model from `EVALKIT_JUDGE_MODEL`, default `claude-haiku-5-5`.
- Offline: `JUDGE = evalkit.FakeJudge(fn)`.
- Use a different or stronger model family for the judge than the system under test when possible, to reduce self-preference bias.

## Reading the report

- **Score**: mean per-case score (fraction of checks passed, judge score for judge checks). **Pass rate**: cases with every check passing.
- **By tag**: find the weak segment; an overall score can hide a failing tag.
- **Failures**: each failing check with its reason.
- **compare** output: baseline vs current score, cases that flipped pass to fail (these fail the gate even if the average holds), and cases fixed.
