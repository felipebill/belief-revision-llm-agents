"""Run tasks under one condition with a local model and collect predictions.

Example: python run.py --run-id c1-pilot --pilot --repeats 3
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
    ap.add_argument("--model", default="qwen3.5:4b")
    ap.add_argument("--condition", choices=policies.CONDITIONS, default="C1")
    ap.add_argument("--budget", type=int, help="token budget B, for every condition but C1")
    ap.add_argument("--guideline", help="summary guideline file, for C6")
    ap.add_argument("--param", nargs="*", default=[], metavar="NAME=VALUE", help="policy parameters, such as kappa=0.7")
    ap.add_argument("--tasks", nargs="*", help="instance ids")
    ap.add_argument("--pilot", action="store_true", help="the pilot tasks of tasks.csv")
    ap.add_argument("--repeats", type=int, default=1)
    ap.add_argument("--max-steps", type=int, default=30)
    ap.add_argument("--num-ctx", type=int, default=65536)
    ap.add_argument("--num-predict", type=int, default=768)
    ap.add_argument("--temperature", type=float, default=0.2)
    ap.add_argument("--actions", choices=agent.FORMATS, default="plain",
                    help="action format; openhands for models trained on its trajectories, only with C1")
    ap.add_argument("--presence-penalty", type=float, help="default: the one in the model file (1.5 for qwen3.5)")
    ap.add_argument("--think", action="store_true", help="turn on the reasoning phase of a reasoning model")
    a = ap.parse_args()
    if a.actions != "plain" and a.condition != "C1":
        ap.error("the policies read the plain format only")
    params = {}
    for k, v in (p.split("=", 1) for p in a.param):
        try:
            params[k] = json.loads(v)
        except ValueError:   # a word, such as relevance=cosine
            params[k] = v
    try:
        policies.make(a.condition, a.budget, a.guideline, **params)
    except (ValueError, TypeError, OSError) as e:
        ap.error(str(e))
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
            policy = policies.make(a.condition, a.budget, a.guideline, **params)
            options = {"num_ctx": a.num_ctx, "num_predict": a.num_predict, "temperature": a.temperature,
                       "top_p": 0.9, "seed": seed}
            if a.presence_penalty is not None:
                options["presence_penalty"] = a.presence_penalty
            try:
                summary, patch = agent.run_task(data[iid], policy, a.model, options, a.max_steps, log,
                                                think=a.think, actions=a.actions)
            except (subprocess.SubprocessError, OSError) as e:   # keep the batch going; the task is rerun next time
                print(iid, "FAILED", repr(e)[:300], flush=True)
                continue
            done.write_text(json.dumps({**summary, "model": a.model, "patch": patch}, indent=1),
                            encoding="utf-8", newline="\n")
            print(iid, seed, {k: summary[k] for k in ("status", "steps", "peak_context", "patch_lines", "elapsed_s")},
                  flush=True)


if __name__ == "__main__":
    main()
