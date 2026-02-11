"""Plot 3x3 grid: (success / cost / memory) × (servicenow / gitlab / erpnext).

Single matplotlib figure for perfect alignment.

Usage:
    python scripts/plot_skills_grid.py \
        --baseline results/sn_base results/gl_base results/er_base \
        --skills results/sn_skills results/gl_skills results/er_skills \
        --output figures/skills_grid.pdf
"""

import argparse
from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd


DOMAINS = ["ServiceNow", "GitLab", "ERPNext"]
BENCHMARK_SIZES = [330, 192, 207]


def load_csv(run_dir):
    df = pd.read_csv(Path(run_dir) / "task_order.csv")
    return df


def main():
    parser = argparse.ArgumentParser(description="Plot 3x3 skills grid")
    parser.add_argument(
        "--baseline", nargs=3, required=True,
        help="No-skills run dirs: servicenow gitlab erpnext",
    )
    parser.add_argument(
        "--skills", nargs=3, required=True,
        help="With-skills run dirs: servicenow gitlab erpnext",
    )
    parser.add_argument("--output", default="figures/skills_grid.pdf")
    args = parser.parse_args()

    colors = {"baseline": "black", "skills": "#4a9ede"}
    lw = 3

    fig, axes = plt.subplots(
        3, 3,
        figsize=(17, 10),
        gridspec_kw={"hspace": 0.12, "wspace": 0.17},
    )

    # Align ylabels across rows
    fig.align_ylabels(axes[:, 0])

    for col in range(3):
        df_base = load_csv(args.baseline[col])
        df_skills = load_csv(args.skills[col])
        xlim = max(len(df_base), len(df_skills))

        # --- Row 0: Cumulative success ---
        ax = axes[0, col]
        ax.plot([0] + df_base["task_number"].tolist(),
                [0] + df_base["cumulative_score"].tolist(),
                color=colors["baseline"], linewidth=lw, label="No Memory")
        ax.plot([0] + df_skills["task_number"].tolist(),
                [0] + df_skills["cumulative_score"].tolist(),
                color=colors["skills"], linewidth=lw, label="With Memory")
        ax.plot([0, xlim], [0, xlim], linestyle="--", color="red",
                alpha=0.5, linewidth=1, label="Perfect")
        ax.set_xlim(0, xlim)
        ax.set_ylim(0, None)
        ax.set_title(DOMAINS[col], fontsize=16, fontweight="demibold", fontfamily="serif", pad=8)
        ax.tick_params(axis="both", labelsize=14)
        ax.set_xticklabels([])
        ax.grid(True, alpha=0.3)
        if col == 0:
            ax.set_ylabel("# Successful Tasks", fontsize=16)

        # --- Row 1: Cumulative cost ---
        ax = axes[1, col]
        ax.plot([0] + df_base["task_number"].tolist(),
                [0.0] + df_base["cumulative_cost_usd"].tolist(),
                color=colors["baseline"], linewidth=lw)
        ax.plot([0] + df_skills["task_number"].tolist(),
                [0.0] + df_skills["cumulative_cost_usd"].tolist(),
                color=colors["skills"], linewidth=lw)
        ax.set_xlim(0, xlim)
        ax.set_ylim(0, None)
        ax.tick_params(axis="both", labelsize=14)
        ax.set_xticklabels([])
        ax.grid(True, alpha=0.3)
        if col == 0:
            ax.set_ylabel("Total Cost ($USD)", fontsize=16)

        # --- Row 2: Memory size ---
        ax = axes[2, col]
        has_col = "skills_snapshot_bytes" in df_skills.columns
        task_nums = [0]
        sizes_kb = [0.0]
        for _, row in df_skills.iterrows():
            if has_col and pd.notna(row.get("skills_snapshot_bytes")):
                size_bytes = int(row["skills_snapshot_bytes"])
            else:
                size_bytes = 0
            task_nums.append(int(row["task_number"]))
            sizes_kb.append(size_bytes / 1024.0)
        ax.plot(task_nums, sizes_kb, color=colors["skills"], linewidth=lw)
        ax.set_xlim(0, xlim)
        ax.set_ylim(0, None)
        ax.set_xlabel("# Tested Tasks", fontsize=16)
        ax.tick_params(axis="both", labelsize=14)
        ax.grid(True, alpha=0.3)
        if col == 0:
            ax.set_ylabel("Memory Size (KB)", fontsize=16)

    # Place legend in bottom-right cell (ERPNext memory) with all 3 line styles
    from matplotlib.lines import Line2D
    legend_handles = [
        Line2D([0], [0], color=colors["baseline"], linewidth=lw, label="No Memory"),
        Line2D([0], [0], color=colors["skills"], linewidth=lw, label="With Memory"),
        Line2D([0], [0], color="red", linewidth=1, linestyle="--", alpha=0.5, label="Perfect"),
    ]
    axes[2, 2].legend(handles=legend_handles, loc="lower right", frameon=True, fontsize=14)

    output_path = Path(args.output)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    plt.savefig(output_path, dpi=150, bbox_inches="tight", pad_inches=0.02)
    print(f"Saved {output_path}")


if __name__ == "__main__":
    main()
