"""Optional LLM stage of the pilot: a local model answers questions from each
policy's final context.

For every test episode and policy, the final context (step T) is rendered as text
(render.py) and the model is asked, in one request, for the current value of one key
in every file that the active goals touch and that was observed during the episode.
Ground truth is the value at the latest version. Stale reads, superseded edits and
conclusions drawn from stale reads all carry wrong values, so the score measures
whether the context lets the model answer with the current state.

Requires a local server, for example Ollama (https://ollama.com):
    ollama pull llama3.2:3b
    python llm_eval.py --model llama3.2:3b --episodes 20
Any OpenAI-compatible server (llama.cpp server, LM Studio, vLLM) also works:
    python llm_eval.py --api openai --url http://localhost:8080/v1 --model local

Parameters and budgets come from results/params.json, written by run_pilot.py.
Results: results/llm_raw.csv (one row per question) and results/llm_summary.md.
"""
from __future__ import annotations

import argparse
import csv
import json
import re
import time
import urllib.request
from pathlib import Path

import numpy as np

from sim import generate, T_STEPS
from render import render_context, fname, keys_of, value
from run_pilot import simulate, probe_items, ORDER, LABEL, OUT, boot_ci

SYSTEM = ("You are a coding agent. The context below is your working memory: file reads, "
          "edits, upstream commits, reviewer comments and your own notes, in chronological "
          "order (later entries are more recent). Answer only from the context.")


def ask(api: str, url: str, model: str, prompt: str, num_ctx: int, think: bool = False) -> str:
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


def build_prompt(ctx_text: str, questions: list[tuple[str, str]]) -> str:
    qs = "\n".join(f'"{i}": current value of {k} in {f}' for i, (f, k) in enumerate(questions))
    return (f"<context>\n{ctx_text}\n</context>\n\n"
            "For each question, give the CURRENT value (the most recent one in the context) as "
            "an integer, or null if the context does not contain it. Reply with a JSON object "
            "mapping each question id to its answer, and nothing else.\n" + qs)


def parse(answer: str, n: int) -> list[int | None]:
    m = re.search(r"\{.*\}", answer, re.S)
    try:
        d = json.loads(m.group(0)) if m else {}
    except json.JSONDecodeError:
        d = {}
    out = []
    for i in range(n):
        v = d.get(str(i), d.get(i))
        try:
            out.append(int(str(v).strip()))
        except (TypeError, ValueError):
            out.append(None)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default="llama3.2:3b")
    ap.add_argument("--api", choices=["ollama", "openai"], default="ollama")
    ap.add_argument("--url", default="http://localhost:11434")
    ap.add_argument("--episodes", type=int, default=20)
    ap.add_argument("--budget", default="moderate",
                    help="'moderate' (50%% of the median peak), 'tight' (25%%), or a fraction such as 0.15")
    ap.add_argument("--noise", type=float, default=0.0)
    ap.add_argument("--num-ctx", type=int, default=16384)
    ap.add_argument("--think", action="store_true",
                    help="let reasoning models think before answering (Ollama 'think'); off by default")
    ap.add_argument("--dry-run", action="store_true",
                    help="print one prompt and its size, without calling a model")
    a = ap.parse_args()

    cfg = json.loads((OUT / "params.json").read_text())
    params = cfg["params"]
    if a.budget in cfg["budgets"]:
        B = cfg["budgets"][a.budget]
    else:  # a fraction of the median peak context of full history
        frac = float(a.budget)
        B = frac * cfg["median_peak"]
        a.budget = f"frac{frac:g}"
    seeds = cfg["test_seeds"][: a.episodes]
    tag = re.sub(r"[^A-Za-z0-9]+", "-", a.model).strip("-")
    rows = []
    t0 = time.time()
    for s in seeds:
        ep = generate(s, a.noise)
        items = probe_items(ep, T_STEPS)
        qs = [(fname(f), keys_of(f)[0]) for _, f, _, _ in items]
        truth = [value(s, f, keys_of(f)[0], ep.blocks[key].version) for _, f, key, _ in items]
        for name in ORDER:
            snap, _, _ = simulate(ep, name, params[name], B, s)
            ctx = snap[T_STEPS]
            prompt = build_prompt(render_context(ep, ctx, s), qs)
            if a.dry_run:
                print(prompt[:3000], "\n...\n", f"[{len(prompt)} chars, ~{len(prompt) // 4} tokens]")
                return
            ans = parse(ask(a.api, a.url, a.model, prompt, a.num_ctx, a.think), len(qs))
            cset = set(ctx)
            for (g, f, key, stale), q, y, yhat in zip(items, qs, truth, ans):
                rows.append({"model": a.model, "budget": a.budget, "noise": a.noise, "seed": s,
                             "policy": name, "goal": g, "file": q[0], "key": q[1],
                             "truth": y, "answer": yhat, "correct": int(yhat == y),
                             "proxy_answerable": int(key in cset and not (stale & cset)),
                             "prompt_chars": len(prompt)})
        print(f"episode {s} done ({time.time() - t0:.0f}s)", flush=True)

    raw_path = OUT / f"llm_raw_{tag}_{a.budget}.csv"
    with open(raw_path, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)

    lines = [f"## LLM stage: {a.model}, {a.budget} budget, noise {a.noise}, {len(seeds)} episodes\n",
             "| Policy | Accuracy (%) [95% CI] | Proxy: answerable (%) | Mean prompt (chars) |",
             "|---|---|---|---|"]
    for name in ORDER:
        rs = [r for r in rows if r["policy"] == name]
        # episode-level means, so that the CI resamples episodes
        acc = [np.mean([r["correct"] for r in rs if r["seed"] == s]) for s in seeds]
        m, lo, hi = boot_ci(acc)
        px = np.mean([r["proxy_answerable"] for r in rs])
        ch = np.mean([r["prompt_chars"] for r in rs])
        lines.append(f"| {LABEL[name]} | {100 * m:.1f} [{100 * lo:.1f}, {100 * hi:.1f}] | "
                     f"{100 * px:.1f} | {ch:.0f} |")
    agree = np.mean([r["correct"] == r["proxy_answerable"] for r in rows])
    lines.append(f"\nAgreement between LLM correctness and the no-LLM proxy: {100 * agree:.1f}% of questions.")
    (OUT / f"llm_summary_{tag}_{a.budget}.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
