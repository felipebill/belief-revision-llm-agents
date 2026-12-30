"""Run tasks under one condition with a local model and collect predictions.

Example: python run.py --run-id c1-pilot --model llama3.1:8b --pilot
"""
import argparse
import csv
import json
import subprocess
from pathlib import Path

import agent
import policies
from select_tasks import load

HERE = Path(__file__).parent


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--run-id", required=True)
    ap.add_argument("--model", default="llama3.1:8b")
    ap.add_argument("--condition", choices=["C1", "C2"], default="C1")
    ap.add_argument("--budget", type=int, help="token budget B, for C2")
    ap.add_argument("--tasks", nargs="*", help="instance ids")
    ap.add_argument("--pilot", action="store_true", help="the pilot tasks of tasks.csv")
    ap.add_argument("--repeats", type=int, default=1)
    ap.add_argument("--max-steps", type=int, default=30)
    ap.add_argument("--num-ctx", type=int, default=16384)
    ap.add_argument("--num-predict", type=int, default=768)
    ap.add_argument("--temperature", type=float, default=0.2)
    ap.add_argument("--no-think", action="store_true", help="turn off the reasoning phase of a reasoning model")
    a = ap.parse_args()
    if a.condition == "C2" and not a.budget:
        ap.error("C2 needs --budget")
    ids = a.tasks or []
    if a.pilot:
        with open(HERE / "tasks.csv", encoding="utf-8") as f:
            ids = [r["instance_id"] for r in csv.DictReader(f) if r["pilot"] == "1"]
    data = {r["instance_id"]: r for r in load()}
    out = HERE / "runs" / a.run_id
    out.mkdir(parents=True, exist_ok=True)
    for seed in range(1, a.repeats + 1):
        for iid in ids:
            log = out / f"{iid}.s{seed}.jsonl"
            done = out / f"{iid}.s{seed}.json"
            if done.exists():
                continue
            policy = policies.FullHistory() if a.condition == "C1" else policies.DropOldest(a.budget)
            options = {"num_ctx": a.num_ctx, "num_predict": a.num_predict, "temperature": a.temperature,
                       "top_p": 0.9, "seed": seed}
            try:
                summary, patch = agent.run_task(data[iid], policy, a.model, options, a.max_steps, log,
                                                think=False if a.no_think else None)
            except (subprocess.SubprocessError, OSError) as e:   # keep the batch going; the task is rerun next time
                print(iid, "FAILED", repr(e)[:300], flush=True)
                continue
            done.write_text(json.dumps({**summary, "model": a.model, "patch": patch}, indent=1),
                            encoding="utf-8", newline="\n")
            print(iid, seed, {k: summary[k] for k in ("status", "steps", "peak_context", "patch_lines", "elapsed_s")},
                  flush=True)


if __name__ == "__main__":
    main()
