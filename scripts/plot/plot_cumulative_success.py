"""Plot cumulative success from task_order.csv in result directories.

Reads task_order.csv from one or more run directories and plots
cumulative successful tasks vs number of tested tasks.

Usage:
    python scripts/plot_cumulative_success.py results/run1
    python scripts/plot_cumulative_success.py results/run1 results/run2
    python scripts/plot_cumulative_success.py results/run1 results/run2 --labels "No Memory" "With Memory"
"""

import argparse
from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd


def main():
    parser = argparse.ArgumentParser(
        description="Plot cumulative success from result directories"
    )
    parser.add_argument(
        "run_dirs", nargs="+",
        help="Path(s) to result directories (must contain task_order.csv)",
    )
    parser.add_argument(
        "--labels", nargs="*", default=None,
        help="Legend labels (one per run dir; defaults to dir name)",
    )
    parser.add_argument("--title", default=None, help="Chart title")
    parser.add_argument("--output", default=None, help="Output file path (overrides default)")
    parser.add_argument("--no-xlabel", action="store_true", help="Hide x-axis label and tick labels")
    parser.add_argument("--no-legend", action="store_true", help="Hide legend")
    parser.add_argument("--figsize", nargs=2, type=float, default=[8, 5], help="Figure size (w h)")
    parser.add_argument("--no-ylabel", action="store_true", help="Hide y-axis label")
    args = parser.parse_args()

    labels = args.labels or [Path(p).name for p in args.run_dirs]
    if len(labels) != len(args.run_dirs):
        parser.error(f"Expected {len(args.run_dirs)} labels, got {len(labels)}")

    colors = ["black", "#4a9ede", "#e07b39", "#59a14f", "#b07aa1", "#ff9da7"]

    fig, ax = plt.subplots(figsize=tuple(args.figsize))

    max_tasks = 0
    domain = None
    for i, (run_dir, label) in enumerate(zip(args.run_dirs, labels)):
        csv_path = Path(run_dir) / "task_order.csv"
        if not csv_path.exists():
            parser.error(f"No task_order.csv in {run_dir}")

        df = pd.read_csv(csv_path)
        max_tasks = max(max_tasks, len(df))
        if domain is None and "domain" in df.columns:
            domain = df["domain"].iloc[0]

        task_nums = [0] + df["task_number"].tolist()
        cum_scores = [0] + df["cumulative_score"].tolist()

        color = colors[i % len(colors)]
        ax.plot(task_nums, cum_scores, color=color, linewidth=3, label=label)

    # Perfect score diagonal
    ax.plot([0, max_tasks], [0, max_tasks], linestyle="--", color="red",
            alpha=0.5, linewidth=1, label="Perfect")

    if args.no_xlabel:
        ax.set_xlabel("")
        ax.set_xticklabels([])
    else:
        ax.set_xlabel("Number of Tested Tasks", fontsize=18)
        ax.tick_params(axis="x", labelsize=14)
    if not args.no_ylabel:
        ax.set_ylabel("# Successful Tasks", fontsize=18)
    ax.tick_params(axis="y", labelsize=14)
    ax.set_xlim(0, max_tasks)
    ax.set_ylim(0, None)
    if not args.no_legend:
        ax.legend(loc="upper left", frameon=True, fontsize=16)
    ax.grid(True, alpha=0.3)

    if args.title:
        ax.set_title(args.title, fontsize=18)

    plt.tight_layout()

    if args.output:
        output_path = Path(args.output)
    elif domain:
        output_dir = Path("figures")
        output_dir.mkdir(parents=True, exist_ok=True)
        output_path = output_dir / f"{domain}_cumulative_success.png"
    else:
        output_path = Path(args.run_dirs[0]) / "cumulative_success.png"
    output_path.parent.mkdir(parents=True, exist_ok=True)
    plt.savefig(output_path, dpi=150, bbox_inches="tight")
    print(f"Saved {output_path}")


if __name__ == "__main__":
    main()
