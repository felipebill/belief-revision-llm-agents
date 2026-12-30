"""Evaluate a run (or the reference patches) with the official SWE-bench harness.

    python evaluate.py --run-id c1-pilot
    python evaluate.py --gold --tasks django__django-11179

On Windows the harness writes patches in cp1252 with CRLF, which breaks `git apply` in the
container, so text writes are forced to UTF-8 with LF before it starts.
"""
import argparse
import json
import os
import pathlib
import runpy
import sys

HERE = pathlib.Path(__file__).parent


def force_lf():
    original = pathlib.Path.write_text

    def write_text(self, data, encoding=None, errors=None, newline=None):
        return original(self, data, encoding=encoding or "utf-8", errors=errors, newline=newline or "\n")

    pathlib.Path.write_text = write_text


def harness(predictions, run_id, tasks, workers):
    sys.argv = ["run_evaluation", "--dataset_name", "SWE-bench/SWE-bench_Lite", "--split", "test",
                "--predictions_path", str(predictions), "--run_id", run_id, "--max_workers", str(workers),
                "--instance_ids", *tasks]
    try:
        runpy.run_module("swebench.harness.run_evaluation", run_name="__main__", alter_sys=True)
    except SystemExit as e:
        if e.code:
            raise


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--run-id", default="gold")
    ap.add_argument("--gold", action="store_true")
    ap.add_argument("--tasks", nargs="*")
    ap.add_argument("--workers", type=int, default=4)
    a = ap.parse_args()
    force_lf()
    os.chdir(HERE)
    if a.gold:
        return harness("gold", a.run_id, a.tasks, a.workers)
    out = HERE / "runs" / a.run_id
    results = {}
    for seed in sorted({p.stem.rsplit(".s", 1)[1] for p in out.glob("*.s*.json")}):
        runs = [json.loads(p.read_text(encoding="utf-8")) for p in sorted(out.glob(f"*.s{seed}.json"))]
        preds = [{"instance_id": r["instance_id"], "model_name_or_path": "agent", "model_patch": r["patch"]}
                 for r in runs if r["patch"].strip()]
        eval_id = f"{a.run_id}-s{seed}"
        resolved = set()
        if preds:
            path = out / f"predictions.s{seed}.jsonl"
            path.write_text("".join(json.dumps(p) + "\n" for p in preds), encoding="utf-8", newline="\n")
            harness(path, eval_id, [p["instance_id"] for p in preds], a.workers)
            for p in preds:
                rep = HERE / "logs/run_evaluation" / eval_id / "agent" / p["instance_id"] / "report.json"
                if rep.exists() and json.loads(rep.read_text(encoding="utf-8"))[p["instance_id"]]["resolved"]:
                    resolved.add(p["instance_id"])
        for r in runs:   # an empty patch counts as not resolved
            results[f"{r['instance_id']}.s{seed}"] = r["instance_id"] in resolved
    (out / "resolved.eval.json").write_text(json.dumps(results, indent=1), encoding="utf-8", newline="\n")
    print(f"resolved {sum(results.values())} of {len(results)}")


if __name__ == "__main__":
    main()
