"""
Rule checks for one scan record from a multi-agent trading-signal system.

A "scan record" is the structured output of one decision cycle: a final
signal, a confidence score, price/stop/target levels, and the individual
votes of the agents that were supposed to converge before that signal was
allowed to fire. See examples/schema.md for the full field reference.

These checks are deliberately independent of any specific agent's
implementation. They express invariants the *system* should hold
regardless of which model produced a given scan: a LONG signal should
never carry a target below price, a converged direction should never
appear unless the agents that were supposed to gate it actually agreed,
and so on. Violating one of these is either a bug in the guardrail code
that produced the scan, or a hallucination that got past it.
"""
from dataclasses import dataclass
from typing import Optional


@dataclass
class RuleViolation:
    rule: str
    detail: str


def _as_float(value) -> Optional[float]:
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def check_target_stop_direction(scan: dict) -> list[RuleViolation]:
    """Target/stop must be on the correct side of price for the signal's direction."""
    violations = []
    signal = scan.get("signal")
    if signal not in ("LONG", "SHORT"):
        return violations

    price = _as_float(scan.get("price_level"))
    if price is None:
        return violations

    target = _as_float(scan.get("suggested_target"))
    stop = _as_float(scan.get("suggested_stop"))

    if target is not None:
        if signal == "LONG" and target <= price:
            violations.append(RuleViolation(
                "target_wrong_side",
                f"LONG target {target} is not above price {price}."
            ))
        if signal == "SHORT" and target >= price:
            violations.append(RuleViolation(
                "target_wrong_side",
                f"SHORT target {target} is not below price {price}."
            ))

    if stop is not None:
        if signal == "LONG" and stop >= price:
            violations.append(RuleViolation(
                "stop_wrong_side",
                f"LONG stop {stop} is not below price {price}."
            ))
        if signal == "SHORT" and stop <= price:
            violations.append(RuleViolation(
                "stop_wrong_side",
                f"SHORT stop {stop} is not above price {price}."
            ))

    return violations


def check_convergence_consistency(scan: dict) -> list[RuleViolation]:
    """
    A LONG/SHORT signal should only appear when every agent vote in
    agent_votes agrees with that direction. A signal that fires without
    full agreement is a hallucinated convergence: the final decision
    claims a consensus the underlying votes don't support.
    """
    violations = []
    signal = scan.get("signal")
    if signal not in ("LONG", "SHORT"):
        return violations

    expected = "BULLISH" if signal == "LONG" else "BEARISH"
    votes = scan.get("agent_votes", {})

    if not votes:
        violations.append(RuleViolation(
            "convergence_unverifiable",
            f"Signal {signal} fired with no agent_votes recorded to verify convergence against."
        ))
        return violations

    for agent_name, vote in votes.items():
        if vote != expected:
            violations.append(RuleViolation(
                "hallucinated_convergence",
                f"Signal {signal} fired but agent '{agent_name}' voted {vote} (expected {expected})."
            ))

    return violations


def check_confidence_bounds(scan: dict) -> list[RuleViolation]:
    """Confidence must be a number in [0, 100]."""
    violations = []
    confidence = scan.get("confidence")
    value = _as_float(confidence)
    if value is None:
        violations.append(RuleViolation("confidence_missing", f"confidence field is not numeric: {confidence!r}"))
    elif not (0 <= value <= 100):
        violations.append(RuleViolation("confidence_out_of_bounds", f"confidence {value} is outside [0, 100]."))
    return violations


ALL_CHECKS = [check_target_stop_direction, check_convergence_consistency, check_confidence_bounds]


def evaluate_scan(scan: dict) -> list[RuleViolation]:
    """Run every rule check against one scan record and return all violations found."""
    violations = []
    for check in ALL_CHECKS:
        violations.extend(check(scan))
    return violations
