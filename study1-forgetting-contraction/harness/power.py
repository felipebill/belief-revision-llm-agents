"""Power of the paired accuracy tests, from the resolve rate and run-to-run variation of a pilot.

    python power.py --run-id c1-llama3.1-8b --out ../pilot-swebench/power.md
    python power.py --rate 0.3 --within 0.10

Model: task j is solved with probability p_j in one run, and the two conditions share p_j (true
difference zero, the usual planning case for non-inferiority). With k runs per condition the
paired difference D_j has variance 2*w/k + tau^2, where w = E[p_j(1-p_j)] is the within-task
variance and tau is the standard deviation of a policy-by-task effect. tau = 0 is the best case.
"""
import argparse
import json
import math
from pathlib import Path
from statistics import NormalDist

import numpy as np

HERE = Path(__file__).parent
Z = NormalDist()
POOLS = {"tier A": 45, "tiers A+B": 103, "SWE-bench Lite": 300}
MARGIN = 0.03
ALPHAS = {"0.05 (single test)": 0.05, "0.05/6 (first Holm step)": 0.05 / 6}


def tasks_needed(var, effect, alpha, power=0.8):
    return math.ceil((Z.inv_cdf(1 - alpha) + Z.inv_cdf(power)) ** 2 * var / effect ** 2)


def detectable(var, n, alpha, power=0.8):
    return (Z.inv_cdf(1 - alpha) + Z.inv_cdf(power)) * math.sqrt(var / n)


def simulate(rate, within, n, k, alpha, margin=MARGIN, sims=1000, boot=1000, seed=0):
    """Power of the non-inferiority test with the paired bootstrap of the paper (percentile bound)."""
    rng = np.random.default_rng(seed)
    icc = min(max(1 - within / (rate * (1 - rate)), 1e-3), 1 - 1e-3)
    s = 1 / icc - 1
    passed = 0
    for _ in range(sims):
        p = rng.beta(rate * s, (1 - rate) * s, n)
        d = (rng.binomial(k, p) - rng.binomial(k, p)) / k
        means = rng.multinomial(n, np.full(n, 1 / n), boot) @ d / n
        passed += np.quantile(means, alpha) > -margin
    return passed / sims


def pilot(run_id):
    """Per-task solved counts of a run evaluated with evaluate.py."""
    res = json.loads((HERE / "runs" / run_id / "resolved.eval.json").read_text(encoding="utf-8"))
    by_task = {}
    for key, ok in res.items():
        by_task.setdefault(key.rsplit(".s", 1)[0], []).append(ok)
    return by_task


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--run-id")
    ap.add_argument("--rate", type=float)
    ap.add_argument("--within", type=float, help="within-task variance; default: the pilot estimate")
    ap.add_argument("--tau", type=float, default=0.0)
    ap.add_argument("--out")
    a = ap.parse_args()
    lines = []
    if a.run_id:
        t = pilot(a.run_id)
        k = min(len(v) for v in t.values())
        solved, runs = sum(map(sum, t.values())), sum(map(len, t.values()))
        rate = solved / runs
        within = float(np.mean([len(v) / (len(v) - 1) * np.mean(v) * (1 - np.mean(v)) for v in t.values()])) \
            if k > 1 else rate * (1 - rate)
        rng = np.random.default_rng(0)
        m = np.array([np.mean(v) for v in t.values()])
        lo, hi = np.quantile(rng.choice(m, (10000, len(m))).mean(1), [0.025, 0.975])
        lines += [f"Pilot: {solved} of {runs} runs solved ({rate:.1%}), {sum(any(v) for v in t.values())} of {len(t)} "
                  f"tasks solved at least once.", f"95% interval of the rate, bootstrap over tasks: {lo:.1%} to {hi:.1%}. "
                  f"Tasks solved in every run: {sum(all(v) for v in t.values())}.", f"Within-task variance w = {within:.3f}.", ""]
    if a.rate is not None:
        rate = a.rate
    if a.within is not None:
        within = a.within
    if a.rate is not None and a.within is None and not a.run_id:
        ap.error("--rate needs --within")
    lines += [f"Tasks needed for 80% power to show non-inferiority with margin {MARGIN} "
              f"(true difference 0, tau = {a.tau}):", "",
              "| runs per task and condition | " + " | ".join(f"alpha = {x}" for x in ALPHAS) + " |", "|---|---|---|"]
    for k in (1, 3, 5, 10, 20):
        var = 2 * within / k + a.tau ** 2
        lines.append(f"| {k} | " + " | ".join(str(tasks_needed(var, MARGIN, al)) for al in ALPHAS.values()) + " |")
    lines += ["", "Smallest accuracy difference (percentage points) detectable with 80% power by the paired tests:", "",
              "| tasks | runs | " + " | ".join(f"alpha = {x}" for x in ALPHAS) + " | simulated power of the "
              "non-inferiority test, margin 0.03, alpha 0.05 |", "|---|---|---|---|---|"]
    for name, n in POOLS.items():
        for k in (3, 10):
            var = 2 * within / k + a.tau ** 2
            sim = simulate(rate, within, n, k, 0.05) if 0 < rate < 1 and within > 0 else float("nan")
            lines.append(f"| {n} ({name}) | {k} | " + " | ".join(f"{100 * detectable(var, n, al):.1f}"
                         for al in ALPHAS.values()) + f" | {sim:.0%} |")
    text = "\n".join(lines) + "\n"
    print(text)
    if a.out:
        Path(a.out).parent.mkdir(parents=True, exist_ok=True)
        Path(a.out).write_text(text, encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
