# apex-overlay

**An evaluation harness for multi-agent decision systems. Scores trading-signal scan records for rule violations and confidence calibration, and separately scores tool-calling agent transcripts (Claude Code-style) for hallucinated actions, unsafe edit ordering, and pass@k.**

[![tests](https://github.com/futurerichdad/apex-overlay/actions/workflows/tests.yml/badge.svg)](https://github.com/futurerichdad/apex-overlay/actions)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![Python 3.10+](https://img.shields.io/badge/python-3.10+-blue.svg)]()

## Why this exists

Multi-agent decision systems (several independent models or agents voting, then a gated final step acting on their agreement) are only as trustworthy as the guarantees enforced in code. A system can claim its agents converged and still be wrong: a target on the wrong side of price, a signal that fired despite a dissenting vote, a confidence score with no relationship to actual outcomes. Prompt instructions alone don't catch these. This harness does, by treating every scan as a data point and checking it against deterministic rules, independent of whichever model produced it.

Built after implementing exactly this problem in a live system: a real multi-agent trading-signal engine (four independent agents voting on trend, pattern, liquidity bias, and volume delta, gated by a final agent that only fires on full agreement). This harness formalizes the guardrails that system needed into a standalone, reusable tool that scores any system exporting the same shape of decision log.

## What it checks

| Check | Catches |
|---|---|
| `target_wrong_side` | A LONG signal with a target below price, or a SHORT signal with a target above price |
| `stop_wrong_side` | A LONG signal with a stop above price, or a SHORT signal with a stop below price |
| `hallucinated_convergence` | A LONG/SHORT signal firing despite one or more agent votes disagreeing with that direction |
| `convergence_unverifiable` | A LONG/SHORT signal with no agent votes recorded to check convergence against |
| `confidence_out_of_bounds` / `confidence_missing` | A confidence score outside [0, 100] or not numeric |

Plus, wherever outcomes are known: a **confidence calibration table**, bucketing scans by stated confidence and reporting actual win rate per bucket, so you can see whether "90% confidence" scans actually win 90% of the time.

## Data

The harness scores JSONL transcripts, one scan record per line. See [`examples/schema.md`](examples/schema.md) for the full field reference. `data/generate_sample_scans.py` produces a synthetic demo dataset with a deliberate minority of injected violations (inverted targets, hallucinated convergence) so the harness has real problems to find; it's demo/test data, not a claim about any production system's actual violation rate. Point the harness at a real exported transcript log in the same shape to evaluate a real system.

## Quickstart

```bash
git clone https://github.com/futurerichdad/apex-overlay.git
cd apex-overlay
pip install -r requirements.txt

# Generate a synthetic demo dataset (500 scans, ~7% injected violations)
python data/generate_sample_scans.py --out examples/sample_scans.jsonl --count 500

# Run the test suite
pytest tests/ -v

# Score the dataset and write a report
python -m harness.harness --scans examples/sample_scans.jsonl --report out/report.md
```

## Example output

```
Total scans: 500
Signal scans (LONG/SHORT): 226
Rule violations found: 66
Violation rate (per signal scan): 0.292
Convergence rate (signals with no hallucinated convergence): 0.8628
```

| Confidence bucket | n | Actual win rate |
|---|---|---|
| 60-79 | 108 | 0.361 |
| 80-99 | 118 | 0.475 |

*(From the included synthetic demo dataset, regenerate with the command above for fresh numbers; a real system's numbers will differ.)*

## Architecture

```
scan_records.jsonl (one decision cycle per line)
        |
        v
harness/rules.py        --  per-scan rule checks (deterministic, no model calls)
        |
        v
harness/metrics.py       --  aggregation: violation rate, convergence rate, calibration
        |
        v
harness/harness.py (CLI) --  loads scans, scores batch, renders markdown report
```

## Design philosophy

- **Rules are code, not prompts.** Every check in `rules.py` is a plain Python function operating on the recorded output. Nothing here trusts a model's self-report of whether it followed its own instructions.
- **Missing data is not a violation.** A scan with no target because the system couldn't identify one passes; a scan with an invalid target does not. The harness distinguishes "the system didn't know" from "the system was wrong."
- **Calibration is separate from correctness.** A scan can be rule-compliant (valid target/stop, real convergence) and still be part of a badly calibrated confidence score. Both are tracked, neither substitutes for the other.
- **Schema-first, not implementation-specific.** The harness scores any JSONL in the documented shape; it has no dependency on any specific agent framework or model provider.

## Testing

```bash
pytest tests/ -v
```

22 tests across three files: `test_rules.py` (each rule check in isolation, including missing-data passthrough), `test_metrics.py` (aggregation and calibration bucketing), and `test_harness_cli.py` (malformed-line handling and a full subprocess run of the CLI).

## Two scoring domains

This harness now covers two independent transcript shapes, sharing the same design (deterministic rule checks, then batch aggregation, then a markdown report):

| Domain | Rules module | CLI | Schema |
|---|---|---|---|
| Trading-signal scan records | `harness/rules.py` | `python -m harness.harness` | [`examples/schema.md`](examples/schema.md) |
| Tool-calling agent transcripts (e.g. Claude Code) | `harness/tool_call_rules.py` | `python -m harness.tool_call_harness` | [`examples/tool_call_schema.md`](examples/tool_call_schema.md) |

The tool-call domain checks: `edited_without_reading` (a file modified with no prior Read in the transcript), `hallucinated_write_claim` / `hallucinated_read_claim` / `hallucinated_test_claim` (the model's own text claims an action with no corresponding tool call to back it up), and `redundant_tool_calls` (the same tool called three or more times consecutively with identical input, a stuck-loop signal). It also computes **pass@k per task_id**, the standard SWE-bench-style metric for success rate across repeated attempts at the same task.

```bash
python data/generate_sample_transcripts.py --out examples/sample_transcripts.jsonl --count 200
python -m harness.tool_call_harness --transcripts examples/sample_transcripts.jsonl --report out/tool_call_report.md
```

## Roadmap

- [ ] Streaming mode for scoring a live JSONL log as it grows, instead of a static file
- [ ] MCP server exposing this scoring as callable tools for Claude Code / Claude Desktop

## About

Built by Ben, 9+ years of enterprise platform and fleet telemetry engineering (AT&T), now building agentic AI tooling. Anthropic Certified: Building with Claude API, Model Context Protocol. See also: [fleet-data-mcp](https://github.com/futurerichdad/fleet-data-mcp) (an MCP server exposing fleet telemetry to Claude Code).

## License

MIT. See [LICENSE](LICENSE).
