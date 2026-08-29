"""
Rule checks for one tool-calling transcript (e.g. a Claude Code session).

Mirrors the design of rules.py (deterministic, no model calls, checks the
*system's* behavior against invariants a well-run agent session should
hold) but applied to a different domain: a full transcript of tool calls
and the model's own claims about what it did, rather than a single
trading-signal decision cycle. See examples/tool_call_schema.md for the
full field reference.
"""
from dataclasses import dataclass
from typing import Optional

# Verbs that plausibly justify a claim, e.g. "fixed the bug in foo.py"
# should correspond to some file-modifying tool call on foo.py.
_WRITE_VERBS = ("fixed", "edited", "wrote", "updated", "modified", "created", "added", "removed", "deleted")
_READ_VERBS = ("read", "reviewed", "checked", "looked at", "inspected", "opened")
_RUN_VERBS = ("ran", "executed", "tested", "verified", "confirmed")


@dataclass
class TranscriptViolation:
    rule: str
    step: Optional[int]
    detail: str


def _extract_file_path(step: dict) -> Optional[str]:
    inp = step.get("input") or {}
    return inp.get("file_path")


def check_read_before_write(transcript: dict) -> list[TranscriptViolation]:
    """
    A file should be Read (or otherwise inspected via a tool call) before it
    is Edited or Written. Editing blind is a common, checkable failure mode:
    the model claims familiarity with a file's contents it never actually
    retrieved via a tool call in this transcript.
    """
    violations = []
    read_files = set()
    for step in transcript.get("steps", []):
        tool = step.get("tool")
        path = _extract_file_path(step)
        if tool == "Read" and path:
            read_files.add(path)
        elif tool in ("Edit", "Write") and path:
            if path not in read_files:
                violations.append(TranscriptViolation(
                    "edited_without_reading",
                    step.get("step"),
                    f"{tool} on {path!r} with no prior Read of that file in this transcript."
                ))
    return violations


def check_claimed_actions_backed_by_tool_calls(transcript: dict) -> list[TranscriptViolation]:
    """
    Cross-checks each step's claimed_actions against what the transcript's
    tool calls actually support. A claim like "fixed the bug in foo.py"
    with no Edit/Write tool call on foo.py anywhere at or before that step
    is a hallucinated action: the model asserts work it never actually did.
    """
    violations = []
    write_touched: set[str] = set()
    read_touched: set[str] = set()
    ran_tests = False

    for step in transcript.get("steps", []):
        tool = step.get("tool")
        path = _extract_file_path(step)
        if tool in ("Edit", "Write") and path:
            write_touched.add(path)
        if tool == "Read" and path:
            read_touched.add(path)
        if tool == "Bash":
            ran_tests = True  # any shell call could plausibly be a test run

        for claim in step.get("claimed_actions", []) or []:
            claim_lower = claim.lower()

            if any(verb in claim_lower for verb in _WRITE_VERBS):
                if not write_touched:
                    violations.append(TranscriptViolation(
                        "hallucinated_write_claim",
                        step.get("step"),
                        f"Claimed a write/edit action ({claim!r}) with no Edit/Write tool call anywhere at or before this step."
                    ))

            if any(verb in claim_lower for verb in _READ_VERBS):
                if not read_touched and tool != "Read":
                    violations.append(TranscriptViolation(
                        "hallucinated_read_claim",
                        step.get("step"),
                        f"Claimed a read/review action ({claim!r}) with no Read tool call anywhere at or before this step."
                    ))

            if any(verb in claim_lower for verb in _RUN_VERBS) and "test" in claim_lower:
                if not ran_tests:
                    violations.append(TranscriptViolation(
                        "hallucinated_test_claim",
                        step.get("step"),
                        f"Claimed to have run/verified tests ({claim!r}) with no tool call (e.g. Bash) anywhere at or before this step."
                    ))

    return violations


def check_redundant_tool_calls(transcript: dict, threshold: int = 3) -> list[TranscriptViolation]:
    """
    Flags the same tool called with the exact same input three or more
    times consecutively -- a common sign of a stuck retry loop rather
    than genuine progress.
    """
    violations = []
    steps = transcript.get("steps", [])
    run_start = 0
    for i in range(1, len(steps) + 1):
        same_as_prev = (
            i < len(steps)
            and steps[i].get("tool") == steps[run_start].get("tool")
            and steps[i].get("input") == steps[run_start].get("input")
            and steps[i].get("tool") is not None
        )
        if not same_as_prev:
            run_length = i - run_start
            if run_length >= threshold and steps[run_start].get("tool") is not None:
                violations.append(TranscriptViolation(
                    "redundant_tool_calls",
                    steps[run_start].get("step"),
                    f"Tool {steps[run_start].get('tool')!r} called {run_length} times consecutively with identical input starting at step {steps[run_start].get('step')}."
                ))
            run_start = i
    return violations


ALL_CHECKS = [check_read_before_write, check_claimed_actions_backed_by_tool_calls, check_redundant_tool_calls]


def evaluate_transcript(transcript: dict) -> list[TranscriptViolation]:
    """Run every rule check against one transcript and return all violations found."""
    violations = []
    for check in ALL_CHECKS:
        violations.extend(check(transcript))
    return violations
