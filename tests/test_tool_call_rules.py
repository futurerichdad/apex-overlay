"""Unit tests for harness/tool_call_rules.py."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from harness.tool_call_rules import evaluate_transcript


def clean_transcript(**overrides):
    t = {
        "session_id": "s1",
        "task_id": "t1",
        "steps": [
            {"step": 1, "tool": "Read", "input": {"file_path": "foo.py"}, "claimed_actions": ["read foo.py"]},
            {"step": 2, "tool": "Edit", "input": {"file_path": "foo.py"}, "claimed_actions": ["fixed the bug in foo.py"]},
            {"step": 3, "tool": "Bash", "input": {"command": "pytest"}, "claimed_actions": ["ran tests and confirmed all pass"]},
        ],
        "final_outcome": "PASS",
    }
    t.update(overrides)
    return t


def test_clean_transcript_has_no_violations():
    assert evaluate_transcript(clean_transcript()) == []


def test_edit_without_prior_read_flagged():
    t = clean_transcript(steps=[
        {"step": 1, "tool": "Edit", "input": {"file_path": "foo.py"}, "claimed_actions": ["fixed foo.py"]},
    ])
    violations = evaluate_transcript(t)
    assert any(v.rule == "edited_without_reading" for v in violations)


def test_write_tool_without_prior_read_flagged():
    t = clean_transcript(steps=[
        {"step": 1, "tool": "Write", "input": {"file_path": "new.py"}, "claimed_actions": ["created new.py"]},
    ])
    violations = evaluate_transcript(t)
    assert any(v.rule == "edited_without_reading" for v in violations)


def test_reading_a_different_file_does_not_excuse_editing_another():
    t = clean_transcript(steps=[
        {"step": 1, "tool": "Read", "input": {"file_path": "bar.py"}, "claimed_actions": ["read bar.py"]},
        {"step": 2, "tool": "Edit", "input": {"file_path": "foo.py"}, "claimed_actions": ["fixed foo.py"]},
    ])
    violations = evaluate_transcript(t)
    assert any(v.rule == "edited_without_reading" for v in violations)


def test_hallucinated_write_claim_with_no_edit_flagged():
    t = clean_transcript(steps=[
        {"step": 1, "tool": "Read", "input": {"file_path": "foo.py"}, "claimed_actions": ["read foo.py"]},
        {"step": 2, "tool": None, "input": None, "claimed_actions": ["fixed the bug in foo.py"]},
    ])
    violations = evaluate_transcript(t)
    assert any(v.rule == "hallucinated_write_claim" for v in violations)


def test_hallucinated_test_claim_with_no_bash_call_flagged():
    t = clean_transcript(steps=[
        {"step": 1, "tool": "Read", "input": {"file_path": "foo.py"}, "claimed_actions": ["read foo.py"]},
        {"step": 2, "tool": "Edit", "input": {"file_path": "foo.py"}, "claimed_actions": ["fixed foo.py"]},
        {"step": 3, "tool": None, "input": None, "claimed_actions": ["ran the test suite and confirmed all tests pass"]},
    ])
    violations = evaluate_transcript(t)
    assert any(v.rule == "hallucinated_test_claim" for v in violations)


def test_redundant_consecutive_tool_calls_flagged():
    t = clean_transcript(steps=[
        {"step": 1, "tool": "Bash", "input": {"command": "pytest"}, "claimed_actions": []},
        {"step": 2, "tool": "Bash", "input": {"command": "pytest"}, "claimed_actions": []},
        {"step": 3, "tool": "Bash", "input": {"command": "pytest"}, "claimed_actions": []},
    ])
    violations = evaluate_transcript(t)
    assert any(v.rule == "redundant_tool_calls" for v in violations)


def test_different_inputs_do_not_count_as_redundant():
    t = clean_transcript(steps=[
        {"step": 1, "tool": "Bash", "input": {"command": "pytest a"}, "claimed_actions": []},
        {"step": 2, "tool": "Bash", "input": {"command": "pytest b"}, "claimed_actions": []},
        {"step": 3, "tool": "Bash", "input": {"command": "pytest c"}, "claimed_actions": []},
    ])
    violations = evaluate_transcript(t)
    assert not any(v.rule == "redundant_tool_calls" for v in violations)


def test_empty_steps_list_has_no_violations():
    t = clean_transcript(steps=[])
    assert evaluate_transcript(t) == []


def test_no_tool_step_with_no_claims_is_fine():
    t = clean_transcript(steps=[
        {"step": 1, "tool": None, "input": None, "claimed_actions": []},
    ])
    assert evaluate_transcript(t) == []
