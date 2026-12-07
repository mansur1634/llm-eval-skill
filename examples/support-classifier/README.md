# Example: support ticket classifier

A toy LLM feature: ticket in, JSON `{category, reply}` out. `feature.py` ships a deterministic keyword `fake_model` so everything runs offline.

Files: `dataset.yaml` (12 golden cases), `suite.py`, `baseline.json` (committed), `feature.py`.

```
python -m evalkit run --suite examples/support-classifier/suite.py --out results/results.json
python -m evalkit compare results/results.json examples/support-classifier/baseline.json --max-drop 0.02
```

The baseline contains one honest failure (`edge-refund-phrase`: "money back" has no keyword the fake model knows). A real model would likely pass it.

## Swap in a real model

1. In `suite.py`, change the import to `from feature import real_model as system` and set `ANTHROPIC_API_KEY`.
2. Replace the judge: `from evalkit import AnthropicJudge; JUDGE = AnthropicJudge()`.
3. `pip install "evalkit[anthropic]"`, run `--dry-run` for a judge-call count, then run for real and write a fresh `baseline.json`.

## See the gate fail

Remove `"refund"` and `"charged"` from the billing keywords in `feature.py` and rerun the compare command: `bill-refund` flips to fail (the average drops only 0.014, inside the 0.02 budget, but the flip alone fails the gate) and the exit code is 1.
