"""Tables, figures and statistics of the Study 3 pilot.

Reads results/llm_raw_<model>.csv, extract_<model>.csv and memory_<model>.csv and writes:
  results/summary.md                 tables and tests
  results/summary.csv                accuracy per model, arm and budget (95% CI)
  results/stats_pooled.csv           pooled GEE odds ratios (Ontology + DBR vs. each arm)
  results/fig_memory_by_budget.png   accuracy by budget, one panel per model, one line per arm
  results/fig_memory_outcomes.png    correct / stale / wrong / null per arm (full memory), goal vs. derived
  results/fig_extraction.png         extraction recall and invalid records per model

Statistics as in the Study 2 pilot: per budget, logistic GEE on every answer with arm
(reference: Ontology + DBR) and model as fixed effects, exchangeable correlation clustered by
(model, episode), Holm over budgets x arms; per model and budget, paired Wilcoxon on episode
accuracy, Holm over all tests.
"""
from __future__ import annotations

import re
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats
import statsmodels.api as sm
import statsmodels.formula.api as smf
from statsmodels.stats.multitest import multipletests
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from memory import ARMS, LABEL

OUT = Path(__file__).parent / "results"
TEXT, MUTED, GRID = "#191919", "#666666", "#e6e6e6"
COLOR = {"rag": "#191919", "free": "#9a9a9a", "onto_append": "#257de0", "onto_last": "#2a9d8f",
         "onto_newest": "#e9b10a", "onto_dbr": "#f47230", "onto_dbr_norel": "#b07cd8"}
OUTCOMES = [("correct", "#2a9d8f"), ("stale", "#f47230"), ("wrong", "#c0392b"), ("null", "#bdbdbd")]
REF = "onto_dbr"
N_BOOT = 2000


def size_of(model):
    m = re.search(r":(\d+(?:\.\d+)?)b", model)
    return float(m.group(1)) if m else 99.0


def boot_ci(x, seed=0):
    x = np.asarray(x, float)
    rng = np.random.default_rng(seed)
    m = rng.choice(x, size=(N_BOOT, len(x)), replace=True).mean(1)
    return float(x.mean()), float(np.percentile(m, 2.5)), float(np.percentile(m, 97.5))


def read(prefix):
    fs = sorted(OUT.glob(f"{prefix}_*.csv"))
    if not fs:
        return pd.DataFrame()
    return pd.concat([pd.read_csv(f, encoding="utf-8", dtype={"budget": str}, keep_default_na=False,
                                  na_values=[""]) for f in fs], ignore_index=True)


def summarize(df):
    rows = []
    for (m, a, b), g in df.groupby(["model", "arm", "budget"]):
        acc = g.groupby("seed")["correct"].mean().values
        x, lo, hi = boot_ci(acc)
        oc = g["outcome"].value_counts(normalize=True)
        rows.append({"model": m, "arm": a, "budget": b, "accuracy": 100 * x, "ci_lo": 100 * lo,
                     "ci_hi": 100 * hi, **{f"pct_{o}": 100 * float(oc.get(o, 0)) for o, _ in OUTCOMES},
                     "acc_goal": 100 * g[g["kind"] == "goal"]["correct"].mean(),
                     "acc_derived": 100 * g[g["kind"] == "derived"]["correct"].mean(),
                     "memory_tokens": g.groupby("seed")["memory_tokens"].first().mean(),
                     "episodes": g["seed"].nunique()})
    return pd.DataFrame(rows)


def gee(g, others):
    g = g.copy()
    g["arm"] = pd.Categorical(g["arm"], categories=[REF] + others)
    g["cluster"] = g["model"] + "/" + g["seed"].astype(str)
    terms = "C(arm) + C(model)" if g["model"].nunique() > 1 else "C(arm)"
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        m = smf.gee(f"correct ~ {terms}", groups="cluster", data=g, family=sm.families.Binomial(),
                    cov_struct=sm.cov_struct.Exchangeable()).fit()
    ci = m.conf_int()
    return [{"arm": p, "or": float(np.exp(-m.params[f"C(arm)[T.{p}]"])),
             "or_lo": float(np.exp(-ci.loc[f"C(arm)[T.{p}]", 1])),
             "or_hi": float(np.exp(-ci.loc[f"C(arm)[T.{p}]", 0])),
             "p": float(m.pvalues[f"C(arm)[T.{p}]"])} for p in others]


def pooled(df, budgets):
    others = [a for a in ARMS if a != REF]
    rows = []
    for b in budgets:
        for r in gee(df[df["budget"] == b], others):
            rows.append({"budget": b, **r})
    r = pd.DataFrame(rows)
    r["p_holm"] = multipletests(r["p"], method="holm")[1]
    return r


def wilcoxon(df):
    rows = []
    for (m, b), g in df.groupby(["model", "budget"]):
        ep = g.groupby(["arm", "seed"])["correct"].mean().unstack("seed")
        for a in ep.index:
            if a == REF:
                continue
            d = (ep.loc[REF] - ep.loc[a]).values
            nz = d[d != 0]
            rows.append({"model": m, "budget": b, "arm": a, "diff_pp": 100 * d.mean(),
                         "p": stats.wilcoxon(nz).pvalue if len(nz) else 1.0})
    r = pd.DataFrame(rows)
    r["p_holm"] = multipletests(r["p"], method="holm")[1]
    return r


def style(ax):
    ax.spines[["top", "right"]].set_visible(False)
    ax.spines[["left", "bottom"]].set_color(MUTED)
    ax.tick_params(colors=MUTED, labelsize=8)
    ax.grid(axis="y", color=GRID, lw=0.8)
    ax.set_axisbelow(True)


def fig_by_budget(S, models, budgets):
    n = len(models)
    fig, axes = plt.subplots(1, n, figsize=(3.2 * n, 3.6), sharey=True, squeeze=False)
    xs = [float(b) * 100 for b in budgets]
    for ax, m in zip(axes[0], models):
        for a in ARMS:
            d = S[(S["model"] == m) & (S["arm"] == a)].set_index("budget").reindex(budgets)
            ls = "--" if a == "rag" else "-"
            ax.plot(xs, d["accuracy"], marker="o", ms=4, lw=2.4 if a == REF else 1.6, ls=ls,
                    color=COLOR[a], label=LABEL[a])
            if a == REF:
                ax.fill_between(xs, d["ci_lo"], d["ci_hi"], color=COLOR[a], alpha=0.15, lw=0)
        ax.set_title(m, fontsize=9, color=TEXT)
        ax.set_xticks(xs, [f"{x:g}" for x in xs])
        ax.set_xlabel("Memory budget (% of raw memory)", fontsize=8, color=MUTED)
        style(ax)
    axes[0][0].set_ylabel("Accuracy (%)", fontsize=8, color=MUTED)
    axes[0][0].set_ylim(0, 100)
    h, l = axes[0][0].get_legend_handles_labels()
    fig.legend(h, l, loc="lower center", ncol=4 if n < 4 else 7, fontsize=8, frameon=False)
    fig.suptitle("Study 3 pilot: accuracy by memory budget (DBR band = 95% CI)", fontsize=10, color=TEXT)
    fig.tight_layout(rect=(0, 0.12, 1, 0.95))
    fig.savefig(OUT / "fig_memory_by_budget.png", dpi=200)
    plt.close(fig)


def fig_outcomes(df):
    g = df[df["budget"] == "none"]
    fig, axes = plt.subplots(1, 2, figsize=(10, 3.4), sharey=True)
    for ax, kind in zip(axes, ["goal", "derived"]):
        d = g[g["kind"] == kind].groupby("arm")["outcome"].value_counts(normalize=True).unstack().reindex(ARMS).fillna(0) * 100
        left = np.zeros(len(ARMS))
        for o, c in OUTCOMES:
            v = d[o].values if o in d else np.zeros(len(ARMS))
            ax.barh(range(len(ARMS)), v, left=left, color=c, label=o, height=0.7, edgecolor="white", lw=1)
            left += v
        ax.set_yticks(range(len(ARMS)), [LABEL[a] for a in ARMS], fontsize=8)
        ax.invert_yaxis()
        ax.set_title("Goal settings" if kind == "goal" else "Derived settings", fontsize=9, color=TEXT)
        ax.set_xlabel("Share of answers (%), full memory, mean over models", fontsize=8, color=MUTED)
        style(ax)
        ax.grid(axis="x", color=GRID, lw=0.8)
        ax.grid(axis="y", visible=False)
    axes[0].legend(ncol=4, fontsize=8, frameon=False, loc="lower center", bbox_to_anchor=(1.0, 1.08))
    fig.tight_layout()
    fig.savefig(OUT / "fig_memory_outcomes.png", dpi=200)
    plt.close(fig)


def fig_extraction(E, models):
    o = E[E["kind"] == "onto"].groupby("model")[["true_pos", "gold", "extracted", "valid", "invalid"]].sum().reindex(models)
    rec = 100 * o["true_pos"] / o["gold"]
    prec = 100 * o["true_pos"] / o["extracted"].clip(lower=1)
    inv = 100 * o["invalid"] / (o["valid"] + o["invalid"]).clip(lower=1)
    fig, ax = plt.subplots(figsize=(1.6 * len(models) + 2, 3.2))
    x = np.arange(len(models))
    for k, (v, c, l) in enumerate([(rec, "#257de0", "Recall"), (prec, "#2a9d8f", "Precision"),
                                   (inv, "#c0392b", "Invalid records (dropped)")]):
        ax.bar(x + (k - 1) * 0.26, v, 0.24, color=c, label=l)
    ax.set_xticks(x, models, fontsize=8)
    ax.set_ylim(0, 100)
    ax.set_ylabel("%", fontsize=8, color=MUTED)
    ax.legend(ncol=3, fontsize=8, frameon=False, loc="lower center", bbox_to_anchor=(0.5, 1.0))
    style(ax)
    fig.tight_layout()
    fig.savefig(OUT / "fig_extraction.png", dpi=200)
    plt.close(fig)


def main():
    df, E, M = read("llm_raw"), read("extract"), read("memory")
    models = sorted(df["model"].unique(), key=lambda m: (size_of(m), m))
    budgets = sorted([b for b in df["budget"].unique() if b != "none"], key=float)
    S = summarize(df)
    S.to_csv(OUT / "summary.csv", index=False, float_format="%.2f")
    P = pooled(df, budgets + ["none"])
    P.to_csv(OUT / "stats_pooled.csv", index=False, float_format="%.6g")
    W = wilcoxon(df)
    fig_by_budget(S, models, budgets)
    fig_outcomes(df)
    fig_extraction(E, models)

    L = ["# Study 3 pilot: results", "",
         f"Generated by `analyze.py`: {len(models)} models, {df['seed'].nunique()} episodes each, 6 sessions "
         "per episode, 16 questions (12 goal settings, 4 derived settings) answered from long-term memory "
         "after the last session. Accuracy: mean over episodes, 95% bootstrap CI. Synthetic episodes; see "
         "README.md for the threats to validity.", ""]
    L += ["## Accuracy by memory budget", ""]
    for b in budgets + ["none"]:
        title = "Full memory (no budget)" if b == "none" else f"Budget {float(b) * 100:g}% of the raw memory"
        L += [f"### {title}", "", "| Arm | " + " | ".join(f"`{m}`" for m in models) + " | Mean |",
              "|---|" + "---|" * (len(models) + 1)]
        for a in ARMS:
            cells = []
            for m in models:
                r = S[(S["model"] == m) & (S["arm"] == a) & (S["budget"] == b)]
                cells.append("" if r.empty else f"{r['accuracy'].iloc[0]:.1f} [{r['ci_lo'].iloc[0]:.1f}, {r['ci_hi'].iloc[0]:.1f}]")
            mean = S[(S["arm"] == a) & (S["budget"] == b)]["accuracy"].mean()
            L.append(f"| {LABEL[a]} | " + " | ".join(cells) + f" | {mean:.1f} |")
        L.append("")
    L += ["### Full memory: outcomes and size (mean over models)", "",
          "| Arm | Correct | Stale | Wrong | Null | Goal acc. | Derived acc. | Memory tokens |",
          "|---|---|---|---|---|---|---|---|"]
    for a in ARMS:
        d = S[(S["arm"] == a) & (S["budget"] == "none")].mean(numeric_only=True)
        L.append(f"| {LABEL[a]} | {d['pct_correct']:.1f} | {d['pct_stale']:.1f} | {d['pct_wrong']:.1f} | "
                 f"{d['pct_null']:.1f} | {d['acc_goal']:.1f} | {d['acc_derived']:.1f} | {d['memory_tokens']:.0f} |")
    L.append("")
    if len(M):
        L += ["### Memory state after revision (full memory, mean over models, % of questions)", "",
              "| Arm | Current value active | Stale value active | Other wrong value active |", "|---|---|---|---|"]
        for a in [x for x in ARMS if x.startswith("onto")]:
            d = M[M["arm"] == a]
            L.append(f"| {LABEL[a]} | {100 * d['current_active'].mean():.1f} | {100 * d['stale_active'].mean():.1f} | "
                     f"{100 * d['other_active'].mean():.1f} |")
        L.append("")
    if len(E):
        L += ["## Extraction quality (ontology prompt, against the gold statements of each session)", "",
              "| Model | Recall | Precision | Invalid records dropped | Mean seconds per extraction |", "|---|---|---|---|---|"]
        for m in models:
            o = E[(E["model"] == m) & (E["kind"] == "onto")]
            L.append(f"| `{m}` | {100 * o['true_pos'].sum() / max(1, o['gold'].sum()):.1f} | "
                     f"{100 * o['true_pos'].sum() / max(1, o['extracted'].sum()):.1f} | "
                     f"{100 * o['invalid'].sum() / max(1, (o['valid'] + o['invalid']).sum()):.1f} | "
                     f"{E[E['model'] == m]['seconds'].mean():.1f} |")
        L.append("")
    L += ["## Statistical tests (pooled over models, GEE)", "",
          "Odds ratio of a correct answer, Ontology + DBR vs. each arm, adjusted for the model; 95% CI; "
          "\\* = Holm-adjusted p < 0.05. OR > 1 favors Ontology + DBR.", "",
          "| vs. | " + " | ".join(("full" if b == "none" else f"{float(b) * 100:g}%") for b in budgets + ["none"]) + " |",
          "|---|" + "---|" * (len(budgets) + 1)]
    for a in [x for x in ARMS if x != REF]:
        cells = []
        for b in budgets + ["none"]:
            r = P[(P["budget"] == b) & (P["arm"] == a)].iloc[0]
            cells.append(f"{r['or']:.2f} [{r['or_lo']:.2f}, {r['or_hi']:.2f}]{'*' if r['p_holm'] < 0.05 else ''}")
        L.append(f"| {LABEL[a]} | " + " | ".join(cells) + " |")
    sig = W["p_holm"] < 0.05
    L += ["", f"Per model and budget (paired Wilcoxon, Holm over {len(W)} tests): "
          f"{int((sig & (W['diff_pp'] > 0)).sum())} comparisons significantly favor Ontology + DBR, "
          f"{int((sig & (W['diff_pp'] < 0)).sum())} favor the other arm.", ""]
    (OUT / "summary.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    print("\n".join(L))


if __name__ == "__main__":
    main()
