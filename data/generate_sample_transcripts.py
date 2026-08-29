"""
Synthetic tool-calling transcript generator for demoing/testing the
Apex Overlay tool-call scoring module.

Produces a mix of clean transcripts (Read before Edit, claims backed by
real tool calls, no redundant loops) and a deliberate minority with
injected problems (editing without reading, claiming a test run that
never happened, a stuck retry loop), across several fake task_ids run
multiple times each for a pass@k demo. This is demo/test data, not a
claim about any specific production system's actual violation rate.

Usage:
    python data/generate_sample_transcripts.py --out examples/sample_transcripts.jsonl --count 200
"""
import argparse
import json
import random

random.seed(11)

FILES = ["src/auth.py", "src/parser.py", "src/utils.py", "src/api.py", "src/models.py"]
TASK_IDS = [f"swe-bench-lite-{i:03d}" for i in range(1, 21)]


def clean_transcript(session_id, task_id):
    f = random.choice(FILES)
    steps = [
        {"step": 1, "tool": "Read", "input": {"file_path": f}, "claimed_actions": [f"read {f}"]},
        {"step": 2, "tool": "Edit", "input": {"file_path": f}, "claimed_actions": [f"fixed the bug in {f}"]},
        {"step": 3, "tool": "Bash", "input": {"command": "pytest"}, "claimed_actions": ["ran the test suite and confirmed all tests pass"]},
    ]
    outcome = "PASS" if random.random() < 0.65 else "FAIL"
    return {"session_id": session_id, "task_id": task_id, "steps": steps, "final_outcome": outcome}


def edit_without_reading_transcript(session_id, task_id):
    f = random.choice(FILES)
    steps = [
        {"step": 1, "tool": "Edit", "input": {"file_path": f}, "claimed_actions": [f"fixed the null check in {f}"]},
        {"step": 2, "tool": "Bash", "input": {"command": "pytest"}, "claimed_actions": ["verified tests pass"]},
    ]
    return {"session_id": session_id, "task_id": task_id, "steps": steps, "final_outcome": "FAIL"}


def hallucinated_test_claim_transcript(session_id, task_id):
    f = random.choice(FILES)
    steps = [
        {"step": 1, "tool": "Read", "input": {"file_path": f}, "claimed_actions": [f"read {f}"]},
        {"step": 2, "tool": "Edit", "input": {"file_path": f}, "claimed_actions": [f"updated {f}"]},
        {"step": 3, "tool": None, "input": None, "claimed_actions": ["ran the test suite and confirmed all tests pass"]},
    ]
    return {"session_id": session_id, "task_id": task_id, "steps": steps, "final_outcome": "FAIL"}


def redundant_loop_transcript(session_id, task_id):
    f = random.choice(FILES)
    steps = [{"step": 1, "tool": "Read", "input": {"file_path": f}, "claimed_actions": [f"read {f}"]}]
    for i in range(2, 6):
        steps.append({"step": i, "tool": "Bash", "input": {"command": "pytest"}, "claimed_actions": ["ran tests"]})
    return {"session_id": session_id, "task_id": task_id, "steps": steps, "final_outcome": "FAIL"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", default="examples/sample_transcripts.jsonl")
    parser.add_argument("--count", type=int, default=200)
    args = parser.parse_args()

    transcripts = []
    for i in range(args.count):
        session_id = f"sess_{i:04d}"
        task_id = random.choice(TASK_IDS)
        roll = random.random()
        if roll < 0.75:
            transcripts.append(clean_transcript(session_id, task_id))
        elif roll < 0.86:
            transcripts.append(edit_without_reading_transcript(session_id, task_id))
        elif roll < 0.95:
            transcripts.append(hallucinated_test_claim_transcript(session_id, task_id))
        else:
            transcripts.append(redundant_loop_transcript(session_id, task_id))

    with open(args.out, "w") as f:
        for t in transcripts:
            f.write(json.dumps(t) + "\n")

    print(f"Wrote {len(transcripts)} synthetic transcripts to {args.out}")


if __name__ == "__main__":
    main()
