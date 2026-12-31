"""Several attempts per task and a verifier that picks one, computed from runs that already exist.

The repeats of a run are the attempts, so no new agent run is needed. A verifier model reads the issue and a
patch and gives the probability that the patch solves the issue; it never sees the tests of the benchmark.
The expected resolve rate is averaged over every subset of n repeats.

    python best_of_n.py --run-id c1-v2 --n 1 2 3
"""
import argparse
import json
from collections import Counter, defaultdict
from itertools import combinations, islice
from pathlib import Path

import ollama_client
from select_tasks import load

HERE = Path(__file__).parent

PROMPT = """Review a patch for a bug in {repo}.

<issue>
{issue}
</issue>

<patch>
{patch}
</patch>

Does the patch change the right code and solve the issue completely, without breaking other behavior? Answer with one word, YES or NO."""


def key(patch):
    """Two patches are the same attempt when they add and remove the same lines, spaces aside."""
    return tuple("".join(line.split()) for line in patch.splitlines()
                 if line[:1] in "+-" and line[:3] not in ("+++", "---") and line[1:].strip())


def choose(attempts, rule):
    """Index of the chosen attempt, or None when no attempt changed anything. `attempts` holds (key, score)."""
    votes = Counter(k for k, _ in attempts if k)
    options = [i for i, (k, _) in enumerate(attempts) if k]
    if not options:
        return None
    value = {"majority": lambda i: (votes[attempts[i][0]], -i),
             "verifier": lambda i: (attempts[i][1], -i),
             "both": lambda i: (votes[attempts[i][0]], attempts[i][1], -i)}[rule]
    return max(options, key=value)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--run-id", required=True, help="an evaluated run with several repeats")
    ap.add_argument("--verifier", default="qwen3.5:4b")
    ap.add_argument("--n", type=int, nargs="+", default=[1, 2, 3])
    ap.add_argument("--max-subsets", type=int, default=500)
    a = ap.parse_args()
    src = HERE / "runs" / a.run_id
    resolved = json.loads((src / "resolved.eval.json").read_text(encoding="utf-8"))
    cache_path = src / f"verifier.{a.verifier.replace(':', '-').replace('/', '-')}.eval.json"
    cache = json.loads(cache_path.read_text(encoding="utf-8")) if cache_path.exists() else {}
    issues = {r["instance_id"]: r for r in load()}
    tasks = defaultdict(list)
    for p in sorted(src.glob("*__*.s*.json")):
        run = json.loads(p.read_text(encoding="utf-8"))
        iid, k = run["instance_id"], key(run["patch"])
        if k and p.stem not in cache:
            prompt = PROMPT.format(repo=issues[iid]["repo"], issue=issues[iid]["problem_statement"][:12000],
                                   patch=run["patch"][:12000])
            cache[p.stem] = ollama_client.yes_probability(a.verifier, prompt, {"num_ctx": 65536})
            cache_path.write_text(json.dumps(cache, indent=1), encoding="utf-8", newline="\n")
        tasks[iid].append((k, cache.get(p.stem, 0.0), resolved[p.stem]))

    good = [s for v in tasks.values() for k, s, ok in v if k and ok]
    bad = [s for v in tasks.values() for k, s, ok in v if k and not ok]
    pairs = [(g > b) + 0.5 * (g == b) for g in good for b in bad]
    if pairs:
        print(f"verifier: {len(good)} right and {len(bad)} wrong patches, AUC {sum(pairs) / len(pairs):.2f}")
    print("| attempts | one at random | majority | verifier | majority, then verifier | any attempt right |")
    print("|---|---|---|---|---|---|")
    for n in a.n:
        rates = defaultdict(list)
        for v in tasks.values():
            sets = list(islice(combinations(v, n), a.max_subsets))
            rates["random"].append(sum(sum(x[2] for x in s) / n for s in sets) / len(sets))
            rates["oracle"].append(sum(any(x[2] for x in s) for s in sets) / len(sets))
            for rule in ("majority", "verifier", "both"):
                picks = [choose([x[:2] for x in s], rule) for s in sets]
                rates[rule].append(sum(i is not None and s[i][2] for i, s in zip(picks, sets)) / len(sets))
        print(f"| {n} | " + " | ".join(f"{100 * sum(rates[r]) / len(tasks):.0f}%" for r in
                                       ("random", "majority", "verifier", "both", "oracle")) + " |")


if __name__ == "__main__":
    main()
