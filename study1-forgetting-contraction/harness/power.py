"""Power of the paired accuracy tests, from the resolve rate and run-to-run variation of a pilot.

    python power.py --run-id c1-llama3.1-8b --out ../pilot-swebench/power.md
    python power.py --rates 0.2 0.4 --icc 0.6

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
MARGIN = 0.05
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
    """Per-task solved flags of a run evaluated with evaluate.py."""
    res = json.loads((HERE / "runs" / run_id / "resolved.eval.json").read_text(encoding="utf-8"))
    by_task = {}
    for key, ok in res.items():
        by_task.setdefault(key.rsplit(".s", 1)[0], []).append(ok)
    return by_task


def describe(tasks):
    solved, runs, n = sum(map(sum, tasks.values())), sum(map(len, tasks.values())), len(tasks)
    lines = [f"Pilot: {solved} of {runs} runs solved ({solved / runs:.1%}); {sum(map(any, tasks.values()))} of {n} tasks "
             "solved at least once."]
    if solved == 0:
        lines.append(f"With no success, the one-sided 95% upper bound is {1 - 0.05 ** (1 / n):.0%} for the share of tasks "
                     f"solved at least once in this many runs, and {1 - 0.05 ** (1 / runs):.0%} for the resolve rate if the "
                     "runs were independent. The variance cannot be estimated, so the tables use assumed rates.")
        return lines, None
    m = np.array([np.mean(v) for v in tasks.values()])
    lo, hi = np.quantile(np.random.default_rng(0).choice(m, (10000, n)).mean(1), [0.025, 0.975])
    lines.append(f"95% interval of the resolve rate, bootstrap over tasks: {lo:.1%} to {hi:.1%}.")
    if min(map(len, tasks.values())) < 2:
        return lines, None
    w = float(np.mean([len(v) / (len(v) - 1) * np.mean(v) * (1 - np.mean(v)) for v in tasks.values()]))
    lines.append(f"Within-task variance w = {w:.3f}.")
    return lines, (solved / runs, w)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--run-id")
    ap.add_argument("--rates", type=float, nargs="*", default=[0.05, 0.1, 0.2, 0.3, 0.5])
    ap.add_argument("--icc", type=float, default=0.5, help="share of the variance that lies between tasks")
    ap.add_argument("--tau", type=float, default=0.0)
    ap.add_argument("--out")
    a = ap.parse_args()
    lines, scenarios = [], [(r, r * (1 - r) * (1 - a.icc), "assumed") for r in a.rates]
    if a.run_id:
        lines, estimate = describe(pilot(a.run_id))
        if estimate:
            scenarios.insert(0, (*estimate, "pilot"))
    lines += ["", f"Assumed rates use w = rate * (1 - rate) * {1 - a.icc:g} (half of the variance between tasks by default). "
              f"tau = {a.tau:g}.", "", f"Tasks needed for 80% power to show non-inferiority with margin {MARGIN} when the true "
              "difference is zero:", "", "| resolve rate | runs per task and condition | " + " | ".join(
                  f"alpha = {x}" for x in ALPHAS) + " |", "|---|---|---|---|"]
    for rate, w, src in scenarios:
        for k in (3, 10):
            need = [tasks_needed(2 * w / k + a.tau ** 2, MARGIN, al) for al in ALPHAS.values()]
            lines.append(f"| {rate:.0%} ({src}) | {k} | {need[0]} | {need[1]} |")
    lines += ["", "What the available tasks can decide. The detectable difference is the smallest true gain, in percentage "
              "points, found with 80% power by a superiority test; the power is that of the non-inferiority test "
              "(paired bootstrap, simulated).", "",
              f"| resolve rate | tasks | runs | detectable difference, alpha = 0.05 | alpha = 0.05/6 | power, margin {MARGIN}, "
              "alpha 0.05 |", "|---|---|---|---|---|---|"]
    for rate, w, src in scenarios:
        for name, n in POOLS.items():
            for k in (3, 10):
                det = [100 * detectable(2 * w / k + a.tau ** 2, n, al) for al in ALPHAS.values()]
                lines.append(f"| {rate:.0%} ({src}) | {n} ({name}) | {k} | {det[0]:.1f} | {det[1]:.1f} | "
                             f"{simulate(rate, w, n, k, 0.05, sims=400, boot=500):.0%} |")
    text = "\n".join(lines) + "\n"
    print(text)
    if a.out:
        Path(a.out).parent.mkdir(parents=True, exist_ok=True)
        Path(a.out).write_text(text, encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
