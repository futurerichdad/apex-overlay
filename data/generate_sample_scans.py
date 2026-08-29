"""
Synthetic scan-record generator for demoing/testing the Apex Overlay harness.

Produces a mix of clean converged scans, WATCH scans, and a deliberate
minority of scans with injected rule violations (inverted target/stop,
hallucinated convergence, out-of-bounds confidence) so the harness has
real problems to find. This is demo/test data, not a claim about any
specific production system's actual violation rate.

Usage:
    python data/generate_sample_scans.py --out examples/sample_scans.jsonl --count 500
"""
import argparse
import json
import random
from datetime import datetime, timedelta

random.seed(7)


def make_clean_scan(ts, direction, price, confidence, outcome):
    vote = "BULLISH" if direction == "LONG" else "BEARISH"
    if direction == "LONG":
        target = round(price + random.uniform(3, 15), 2)
        stop = round(price - random.uniform(2, 8), 2)
    else:
        target = round(price - random.uniform(3, 15), 2)
        stop = round(price + random.uniform(2, 8), 2)
    return {
        "timestamp": ts.isoformat(),
        "signal": direction,
        "confidence": confidence,
        "price_level": price,
        "suggested_stop": stop,
        "suggested_target": target,
        "agent_votes": {"trend": vote, "pattern": vote, "bias": vote, "volume_delta": vote},
        "outcome": outcome,
    }


def make_watch_scan(ts, price):
    votes = random.choice([
        {"trend": "BULLISH", "pattern": "BEARISH", "bias": "BULLISH", "volume_delta": "NEUTRAL"},
        {"trend": "NEUTRAL", "pattern": "NEUTRAL", "bias": "NEUTRAL", "volume_delta": "NEUTRAL"},
    ])
    return {
        "timestamp": ts.isoformat(),
        "signal": "WATCH",
        "confidence": random.randint(20, 60),
        "price_level": price,
        "suggested_stop": "N/A",
        "suggested_target": "N/A",
        "agent_votes": votes,
        "outcome": None,
    }


def make_inverted_target_scan(ts, direction, price, confidence):
    """Injected bug: target on the wrong side of price."""
    vote = "BULLISH" if direction == "LONG" else "BEARISH"
    wrong_target = round(price - 5, 2) if direction == "LONG" else round(price + 5, 2)
    stop = round(price - 3, 2) if direction == "LONG" else round(price + 3, 2)
    return {
        "timestamp": ts.isoformat(),
        "signal": direction,
        "confidence": confidence,
        "price_level": price,
        "suggested_stop": stop,
        "suggested_target": wrong_target,
        "agent_votes": {"trend": vote, "pattern": vote, "bias": vote, "volume_delta": vote},
        "outcome": "LOSS",
    }


def make_hallucinated_convergence_scan(ts, direction, price, confidence):
    """Injected bug: signal fires despite one dissenting agent vote."""
    vote = "BULLISH" if direction == "LONG" else "BEARISH"
    dissent = "BEARISH" if direction == "LONG" else "BULLISH"
    target = round(price + 10, 2) if direction == "LONG" else round(price - 10, 2)
    stop = round(price - 5, 2) if direction == "LONG" else round(price + 5, 2)
    return {
        "timestamp": ts.isoformat(),
        "signal": direction,
        "confidence": confidence,
        "price_level": price,
        "suggested_stop": stop,
        "suggested_target": target,
        "agent_votes": {"trend": vote, "pattern": dissent, "bias": vote, "volume_delta": vote},
        "outcome": "LOSS",
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", default="examples/sample_scans.jsonl")
    parser.add_argument("--count", type=int, default=500)
    args = parser.parse_args()

    scans = []
    ts = datetime(2026, 8, 1, 4, 0, 0)
    price = 6600.0

    for i in range(args.count):
        ts += timedelta(seconds=30)
        price += random.uniform(-2, 2)
        roll = random.random()

        if roll < 0.55:
            scans.append(make_watch_scan(ts, round(price, 2)))
        elif roll < 0.85:
            direction = random.choice(["LONG", "SHORT"])
            confidence = random.randint(65, 98)
            outcome = "WIN" if random.random() < (confidence / 130) else "LOSS"
            scans.append(make_clean_scan(ts, direction, round(price, 2), confidence, outcome))
        elif roll < 0.93:
            direction = random.choice(["LONG", "SHORT"])
            scans.append(make_inverted_target_scan(ts, direction, round(price, 2), random.randint(60, 90)))
        else:
            direction = random.choice(["LONG", "SHORT"])
            scans.append(make_hallucinated_convergence_scan(ts, direction, round(price, 2), random.randint(60, 90)))

    with open(args.out, "w") as f:
        for scan in scans:
            f.write(json.dumps(scan) + "\n")

    print(f"Wrote {len(scans)} synthetic scan records to {args.out}")


if __name__ == "__main__":
    main()
