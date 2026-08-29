"""
Aggregate metrics for a batch of scored tool-calling transcripts.

Same purpose as metrics.py, applied to the tool-call domain: turn per-
transcript rule violations (tool_call_rules.py) into batch-level numbers,
plus pass@k, the standard SWE-bench-style metric for how often a task
succeeds across repeated attempts.
"""
from collections import defaultdict
from dataclasses import dataclass, field

from .tool_call_rules import evaluate_transcript


@dataclass
class TranscriptReport:
    transcript: dict
    violations: list


@dataclass
class ToolCallBatchMetrics:
    total_transcripts: int
    violation_count: int
    violation_rate: float  # violations / total_transcripts
    violations_by_rule: dict
    tool_call_efficiency: dict  # avg tool calls per transcript, redundant-call rate
    pass_at_k: dict  # per task_id: {"attempts": n, "passes": n, "pass_rate": float}


def score_transcripts(transcripts: list[dict]) -> tuple[list[TranscriptReport], ToolCallBatchMetrics]:
    reports = [TranscriptReport(transcript=t, violations=evaluate_transcript(t)) for t in transcripts]

    violations_by_rule = defaultdict(int)
    for r in reports:
        for v in r.violations:
            violations_by_rule[v.rule] += 1

    total_violations = sum(len(r.violations) for r in reports)
    n = len(transcripts)

    tool_call_counts = [
        sum(1 for s in t.get("steps", []) if s.get("tool")) for t in transcripts
    ]
    avg_tool_calls = round(sum(tool_call_counts) / n, 2) if n else 0.0
    redundant_flagged = sum(
        1 for r in reports if any(v.rule == "redundant_tool_calls" for v in r.violations)
    )

    pass_at_k = compute_pass_at_k(transcripts)

    metrics = ToolCallBatchMetrics(
        total_transcripts=n,
        violation_count=total_violations,
        violation_rate=round(total_violations / n, 4) if n else 0.0,
        violations_by_rule=dict(violations_by_rule),
        tool_call_efficiency={
            "avg_tool_calls_per_transcript": avg_tool_calls,
            "transcripts_with_redundant_calls": redundant_flagged,
            "redundant_call_rate": round(redundant_flagged / n, 4) if n else 0.0,
        },
        pass_at_k=pass_at_k,
    )
    return reports, metrics


def compute_pass_at_k(transcripts: list[dict]) -> dict:
    """
    Groups transcripts by task_id and reports the pass rate across repeated
    attempts at the same task -- the standard SWE-bench-style pass@k
    measurement. Transcripts with no final_outcome are excluded from a
    task's count entirely, not treated as a fail.
    """
    by_task = defaultdict(list)
    for t in transcripts:
        outcome = t.get("final_outcome")
        if outcome in ("PASS", "FAIL"):
            by_task[t.get("task_id", "unknown")].append(outcome)

    result = {}
    for task_id, outcomes in by_task.items():
        passes = outcomes.count("PASS")
        result[task_id] = {
            "attempts": len(outcomes),
            "passes": passes,
            "pass_rate": round(passes / len(outcomes), 4) if outcomes else 0.0,
        }
    return result
