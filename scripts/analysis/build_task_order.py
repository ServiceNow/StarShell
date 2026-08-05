"""Build a shuffled task order CSV from an eval run directory.

Reads summary.json from the run directory, shuffles tasks with a fixed seed,
and saves task_order.csv alongside the summary.

The resulting CSV defines the canonical task order for sequential experiments
(e.g. cumulative learning with episodic memory).

Usage:
    python scripts/build_task_order.py results/20260227_..._servicenow_all
    python scripts/build_task_order.py results/20260228_..._erpnext_all
"""

import argparse
import json
from pathlib import Path

import pandas as pd

from starshell.eval import compute_cost


def load_tasks(run_dir: Path) -> tuple[pd.DataFrame, str]:
    """Load outcomes from a run directory. Returns (DataFrame, model_id)."""
    summary_path = run_dir / "summary.json"
    if not summary_path.exists():
        raise FileNotFoundError(f"Missing {summary_path}")

    with open(summary_path) as f:
        summary = json.load(f)

    model_id = summary.get("model_id", "")
    domain = summary.get("domain", "")
    rows = []

    for result in summary["results"]:
        if result.get("skipped"):
            continue

        usage = result.get("usage", {})
        cost = compute_cost(usage, model_id)

        rows.append({
            "domain": domain,
            "task_id": result["task_id"],
            "task_name": result["task_name"],
            "task_seed": result["task_seed"],
            "score": result["score"],
            "cost_usd": round(cost, 6),
            "time_s": result.get("agent_time_s", 0),
            "num_tool_calls": result.get("num_tool_calls", 0),
            "num_messages": result.get("num_messages", 0),
            "input_tokens": usage.get("input_tokens", 0),
            "output_tokens": usage.get("output_tokens", 0),
        })

    return pd.DataFrame(rows), model_id


def main():
    parser = argparse.ArgumentParser(
        description="Build shuffled task order CSV from an eval run directory"
    )
    parser.add_argument(
        "run_dir",
        help="Path to the eval run directory (contains summary.json)",
    )
    args = parser.parse_args()

    SEED = 67

    run_dir = Path(args.run_dir)
    df, model_id = load_tasks(run_dir)
    print(f"Loaded {len(df)} tasks from {run_dir.name}")

    # Shuffle with fixed seed
    df = df.sample(frac=1, random_state=SEED).reset_index(drop=True)

    # Cumulative columns
    df["task_number"] = range(1, len(df) + 1)
    df["cumulative_score"] = df["score"].cumsum()
    df["cumulative_accuracy"] = (df["cumulative_score"] / df["task_number"]).round(4)
    df["cumulative_cost_usd"] = df["cost_usd"].cumsum().round(6)
    df["cumulative_time_s"] = df["time_s"].cumsum().round(2)
    df["cumulative_tool_calls"] = df["num_tool_calls"].cumsum()

    # Reorder columns
    df = df[[
        "task_number",
        "domain",
        "task_id",
        "task_name",
        "task_seed",
        "score",
        "cost_usd",
        "time_s",
        "num_tool_calls",
        "num_messages",
        "input_tokens",
        "output_tokens",
        "cumulative_score",
        "cumulative_accuracy",
        "cumulative_cost_usd",
        "cumulative_time_s",
        "cumulative_tool_calls",
    ]]

    output_path = run_dir / "task_order.csv"
    df.to_csv(output_path, index=False)

    n = len(df)
    print(f"Wrote {n} rows to {output_path}")
    print(f"\nSummary ({n} tasks):")
    print(f"  Score:          {df['score'].sum()}/{n} ({df['score'].mean():.1%})")
    print(f"  Cost:           ${df['cost_usd'].sum():.2f} total, ${df['cost_usd'].mean():.2f} avg/task")
    print(f"  Time:           {df['time_s'].sum():.0f}s total ({df['time_s'].sum()/3600:.1f}h), {df['time_s'].mean():.1f}s avg/task")
    print(f"  Tool calls:     {df['num_tool_calls'].sum()} total, {df['num_tool_calls'].mean():.1f} avg/task")


if __name__ == "__main__":
    main()
