"""Summarize an evaluated run: one CSV row per run and the peak context distribution.

    python summarize.py --run-id c1-llama3.1-8b --out ../pilot-swebench
"""
import argparse
import csv
import json
from collections import Counter
from pathlib import Path

import numpy as np

HERE = Path(__file__).parent
FIELDS = ["instance_id", "seed", "resolved", "status", "steps", "invalid_actions", "patch_lines", "peak_context",
          "prompt_tokens", "cached_tokens", "evaluated_tokens", "output_tokens", "wall_s", "elapsed_s"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--run-id", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    src, out = HERE / "runs" / a.run_id, Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    resolved = json.loads((src / "resolved.eval.json").read_text(encoding="utf-8"))
    rows = []
    for p in sorted(src.glob("*.s*.json")):
        r = json.loads(p.read_text(encoding="utf-8"))
        rows.append({**{k: r.get(k) for k in FIELDS}, "resolved": int(resolved[p.stem])})
    with open(out / f"{a.run_id}.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, FIELDS, lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    q = lambda k: [round(float(x), 1) for x in np.quantile([r[k] for r in rows], [0, .25, .5, .75, .9, 1])]
    print(len(rows), "runs, resolved", sum(r["resolved"] for r in rows), dict(Counter(r["status"] for r in rows)))
    print("runs with an empty patch:", sum(r["patch_lines"] == 0 for r in rows))
    for k in ("peak_context", "steps", "wall_s", "elapsed_s"):
        print(f"{k}: min, quartiles, p90, max =", q(k))
    total = {k: sum(r[k] for r in rows) for k in FIELDS[8:]}
    print("tokens reused from the KV cache:", f"{total['cached_tokens'] / total['prompt_tokens']:.1%}", total)
    per_task = {}
    for r in rows:
        per_task.setdefault(r["instance_id"], []).append(r)
    for t, v in sorted(per_task.items()):
        print(t, "resolved", [r["resolved"] for r in v], "peak", [r["peak_context"] for r in v])


if __name__ == "__main__":
    main()
