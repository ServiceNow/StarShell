"""Plot memory (skills) size growth over sequential tasks.

Reads task_order.csv — uses the skills_snapshot_bytes column if available,
otherwise falls back to measuring skills_snapshot/ directories on disk.

Usage:
    python scripts/plot_memory_size.py results/run1
    python scripts/plot_memory_size.py results/run1 results/run2 --labels "Run A" "Run B"
"""

import argparse
from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd


def measure_snapshot_bytes(snapshot_dir: Path) -> int:
    """Total bytes of all files in a skills_snapshot directory."""
    if not snapshot_dir.is_dir():
        return 0
    return sum(f.stat().st_size for f in snapshot_dir.rglob("*") if f.is_file())


def main():
    parser = argparse.ArgumentParser(
        description="Plot memory size growth from result directories"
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

    colors = ["#4a9ede", "#e07b39", "#59a14f", "#b07aa1", "#ff9da7", "black"]

    fig, ax = plt.subplots(figsize=tuple(args.figsize))

    max_tasks = 0
    domain = None
    for i, (run_dir, label) in enumerate(zip(args.run_dirs, labels)):
        run_path = Path(run_dir)
        csv_path = run_path / "task_order.csv"
        if not csv_path.exists():
            parser.error(f"No task_order.csv in {run_dir}")

        df = pd.read_csv(csv_path)
        max_tasks = max(max_tasks, len(df))
        if domain is None and "domain" in df.columns:
            domain = df["domain"].iloc[0]

        has_column = "skills_snapshot_bytes" in df.columns

        task_nums = [0]
        sizes_kb = [0.0]

        for _, row in df.iterrows():
            if has_column and pd.notna(row.get("skills_snapshot_bytes")):
                size_bytes = int(row["skills_snapshot_bytes"])
            else:
                snapshot_dir = run_path / row["task_id"] / "skills_snapshot"
                size_bytes = measure_snapshot_bytes(snapshot_dir)
            task_nums.append(int(row["task_number"]))
            sizes_kb.append(size_bytes / 1024.0)

        color = colors[i % len(colors)]
        ax.plot(task_nums, sizes_kb, color=color, linewidth=3, label=label)

    if args.no_xlabel:
        ax.set_xlabel("")
        ax.set_xticklabels([])
        ax.tick_params(axis="y", labelsize=14)
    else:
        ax.set_xlabel("Number of Tested Tasks", fontsize=18)
        ax.tick_params(axis="both", labelsize=14)
    if not args.no_ylabel:
        ax.set_ylabel("Memory Size (KB)", fontsize=18)
    # Use full benchmark size for x-axis, not just tasks completed so far
    benchmark_sizes = {"servicenow": 330, "gitlab": 192, "erpnext": 207}
    xlim = benchmark_sizes.get(domain, max_tasks)
    ax.set_xlim(0, xlim)
    ax.set_ylim(0, None)
    if not args.no_legend and len(args.run_dirs) > 1:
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
        output_path = output_dir / f"{domain}_memory_size.png"
    else:
        output_path = Path(args.run_dirs[0]) / "memory_size.png"
    output_path.parent.mkdir(parents=True, exist_ok=True)
    plt.savefig(output_path, dpi=150, bbox_inches="tight")
    print(f"Saved {output_path}")


if __name__ == "__main__":
    main()
