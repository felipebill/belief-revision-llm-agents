"""Study 1 pilot without an LLM: compare forgetting policies on synthetic episodes.

Usage:  python run_pilot.py            (tuning + test, writes results/)
        python run_pilot.py --quick    (fewer episodes, for a smoke test)

Protocol (mirrors the Study 1 method at small scale):
  1. Budgets: moderate = 50% and tight = 25% of the median peak context of full
     history on the tuning episodes.
  2. Tuning: every tunable policy gets the same number of configurations (4),
     evaluated on 30 tuning episodes at the moderate budget with exact extraction,
     maximizing probe answerability (tie-break: fewer tokens processed). Parameters
     shared by uniform/weighted/dbr are tuned once on uniform and reused.
  3. Test: 100 new episodes x {moderate, tight} x extraction noise {0, 0.2, 0.4};
     parameters stay frozen. Noise only affects the policies that use the network.
"""
from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path

import numpy as np

from sim import generate, Episode, T_STEPS
from policies import POLICIES, tokens

HERE = Path(__file__).parent
OUT = HERE / "results"
PROBE_STEPS = list(range(20, T_STEPS + 1, 10))
ORDER = ["full", "random", "oldest", "supersede", "decay", "uniform", "weighted", "dbr"]
LABEL = {"full": "Full history (C1)", "random": "Random", "oldest": "Drop oldest (C2)",
         "supersede": "Supersession filter + drop oldest",
         "decay": "Time decay", "uniform": "Forgetting, uniform (C4a)",
         "weighted": "Forgetting, weighted (C4b)", "dbr": "DBR: forgetting + contraction (C5)"}


# ----------------------------------------------------------------- simulation
def simulate(ep: Episode, name: str, params: dict, B: float, seed: int):
    """Run one policy over an episode; return contexts at probe steps and costs."""
    pol = None if name == "full" else POLICIES[name](seed=seed, **params)
    ctx: list[int] = []
    snap, processed = {}, 0
    for t in range(T_STEPS + 1):
        ctx = ctx + ep.steps[t]
        if pol is not None:
            ctx = pol.apply(ep, ctx, t, B)
        processed += tokens(ep, ctx)
        if t in PROBE_STEPS:
            snap[t] = list(ctx)
    return snap, processed, (pol.events if pol else 0)


def probe_items(ep: Episode, t: int):
    """(goal, file, key evidence block, stale blocks about that file) for every
    file of every active goal that has been observed by step t."""
    last = max(b for s in ep.steps[:t + 1] for b in s)
    items = []
    for g in sorted(ep.active_goals(t)):
        for f in ep.goals[g].files:
            obs = [b for b in ep.blocks[:last + 1]
                   if b.kind in ("read", "edit", "commit") and b.obj == ("file", f)]
            if not obs:
                continue
            key = obs[-1]
            stale = {b.bid for b in obs if b.version != key.version}
            stale |= {c.bid for c in ep.blocks[:last + 1] if c.kind == "conclusion"
                      and any(s in stale for s in c.supports)}
            items.append((g, int(f), key.bid, stale))
    return items


def metrics(ep: Episode, snap: dict, processed: int, events: int) -> dict:
    T = T_STEPS
    ctx = set(snap[T])
    useful = [b.bid for b in ep.blocks if ep.useful(b, T)]
    obsolete = [b.bid for b in ep.blocks if ep.superseded(b, T)]
    ans, clean = [], []
    for t in PROBE_STEPS:
        c = set(snap[t])
        for g, f, key, stale in probe_items(ep, t):
            has = key in c
            ans.append(has and not (stale & c))
            clean.append(has)
    useful_tok = sum(ep.blocks[b].tokens for b in ctx if ep.useful(ep.blocks[b], T))
    return {
        "useful_retained": np.mean([b in ctx for b in useful]) if useful else np.nan,
        "obsolete_removed": np.mean([b not in ctx for b in obsolete]) if obsolete else np.nan,
        "answerable": float(np.mean(ans)),
        "key_evidence_present": float(np.mean(clean)),
        "precision_tokens": useful_tok / max(1, sum(ep.blocks[b].tokens for b in ctx)),
        "tokens_processed": processed,
        "removal_events": events,
    }


# ----------------------------------------------------------------- tuning
GRIDS = {
    "random": [{}], "oldest": [{}], "supersede": [{}],
    "decay": [{"tau": x} for x in (5, 10, 20, 40)],
    # theta_r on both sides of the guarantee v_min/V (1/6 with six uniform goals)
    "uniform": [{"theta_r": r, "theta_i": i} for r in (0.0, 0.2) for i in (0.02, 0.1)],
    "weighted": [{"w_s": w} for w in (0.1, 0.2, 0.35, 0.5)],
    "dbr": [{"lam": l, "theta_c": c} for l in (0.0, 0.5) for c in (0.4, 0.6)],
}


def run_many(name, params, seeds, B, noise=0.0):
    rows = []
    for s in seeds:
        ep = generate(s, noise)
        snap, proc, ev = simulate(ep, name, params, B, s)
        rows.append(metrics(ep, snap, proc, ev))
    return rows


def tune(tune_seeds, B):
    chosen = {"full": {}}
    log = []

    def best(name, base):
        scored = []
        for g in GRIDS[name]:
            p = {**base, **g}
            rows = run_many(name, p, tune_seeds, B)
            a = np.mean([r["answerable"] for r in rows])
            tp = np.mean([r["tokens_processed"] for r in rows])
            scored.append((-a, tp, json.dumps(p, sort_keys=True), p))
            log.append({"policy": name, "params": p, "answerable": round(a, 4),
                        "tokens_processed": round(tp)})
        return min(scored)[3]

    for n in ("random", "oldest", "supersede", "decay", "uniform"):
        chosen[n] = best(n, {})
    shared = {k: chosen["uniform"][k] for k in ("theta_r", "theta_i")}
    chosen["weighted"] = best("weighted", shared)
    chosen["dbr"] = best("dbr", chosen["weighted"])
    return chosen, log


# ----------------------------------------------------------------- stats
def boot_ci(x, n=2000, seed=0):
    x = np.asarray(x, float)
    x = x[~np.isnan(x)]
    rng = np.random.default_rng(seed)
    m = rng.choice(x, size=(n, len(x)), replace=True).mean(1)
    return float(x.mean()), float(np.percentile(m, 2.5)), float(np.percentile(m, 97.5))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--quick", action="store_true")
    a = ap.parse_args()
    n_tune, n_test = (8, 20) if a.quick else (30, 100)
    tune_seeds = list(range(1000, 1000 + n_tune))
    test_seeds = list(range(n_test))
    OUT.mkdir(exist_ok=True)

    peaks = [tokens(ep, [b.bid for b in ep.blocks]) for ep in map(generate, tune_seeds)]
    med = float(np.median(peaks))
    budgets = {"moderate": 0.5 * med, "tight": 0.25 * med}
    print(f"median peak {med:.0f} tokens; budgets {budgets}")

    params, log = tune(tune_seeds, budgets["moderate"])
    print("tuned:", params)
    (OUT / "params.json").write_text(json.dumps(
        {"budgets": budgets, "median_peak": med, "params": params, "tuning_log": log,
         "tune_seeds": tune_seeds, "test_seeds": test_seeds}, indent=1))

    raw = []
    for bname, B in budgets.items():
        for noise in (0.0, 0.2, 0.4):
            for name in ORDER:
                if noise > 0 and not (name in ("uniform", "weighted", "dbr")):
                    continue
                rows = run_many(name, params[name], test_seeds, B, noise)
                for s, r in zip(test_seeds, rows):
                    raw.append({"budget": bname, "noise": noise, "policy": name, "seed": s, **r})
            print("done", bname, noise)
    keys = list(raw[0].keys())
    with open(OUT / "raw.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, keys)
        w.writeheader()
        w.writerows(raw)

    # summary with bootstrap CIs; non-network policies reused across noise levels
    METRICS = ["useful_retained", "obsolete_removed", "answerable", "key_evidence_present", "precision_tokens",
               "tokens_processed", "removal_events"]
    full_tp = {s: r["tokens_processed"] for r in raw for s in [r["seed"]]
               if r["policy"] == "full" and r["budget"] == "moderate" and r["noise"] == 0}
    summary = []
    for bname in budgets:
        for noise in (0.0, 0.2, 0.4):
            for name in ORDER:
                src_noise = noise if name in ("uniform", "weighted", "dbr") else 0.0
                rows = [r for r in raw if r["budget"] == bname and r["noise"] == src_noise
                        and r["policy"] == name]
                row = {"budget": bname, "noise": noise, "policy": name}
                for m in METRICS:
                    vals = [r[m] for r in rows]
                    if m == "tokens_processed":
                        vals = [r[m] / full_tp[r["seed"]] for r in rows]
                    mean, lo, hi = boot_ci(vals)
                    row[m], row[m + "_lo"], row[m + "_hi"] = mean, lo, hi
                summary.append(row)
    with open(OUT / "summary.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, list(summary[0].keys()))
        w.writeheader()
        w.writerows(summary)

    # paired differences: dbr minus each baseline, answerable, moderate budget
    diffs = []
    for bname in budgets:
        for noise in (0.0, 0.2, 0.4):
            d = {r["seed"]: r["answerable"] for r in raw if r["policy"] == "dbr"
                 and r["budget"] == bname and r["noise"] == noise}
            for base in ("random", "oldest", "supersede", "decay", "uniform", "weighted"):
                bn = noise if base in ("uniform", "weighted") else 0.0
                b = {r["seed"]: r["answerable"] for r in raw if r["policy"] == base
                     and r["budget"] == bname and r["noise"] == bn}
                mean, lo, hi = boot_ci([d[s] - b[s] for s in test_seeds])
                diffs.append({"budget": bname, "noise": noise, "baseline": base,
                              "diff_answerable": mean, "lo": lo, "hi": hi})
    with open(OUT / "paired_diffs.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, list(diffs[0].keys()))
        w.writeheader()
        w.writerows(diffs)
    write_tables(summary, diffs)
    print("wrote", OUT)


def _fmt(r, m, pct=True):
    f = (lambda v: f"{100 * v:.1f}") if pct else (lambda v: f"{v:.2f}")
    return f"{f(r[m])} [{f(r[m + '_lo'])}, {f(r[m + '_hi'])}]"


def write_tables(summary, diffs):
    lines = []
    for bname in ("moderate", "tight"):
        lines.append(f"\n### Budget: {bname}, exact extraction (noise 0)\n")
        lines.append("| Policy | Useful retained (%) | Obsolete removed (%) | Answerable probes (%) "
                     "| Current evidence present (%) | Useful share of context (%) | Tokens processed (x C1) | Removal events |")
        lines.append("|---|---|---|---|---|---|---|---|")
        for r in summary:
            if r["budget"] == bname and r["noise"] == 0.0:
                lines.append(f"| {LABEL[r['policy']]} | {_fmt(r, 'useful_retained')} | "
                             f"{_fmt(r, 'obsolete_removed')} | {_fmt(r, 'answerable')} | "
                             f"{_fmt(r, 'key_evidence_present')} | {_fmt(r, 'precision_tokens')} | {_fmt(r, 'tokens_processed', False)} | "
                             f"{r['removal_events']:.1f} |")
    lines.append("\n### Extraction noise (answerable probes, %)\n")
    lines.append("| Budget | Policy | noise 0 | noise 0.2 | noise 0.4 |")
    lines.append("|---|---|---|---|---|")
    for bname in ("moderate", "tight"):
        for name in ("uniform", "weighted", "dbr"):
            cells = [_fmt(r, "answerable") for nz in (0.0, 0.2, 0.4) for r in summary
                     if r["budget"] == bname and r["noise"] == nz and r["policy"] == name]
            lines.append(f"| {bname} | {LABEL[name]} | " + " | ".join(cells) + " |")
    lines.append("\n### Paired difference, DBR (C5) minus baseline, answerable probes (pp)\n")
    lines.append("| Budget | Noise | vs. | Difference [95% CI] |")
    lines.append("|---|---|---|---|")
    for d in diffs:
        lines.append(f"| {d['budget']} | {d['noise']} | {LABEL[d['baseline']]} | "
                     f"{100 * d['diff_answerable']:+.1f} [{100 * d['lo']:+.1f}, {100 * d['hi']:+.1f}] |")
    (OUT / "tables.md").write_text("\n".join(lines).strip() + "\n")

    # LaTeX: main table, moderate budget
    tex = ["\\begin{table}[H]",
           "\\caption{\\label{tab:pilot} Pilot without LLM: moderate budget, exact extraction, "
           "100 synthetic episodes (mean and 95\\% bootstrap CI).}",
           "\\centering\\small",
           "\\begin{tabular}{lcccc}", "\\toprule",
           "Policy & Useful retained (\\%) & Obsolete removed (\\%) & Answerable (\\%) & Tokens ($\\times$C1) \\\\",
           "\\midrule"]
    for r in summary:
        if r["budget"] == "moderate" and r["noise"] == 0.0:
            tex.append(f"{LABEL[r['policy']]} & {_fmt(r, 'useful_retained')} & "
                       f"{_fmt(r, 'obsolete_removed')} & {_fmt(r, 'answerable')} & "
                       f"{_fmt(r, 'tokens_processed', False)} \\\\")
    tex += ["\\bottomrule", "\\end{tabular}", "\\fonte{Author's own}", "\\end{table}"]
    (OUT / "table_pilot.tex").write_text("\n".join(tex) + "\n")


if __name__ == "__main__":
    main()
