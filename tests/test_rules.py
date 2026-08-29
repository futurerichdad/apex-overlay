"""Unit tests for harness/rules.py."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from harness.rules import evaluate_scan


def clean_long(**overrides):
    scan = {
        "signal": "LONG",
        "confidence": 80,
        "price_level": 100.0,
        "suggested_stop": 95.0,
        "suggested_target": 110.0,
        "agent_votes": {"trend": "BULLISH", "pattern": "BULLISH", "bias": "BULLISH", "volume_delta": "BULLISH"},
    }
    scan.update(overrides)
    return scan


def test_clean_long_has_no_violations():
    assert evaluate_scan(clean_long()) == []


def test_watch_signal_is_never_checked_for_direction():
    scan = clean_long(signal="WATCH", suggested_target=50.0)  # would be wrong-side if checked
    violations = evaluate_scan(scan)
    assert not any(v.rule == "target_wrong_side" for v in violations)


def test_inverted_long_target_flagged():
    scan = clean_long(suggested_target=90.0)  # below price on a LONG
    violations = evaluate_scan(scan)
    assert any(v.rule == "target_wrong_side" for v in violations)


def test_inverted_long_stop_flagged():
    scan = clean_long(suggested_stop=105.0)  # above price on a LONG
    violations = evaluate_scan(scan)
    assert any(v.rule == "stop_wrong_side" for v in violations)


def test_inverted_short_levels_flagged():
    scan = clean_long(signal="SHORT", suggested_stop=90.0, suggested_target=110.0,
                       agent_votes={"trend": "BEARISH", "pattern": "BEARISH", "bias": "BEARISH", "volume_delta": "BEARISH"})
    violations = evaluate_scan(scan)
    rules = {v.rule for v in violations}
    assert "target_wrong_side" in rules
    assert "stop_wrong_side" in rules


def test_hallucinated_convergence_flagged():
    scan = clean_long(agent_votes={"trend": "BULLISH", "pattern": "BEARISH", "bias": "BULLISH", "volume_delta": "BULLISH"})
    violations = evaluate_scan(scan)
    assert any(v.rule == "hallucinated_convergence" for v in violations)


def test_signal_with_no_agent_votes_flagged_unverifiable():
    scan = clean_long(agent_votes={})
    violations = evaluate_scan(scan)
    assert any(v.rule == "convergence_unverifiable" for v in violations)


def test_confidence_out_of_bounds_flagged():
    scan = clean_long(confidence=150)
    violations = evaluate_scan(scan)
    assert any(v.rule == "confidence_out_of_bounds" for v in violations)


def test_confidence_non_numeric_flagged():
    scan = clean_long(confidence="high")
    violations = evaluate_scan(scan)
    assert any(v.rule == "confidence_missing" for v in violations)


def test_missing_price_level_skips_direction_checks():
    scan = clean_long(price_level=None)
    violations = evaluate_scan(scan)
    assert not any(v.rule in ("target_wrong_side", "stop_wrong_side") for v in violations)


def test_na_target_does_not_raise():
    scan = clean_long(suggested_target="N/A", suggested_stop="N/A")
    violations = evaluate_scan(scan)
    assert not any(v.rule in ("target_wrong_side", "stop_wrong_side") for v in violations)
