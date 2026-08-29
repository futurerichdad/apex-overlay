"""
Aggregate metrics computed across a batch of scored scan records.

Takes the per-scan rule violations from rules.py and turns them into the
numbers that actually matter for judging a decision system over time:
how often it breaks its own rules, how often its agents actually agree
before it acts, and -- when outcomes are available -- whether its stated
confidence tracks reality or is just noise.
"""
from collections import defaultdict
from dataclasses import dataclass, field

from .rules import evaluate_scan


@dataclass
class ScanReport:
    scan: dict
    violations: list


@dataclass
class BatchMetrics:
    total_scans: int
    signal_scans: int  # scans where signal was LONG or SHORT
    violation_count: int
    violation_rate: float  # violations / signal_scans
    violations_by_rule: dict
    convergence_rate: float  # fraction of signal_scans with zero hallucinated_convergence violations
    calibration: list = field(default_factory=list)  # only populated if outcomes present


def score_batch(scans: list[dict]) -> tuple[list[ScanReport], BatchMetrics]:
    reports = [ScanReport(scan=s, violations=evaluate_scan(s)) for s in scans]

    signal_reports = [r for r in reports if r.scan.get("signal") in ("LONG", "SHORT")]
    violations_by_rule = defaultdict(int)
    for r in reports:
        for v in r.violations:
            violations_by_rule[v.rule] += 1

    total_violations = sum(len(r.violations) for r in reports)
    n_signals = len(signal_reports)

    hallucinated_convergence_scans = sum(
        1 for r in signal_reports if any(v.rule == "hallucinated_convergence" for v in r.violations)
    )
    convergence_rate = (
        1.0 - (hallucinated_convergence_scans / n_signals) if n_signals else 1.0
    )

    calibration = compute_calibration(scans)

    metrics = BatchMetrics(
        total_scans=len(scans),
        signal_scans=n_signals,
        violation_count=total_violations,
        violation_rate=round(total_violations / n_signals, 4) if n_signals else 0.0,
        violations_by_rule=dict(violations_by_rule),
        convergence_rate=round(convergence_rate, 4),
        calibration=calibration,
    )
    return reports, metrics


def compute_calibration(scans: list[dict], bucket_size: int = 20) -> list[dict]:
    """
    Buckets scans with a recorded outcome ("WIN"/"LOSS") by confidence and
    reports actual win rate per bucket. A well-calibrated system's actual
    win rate in a bucket should track its stated confidence; a system that
    says "90% confidence" but wins 40% of those trades is miscalibrated,
    independent of whether any single scan violated a rule.

    Scans without an "outcome" field are excluded -- calibration can only
    be measured where ground truth exists.
    """
    outcomes = [s for s in scans if s.get("outcome") in ("WIN", "LOSS") and s.get("signal") in ("LONG", "SHORT")]
    if not outcomes:
        return []

    buckets = defaultdict(list)
    for s in outcomes:
        conf = s.get("confidence", 0)
        try:
            conf = float(conf)
        except (TypeError, ValueError):
            continue
        bucket_start = int(conf // bucket_size) * bucket_size
        buckets[bucket_start].append(s["outcome"] == "WIN")

    result = []
    for bucket_start in sorted(buckets):
        wins = buckets[bucket_start]
        result.append({
            "confidence_bucket": f"{bucket_start}-{bucket_start + bucket_size - 1}",
            "n": len(wins),
            "actual_win_rate": round(sum(wins) / len(wins), 3),
        })
    return result
