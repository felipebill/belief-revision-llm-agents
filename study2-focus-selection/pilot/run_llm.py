"""LLM run of the Study 2 pilot: a local model answers, from each policy's context, the
current value of every goal fact.

    python run_llm.py --model llama3.2:3b            # all conditions, 20 episodes
    python run_llm.py --dry-run                      # sizes and one prompt, no model

Conditions per episode:
  Experiment A (selection): the full pool without budget, and the six selection policies at
  each budget, a fraction of the median token size of the full pool (the same fractions as
  the Study 1 pilot: 15, 25, 37.5, 50 and 75%).
  Experiment B (focus): the four focus policies under the same budget of tool calls.
Identical contexts are sent to the model only once per episode (the answer is reused).

Output: results/llm_raw_<model>.csv, one row per question.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import re
import sys
import time
import urllib.request
from pathlib import Path

import numpy as np

from sim import generate
from policies import Ctx, pool, select, focus, SELECTION, FOCUS

OUT = Path(__file__).parent / "results"
FRACS = [0.15, 0.25, 0.375, 0.5, 0.75]
SEEDS = list(range(2000, 2100))

SYSTEM = ("You are a coding agent working on a software project. The context below holds the "
          "evidence you retrieved from several sources (code, CI logs, documentation, pull "
          "requests, team chat). Sources may be outdated or wrong and may disagree. Answer only "
          "from the context.")


def ask(api, url, model, prompt, num_ctx, think=False) -> str:
    if api == "ollama":
        body = {"model": model, "stream": False, "format": "json", "think": think,
                "options": {"temperature": 0, "seed": 0, "num_ctx": num_ctx},
                "messages": [{"role": "system", "content": SYSTEM},
                             {"role": "user", "content": prompt}]}
        req = urllib.request.Request(url.rstrip("/") + "/api/chat", json.dumps(body).encode(),
                                     {"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=600) as r:
            return json.loads(r.read())["message"]["content"]
    body = {"model": model, "temperature": 0, "seed": 0,
            "messages": [{"role": "system", "content": SYSTEM},
                         {"role": "user", "content": prompt}]}
    req = urllib.request.Request(url.rstrip("/") + "/chat/completions", json.dumps(body).encode(),
                                 {"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=600) as r:
        return json.loads(r.read())["choices"][0]["message"]["content"]


def render(items) -> str:
    # chronological order for every condition, so that order is not a confound
    return "\n\n".join(it.text for it in sorted(items, key=lambda it: (it.day, it.iid)))


def build_prompt(ctx_text: str, names: list[str]) -> str:
    qs = "\n".join(f'"{i}": current value of `{n}`' for i, n in enumerate(names))
    return (f"<context>\n{ctx_text}\n</context>\n\n"
            "For each question, give the CURRENT value of the setting in the project as an "
            "integer, or null if the context does not let you tell. Reply with a JSON object "
            "mapping each question id to its answer, and nothing else.\n" + qs)


def parse(answer: str, n: int):
    m = re.search(r"\{.*\}", answer, re.S)
    try:
        d = json.loads(m.group(0)) if m else {}
    except json.JSONDecodeError:
        d = {}
    out = []
    for i in range(n):
        v = d.get(str(i), d.get(i)) if isinstance(d, dict) else None
        try:
            out.append(int(str(v).strip()))
        except (TypeError, ValueError):
            out.append(None)
    return out


def median_pool_tokens(seeds) -> float:
    return float(np.median([sum(it.tokens for it in pool(ep, Ctx(ep)))
                            for ep in (generate(s) for s in seeds)]))


def conditions(ep, c, B0):
    yield "A", "full", "none", select(ep, c, "full", None)
    for fr in FRACS:
        for p in SELECTION:
            yield "A", p, f"{fr:g}", select(ep, c, p, fr * B0)
    for p in FOCUS:
        yield "B", p, "calls", focus(ep, c, p)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default="llama3.2:3b")
    ap.add_argument("--api", choices=["ollama", "openai"], default="ollama")
    ap.add_argument("--url", default="http://localhost:11434")
    ap.add_argument("--episodes", type=int, default=20)
    ap.add_argument("--num-ctx", type=int, default=8192)
    ap.add_argument("--think", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()

    seeds = SEEDS[: a.episodes]
    B0 = median_pool_tokens(seeds)
    OUT.mkdir(exist_ok=True)
    (OUT / "params.json").write_text(json.dumps({"seeds": seeds, "median_pool_tokens": B0,
                                                 "fractions": FRACS}, indent=1))
    if a.dry_run:
        ep = generate(seeds[0])
        c = Ctx(ep)
        names = [ep.names[g] for g in ep.goals]
        n = 0
        for exp, p, b, items in conditions(ep, c, B0):
            n += 1
            print(f"{exp} {p:10s} {b:6s} items={len(items):3d} tokens={sum(i.tokens for i in items)}")
        print(f"median pool tokens: {B0:.0f}; {n} conditions per episode")
        print(build_prompt(render(select(ep, c, 'dbr', 0.25 * B0)), names)[:2500])
        return

    tag = re.sub(r"[^A-Za-z0-9]+", "-", a.model).strip("-")
    rows, t0, calls = [], time.time(), 0
    for s in seeds:
        ep = generate(s)
        c = Ctx(ep)
        names = [ep.names[g] for g in ep.goals]
        cache = {}
        for exp, p, b, items in conditions(ep, c, B0):
            prompt = build_prompt(render(items), names)
            h = hashlib.sha1(prompt.encode()).hexdigest()
            if h not in cache:
                cache[h] = parse(ask(a.api, a.url, a.model, prompt, a.num_ctx, a.think), len(names))
                calls += 1
            ans = cache[h]
            for g, y in zip(ep.goals, ans):
                truth = ep.current(g)
                vals = {it.value for it in items if it.fact == g}
                outcome = ("correct" if y == truth else "null" if y is None
                           else "stale" if y in ep.stale_values(g) else "wrong")
                rows.append({"model": a.model, "experiment": exp, "budget": b, "policy": p, "seed": s,
                             "fact": ep.names[g], "truth": truth, "answer": y, "outcome": outcome,
                             "correct": int(outcome == "correct"),
                             "current_in_context": int(truth in vals),
                             "context_tokens": sum(it.tokens for it in items),
                             "n_items": len(items)})
        print(f"episode {s} done ({time.time() - t0:.0f}s, {calls} model calls)", flush=True)

    path = OUT / f"llm_raw_{tag}.csv"
    with open(path, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    print(f"wrote {path}")


if __name__ == "__main__":
    sys.exit(main())
