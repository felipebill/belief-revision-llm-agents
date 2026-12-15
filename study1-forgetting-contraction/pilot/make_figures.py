"""Figures for the pilot, from results/summary.csv (run run_pilot.py first)."""
import csv
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from run_pilot import ORDER, LABEL

OUT = Path(__file__).parent / "results"
BLUE, ORANGE, AQUA, GRAY, TEXT, MUTED = "#257de0", "#f47230", "#00b894", "#9a9a9a", "#191919", "#666666"

rows = list(csv.DictReader(open(OUT / "summary.csv")))
for r in rows:
    for k, v in r.items():
        if k not in ("budget", "policy"):
            r[k] = float(v)


def get(budget, noise, policy):
    return next(r for r in rows if r["budget"] == budget and r["noise"] == noise and r["policy"] == policy)


plt.rcParams.update({"font.size": 9, "axes.edgecolor": "#cccccc", "axes.labelcolor": TEXT,
                     "xtick.color": MUTED, "ytick.color": TEXT, "axes.spines.top": False,
                     "axes.spines.right": False})

# Figure 1: dot plot with 95% CI, three metrics x two budgets ---------------------
metrics = [("useful_retained", "Useful blocks retained (%)"),
           ("obsolete_removed", "Obsolete blocks removed (%)"),
           ("answerable", "Probes answerable (%)\n(current evidence, no stale conflict)")]
fig, axes = plt.subplots(2, 3, figsize=(11, 5.6), sharey=True)
ys = list(range(len(ORDER)))[::-1]
for i, budget in enumerate(("moderate", "tight")):
    for j, (m, title) in enumerate(metrics):
        ax = axes[i, j]
        for y, p in zip(ys, ORDER):
            r = get(budget, 0.0, p)
            c = BLUE if p == "dbr" else GRAY
            ax.plot([100 * r[m + "_lo"], 100 * r[m + "_hi"]], [y, y], color=c, lw=2, solid_capstyle="round")
            ax.plot(100 * r[m], y, "o", ms=7, color=c, mec="white", mew=1.5)
            ax.text(100 * r[m], y + 0.32, f"{100 * r[m]:.0f}", ha="center", fontsize=7.5, color=MUTED)
        ax.set_xlim(-3, 105)
        ax.grid(axis="x", color="#eeeeee", lw=0.8)
        ax.set_axisbelow(True)
        ax.tick_params(axis="y", length=0)
        if i == 0:
            ax.set_title(title, fontsize=9, color=TEXT, loc="left")
        if j == 0:
            ax.set_yticks(ys, [LABEL[p] for p in ORDER])
            ax.set_ylabel(f"{budget} budget", color=MUTED)
fig.suptitle("Study 1 pilot without LLM: 100 synthetic episodes, exact extraction, mean and 95% bootstrap CI",
             fontsize=10, color=TEXT, x=0.01, ha="left")
fig.text(0.01, 0.005, "Synthetic episodes with planted facts: absolute values are not estimates for real agents.",
         fontsize=7.5, color=MUTED)
fig.tight_layout(rect=(0, 0.02, 1, 0.96))
fig.savefig(OUT / "fig_pilot_metrics.png", dpi=200)

# Figure 2: sensitivity to extraction noise ---------------------------------------
fig, axes = plt.subplots(1, 2, figsize=(9, 3.4), sharey=True)
noises = [0.0, 0.2, 0.4]
series = [("dbr", BLUE, "-"), ("weighted", ORANGE, "-"), ("supersede", AQUA, "--"), ("oldest", GRAY, "--")]
for ax, budget in zip(axes, ("moderate", "tight")):
    ends = sorted(((100 * get(budget, 0.4, p)["answerable"], p) for p, _, _ in series))
    pos, last = {}, -1e9
    for y, p in ends:  # keep end labels at least 4 points apart
        last = max(y, last + 4)
        pos[p] = last
    for p, c, ls in series:
        ms = [100 * get(budget, n, p)["answerable"] for n in noises]
        lo = [100 * get(budget, n, p)["answerable_lo"] for n in noises]
        hi = [100 * get(budget, n, p)["answerable_hi"] for n in noises]
        ax.fill_between(noises, lo, hi, color=c, alpha=0.12, lw=0)
        ax.plot(noises, ms, ls, color=c, lw=2, marker="o", ms=6, mec="white", mew=1.5)
        ax.text(0.41, pos[p], LABEL[p].replace(" + drop oldest", ""), va="center", fontsize=7.5, color=TEXT)
    ax.set_xlim(-0.02, 0.62)
    ax.set_xticks(noises)
    ax.set_xlabel("extraction noise (goal links dropped/added, conclusion contrasts missed)", fontsize=8)
    ax.set_title(f"{budget} budget", fontsize=9, loc="left", color=TEXT)
    ax.grid(axis="y", color="#eeeeee", lw=0.8)
    ax.set_axisbelow(True)
axes[0].set_ylabel("probes answerable (%)")
fig.text(0.01, 0.005, "Dashed: baselines that do not use the belief network (unaffected by noise).",
         fontsize=7.5, color=MUTED)
fig.tight_layout(rect=(0, 0.03, 1, 1))
fig.savefig(OUT / "fig_pilot_noise.png", dpi=200)
print("figures written")
