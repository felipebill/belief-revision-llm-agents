"""Tables, figures and statistics of the Study 2 pilot.

Reads every results/llm_raw_<model>.csv written by run_llm.py and writes:
  results/summary.md            accuracy tables, outcome breakdown and statistical tests
  results/summary.csv           accuracy per model, experiment, budget and policy (95% CI)
  results/stats_pooled.csv      pooled GEE odds ratios (DBR vs. each policy)
  results/fig_selection_by_budget.png  experiment A: accuracy by budget, one panel per model
  results/fig_selection_outcomes.png   experiment A: correct / stale / wrong / null per policy
  results/fig_focus.png         experiment B: accuracy per focus policy and model

Statistics (exploratory). Per budget, logistic regression on every answer (correct = 0/1),
with policy (reference: DBR) and LLM model as fixed effects, estimated by GEE with an
exchangeable working correlation clustered by (model, episode) and robust standard errors.
Odds ratio > 1 means DBR is more likely to answer correctly. Holm correction over all
budgets x policies of an experiment. Per model and budget, a paired Wilcoxon test on the
episode accuracies (Holm over all such tests) is reported as a count.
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

from policies import SELECTION, FOCUS, LABEL

OUT = Path(__file__).parent / "results"
TEXT, MUTED, GRID = "#191919", "#666666", "#e6e6e6"
COLOR = {"retrieval": "#9a9a9a", "recency": "#257de0", "majority": "#2a9d8f", "prior": "#e9b10a",
         "dbr_norel": "#b07cd8", "dbr": "#f47230", "full": "#191919",
         "f_random": "#9a9a9a", "f_fixed": "#257de0", "f_rag": "#2a9d8f", "f_dbr": "#f47230"}
OUTCOMES = [("correct", "#2a9d8f"), ("stale", "#f47230"), ("wrong", "#c0392b"), ("null", "#bdbdbd")]
N_BOOT = 2000


def size_of(model):
    m = re.search(r":(\d+(?:\.\d+)?)b", model)
    return float(m.group(1)) if m else 99.0


def boot_ci(x, seed=0):
    x = np.asarray(x, float)
    rng = np.random.default_rng(seed)
    m = rng.choice(x, size=(N_BOOT, len(x)), replace=True).mean(1)
    return float(x.mean()), float(np.percentile(m, 2.5)), float(np.percentile(m, 97.5))


def load():
    df = pd.concat([pd.read_csv(f, encoding="utf-8", dtype={"budget": str})
                    for f in sorted(OUT.glob("llm_raw_*.csv"))], ignore_index=True)
    # pandas reads the outcome label "null" as NaN; restore it so null answers are counted
    df["outcome"] = df["outcome"].fillna("null")
    return df


def summarize(df):
    rows = []
    for (m, e, b, p), g in df.groupby(["model", "experiment", "budget", "policy"]):
        acc = g.groupby("seed")["correct"].mean().values
        a, lo, hi = boot_ci(acc)
        oc = g["outcome"].value_counts(normalize=True)
        rows.append({"model": m, "experiment": e, "budget": b, "policy": p,
                     "accuracy": 100 * a, "ci_lo": 100 * lo, "ci_hi": 100 * hi,
                     **{f"pct_{o}": 100 * float(oc.get(o, 0)) for o, _ in OUTCOMES},
                     "current_in_context": 100 * g["current_in_context"].mean(),
                     "context_tokens": g.groupby("seed")["context_tokens"].first().mean(),
                     "episodes": g["seed"].nunique()})
    return pd.DataFrame(rows)


def gee(g, ref, others):
    g = g.copy()
    g["policy"] = pd.Categorical(g["policy"], categories=[ref] + others)
    g["cluster"] = g["model"] + "/" + g["seed"].astype(str)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        terms = "C(policy) + C(model)" if g["model"].nunique() > 1 else "C(policy)"
        m = smf.gee(f"correct ~ {terms}", groups="cluster", data=g,
                    family=sm.families.Binomial(), cov_struct=sm.cov_struct.Exchangeable()).fit()
    ci = m.conf_int()
    out = []
    for p in others:
        k = f"C(policy)[T.{p}]"
        out.append({"policy": p, "or": float(np.exp(-m.params[k])), "or_lo": float(np.exp(-ci.loc[k, 1])),
                    "or_hi": float(np.exp(-ci.loc[k, 0])), "p": float(m.pvalues[k])})
    return out


def pooled(df):
    rows = []
    A = df[df["experiment"] == "A"]
    full = A[A["budget"] == "none"]
    for b in sorted(A.loc[A["budget"] != "none", "budget"].unique(), key=float):
        g = pd.concat([A[A["budget"] == b], full])
        for r in gee(g, "dbr", [p for p in SELECTION if p != "dbr"] + ["full"]):
            rows.append({"experiment": "A", "budget": b, **r})
    B = df[df["experiment"] == "B"]
    if len(B):
        for r in gee(B, "f_dbr", [p for p in FOCUS if p != "f_dbr"]):
            rows.append({"experiment": "B", "budget": "calls", **r})
    r = pd.DataFrame(rows)
    for e in r["experiment"].unique():
        idx = r["experiment"] == e
        r.loc[idx, "p_holm"] = multipletests(r.loc[idx, "p"], method="holm")[1]
    return r


def per_model_wilcoxon(df):
    rows = []
    for (m, e, b), g in df.groupby(["model", "experiment", "budget"]):
        if b == "none":
            continue
        ref = "dbr" if e == "A" else "f_dbr"
        ep = g.groupby(["policy", "seed"])["correct"].mean().unstack("seed")
        others = [p for p in ep.index if p != ref]
        if e == "A":
            fullrow = df[(df["model"] == m) & (df["budget"] == "none")].groupby("seed")["correct"].mean()
            ep.loc["full"] = fullrow.reindex(ep.columns).values
            others.append("full")
        for p in others:
            d = (ep.loc[ref] - ep.loc[p]).values
            nz = d[d != 0]
            pw = stats.wilcoxon(nz).pvalue if len(nz) > 0 else 1.0
            rows.append({"model": m, "experiment": e, "budget": b, "policy": p,
                         "diff_pp": 100 * d.mean(), "p": pw})
    r = pd.DataFrame(rows)
    r["p_holm"] = multipletests(r["p"], method="holm")[1]
    return r


def style(ax):
    ax.spines[["top", "right"]].set_visible(False)
    ax.spines[["left", "bottom"]].set_color(MUTED)
    ax.tick_params(colors=MUTED, labelsize=8)
    ax.grid(axis="y", color=GRID, lw=0.8)
    ax.set_axisbelow(True)


def fig_by_budget(S, models):
    A = S[(S["experiment"] == "A") & (S["budget"] != "none")]
    n = len(models)
    fig, axes = plt.subplots(1, n, figsize=(3.2 * n, 3.6), sharey=True, squeeze=False)
    for ax, m in zip(axes[0], models):
        d = A[A["model"] == m]
        for p in SELECTION:
            x = d[d["policy"] == p].copy()
            x["f"] = x["budget"].astype(float) * 100
            x = x.sort_values("f")
            lw = 2.4 if p == "dbr" else 1.6
            ax.plot(x["f"], x["accuracy"], marker="o", ms=4, lw=lw, color=COLOR[p], label=LABEL[p])
            if p == "dbr":
                ax.fill_between(x["f"], x["ci_lo"], x["ci_hi"], color=COLOR[p], alpha=0.15, lw=0)
        full = S[(S["model"] == m) & (S["budget"] == "none")]
        if len(full):
            ax.axhline(full["accuracy"].iloc[0], color=COLOR["full"], ls="--", lw=1.2, label=LABEL["full"])
        ax.set_title(m, fontsize=9, color=TEXT)
        ax.set_xticks([15, 25, 37.5, 50, 75], ["15", "25", "37.5", "50", "75"])
        ax.set_xlabel("Token budget (% of full pool)", fontsize=8, color=MUTED)
        style(ax)
    axes[0][0].set_ylabel("Accuracy (%)", fontsize=8, color=MUTED)
    axes[0][0].set_ylim(0, 100)
    h, l = axes[0][0].get_legend_handles_labels()
    fig.legend(h, l, loc="lower center", ncol=4 if n < 4 else 7, fontsize=8, frameon=False)
    fig.suptitle("Study 2 pilot, selection: accuracy by budget (DBR band = 95% CI)", fontsize=10, color=TEXT)
    fig.tight_layout(rect=(0, 0.12, 1, 0.95))
    fig.savefig(OUT / "fig_selection_by_budget.png", dpi=200)
    plt.close(fig)


def fig_outcomes(S, budget="0.25"):
    A = S[(S["experiment"] == "A") & ((S["budget"] == budget) | (S["budget"] == "none"))]
    pols = ["full"] + SELECTION
    d = A.groupby("policy")[[f"pct_{o}" for o, _ in OUTCOMES]].mean().reindex(pols)
    fig, ax = plt.subplots(figsize=(7.5, 3.4))
    left = np.zeros(len(pols))
    for o, c in OUTCOMES:
        v = d[f"pct_{o}"].values
        ax.barh(range(len(pols)), v, left=left, color=c, label=o, height=0.7, edgecolor="white", lw=1)
        left += v
    ax.set_yticks(range(len(pols)))
    ax.set_yticklabels([LABEL[p] + (" " if p == "full" else f" ({float(budget) * 100:g}%)") for p in pols], fontsize=8)
    ax.invert_yaxis()
    ax.set_xlabel("Share of answers (%), mean over models", fontsize=8, color=MUTED)
    ax.legend(ncol=4, fontsize=8, frameon=False, loc="lower center", bbox_to_anchor=(0.5, 1.0))
    style(ax)
    ax.grid(axis="x", color=GRID, lw=0.8)
    ax.grid(axis="y", visible=False)
    fig.tight_layout()
    fig.savefig(OUT / "fig_selection_outcomes.png", dpi=200)
    plt.close(fig)


def fig_focus(S, models):
    B = S[S["experiment"] == "B"]
    if not len(B):
        return
    fig, ax = plt.subplots(figsize=(1.6 * len(models) + 2, 3.4))
    w = 0.8 / len(FOCUS)
    for k, p in enumerate(FOCUS):
        d = B[B["policy"] == p].set_index("model").reindex(models)
        x = np.arange(len(models)) + (k - (len(FOCUS) - 1) / 2) * w
        ax.bar(x, d["accuracy"], w * 0.92, color=COLOR[p], label=LABEL[p])
        ax.errorbar(x, d["accuracy"], yerr=[d["accuracy"] - d["ci_lo"], d["ci_hi"] - d["accuracy"]],
                    fmt="none", ecolor=TEXT, lw=0.8, capsize=2)
    ax.set_xticks(range(len(models)))
    ax.set_xticklabels(models, fontsize=8)
    ax.set_ylabel("Accuracy (%)", fontsize=8, color=MUTED)
    ax.set_ylim(0, 100)
    ax.legend(ncol=2, fontsize=8, frameon=False, loc="lower center", bbox_to_anchor=(0.5, 1.0))
    style(ax)
    fig.tight_layout()
    fig.savefig(OUT / "fig_focus.png", dpi=200)
    plt.close(fig)


def fmt_p(p):
    return "<0.001" if p < 0.001 else f"{p:.3f}"


def main():
    df = load()
    models = sorted(df["model"].unique(), key=lambda m: (size_of(m), m))
    S = summarize(df)
    S.to_csv(OUT / "summary.csv", index=False, float_format="%.2f")
    P = pooled(df)
    P.to_csv(OUT / "stats_pooled.csv", index=False, float_format="%.6g")
    W = per_model_wilcoxon(df)
    fig_by_budget(S, models)
    fig_outcomes(S)
    fig_focus(S, models)

    budgets = sorted(S.loc[(S["experiment"] == "A") & (S["budget"] != "none"), "budget"].unique(), key=float)
    L = ["# Study 2 pilot: results", "",
         f"Generated by `analyze.py` from {len(models)} models, {df['seed'].nunique()} episodes each, "
         "12 questions per episode. Accuracy = share of goal facts whose current value the model "
         "answered, mean over episodes with 95% bootstrap CI. Synthetic episodes: see README.md for "
         "the threats to validity.", ""]
    L += ["## Experiment A: selection under a token budget", ""]
    for b in budgets:
        L += [f"### Budget {float(b) * 100:g}% of the full pool", "",
              "| Policy | " + " | ".join(f"`{m}`" for m in models) + " |", "|---|" + "---|" * len(models)]
        for p in ["full"] + SELECTION:
            bb = "none" if p == "full" else b
            cells = []
            for m in models:
                r = S[(S["model"] == m) & (S["experiment"] == "A") & (S["budget"] == bb) & (S["policy"] == p)]
                cells.append("" if r.empty else f"{r['accuracy'].iloc[0]:.1f} [{r['ci_lo'].iloc[0]:.1f}, {r['ci_hi'].iloc[0]:.1f}]")
            L.append(f"| {LABEL[p]} | " + " | ".join(cells) + " |")
        L.append("")
    L += ["### Outcomes at 25% budget (mean over models, % of answers)", "",
          "| Policy | Correct | Stale | Wrong | Null | Current value in context | Context tokens |",
          "|---|---|---|---|---|---|---|"]
    for p in ["full"] + SELECTION:
        bb = "none" if p == "full" else "0.25"
        d = S[(S["experiment"] == "A") & (S["budget"] == bb) & (S["policy"] == p)].mean(numeric_only=True)
        L.append(f"| {LABEL[p]} | {d['pct_correct']:.1f} | {d['pct_stale']:.1f} | {d['pct_wrong']:.1f} | "
                 f"{d['pct_null']:.1f} | {d['current_in_context']:.1f} | {d['context_tokens']:.0f} |")
    L.append("")
    L += ["## Experiment B: focus under a budget of tool calls (2 per goal)", "",
          "| Policy | " + " | ".join(f"`{m}`" for m in models) + " | Tokens |", "|---|" + "---|" * (len(models) + 1)]
    for p in FOCUS:
        cells = []
        for m in models:
            r = S[(S["model"] == m) & (S["experiment"] == "B") & (S["policy"] == p)]
            cells.append("" if r.empty else f"{r['accuracy'].iloc[0]:.1f} [{r['ci_lo'].iloc[0]:.1f}, {r['ci_hi'].iloc[0]:.1f}]")
        tk = S[(S["experiment"] == "B") & (S["policy"] == p)]["context_tokens"].mean()
        L.append(f"| {LABEL[p]} | " + " | ".join(cells) + f" | {tk:.0f} |")
    L.append("")
    L += ["## Statistical tests (pooled over models, GEE)", "",
          "Odds ratio of a correct answer, DBR vs. each policy, adjusted for the model; 95% CI; "
          "\\* = Holm-adjusted p < 0.05. OR > 1 favors DBR.", "",
          "| vs. | " + " | ".join(f"{float(b) * 100:g}%" for b in budgets) + " |", "|---|" + "---|" * len(budgets)]
    for p in [x for x in SELECTION if x != "dbr"] + ["full"]:
        cells = []
        for b in budgets:
            r = P[(P["experiment"] == "A") & (P["budget"] == b) & (P["policy"] == p)].iloc[0]
            cells.append(f"{r['or']:.2f} [{r['or_lo']:.2f}, {r['or_hi']:.2f}]{'*' if r['p_holm'] < 0.05 else ''}")
        L.append(f"| {LABEL[p]} | " + " | ".join(cells) + " |")
    L.append("")
    PB = P[P["experiment"] == "B"]
    if len(PB):
        L += ["Focus (DBR focus vs. each policy):", "", "| vs. | OR [95% CI] | p (Holm) |", "|---|---|---|"]
        for _, r in PB.iterrows():
            L.append(f"| {LABEL[r['policy']]} | {r['or']:.2f} [{r['or_lo']:.2f}, {r['or_hi']:.2f}] | {fmt_p(r['p_holm'])} |")
        L.append("")
    sig = W["p_holm"] < 0.05
    L += [f"Per model and budget (paired Wilcoxon on episode accuracy, Holm over {len(W)} tests): "
          f"{int((sig & (W['diff_pp'] > 0)).sum())} comparisons significantly favor DBR, "
          f"{int((sig & (W['diff_pp'] < 0)).sum())} significantly favor the other policy.", ""]
    (OUT / "summary.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    print("\n".join(L))


if __name__ == "__main__":
    main()
