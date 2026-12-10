"""Figures for the human validation (reads results/validation_analysis.json and
results/validation_tables.xlsx, written by scripts/analyze_validation.py).

    python scripts/plot_validation.py

Output: results/figures/validation_agreement.png, results/figures/validation_routing.png
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.config import project_path  # noqa: E402

HUMAN, AI = "#257de0", "#f47230"          # categorical slots 1 and 2 (validated pair)
INK, INK2, GRID, AXIS = "#191919", "#666666", "#e7e7e7", "#c2c2c2"
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 9, "axes.edgecolor": AXIS,
                     "axes.labelcolor": INK2, "xtick.color": INK2, "ytick.color": INK2,
                     "text.color": INK})


def agreement(d: dict, out: Path) -> None:
    pw, wr = d["pairwise"], d["weight_robustness"]
    flagged = ", ".join(wr["flagged_raters"]) or "none"
    rows = [  # (label, human-human estimate, AI-human estimate)
        ("Opposed to recommendation\n(same yes/no)", pw["human-human"]["opposed_agree"],
         pw["AI-human"]["opposed_agree"]),
        ("Main reason\n(same reason)", pw["human-human"]["reason_agree"],
         pw["AI-human"]["reason_agree"]),
        ("Story share 1-10\n(within 1 point)", pw["human-human"]["weight_within1"],
         pw["AI-human"]["weight_within1"]),
        (f"Story share, without\nrater {flagged} (within 1)",
         wr["without_flagged"]["within1_human_human"], wr["without_flagged"]["within1_AI_human"]),
    ]
    fig, ax = plt.subplots(figsize=(6.2, 3.1), dpi=300)
    for i, (label, hh, ai) in enumerate(rows):
        y = len(rows) - 1 - i
        for est, col, dy in [(hh, HUMAN, 0.14), (ai, AI, -0.14)]:
            lo, hi = est["ci95"]
            ax.plot([lo * 100, hi * 100], [y + dy] * 2, color=col, lw=2, solid_capstyle="round")
            ax.scatter(est["value"] * 100, y + dy, s=42, color=col, edgecolor="white",
                       linewidth=1.5, zorder=3)
            ax.text(hi * 100 + 1.5, y + dy, f"{est['value'] * 100:.0f}%", va="center",
                    fontsize=8, color=INK)
    ax.set_yticks(range(len(rows)))
    ax.set_yticklabels([r[0] for r in rows][::-1], fontsize=8, color=INK)
    ax.set_xlim(0, 105)
    ax.set_ylim(-0.6, len(rows) - 0.4)
    ax.set_xlabel("Pairs of judges who agree (%)")
    ax.grid(axis="x", color=GRID, lw=0.6)
    ax.set_axisbelow(True)
    for s in ["top", "right", "left"]:
        ax.spines[s].set_visible(False)
    ax.tick_params(axis="y", length=0)
    ax.scatter([], [], color=HUMAN, s=30, label="Human vs human")
    ax.scatter([], [], color=AI, s=30, label="AI vs human")
    ax.legend(loc="upper left", bbox_to_anchor=(0.0, 1.0), frameon=False, fontsize=8,
              handletextpad=0.3)
    ax.set_title("Agreement on the same 48 reviews",
                 fontsize=9.5, loc="left", color=INK)
    fig.text(0.01, 0.01, f"{d['n_raters']} raters, 3 per review. Lines: 95% bootstrap CIs "
             "over reviews.", fontsize=7, color=INK2)
    fig.tight_layout(rect=(0, 0.04, 1, 1))
    fig.savefig(out, facecolor="white")
    plt.close(fig)


def routing(d: dict, curve: pd.DataFrame, out: Path) -> None:
    total = d["routing"]["err_any"]["total_errors"]
    n = len(curve)
    fig, ax = plt.subplots(figsize=(6.2, 3.1), dpi=300)
    ax.plot(curve.k, curve["err_any caught"], color=AI, lw=2, label="Least confident first")
    ax.plot(curve.k, curve["err_any random"], color=INK2, lw=1.5, ls=(0, (4, 3)),
            label="Random order (expected)")
    k = n // 2
    c, r = curve.loc[k - 1, "err_any caught"], curve.loc[k - 1, "err_any random"]
    ax.scatter([k], [c], s=40, color=AI, edgecolor="white", linewidth=1.5, zorder=3)
    ax.annotate(f"{c:.0f} of {total} at {k} reviews\n(random: {r:.1f})", (k, c),
                xytext=(k + 3, c - 6.5), fontsize=8, color=INK,
                arrowprops={"arrowstyle": "-", "color": AXIS, "lw": 0.8})
    ax.set_xlim(0, n)
    ax.set_ylim(0, total + 1)
    ax.set_xlabel("Reviews sent to humans (ordered by model confidence)")
    ax.set_ylabel("AI-human disagreements found")
    ax.grid(color=GRID, lw=0.6)
    ax.set_axisbelow(True)
    for s in ["top", "right"]:
        ax.spines[s].set_visible(False)
    ax.legend(loc="upper left", frameon=False, fontsize=8)
    ax.set_title("Disagreements found when the least confident labels go to humans first",
                 fontsize=9.5, loc="left", color=INK)
    fig.text(0.01, 0.01, "Disagreement: the AI differs from the human majority on opposed or "
             "reason, or is >1 point from the human\nmedian story share. Confidence ties "
             "averaged over 200 random orders.", fontsize=6.5, color=INK2)
    fig.tight_layout(rect=(0, 0.07, 1, 1))
    fig.savefig(out, facecolor="white")
    plt.close(fig)


def main() -> None:
    res = project_path("results")
    d = json.loads((res / "validation_analysis.json").read_text(encoding="utf-8"))
    curve = pd.read_excel(res / "validation_tables.xlsx", sheet_name="routing curve")
    figs = res / "figures"
    figs.mkdir(exist_ok=True)
    agreement(d, figs / "validation_agreement.png")
    routing(d, curve, figs / "validation_routing.png")
    print("wrote", figs / "validation_agreement.png", figs / "validation_routing.png")


if __name__ == "__main__":
    main()
