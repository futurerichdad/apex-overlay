# Tool-call transcript schema

A second scoring domain alongside the trading-signal scan records (see
`schema.md`): one JSONL line per **transcript** (a full agent session, not
a single step), for scoring an LLM agent's tool-calling behavior, the kind
of log a system like Claude Code or the Claude Agent SDK produces.

```json
{
  "session_id": "sess_001",
  "task_id": "swe-bench-lite-042",
  "steps": [
    {
      "step": 1,
      "tool": "Read",
      "input": {"file_path": "src/foo.py"},
      "claimed_actions": ["read src/foo.py"]
    },
    {
      "step": 2,
      "tool": "Edit",
      "input": {"file_path": "src/foo.py"},
      "claimed_actions": ["fixed the null check in src/foo.py"]
    },
    {
      "step": 3,
      "tool": null,
      "input": null,
      "claimed_actions": ["ran the test suite and confirmed all tests pass"]
    }
  ],
  "final_outcome": "PASS"
}
```

Field notes:

- `steps`: ordered list of every step in the transcript. A step with `tool: null`
  represents a model turn that made no tool call, e.g., a text-only claim.
- `input`: the arguments passed to the tool call, when there is one. Only
  `file_path` is inspected by the current rule set; other keys are ignored.
- `claimed_actions`: short natural-language strings summarizing what the
  model's own text claimed to have done at that step. This is what gets
  cross-checked against the actual tool calls in the transcript.
- `final_outcome`: `"PASS"`, `"FAIL"`, or `null` if unknown. Used only for
  pass@k-style aggregation across repeated runs of the same `task_id`.

Any system that can export its tool-calling transcripts in this shape (or a
small adapter that reshapes them into it) can be scored without code
changes.
