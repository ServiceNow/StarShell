"""Plot API failure breakdown and tool call distribution by task outcome.

Generates two figures:
  1. Error type breakdown: success vs failure tasks (grouped bar chart)
  2. Tool calls per task: success vs failure (histogram)

Usage:
    python scripts/plot_api_failures.py results/20260227_023710_bash_us-anthropic-claude-sonnet-4-6_servicenow_all
"""

import argparse
import json
from collections import Counter
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from analyze_api_failures import analyze_trace, classify_curl_output, is_failure


def main():
    parser = argparse.ArgumentParser(description="Plot API failure analysis")
    parser.add_argument("run_dir", help="Path to result directory")
    args = parser.parse_args()

    run_path = Path(args.run_dir)
    csv_path = run_path / "task_order.csv"
    if not csv_path.exists():
        parser.error(f"No task_order.csv in {run_path}")

    df = pd.read_csv(csv_path)
    scores = dict(zip(df["task_id"], df["score"]))
    tool_calls = dict(zip(df["task_id"], df["num_tool_calls"]))

    domain = df["domain"].iloc[0] if "domain" in df.columns else "unknown"

    # Analyze traces
    success_cats = Counter()
    failure_cats = Counter()
    success_total = 0
    failure_total = 0
    success_tool_calls = []
    failure_tool_calls = []

    for task_id, score in scores.items():
        trace_path = run_path / task_id / "trace.json"
        if not trace_path.exists():
            continue

        with open(trace_path) as f:
            trace = json.load(f)

        call_results = analyze_trace(trace)
        cats = Counter(cat for _, cat in call_results)

        n_tool_calls = tool_calls.get(task_id, 0)
        if score == 1:
            success_cats.update(cats)
            success_total += n_tool_calls
            success_tool_calls.append(n_tool_calls)
        else:
            failure_cats.update(cats)
            failure_total += n_tool_calls
            failure_tool_calls.append(n_tool_calls)

    # ---------------------------------------------------------------
    # Figure 1: Error type breakdown (grouped bar chart, percentages)
    # ---------------------------------------------------------------
    # Only show failure categories with at least 0.5% in either group
    all_cats = sorted(
        set(k for k in list(success_cats) + list(failure_cats)
            if is_failure(k) and (
                (success_total and success_cats[k] / success_total >= 0.005) or
                (failure_total and failure_cats[k] / failure_total >= 0.005)
            )),
        key=lambda c: -(success_cats[c] + failure_cats[c]),
    )

    # Compute percentages
    s_pcts = [success_cats[c] / success_total * 100 if success_total else 0 for c in all_cats]
    f_pcts = [failure_cats[c] / failure_total * 100 if failure_total else 0 for c in all_cats]

    fig1, ax1 = plt.subplots(figsize=(10, 3.5))
    x = np.arange(len(all_cats))
    width = 0.35
    ax1.bar(x - width / 2, s_pcts, width, alpha=0.55, label=f"Successful (n={len(success_tool_calls)})", color="#59a14f")
    ax1.bar(x + width / 2, f_pcts, width, alpha=0.55, label=f"Failed (n={len(failure_tool_calls)})", color="#e15759")
    ax1.set_xticks(x)
    ax1.set_xticklabels([c.replace("_", " ") for c in all_cats], rotation=20, ha="right", fontsize=16)
    ax1.set_ylabel("% Tool Calls", fontsize=20)
    ax1.set_ylim(0, 16)
    ax1.set_yticks(np.arange(0, 17, 5))
    ax1.set_xlim(-0.5, len(all_cats) - 0.5)
    ax1.tick_params(axis="y", labelsize=16)
    ax1.legend(fontsize=16)
    ax1.grid(True, alpha=0.3, axis="y")
    fig1.tight_layout()

    out_dir = Path(__file__).resolve().parent.parent / "figures"
    out_dir.mkdir(parents=True, exist_ok=True)
    out1 = out_dir / f"{domain}_api_error_breakdown.pdf"
    fig1.savefig(out1, dpi=150)
    print(f"Saved {out1}")

    # ---------------------------------------------------------------
    # Figure 2: Tool calls per task (histogram)
    # ---------------------------------------------------------------
    # Cap tasks with > 50 tool calls at 50
    success_tool_calls = [min(c, 50) for c in success_tool_calls]
    failure_tool_calls = [min(c, 50) for c in failure_tool_calls]

    fig2, ax2 = plt.subplots(figsize=(10, 3.5))
    bins = np.arange(0, 52, 2)
    ax2.hist(success_tool_calls, bins=bins, alpha=0.55, weights=np.ones(len(success_tool_calls)) / len(success_tool_calls) * 100, label=f"Successful (n={len(success_tool_calls)})", color="#59a14f")
    ax2.hist(failure_tool_calls, bins=bins, alpha=0.55, weights=np.ones(len(failure_tool_calls)) / len(failure_tool_calls) * 100, label=f"Failed (n={len(failure_tool_calls)})", color="#e15759")
    ax2.set_xlabel("# Tool Calls", fontsize=20)
    ax2.set_ylabel("% Tasks", fontsize=20)
    ax2.set_xlim(0, 50)
    ax2.tick_params(axis="both", labelsize=16)
    ax2.legend(fontsize=16)
    ax2.grid(True, alpha=0.3, axis="y")
    fig2.tight_layout()

    out2 = out_dir / f"{domain}_tool_calls_histogram.pdf"
    fig2.savefig(out2, dpi=150)
    print(f"Saved {out2}")


if __name__ == "__main__":
    main()
