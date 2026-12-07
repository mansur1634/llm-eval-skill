from evalkit.checks import run_check


def chk(spec, out, judge=None):
    return run_check(spec, "in", out, judge)


def test_contains():
    assert chk({"contains": "abc"}, "xabcx").passed
    assert not chk({"contains": "abc"}, "ABC").passed
    assert chk({"contains": {"value": "abc", "ignore_case": True}}, "ABC").passed


def test_not_contains():
    assert chk({"not_contains": "bad"}, "good").passed
    r = chk({"not_contains": "bad"}, "so bad")
    assert not r.passed and "bad" in r.detail


def test_equals():
    assert chk({"equals": "yes"}, " yes \n").passed
    assert not chk({"equals": "yes"}, "yes!").passed


def test_regex():
    assert chk({"regex": r"^\d{3}$"}, "123").passed
    assert not chk({"regex": r"^\d{3}$"}, "12").passed
    assert chk({"regex": {"pattern": "hello", "ignore_case": True}}, "HELLO").passed
    assert not chk({"regex": "("}, "x").passed


def test_json_valid():
    assert chk({"json_valid": True}, '{"a": 1}').passed
    assert not chk({"json_valid": True}, "{nope").passed


def test_json_schema_ok_and_missing():
    schema = {"required": ["a", "b"], "types": {"a": "string", "b": "integer"}}
    assert chk({"json_schema": schema}, '{"a": "x", "b": 2}').passed
    r = chk({"json_schema": schema}, '{"a": "x"}')
    assert not r.passed and "missing" in r.detail


def test_json_schema_wrong_type():
    schema = {"types": {"n": "number"}}
    assert not chk({"json_schema": schema}, '{"n": "1"}').passed
    assert not chk({"json_schema": {"types": {"n": "integer"}}}, '{"n": true}').passed


def test_json_schema_properties_style_and_non_object():
    schema = {"type": "object", "properties": {"k": {"type": "array"}}}
    assert chk({"json_schema": schema}, '{"k": []}').passed
    assert not chk({"json_schema": {"required": ["k"]}}, "[1]").passed
    assert not chk({"json_schema": schema}, "not json").passed


def test_max_length():
    assert chk({"max_length": 3}, "abc").passed
    assert not chk({"max_length": 3}, "abcd").passed


def test_unknown_check():
    r = chk({"bogus": 1}, "x")
    assert not r.passed and "unknown" in r.detail


def test_non_string_output_is_json_encoded():
    assert run_check({"json_valid": True}, "i", {"a": 1}).passed
