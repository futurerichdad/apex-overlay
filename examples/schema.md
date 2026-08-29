# Scan record schema

Apex Overlay scores JSONL files where each line is one "scan record": the
structured output of one decision cycle from a multi-agent signal system
(trend/pattern/bias/volume-delta agents voting, then a gated final agent
setting concrete levels once they converge). This shape is generic to any
system with that structure, not tied to a specific product.

```json
{
  "timestamp": "2026-08-29T14:32:10",
  "signal": "LONG",
  "confidence": 82,
  "price_level": 6645.0,
  "suggested_stop": 6640.0,
  "suggested_target": 6660.0,
  "agent_votes": {
    "trend": "BULLISH",
    "pattern": "BULLISH",
    "bias": "BULLISH",
    "volume_delta": "BULLISH"
  },
  "outcome": "WIN"
}
```

Field notes:

- `signal`: `"LONG"`, `"SHORT"`, or `"WATCH"`. Only `LONG`/`SHORT` scans are checked
  for target/stop direction and convergence consistency.
- `confidence`: 0-100. Checked for type and bounds.
- `price_level`, `suggested_stop`, `suggested_target`: numeric, or `"N/A"`/`null`
  when the system couldn't identify a level. Missing values are treated as
  "nothing to validate," not as violations.
- `agent_votes`: a mapping of agent name to `"BULLISH"`, `"BEARISH"`, or `"NEUTRAL"`.
  A `LONG`/`SHORT` signal is checked against these votes: every vote must agree
  with the signal's direction, or it's flagged as a hallucinated convergence.
- `outcome` (optional): `"WIN"` or `"LOSS"`, if known. Only used for the
  confidence calibration report; scans without it are excluded from calibration
  but still checked for rule violations.

Any system that can export its decision logs in this shape (or a small adapter
that reshapes them into it) can be scored by this harness without code
changes.
