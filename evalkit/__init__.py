"""evalkit: a tiny regression-eval library for LLM features."""
from .checks import CheckResult, run_check
from .dataset import Case, load_dataset
from .providers import AnthropicJudge, CallableProvider, FakeJudge, JudgeVerdict, parse_verdict
from .runner import run_suite
from .compare import compare_results

__all__ = [
    "AnthropicJudge", "CallableProvider", "Case", "CheckResult", "FakeJudge",
    "JudgeVerdict", "compare_results", "load_dataset", "parse_verdict",
    "run_check", "run_suite",
]
__version__ = "1.0.0"
