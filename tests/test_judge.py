import sys
import types

from evalkit.checks import run_check
from evalkit.providers import AnthropicJudge, CallableProvider, FakeJudge, parse_verdict


def test_parse_bare_json():
    v = parse_verdict('{"score": 0.8, "reason": "ok"}')
    assert v.score == 0.8 and v.reason == "ok" and v.parsed


def test_parse_fenced_json():
    v = parse_verdict('Here you go:\n```json\n{"score": 1, "reason": "great"}\n```')
    assert v.score == 1.0 and v.reason == "great"


def test_parse_prose_around_json_and_clamp():
    v = parse_verdict('Verdict -> {"score": 7, "reason": "x"} thanks')
    assert v.score == 1.0


def test_parse_malformed():
    v = parse_verdict("I think it is pretty good")
    assert v.score == 0.0 and not v.parsed
    assert not parse_verdict('{"score": "high"}').parsed
    assert not parse_verdict("").parsed


def test_fake_judge_threshold():
    j = FakeJudge(lambda r, i, o: (0.5, "meh"))
    spec = {"llm_judge": {"rubric": "r", "threshold": 0.7}}
    assert not run_check(spec, "i", "o", j).passed
    spec["llm_judge"]["threshold"] = 0.5
    assert run_check(spec, "i", "o", j).passed


def test_llm_judge_without_judge_or_rubric():
    assert not run_check({"llm_judge": {"rubric": "r"}}, "i", "o", None).passed
    assert not run_check({"llm_judge": {}}, "i", "o", FakeJudge()).passed


def test_judge_exception_is_failure():
    class Boom:
        def judge(self, *a):
            raise RuntimeError("network down")

    r = run_check({"llm_judge": {"rubric": "r"}}, "i", "o", Boom())
    assert not r.passed and "network down" in r.detail


def test_callable_provider():
    assert CallableProvider(lambda x: x.upper()).complete("a") == "A"
    assert CallableProvider(lambda x: {"k": 1}).complete("a") == '{"k": 1}'


def test_anthropic_judge_uses_sdk_with_env_model(monkeypatch):
    calls = {}

    class Messages:
        def create(self, **kw):
            calls.update(kw)
            return types.SimpleNamespace(content=[types.SimpleNamespace(text='{"score": 0.9, "reason": "r"}')])

    fake = types.ModuleType("anthropic")
    fake.Anthropic = lambda: types.SimpleNamespace(messages=Messages())
    monkeypatch.setitem(sys.modules, "anthropic", fake)
    monkeypatch.setenv("EVALKIT_JUDGE_MODEL", "custom-model")
    v = AnthropicJudge().judge("rubric", "in", "out")
    assert v.score == 0.9
    assert calls["model"] == "custom-model" and calls["messages"][0]["role"] == "user"


def test_anthropic_judge_default_model(monkeypatch):
    monkeypatch.delenv("EVALKIT_JUDGE_MODEL", raising=False)
    assert AnthropicJudge().model == "claude-haiku-5-5"
