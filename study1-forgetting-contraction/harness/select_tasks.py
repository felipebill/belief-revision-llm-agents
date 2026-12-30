"""Select the easy tasks of SWE-bench Lite by a fixed rule and write tasks.csv.

Tier A: Lite tasks that SWE-bench Verified annotators estimated at under 15 minutes.
Tier B: Lite tasks without an annotation whose reference patch touches one file, in one hunk,
        with at most --max-lines changed lines (default: the median of tier A).
Tasks are ranked within tier and repository by changed lines, then by id. The pilot takes the
first tasks of tier A round-robin over repositories, so that every repository is represented.
The tuning split is the pilot plus tasks drawn at random with SPLIT_SEED; the rest is the test split.
"""
import argparse
import csv
import random
import statistics
from collections import defaultdict

from datasets import load_dataset

DATASET = "SWE-bench/SWE-bench_Lite"
SPLIT_SEED = 2026
REVISION = "b0dde1093fe417d83b7184254edf8199c1f0dff5"


def shape(patch):
    lines = patch.splitlines()
    return {"files": sum(l.startswith("diff --git") for l in lines), "hunks": sum(l.startswith("@@") for l in lines),
            "changed": sum(1 for l in lines if l[:1] in ("+", "-") and l[:3] not in ("+++", "---"))}


def load():
    return list(load_dataset(DATASET, revision=REVISION, split="test"))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--max-lines", type=int)
    ap.add_argument("--pilot", type=int, default=12)
    ap.add_argument("--tuning", type=int, default=27, help="size of the tuning split, pilot included")
    ap.add_argument("--out", default="tasks.csv")
    a = ap.parse_args()
    rows = [{"instance_id": r["instance_id"], "repo": r["repo"], "difficulty": r["difficulty"],
             "issue_chars": len(r["problem_statement"]), **shape(r["patch"])} for r in load()]
    easy = [r for r in rows if r["difficulty"].startswith("<15")]
    cap = a.max_lines or int(statistics.median(r["changed"] for r in easy))
    proxy = lambda r: r["files"] == 1 and r["hunks"] == 1 and r["changed"] <= cap
    annotated = [r for r in rows if r["difficulty"]]
    hit = [r for r in annotated if proxy(r)]
    print(f"cap={cap} lines; the size rule selects {len(hit)} of {len(annotated)} annotated tasks, "
          f"{sum(r['difficulty'].startswith('<15') for r in hit)} of them annotated <15 min")
    for r in rows:
        r["tier"] = "A" if r in easy else "B" if not r["difficulty"] and proxy(r) else ""
    pool = sorted((r for r in rows if r["tier"]), key=lambda r: (r["tier"], r["repo"], r["changed"], r["instance_id"]))
    queues = defaultdict(list)
    for r in pool:
        if r["tier"] == "A":
            queues[r["repo"]].append(r)
    order, pilot = sorted(queues, key=lambda k: (-len(queues[k]), k)), []
    while len(pilot) < a.pilot and any(queues.values()):
        for repo in order:
            if queues[repo] and len(pilot) < a.pilot:
                pilot.append(queues[repo].pop(0)["instance_id"])
    for r in pool:
        r["pilot"] = int(r["instance_id"] in pilot)
    rest = sorted(r["instance_id"] for r in pool if not r["pilot"])
    tuning = set(pilot) | set(random.Random(SPLIT_SEED).sample(rest, a.tuning - len(pilot)))
    for r in pool:
        r["split"] = "tuning" if r["instance_id"] in tuning else "test"
    with open(a.out, "w", newline="\n", encoding="utf-8") as f:
        w = csv.DictWriter(f, ["instance_id", "repo", "tier", "difficulty", "files", "hunks", "changed",
                               "issue_chars", "pilot", "split"], lineterminator="\n")
        w.writeheader()
        w.writerows(pool)
    print("tier A", sum(r["tier"] == "A" for r in pool), "tier B", sum(r["tier"] == "B" for r in pool))
    print("pilot", pilot)


if __name__ == "__main__":
    main()
