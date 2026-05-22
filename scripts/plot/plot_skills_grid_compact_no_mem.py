"""Plot compact 2x3 grid: (success / cost) × (servicenow / gitlab / erpnext).

Same as plot_skills_grid_compact.py but without the memory size row.

Usage:
    python scripts/plot/plot_skills_grid_compact_no_mem.py \
        --baseline results/sn_base results/gl_base results/er_base \
        --skills results/sn_skills results/gl_skills results/er_skills \
        --output figures/skills_grid_compact_no_mem.pdf
"""

import argparse
from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd


DOMAINS = ["ServiceNow", "GitLab", "ERPNext"]


MAX_TOOL_CALLS = 50


def load_csv(run_dir, cap_cost=True):
    df = pd.read_csv(Path(run_dir) / "task_order.csv")
    if cap_cost:
        mask = df["num_tool_calls"] > MAX_TOOL_CALLS
        if mask.any():
            median_cost = df.loc[~mask, "cost_usd"].median()
            df.loc[mask, "cost_usd"] = median_cost
        df["cumulative_cost_usd"] = df["cost_usd"].cumsum()
    return df


def main():
    parser = argparse.ArgumentParser(description="Plot compact 2x3 skills grid (no memory row)")
    parser.add_argument(
        "--baseline", nargs=3, required=True,
        help="No-skills run dirs: servicenow gitlab erpnext",
    )
    parser.add_argument(
        "--skills", nargs=3, required=True,
        help="With-skills run dirs: servicenow gitlab erpnext",
    )
    parser.add_argument("--output", default="figures/skills_grid_compact_no_mem.pdf")
    args = parser.parse_args()

    colors = {"baseline": "black", "skills": "#4a9ede"}
    lw = 2.5

    fig, axes = plt.subplots(
        2, 3,
        figsize=(10, 6),
        gridspec_kw={"hspace": 0.10, "wspace": 0.20},
    )

    fig.align_ylabels(axes[:, 0])

    for col in range(3):
        cap = col != 2  # Don't cap ERPNext
        df_base = load_csv(args.baseline[col], cap_cost=cap)
        df_skills = load_csv(args.skills[col], cap_cost=cap)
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
        ax.set_title(DOMAINS[col], fontsize=18, fontweight="demibold", fontfamily="serif", pad=6)
        ax.tick_params(axis="both", labelsize=12)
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
        ax.set_xlabel("# Tested Tasks", fontsize=16)
        ax.tick_params(axis="both", labelsize=12)
        ax.grid(True, alpha=0.3)
        if col == 0:
            ax.set_ylabel("Total Cost ($USD)", fontsize=16)

    # Legend in bottom-right cell
    from matplotlib.lines import Line2D
    legend_handles = [
        Line2D([0], [0], color=colors["baseline"], linewidth=lw, label="No Memory"),
        Line2D([0], [0], color=colors["skills"], linewidth=lw, label="With Memory"),
        Line2D([0], [0], color="red", linewidth=1, linestyle="--", alpha=0.5, label="Perfect"),
    ]
    axes[0, 0].legend(handles=legend_handles, loc="upper left", frameon=True, fontsize=12)

    output_path = Path(args.output)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    plt.savefig(output_path, dpi=150, bbox_inches="tight", pad_inches=0.02)
    png_path = output_path.with_suffix(".png")
    plt.savefig(png_path, dpi=300, bbox_inches="tight", pad_inches=0.02)
    print(f"Saved {output_path}")
    print(f"Saved {png_path}")


if __name__ == "__main__":
    main()
