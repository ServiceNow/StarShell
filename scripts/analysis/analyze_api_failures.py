"""Analyze API call failure rates in evaluation traces.

For each task trace, identifies curl/API calls and classifies their outputs
as success or failure. Reports overall failure rates and compares failure
rates between successful (reward=1) and unsuccessful (reward=0) tasks.

Usage:
    python scripts/analyze_api_failures.py results/20260227_023710_bash_us-anthropic-claude-sonnet-4-6_servicenow_all
"""

import argparse
import json
import os
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

import pandas as pd


# ---------------------------------------------------------------------------
# Classification
# ---------------------------------------------------------------------------

def classify_curl_output(output: str) -> str:
    """Classify a curl command's output into a failure category or 'success'.

    Categories:
      - success:            valid JSON response with results or expected data
      - api_error:          JSON with {"error": ..., "status": "failure"}
      - curl_error:         curl itself failed (connection, syntax, no URL, etc.)
      - shell_error:        shell syntax errors (/bin/sh: ...)
      - python_error:       Python traceback (agent piped through python)
      - empty_response:     empty or {} response
      - html_redirect:      got HTML instead of JSON (auth redirect)
      - non_json_success:   non-JSON output that doesn't look like an error
    """
    stripped = output.strip()
    lower = stripped.lower()

    # Empty or no output
    if stripped in ("", "{}"):
        return "empty_response"
    if stripped == "[no output]":
        return "empty_response"
    if stripped.startswith("[exit code"):
        return "shell_error"
    if stripped.startswith("[error] Command timed out"):
        return "timeout"

    # curl-level errors
    if "curl: (" in output:
        return "curl_error"

    # Shell errors
    if "/bin/sh:" in output and ("not found" in lower or "syntax error" in lower):
        return "shell_error"

    # Python tracebacks
    if "Traceback (most recent call last):" in output:
        return "python_error"

    # HTML redirect (auth failure)
    if stripped.startswith("<!DOCTYPE") or stripped.startswith("<html"):
        return "html_redirect"

    # JSON responses
    if stripped.startswith("{") or stripped.startswith("["):
        try:
            data = json.loads(stripped)
        except json.JSONDecodeError:
            # Truncated JSON from output truncation — classify based on content
            if "[OUTPUT TRUNCATED" in output:
                return "success_truncated"
            if '"result"' in stripped[:200]:
                return "success_truncated"
            if '"error"' in lower:
                return "api_error"
            # Multiple JSON objects concatenated (e.g. jq output) — not an error
            if '"element"' in stripped or '"result"' in stripped:
                return "success"
            return "json_parse_error"

        # Check for API error responses
        if isinstance(data, dict):
            if "error" in data and ("status" in data or "message" in data.get("error", {})):
                return "api_error"
            if data.get("status") == "failure":
                return "api_error"

        return "success"

    # Non-JSON output — could be piped through jq/awk/python
    # Check for error indicators
    if any(x in lower for x in ["error:", "failed", "permission denied"]):
        return "shell_error"

    return "non_json_success"


def is_curl_command(command: str) -> bool:
    """Check if a terminal command involves curl."""
    return "curl" in command


def is_failure(category: str) -> bool:
    """Whether a classification category counts as a failure."""
    return category in (
        "api_error", "curl_error", "shell_error", "python_error",
        "empty_response", "html_redirect", "json_parse_error", "timeout",
    )


# ---------------------------------------------------------------------------
# Trace analysis
# ---------------------------------------------------------------------------

@dataclass
class TaskStats:
    task_id: str
    score: int
    total_curl_calls: int = 0
    failed_curl_calls: int = 0
    category_counts: Counter = field(default_factory=Counter)


def analyze_trace(trace: list) -> list[tuple[str, str]]:
    """Extract (command, category) pairs for all curl calls in a trace."""
    results = []
    for i, entry in enumerate(trace):
        if entry.get("type") != "function_call":
            continue
        args = entry.get("arguments", "")
        if isinstance(args, str):
            try:
                args = json.loads(args)
            except (json.JSONDecodeError, TypeError):
                continue
        command = args.get("command", "")
        if not is_curl_command(command):
            continue

        # Find the corresponding output
        output = ""
        for j in range(i + 1, len(trace)):
            if trace[j].get("type") == "function_call_output":
                output = trace[j].get("output", "")
                break

        category = classify_curl_output(output)
        results.append((command, category))

    return results


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main():
    parser = argparse.ArgumentParser(description="Analyze API call failures in traces")
    parser.add_argument("run_dir", help="Path to result directory")
    args = parser.parse_args()

    run_path = Path(args.run_dir)
    csv_path = run_path / "task_order.csv"
    if not csv_path.exists():
        parser.error(f"No task_order.csv in {run_path}")

    df = pd.read_csv(csv_path)
    scores = dict(zip(df["task_id"], df["score"]))

    # Analyze each task
    task_stats: list[TaskStats] = []
    global_categories = Counter()

    for task_id, score in scores.items():
        trace_path = run_path / task_id / "trace.json"
        if not trace_path.exists():
            continue

        with open(trace_path) as f:
            trace = json.load(f)

        call_results = analyze_trace(trace)
        stats = TaskStats(task_id=task_id, score=score)
        for _cmd, category in call_results:
            stats.total_curl_calls += 1
            stats.category_counts[category] += 1
            global_categories[category] += 1
            if is_failure(category):
                stats.failed_curl_calls += 1

        task_stats.append(stats)

    # --- Report ---
    total_calls = sum(s.total_curl_calls for s in task_stats)
    total_failures = sum(s.failed_curl_calls for s in task_stats)
    tasks_with_failures = sum(1 for s in task_stats if s.failed_curl_calls > 0)
    total_tasks = len(task_stats)

    print("=" * 60)
    print("API CALL FAILURE ANALYSIS")
    print(f"Run: {run_path.name}")
    print("=" * 60)

    print(f"\n--- Overall ---")
    print(f"Total curl calls:       {total_calls}")
    print(f"Failed curl calls:      {total_failures} ({total_failures/total_calls*100:.1f}%)")
    print(f"Traces with failures:   {tasks_with_failures}/{total_tasks} ({tasks_with_failures/total_tasks*100:.1f}%)")

    print(f"\n--- Category breakdown ---")
    for cat, count in global_categories.most_common():
        marker = " [FAIL]" if is_failure(cat) else ""
        print(f"  {cat:25s} {count:5d} ({count/total_calls*100:5.1f}%){marker}")

    # Split by reward
    success_tasks = [s for s in task_stats if s.score == 1]
    failure_tasks = [s for s in task_stats if s.score == 0]

    print(f"\n--- Successful tasks (reward=1, n={len(success_tasks)}) ---")
    if success_tasks:
        s_calls = sum(s.total_curl_calls for s in success_tasks)
        s_fails = sum(s.failed_curl_calls for s in success_tasks)
        s_with_fail = sum(1 for s in success_tasks if s.failed_curl_calls > 0)
        print(f"  Total curl calls:     {s_calls} ({s_calls/len(success_tasks):.1f} per task)")
        print(f"  Failed curl calls:    {s_fails} ({s_fails/s_calls*100:.1f}%)" if s_calls else "  No curl calls")
        print(f"  Tasks with failures:  {s_with_fail}/{len(success_tasks)} ({s_with_fail/len(success_tasks)*100:.1f}%)")
        # Category breakdown
        s_cats = Counter()
        for s in success_tasks:
            s_cats.update(s.category_counts)
        for cat, count in s_cats.most_common():
            if is_failure(cat):
                print(f"    {cat:23s} {count:5d} ({count/s_calls*100:5.1f}%)")

    print(f"\n--- Failed tasks (reward=0, n={len(failure_tasks)}) ---")
    if failure_tasks:
        f_calls = sum(s.total_curl_calls for s in failure_tasks)
        f_fails = sum(s.failed_curl_calls for s in failure_tasks)
        f_with_fail = sum(1 for s in failure_tasks if s.failed_curl_calls > 0)
        print(f"  Total curl calls:     {f_calls} ({f_calls/len(failure_tasks):.1f} per task)")
        print(f"  Failed curl calls:    {f_fails} ({f_fails/f_calls*100:.1f}%)" if f_calls else "  No curl calls")
        print(f"  Tasks with failures:  {f_with_fail}/{len(failure_tasks)} ({f_with_fail/len(failure_tasks)*100:.1f}%)")
        # Category breakdown
        f_cats = Counter()
        for s in failure_tasks:
            f_cats.update(s.category_counts)
        for cat, count in f_cats.most_common():
            if is_failure(cat):
                print(f"    {cat:23s} {count:5d} ({count/f_calls*100:5.1f}%)")

    # Top tasks by failure count
    print(f"\n--- Top 10 tasks by API failure count ---")
    by_failures = sorted(task_stats, key=lambda s: s.failed_curl_calls, reverse=True)
    for s in by_failures[:10]:
        if s.failed_curl_calls == 0:
            break
        rate = s.failed_curl_calls / s.total_curl_calls * 100 if s.total_curl_calls else 0
        print(f"  {s.task_id:60s}  score={s.score}  {s.failed_curl_calls}/{s.total_curl_calls} failed ({rate:.0f}%)")


if __name__ == "__main__":
    main()
