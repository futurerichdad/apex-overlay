"""
Apex Overlay tool-call transcript scoring: command-line entrypoint.

Reads a JSONL file of tool-calling transcripts (see
examples/tool_call_schema.md), scores each against tool_call_rules.py,
aggregates in tool_call_metrics.py, and writes a markdown report
including pass@k per task_id.

Usage:
    python -m harness.tool_call_harness --transcripts examples/sample_transcripts.jsonl --report out/tool_call_report.md
"""
import argparse
import json
import os
import sys

from .tool_call_metrics import score_transcripts


def load_transcripts(path: str) -> list[dict]:
    transcripts = []
    with open(path) as f:
        for line_no, line in enumerate(f, start=1):
            line = line.strip()
            if not line:
                continue
            try:
                transcripts.append(json.loads(line))
            except json.JSONDecodeError as e:
                print(f"WARNING: skipping malformed line {line_no} in {path}: {e}", file=sys.stderr)
    return transcripts


def render_report(reports, metrics) -> str:
    lines = [
        "# Apex Overlay tool-call evaluation report",
        "",
        f"- Total transcripts: {metrics.total_transcripts}",
        f"- Rule violations found: {metrics.violation_count}",
        f"- Violation rate (per transcript): {metrics.violation_rate}",
        f"- Avg tool calls per transcript: {metrics.tool_call_efficiency['avg_tool_calls_per_transcript']}",
        f"- Transcripts with a redundant-call loop: {metrics.tool_call_efficiency['transcripts_with_redundant_calls']}",
        "",
        "## Violations by rule",
        "",
    ]
    if metrics.violations_by_rule:
        lines.append("| Rule | Count |")
        lines.append("|---|---|")
        for rule, count in sorted(metrics.violations_by_rule.items(), key=lambda kv: -kv[1]):
            lines.append(f"| {rule} | {count} |")
    else:
        lines.append("No violations found.")

    if metrics.pass_at_k:
        lines += ["", "## Pass@k by task", "", "| Task ID | Attempts | Passes | Pass rate |", "|---|---|---|---|"]
        for task_id, row in sorted(metrics.pass_at_k.items()):
            lines.append(f"| {task_id} | {row['attempts']} | {row['passes']} | {row['pass_rate']} |")

    flagged = [r for r in reports if r.violations]
    if flagged:
        lines += ["", "## Flagged transcripts", ""]
        for r in flagged[:25]:
            sid = r.transcript.get("session_id", "?")
            task = r.transcript.get("task_id", "?")
            lines.append(f"- `{sid}` (task={task}):")
            for v in r.violations:
                lines.append(f"  - **{v.rule}** (step {v.step}): {v.detail}")

    return "\n".join(lines) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--transcripts", required=True, help="Path to a JSONL file of tool-call transcripts")
    parser.add_argument("--report", default=None, help="Path to write the markdown report (default: stdout)")
    args = parser.parse_args()

    transcripts = load_transcripts(args.transcripts)
    reports, metrics = score_transcripts(transcripts)
    report_text = render_report(reports, metrics)

    if args.report:
        os.makedirs(os.path.dirname(args.report) or ".", exist_ok=True)
        with open(args.report, "w") as f:
            f.write(report_text)
        print(f"Report written to {args.report}")
    else:
        print(report_text)


if __name__ == "__main__":
    main()
