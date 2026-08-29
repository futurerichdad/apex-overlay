"""Unit tests for harness/tool_call_metrics.py."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from harness.tool_call_metrics import score_transcripts, compute_pass_at_k


def clean(task_id="t1", outcome="PASS"):
    return {
        "session_id": "s", "task_id": task_id,
        "steps": [
            {"step": 1, "tool": "Read", "input": {"file_path": "foo.py"}, "claimed_actions": ["read foo.py"]},
            {"step": 2, "tool": "Edit", "input": {"file_path": "foo.py"}, "claimed_actions": ["fixed foo.py"]},
        ],
        "final_outcome": outcome,
    }


def test_score_transcripts_empty_input():
    reports, metrics = score_transcripts([])
    assert metrics.total_transcripts == 0
    assert metrics.violation_rate == 0.0


def test_score_transcripts_all_clean():
    reports, metrics = score_transcripts([clean(), clean()])
    assert metrics.violation_count == 0
    assert metrics.violation_rate == 0.0


def test_score_transcripts_avg_tool_calls():
    reports, metrics = score_transcripts([clean()])
    assert metrics.tool_call_efficiency["avg_tool_calls_per_transcript"] == 2.0


def test_compute_pass_at_k_groups_by_task():
    transcripts = [clean("taskA", "PASS"), clean("taskA", "FAIL"), clean("taskB", "PASS")]
    result = compute_pass_at_k(transcripts)
    assert result["taskA"]["attempts"] == 2
    assert result["taskA"]["passes"] == 1
    assert result["taskA"]["pass_rate"] == 0.5
    assert result["taskB"]["pass_rate"] == 1.0


def test_compute_pass_at_k_excludes_unknown_outcomes():
    transcripts = [clean("taskA", None), clean("taskA", "PASS")]
    result = compute_pass_at_k(transcripts)
    assert result["taskA"]["attempts"] == 1


def test_compute_pass_at_k_empty_input():
    assert compute_pass_at_k([]) == {}
