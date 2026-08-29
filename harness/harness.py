"""
Apex Overlay: command-line entrypoint.

Reads a JSONL file of scan records (one decision-cycle output per line,
see examples/schema.md), scores every scan against the rule set in
rules.py, aggregates the results in metrics.py, and writes a markdown
report.

Usage:
    python -m harness.harness --scans examples/sample_scans.jsonl --report out/report.md
"""
import argparse
import json
import sys

from .metrics import score_batch


def load_scans(path: str) -> list[dict]:
    scans = []
    with open(path) as f:
        for line_no, line in enumerate(f, start=1):
            line = line.strip()
            if not line:
                continue
            try:
                scans.append(json.loads(line))
            except json.JSONDecodeError as e:
                print(f"WARNING: skipping malformed line {line_no} in {path}: {e}", file=sys.stderr)
    return scans


def render_report(reports, metrics) -> str:
    lines = [
        "# Apex Overlay evaluation report",
        "",
        f"- Total scans: {metrics.total_scans}",
        f"- Signal scans (LONG/SHORT): {metrics.signal_scans}",
        f"- Rule violations found: {metrics.violation_count}",
        f"- Violation rate (per signal scan): {metrics.violation_rate}",
        f"- Convergence rate (signals with no hallucinated convergence): {metrics.convergence_rate}",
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

    if metrics.calibration:
        lines += ["", "## Confidence calibration", "", "| Confidence bucket | n | Actual win rate |", "|---|---|---|"]
        for row in metrics.calibration:
            lines.append(f"| {row['confidence_bucket']} | {row['n']} | {row['actual_win_rate']} |")

    flagged = [r for r in reports if r.violations]
    if flagged:
        lines += ["", "## Flagged scans", ""]
        for r in flagged[:25]:
            ts = r.scan.get("timestamp", "?")
            signal = r.scan.get("signal", "?")
            lines.append(f"- `{ts}` signal={signal}:")
            for v in r.violations:
                lines.append(f"  - **{v.rule}**: {v.detail}")

    return "\n".join(lines) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scans", required=True, help="Path to a JSONL file of scan records")
    parser.add_argument("--report", default=None, help="Path to write the markdown report (default: stdout)")
    args = parser.parse_args()

    scans = load_scans(args.scans)
    reports, metrics = score_batch(scans)
    report_text = render_report(reports, metrics)

    if args.report:
        import os
        os.makedirs(os.path.dirname(args.report) or ".", exist_ok=True)
        with open(args.report, "w") as f:
            f.write(report_text)
        print(f"Report written to {args.report}")
    else:
        print(report_text)


if __name__ == "__main__":
    main()
