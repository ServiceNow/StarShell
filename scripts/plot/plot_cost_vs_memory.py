"""Plot cumulative cost and memory size on the same chart (dual y-axes).

Usage:
    python scripts/plot_cost_vs_memory.py results/run_dir
"""

import argparse
from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd


def measure_snapshot_bytes(snapshot_dir: Path) -> int:
    if not snapshot_dir.is_dir():
        return 0
    return sum(f.stat().st_size for f in snapshot_dir.rglob("*") if f.is_file())


def main():
    parser = argparse.ArgumentParser(
        description="Plot cumulative cost vs memory size (dual axes)"
    )
    parser.add_argument("run_dir", help="Path to result directory")
    parser.add_argument("--title", default=None, help="Chart title")
    args = parser.parse_args()

    run_path = Path(args.run_dir)
    csv_path = run_path / "task_order.csv"
    if not csv_path.exists():
        parser.error(f"No task_order.csv in {args.run_dir}")

    df = pd.read_csv(csv_path)
    domain = df["domain"].iloc[0] if "domain" in df.columns else None

    task_nums = [0] + df["task_number"].tolist()
    cum_costs = [0.0] + df["cumulative_cost_usd"].tolist()

    sizes_kb = [0.0]
    for _, row in df.iterrows():
        snapshot_dir = run_path / row["task_id"] / "skills_snapshot"
        sizes_kb.append(measure_snapshot_bytes(snapshot_dir) / 1024.0)

    # Scale both axes so the final values align visually, but spikes still show.
    cost_end = cum_costs[-1] if cum_costs[-1] > 0 else 1
    mem_end = sizes_kb[-1] if sizes_kb[-1] > 0 else 1
    # The ratio maps mem_end to cost_end; find the max spike in that scale
    spike_ratio = max(sizes_kb) / mem_end if mem_end > 0 else 1
    # Extend both axes equally to fit the tallest spike
    y_scale = max(spike_ratio, 1.0) * 1.05  # 5% padding
    cost_max = cost_end * y_scale
    mem_max = mem_end * y_scale

    fig, ax1 = plt.subplots(figsize=(8, 5))

    color_cost = "black"
    ax1.plot(task_nums, cum_costs, color=color_cost, linewidth=2, label="Cumulative Cost")
    ax1.set_xlabel("Number of Tested Tasks", fontsize=16)
    ax1.set_ylabel("Total Cost (USD)", fontsize=16, color=color_cost)
    ax1.tick_params(axis="both", labelsize=14)
    ax1.tick_params(axis="y", labelcolor=color_cost)
    ax1.set_xlim(0, len(df))
    ax1.set_ylim(0, cost_max)

    ax2 = ax1.twinx()
    color_mem = "#4a9ede"
    ax2.plot(task_nums, sizes_kb, color=color_mem, linewidth=2, label="Memory Size")
    ax2.set_ylabel("Memory Size (KB)", fontsize=16, color=color_mem)
    ax2.tick_params(axis="y", labelsize=14, labelcolor=color_mem)
    ax2.set_ylim(0, mem_max)

    lines1, labels1 = ax1.get_legend_handles_labels()
    lines2, labels2 = ax2.get_legend_handles_labels()
    ax1.legend(lines1 + lines2, labels1 + labels2, loc="upper left", frameon=True, fontsize=14)

    ax1.grid(True, alpha=0.3)

    if args.title:
        ax1.set_title(args.title, fontsize=14)

    plt.tight_layout()

    if domain:
        output_dir = Path("figures")
        output_dir.mkdir(parents=True, exist_ok=True)
        output_path = output_dir / f"{domain}_cost_vs_memory.png"
    else:
        output_path = run_path / "cost_vs_memory.png"
    plt.savefig(output_path, dpi=150)
    print(f"Saved {output_path}")


if __name__ == "__main__":
    main()
