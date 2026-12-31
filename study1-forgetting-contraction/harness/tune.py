"""Run the tuning grid of the policies on the tuning split, at the moderate budget, and rank the configurations.

    python tune.py run C2 C3 C4a        # resumable: finished runs are skipped
    python tune.py rank C2 C3 C4a       # after the runs; evaluates what is missing
    python tune.py run C5 --base m=2 kappa=0.8 theta_i=0.1        # with the parameters chosen on C4a
    python tune.py run C6 --base m=2 --guidelines guidelines      # with the recent blocks chosen on C3
    python tune.py run C7 --base m=2 kappa=0.8 theta_i=0.1 relevance=combined   # with the parameters chosen on C4a
    python tune.py run C8 --base ... theta_c=0.5 discount=0 keep_i=0 max_tokens=400   # C5 and C7; nothing to choose

Six configurations of C2, C3 and C4a, four of C5, C6 and C7, one of C8; two runs per task and configuration, on 26 easy tasks (30 steps) and 12 medium
tasks (50 steps). The grid and the rule of choice were written before any of these runs (see DESIGN-DECISIONS.md).
"""
import argparse
import csv
import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).parent
MODEL, BUDGET, REPEATS = "qwen3.5:35b-iq3", 6000, 2
FULL = {"easy": "c1-qwen3.5-35b-iq3", "medium": "c1-medium12-35b"}   # C1 on the same tasks and seeds
STEPS = {"easy": 30, "medium": 50}
NAMES = {"m": "keep_recent"}

GRID = {
    "C2": [dict(m=m, kappa=k) for m in (2, 4, 1) for k in (0.5, 0.8)],
    "C3": [dict(m=m) for m in (1, 2, 4, 6)] + [dict(m=m, max_tokens=800) for m in (2, 4)],
    # the three measures of relevance, under the same strong and mild reduction
    "C4a": [dict(m=m, kappa=k, theta_i=0.1, relevance=r) for m, k in ((2, 0.5), (4, 0.8)) for r in ("names", "cosine", "combined")],
    "C5": [dict(theta_c=c, discount=d) for c in (0.3, 0.5) for d in (0, 0.5)],
    "C7": [dict(keep_i=i, max_tokens=t) for i in (0, 0.1) for t in (400, 800)],
    "C8": [{}],
}


def tasks():
    full = {k: sorted({f.name.rsplit(".s", 1)[0] for f in (HERE / "runs" / r).glob("*.s1.json")})
            for k, r in FULL.items()}
    assert (len(full["easy"]), len(full["medium"])) == (26, 12)
    return full


def configs(cond, base, guidelines):
    if cond == "C6":
        return [(dict(base), g) for g in sorted(Path(guidelines).glob("guideline-*.txt"))]
    return [({**base, **c}, None) for c in GRID[cond]]


def run_id(cond, params, guideline, size):
    text = "-".join(f"{k}{v}" for k, v in params.items())
    return "-".join(x for x in ("tune", cond, text, Path(guideline).stem if guideline else "", size) if x)


def call(*args):
    subprocess.run([sys.executable, *map(str, args)], cwd=HERE, check=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("action", choices=["run", "rank"])
    ap.add_argument("conditions", nargs="+", choices=["C2", "C3", "C4a", "C5", "C6", "C7", "C8"])
    ap.add_argument("--base", nargs="*", default=[], metavar="NAME=VALUE")
    ap.add_argument("--repeats", type=int, default=REPEATS, help="stop after this repeat, or rank with so many")
    ap.add_argument("--guidelines", default="guidelines")
    a = ap.parse_args()
    base = {k: v if k == "relevance" else json.loads(v) for k, v in (p.split("=", 1) for p in a.base)}
    ids = tasks()
    plan = [(c, p, g) for c in a.conditions for p, g in configs(c, base, a.guidelines)]
    if a.action == "run":
        # one repeat of every configuration before the second, so that a stop leaves a balanced set
        for repeat in range(1, a.repeats + 1):
            for cond, params, guide in plan:
                for size in ids:
                    extra = ["--guideline", guide] if guide else []
                    call("run.py", "--run-id", run_id(cond, params, guide, size), "--model", MODEL, "--condition", cond,
                         "--budget", BUDGET, "--max-steps", STEPS[size], "--repeats", repeat, *extra,
                         "--param", *(f"{NAMES.get(k, k)}={v}" for k, v in params.items()),
                         "--tasks", *ids[size])
        return
    rows = []
    for cond, params, guide in plan:
        solved, tokens, seconds, n = {}, 0, 0, 0
        for size in ids:
            rid = run_id(cond, params, guide, size)
            out = HERE / "runs" / rid
            files = sorted(out.glob("*.s*.json"))
            if len(files) != a.repeats * len(ids[size]):
                raise SystemExit(f"{rid}: {len(files)} runs, expected {a.repeats * len(ids[size])}")
            call("evaluate.py", "--run-id", rid, "--workers", 3)
            res = json.loads((out / "resolved.eval.json").read_text(encoding="utf-8"))
            runs = [json.loads(f.read_text(encoding="utf-8")) for f in files]
            solved[size] = sum(res[f.stem] for f in files)
            tokens += sum(r["prompt_tokens"] + r["output_tokens"] for r in runs)
            seconds += sum(r["elapsed_s"] for r in runs)
            n += len(files)
        rows.append({"condition": cond, "params": json.dumps(params),
                     "guideline": Path(guide).stem if guide else "", **solved, "rate": round(sum(solved.values()) / n, 4), "tokens_per_run": round(tokens / n),
                     "s_per_run": round(seconds / n)})
    rows.sort(key=lambda r: (r["condition"], -r["rate"], r["tokens_per_run"]))
    w = csv.DictWriter(sys.stdout, rows[0], lineterminator="\n")
    w.writeheader()
    w.writerows(rows)


if __name__ == "__main__":
    main()
