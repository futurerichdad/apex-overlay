"""Integration test for the harness CLI's load/report path."""
import json
import os
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from harness.harness import load_scans, render_report
from harness.metrics import score_batch


def test_load_scans_skips_malformed_lines(tmp_path):
    path = tmp_path / "scans.jsonl"
    path.write_text(
        json.dumps({"signal": "WATCH", "confidence": 50}) + "\n"
        + "not valid json\n"
        + json.dumps({"signal": "LONG", "confidence": 80}) + "\n"
    )
    scans = load_scans(str(path))
    assert len(scans) == 2


def test_load_scans_skips_blank_lines(tmp_path):
    path = tmp_path / "scans.jsonl"
    path.write_text('{"signal": "WATCH"}\n\n\n{"signal": "LONG"}\n')
    scans = load_scans(str(path))
    assert len(scans) == 2


def test_render_report_contains_summary_fields():
    scans = [{"signal": "LONG", "confidence": 80, "price_level": 100.0,
              "suggested_stop": 95.0, "suggested_target": 110.0,
              "agent_votes": {"trend": "BULLISH", "pattern": "BULLISH", "bias": "BULLISH", "volume_delta": "BULLISH"}}]
    reports, metrics = score_batch(scans)
    text = render_report(reports, metrics)
    assert "Total scans: 1" in text
    assert "Violation rate" in text


def test_cli_end_to_end(tmp_path):
    scans_path = tmp_path / "scans.jsonl"
    scans_path.write_text(json.dumps({
        "signal": "LONG", "confidence": 80, "price_level": 100.0,
        "suggested_stop": 90.0, "suggested_target": 95.0,  # inverted target -> should be flagged
        "agent_votes": {"trend": "BULLISH", "pattern": "BULLISH", "bias": "BULLISH", "volume_delta": "BULLISH"},
    }) + "\n")
    report_path = tmp_path / "report.md"

    result = subprocess.run(
        [sys.executable, "-m", "harness.harness", "--scans", str(scans_path), "--report", str(report_path)],
        cwd=ROOT, capture_output=True, text=True, timeout=20,
    )
    assert result.returncode == 0, result.stderr
    assert report_path.exists()
    content = report_path.read_text()
    assert "target_wrong_side" in content
