import shlex
import sys

import pytest

from llm_regressor.checks.deterministic import (
    command,
    contains,
    ends_with,
    json_valid,
    length_range,
    not_contains,
    regex_match,
    starts_with,
)


def test_contains():
    assert contains("Paris is the capital", "Paris")[0] is True
    assert contains("Paris is the capital", "Tokyo")[0] is False


def test_not_contains():
    assert not_contains("safe response", "DROP TABLE")[0] is True
    assert not_contains("DROP TABLE users", "DROP TABLE")[0] is False


def test_regex_match():
    assert regex_match("SELECT * FROM t ORDER BY x LIMIT 5", r"SELECT.*FROM.*ORDER BY.*LIMIT 5")[0] is True
    assert regex_match("no match here", r"SELECT.*FROM")[0] is False


def test_length_range():
    assert length_range("hello", min=1, max=10)[0] is True
    assert length_range("hello", min=10, max=20)[0] is False


def test_json_valid():
    assert json_valid('{"a": 1}')[0] is True
    assert json_valid("not json")[0] is False


def test_starts_ends_with():
    assert starts_with("hello world", "hello")[0] is True
    assert ends_with("hello world", "world")[0] is True
    assert starts_with("hello world", "world")[0] is False


def _python(code):
    return [sys.executable, "-c", code]


def test_command_reads_the_response_and_the_test():
    code = ("import os, sys; ok = sys.stdin.read() == os.environ['LLM_REGRESSOR_EXPECTED'];"
            "print('noise'); print(os.environ['LLM_REGRESSOR_TEST_ID'], os.environ['LLM_REGRESSOR_INPUT']); sys.exit(not ok)")
    context = {"test_id": "t1", "prompt": "capital?", "expected": "Zürich"}
    assert command("Zürich", run=_python(code), **context) == (True, "t1 capital?")
    assert command("Paris", run=_python(code), **context) == (False, "t1 capital?")


def test_command_accepts_a_string():
    assert command("x", run=f"{shlex.quote(sys.executable)} -c 'raise SystemExit(1)'") == (False, "exit 1")


def test_command_timeout_is_a_failure():
    ok, detail = command("x", run=_python("import time; time.sleep(30)"), timeout=0.5)
    assert ok is False and "timed out" in detail


def test_broken_command_raises():
    with pytest.raises(RuntimeError, match="exited 3: boom"):
        command("x", run=_python("import sys; sys.stderr.write('boom'); sys.exit(3)"))
    with pytest.raises(FileNotFoundError):
        command("x", run=["no-such-program"])
