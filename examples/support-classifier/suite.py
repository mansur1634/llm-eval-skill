from evalkit import FakeJudge

from feature import fake_model as system  # swap for real_model to test a real LLM

NAME = "support-classifier"
DATASET = "dataset.yaml"


def _polite(rubric, ticket, output):
    low = output.lower()
    ok = any(w in low for w in ("thanks", "sorry", "thank you"))
    return (1.0, "polite") if ok else (0.0, "not polite")


# Offline stand-in. For a real run use evalkit.AnthropicJudge() (needs ANTHROPIC_API_KEY).
JUDGE = FakeJudge(_polite)
