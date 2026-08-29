"""Unit tests for harness/metrics.py."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from harness.metrics import score_batch, compute_calibration


def bullish_votes():
    return {"trend": "BULLISH", "pattern": "BULLISH", "bias": "BULLISH", "volume_delta": "BULLISH"}


def test_score_batch_empty_input():
    reports, metrics = score_batch([])
    assert metrics.total_scans == 0
    assert metrics.signal_scans == 0
    assert metrics.violation_rate == 0.0
    assert metrics.convergence_rate == 1.0


def test_score_batch_all_clean():
    scans = [
        {"signal": "LONG", "confidence": 80, "price_level": 100.0, "suggested_stop": 95.0,
         "suggested_target": 110.0, "agent_votes": bullish_votes()}
        for _ in range(5)
    ]
    reports, metrics = score_batch(scans)
    assert metrics.violation_count == 0
    assert metrics.violation_rate == 0.0
    assert metrics.convergence_rate == 1.0


def test_score_batch_counts_violations_by_rule():
    bad_scan = {"signal": "LONG", "confidence": 80, "price_level": 100.0, "suggested_stop": 95.0,
                "suggested_target": 90.0, "agent_votes": bullish_votes()}  # inverted target
    good_scan = {"signal": "LONG", "confidence": 80, "price_level": 100.0, "suggested_stop": 95.0,
                 "suggested_target": 110.0, "agent_votes": bullish_votes()}
    reports, metrics = score_batch([bad_scan, good_scan])
    assert metrics.signal_scans == 2
    assert metrics.violations_by_rule.get("target_wrong_side") == 1
    assert metrics.violation_rate == 0.5


def test_watch_scans_excluded_from_signal_scans():
    watch_scan = {"signal": "WATCH", "confidence": 40, "price_level": 100.0,
                  "suggested_stop": "N/A", "suggested_target": "N/A", "agent_votes": {}}
    reports, metrics = score_batch([watch_scan])
    assert metrics.total_scans == 1
    assert metrics.signal_scans == 0
    assert metrics.violation_rate == 0.0


def test_compute_calibration_buckets_by_confidence():
    scans = [
        {"signal": "LONG", "confidence": 65, "outcome": "WIN"},
        {"signal": "LONG", "confidence": 70, "outcome": "LOSS"},
        {"signal": "SHORT", "confidence": 85, "outcome": "WIN"},
        {"signal": "SHORT", "confidence": 90, "outcome": "WIN"},
    ]
    calibration = compute_calibration(scans, bucket_size=20)
    buckets = {row["confidence_bucket"]: row for row in calibration}
    assert buckets["60-79"]["n"] == 2
    assert buckets["60-79"]["actual_win_rate"] == 0.5
    assert buckets["80-99"]["n"] == 2
    assert buckets["80-99"]["actual_win_rate"] == 1.0


def test_compute_calibration_excludes_scans_without_outcome():
    scans = [{"signal": "LONG", "confidence": 80, "outcome": None}]
    assert compute_calibration(scans) == []


def test_compute_calibration_excludes_watch_scans():
    scans = [{"signal": "WATCH", "confidence": 80, "outcome": "WIN"}]
    assert compute_calibration(scans) == []
