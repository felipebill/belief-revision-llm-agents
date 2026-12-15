"""Statistical analysis of the LLM stage: is C5's difference from each policy chance?

Reads every results/llm_raw_<model>_<budget>.csv and writes results/stats_analysis.md and
results/stats_comparisons.csv.

1. Per comparison (C5 vs. each of the 7 other policies, per model and budget), on the
   per-episode accuracy difference (20 paired episodes):
   - paired bootstrap 95% CI (2,000 resamples) and two-sided bootstrap p-value;
   - Wilcoxon signed-rank test (primary; zero differences dropped, two-sided);
   - paired Student t-test (robustness check).
   Holm correction is applied to each family of p-values (all models x budgets x policies).
   Effect size: difference in percentage points and paired Cohen's d_z.
2. Pooled per budget: logistic regression on every answer (correct = 0/1) with policy
   (reference C5) and LLM model as fixed effects, estimated by GEE with an exchangeable
   working correlation clustered by (model, episode), robust standard errors. Reports the
   odds ratio of each policy vs. C5 with 95% CI and p-value (Holm across budgets x policies).
   GEE is used instead of a mixed model because with 5 LLM models a random effect for the
   model is poorly estimated; clustering by episode handles the repeated questions.
"""
import csv
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats
import statsmodels.api as sm
import statsmodels.formula.api as smf
from statsmodels.stats.multitest import multipletests

from run_pilot import ORDER, LABEL
from compare_models import frac_of, size_of

OUT = Path(__file__).parent / "results"
OTHERS = [p for p in ORDER if p != "dbr"]
N_BOOT = 2000


def load() -> pd.DataFrame:
    frames = [pd.read_csv(f, encoding="utf-8") for f in sorted(OUT.glob("llm_raw_*.csv"))]
    df = pd.concat(frames, ignore_index=True)
    df["frac"] = df["budget"].map(frac_of)
    return df


def boot(d, rng):
    d = np.asarray(d, float)
    means = rng.choice(d, size=(N_BOOT, len(d)), replace=True).mean(1)
    lo, hi = np.percentile(means, [2.5, 97.5])
    # two-sided bootstrap p-value: share of resampled means on the other side of 0, doubled
    p = 2 * min((means <= 0).mean(), (means >= 0).mean())
    return lo, hi, min(1.0, max(p, 1 / N_BOOT))


def per_comparison(df):
    rows = []
    rng = np.random.default_rng(0)
    for (model, budget), g in df.groupby(["model", "budget"]):
        ep = g.groupby(["policy", "seed"])["correct"].mean().unstack("seed")
        for p in OTHERS:
            d = (ep.loc["dbr"] - ep.loc[p]).values
            lo, hi, pb = boot(d, rng)
            nz = d[d != 0]
            pw = stats.wilcoxon(nz).pvalue if len(nz) > 0 else 1.0
            pt = stats.ttest_rel(ep.loc["dbr"].values, ep.loc[p].values).pvalue if d.std() > 0 else 1.0
            dz = d.mean() / d.std(ddof=1) if d.std(ddof=1) > 0 else np.nan
            rows.append({"model": model, "budget": budget, "frac": frac_of(budget), "policy": p,
                         "diff_pp": 100 * d.mean(), "boot_lo": 100 * lo, "boot_hi": 100 * hi,
                         "p_boot": pb, "p_wilcoxon": pw, "p_t": float(np.nan_to_num(pt, nan=1.0)),
                         "cohen_dz": dz, "n_episodes": len(d)})
    r = pd.DataFrame(rows)
    for col in ("p_boot", "p_wilcoxon", "p_t"):
        r[col + "_holm"] = multipletests(r[col], method="holm")[1]
    return r


def pooled(df):
    rows = []
    for budget, g in df.groupby("budget"):
        g = g.copy()
        g["policy"] = pd.Categorical(g["policy"], categories=["dbr"] + OTHERS)
        g["cluster"] = g["model"] + "/" + g["seed"].astype(str)
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            m = smf.gee("correct ~ C(policy) + C(model)", groups="cluster", data=g,
                        family=sm.families.Binomial(), cov_struct=sm.cov_struct.Exchangeable()).fit()
        ci = m.conf_int()
        for p in OTHERS:
            k = f"C(policy)[T.{p}]"
            # odds ratio of C5 vs. the policy (>1 means C5 more likely to answer correctly)
            rows.append({"budget": budget, "frac": frac_of(budget), "policy": p,
                         "or_c5_vs_policy": float(np.exp(-m.params[k])),
                         "or_lo": float(np.exp(-ci.loc[k, 1])), "or_hi": float(np.exp(-ci.loc[k, 0])),
                         "p": float(m.pvalues[k]), "n_answers": len(g)})
    r = pd.DataFrame(rows)
    r["p_holm"] = multipletests(r["p"], method="holm")[1]
    return r


def fmt_p(p):
    return "<0.001" if p < 0.001 else f"{p:.3f}"


def main():
    df = load()
    models = sorted(df["model"].unique(), key=lambda m: (size_of(m), m))
    budgets = sorted(df["budget"].unique(), key=frac_of)
    comp = per_comparison(df)
    pool = pooled(df)
    comp.to_csv(OUT / "stats_comparisons.csv", index=False, float_format="%.6g")
    pool.to_csv(OUT / "stats_pooled.csv", index=False, float_format="%.6g")

    n = len(comp)
    sig = comp["p_wilcoxon_holm"] < 0.05
    L = ["# Statistical analysis of the LLM stage", "",
         "Generated by `stats_analysis.py` from `results/llm_raw_*.csv`. Exploratory analysis of a "
         "synthetic pilot: it tests whether differences are chance in this simulator, not whether "
         "they hold for real agents (see the threats to validity in README.md).", "",
         "## Methods", "",
         f"- **Unit:** the episode (20 per model and budget); accuracy per episode = share of correct "
         f"answers (about 7 questions). {len(models)} LLM models x {len(budgets)} budgets x "
         f"{len(OTHERS)} policies compared with C5 = **{n} comparisons**.",
         "- **Per comparison:** paired Wilcoxon signed-rank test on the episode differences "
         "(primary; zero differences dropped), paired Student t-test (robustness), and paired "
         f"bootstrap ({N_BOOT} resamples) with 95% CI and two-sided p-value. Effect size: mean "
         "difference in percentage points (pp) and paired Cohen's d_z.",
         f"- **Multiple comparisons:** Holm correction over all {n} p-values of each test.",
         "- **Pooled per budget:** logistic regression on every answer (0/1), policy (reference C5) "
         "and LLM model as fixed effects, GEE with exchangeable correlation clustered by (model, "
         "episode) and robust standard errors. Odds ratio > 1 means C5 is more likely to answer "
         "correctly than the policy. Holm over budgets x policies.", "",
         "## Summary", "",
         f"- After Holm correction (Wilcoxon), **{int(sig.sum())} of {n}** comparisons are significant "
         f"at 5%; {int((sig & (comp['diff_pp'] > 0)).sum())} favor C5 and "
         f"{int((sig & (comp['diff_pp'] < 0)).sum())} favor the other policy.",
         f"- Without correction, {int((comp['p_wilcoxon'] < 0.05).sum())} are significant "
         f"(Wilcoxon), {int((comp['p_t'] < 0.05).sum())} (t-test), "
         f"{int((comp['p_boot'] < 0.05).sum())} (bootstrap).",
         f"- Wilcoxon and t-test agree on significance after Holm in "
         f"{int(((comp['p_wilcoxon_holm'] < 0.05) == (comp['p_t_holm'] < 0.05)).sum())} of {n} comparisons; "
         f"after Holm the t-test finds {int((comp['p_t_holm'] < 0.05).sum())} significant "
         f"({int(((comp['p_t_holm'] < 0.05) & (comp['diff_pp'] > 0)).sum())} favoring C5).",
         "",
         "**Reading the per-comparison tests.** Each comparison has only 20 paired episodes, and many "
         "episode differences are exactly 0 (both policies answer everything right), which the "
         "Wilcoxon test drops. Its smallest attainable p-values are then of the order of 1e-4, while "
         f"Holm over {n} tests requires p < {0.05 / n:.1e} for the strongest comparison. The bootstrap "
         f"p-value cannot go below 1/{N_BOOT}, so it never survives Holm. The per-cell tests are "
         "therefore underpowered after correction; the pooled analysis below, which uses all answers "
         "of all models per budget, is the appropriate test of whether C5 differs from each policy.",
         ""]

    L += ["### Significant comparisons after Holm (Wilcoxon), per budget", "",
          "| Budget | vs. budgeted policies (6 x 5 models = 30) | vs. full history (5 models) |",
          "|---|---|---|"]
    for b in budgets:
        c = comp[comp["budget"] == b]
        cb, cf = c[c["policy"] != "full"], c[c["policy"] == "full"]
        def count(x):
            s = x["p_wilcoxon_holm"] < 0.05
            return (f"{int((s & (x['diff_pp'] > 0)).sum())} favor C5, "
                    f"{int((s & (x['diff_pp'] < 0)).sum())} against")
        L.append(f"| {100 * frac_of(b):g}% | {count(cb)} | {count(cf)} |")
    L.append("")

    L += ["## Pooled analysis per budget (all models)", "",
          "Odds ratio of a correct answer, C5 vs. each policy, adjusted for the LLM model.", "",
          "| vs. | " + " | ".join(f"{100 * frac_of(b):g}%" for b in budgets) + " |",
          "|---|" + "---|" * len(budgets)]
    for p in OTHERS:
        cells = []
        for b in budgets:
            r = pool[(pool["budget"] == b) & (pool["policy"] == p)].iloc[0]
            star = "*" if r["p_holm"] < 0.05 else ""
            cells.append(f"{r['or_c5_vs_policy']:.2f} [{r['or_lo']:.2f}, {r['or_hi']:.2f}]{star}")
        L.append(f"| {LABEL[p]} | " + " | ".join(cells) + " |")
    L += ["", "\\* Holm-adjusted p < 0.05. OR > 1 favors C5.", ""]

    L += ["## All comparisons", "",
          "Difference = C5 minus policy, in pp; p-values Holm-adjusted; **bold** = significant "
          "(Wilcoxon, Holm) at 5%.", ""]
    for m in models:
        L += [f"### `{m}`", "",
              "| Budget | vs. | Diff. (pp) [bootstrap 95% CI] | d_z | p Wilcoxon | p t-test | p bootstrap |",
              "|---|---|---|---|---|---|---|"]
        for b in budgets:
            for p in OTHERS:
                r = comp[(comp["model"] == m) & (comp["budget"] == b) & (comp["policy"] == p)].iloc[0]
                d = f"{r['diff_pp']:+.1f} [{r['boot_lo']:+.1f}, {r['boot_hi']:+.1f}]"
                if r["p_wilcoxon_holm"] < 0.05:
                    d = f"**{d}**"
                dz = "" if np.isnan(r["cohen_dz"]) else f"{r['cohen_dz']:+.2f}"
                L.append(f"| {100 * frac_of(b):g}% | {LABEL[p]} | {d} | {dz} | "
                         f"{fmt_p(r['p_wilcoxon_holm'])} | {fmt_p(r['p_t_holm'])} | {fmt_p(r['p_boot_holm'])} |")
        L.append("")
    (OUT / "stats_analysis.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    print("\n".join(L[:40]))


if __name__ == "__main__":
    main()
