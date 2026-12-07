"""Providers: the system under test, and judges."""
from __future__ import annotations

import json
import os
import re
from dataclasses import dataclass
from typing import Any, Callable, Protocol, runtime_checkable

DEFAULT_JUDGE_MODEL = "claude-haiku-5-5"


@runtime_checkable
class Provider(Protocol):
    def complete(self, input: Any) -> str: ...


class CallableProvider:
    """Wrap any python function (input -> output) as the system under test."""

    def __init__(self, fn: Callable[[Any], Any]):
        self.fn = fn

    def complete(self, input: Any) -> str:
        out = self.fn(input)
        return out if isinstance(out, str) else json.dumps(out)


@dataclass
class JudgeVerdict:
    score: float
    reason: str = ""
    parsed: bool = True


_FENCE = re.compile(r"```(?:json)?\s*(.*?)```", re.DOTALL | re.IGNORECASE)


def parse_verdict(text: str) -> JudgeVerdict:
    """Parse a judge reply into a verdict. Handles bare JSON, fenced JSON, and prose around JSON."""
    candidates: list[str] = []
    m = _FENCE.search(text or "")
    if m:
        candidates.append(m.group(1))
    candidates.append(text or "")
    dec = json.JSONDecoder()
    for cand in candidates:
        for i, ch in enumerate(cand):
            if ch != "{":
                continue
            try:
                obj, _ = dec.raw_decode(cand[i:])
            except ValueError:
                continue
            if isinstance(obj, dict) and "score" in obj:
                try:
                    score = float(obj["score"])
                except (TypeError, ValueError):
                    continue
                return JudgeVerdict(min(1.0, max(0.0, score)), str(obj.get("reason", "")))
    return JudgeVerdict(0.0, "unparseable judge output: " + (text or "")[:80].replace("\n", " "), parsed=False)


def build_judge_prompt(rubric: str, case_input: Any, output: str) -> str:
    return (
        "You are a strict evaluator. Grade the RESPONSE against the RUBRIC.\n"
        "Reply with only a JSON object: {\"score\": <number from 0 to 1>, \"reason\": \"<one sentence>\"}.\n\n"
        f"RUBRIC:\n{rubric}\n\nINPUT:\n{case_input}\n\nRESPONSE:\n{output}\n"
    )


class AnthropicJudge:
    """LLM-as-judge via the official anthropic SDK (imported lazily; needs ANTHROPIC_API_KEY)."""

    def __init__(self, model: str | None = None, max_tokens: int = 300):
        self.model = model or os.environ.get("EVALKIT_JUDGE_MODEL", DEFAULT_JUDGE_MODEL)
        self.max_tokens = max_tokens
        self._client: Any = None

    def _get_client(self) -> Any:
        if self._client is None:
            try:
                import anthropic
            except ImportError as exc:
                raise RuntimeError("AnthropicJudge needs the anthropic package: pip install 'evalkit[anthropic]'") from exc
            self._client = anthropic.Anthropic()
        return self._client

    def judge(self, rubric: str, case_input: Any, output: str) -> JudgeVerdict:
        msg = self._get_client().messages.create(
            model=self.model,
            max_tokens=self.max_tokens,
            messages=[{"role": "user", "content": build_judge_prompt(rubric, case_input, output)}],
        )
        text = "".join(getattr(b, "text", "") for b in msg.content)
        return parse_verdict(text)


class FakeJudge:
    """Offline judge. `fn(rubric, input, output) -> score | (score, reason)`; default scores non-empty output 1.0."""

    def __init__(self, fn: Callable[[str, Any, str], Any] | None = None):
        self.fn = fn
        self.calls = 0

    def judge(self, rubric: str, case_input: Any, output: str) -> JudgeVerdict:
        self.calls += 1
        if self.fn is None:
            return JudgeVerdict(1.0 if output.strip() else 0.0, "fake judge")
        res = self.fn(rubric, case_input, output)
        if isinstance(res, tuple):
            return JudgeVerdict(float(res[0]), str(res[1]))
        return JudgeVerdict(float(res), "fake judge")
