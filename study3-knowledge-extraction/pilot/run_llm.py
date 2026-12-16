"""LLM run of the Study 3 pilot.

For each episode: after every session, the model extracts the session report with the free
prompt and with the ontology prompt (two calls per session); the records are validated and
stored. At the end of the year, each memory arm is revised, cut to each token budget (the same
fractions as the Study 1 and 2 pilots, of the median size of the direct-indexing memory) and
the model answers the current value of the 12 goal settings and 4 derived settings from it.

    python run_llm.py --dry-run                  # sizes and one prompt, gold extraction
    python run_llm.py --model llama3.2:3b        # 20 episodes

Outputs: results/llm_raw_<model>.csv (one row per question), results/extract_<model>.csv
(one row per session and extraction prompt), results/memory_<model>.csv (one row per
question and memory arm: is the current / a stale value active in the full memory?).
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import re
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

import numpy as np

from sim import generate, SESSION_DAYS, date
from memory import (ARMS, FREE_PROMPT, ONTO_PROMPT, Rec, rag_records, free_records, onto_records,
                    revise, order, fit, render)

OUT = Path(__file__).parent / "results"
FRACS = [0.15, 0.25, 0.375, 0.5, 0.75]
SEEDS = list(range(3000, 3100))
SYSTEM_EXTRACT = "You extract knowledge from the reports of a coding agent. Reply only with JSON."
SYSTEM_QA = ("You are a coding agent starting a new session on a software project. The memory below "
             "holds what was stored from your past sessions. Stored statements may be outdated or "
             "wrong and may disagree. Answer only from the memory.")


MAX_TOKENS = {"extract": 3000, "qa": 400}  # cap on generated tokens: small models can loop without end


def ask(api, url, model, system, prompt, num_ctx, think=False, max_tokens=None) -> str:
    """One model call. A server error or timeout returns "" (scored as a failed extraction or
    a null answer) instead of aborting the run."""
    for attempt in range(SERVER_RETRIES + 1):
        try:
            return _ask(api, url, model, system, prompt, num_ctx, think, max_tokens)
        except urllib.error.HTTPError as e:      # the server answered with an error: a model failure
            print(f"  model call failed: {e!r}", flush=True)
            return ""
        except (urllib.error.URLError, ConnectionError) as e:   # the server is down: wait, never score it
            print(f"  server unreachable ({e!r}); attempt {attempt + 1}/{SERVER_RETRIES}", flush=True)
            if attempt == 0 and api == "ollama":
                _start_ollama()
            time.sleep(30)
        except (TimeoutError, OSError, KeyError, ValueError) as e:
            print(f"  model call failed: {e!r}", flush=True)
            return ""
    sys.exit("server unreachable for too long; aborting this model so no failed calls are scored")


SERVER_RETRIES = 20   # 20 x 30 s = 10 min


def _start_ollama():
    import subprocess
    try:
        subprocess.Popen(["ollama", "serve"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                         creationflags=getattr(subprocess, "DETACHED_PROCESS", 0)
                         | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0))
        print("  started `ollama serve`", flush=True)
    except OSError as e:
        print(f"  could not start ollama: {e!r}", flush=True)


def _ask(api, url, model, system, prompt, num_ctx, think=False, max_tokens=None) -> str:
    if api == "ollama":
        body = {"model": model, "stream": False, "format": "json", "think": think,
                "options": {"temperature": 0, "seed": 0, "num_ctx": num_ctx,
                            **({"num_predict": max_tokens} if max_tokens else {})},
                "messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}]}
        req = urllib.request.Request(url.rstrip("/") + "/api/chat", json.dumps(body).encode(),
                                     {"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=900) as r:
            return json.loads(r.read())["message"]["content"]
    body = {"model": model, "temperature": 0, "seed": 0,
            **({"max_tokens": max_tokens} if max_tokens else {}),
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}]}
    req = urllib.request.Request(url.rstrip("/") + "/chat/completions", json.dumps(body).encode(),
                                 {"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=900) as r:
        return json.loads(r.read())["choices"][0]["message"]["content"]


def qa_prompt(mem_text: str, names: list[str]) -> str:
    qs = "\n".join(f'"{i}": current value of `{n}`' for i, n in enumerate(names))
    return (f"<memory>\n{mem_text}\n</memory>\n\n"
            "For each question, give the CURRENT value of the setting as an integer, or null if the "
            "memory does not let you tell. A derived setting may have to be computed from its rule "
            "and the current value of its base. Reply with a JSON object mapping each question id to "
            "its answer, and nothing else.\n" + qs)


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
            out.append(int(float(str(v).strip())))
        except (TypeError, ValueError):
            out.append(None)
    return out


def gold_answers(ep, kind):
    """What a perfect extractor would return, used by --dry-run and to size the budgets."""
    if kind == "free":
        return [json.dumps({"triples": [[o.setting, "has value", str(o.value)] for o in obs]}) for obs in ep.obs]
    return [json.dumps({"records": [{"setting": o.setting, "value": o.value, "source": o.source,
                                     "date": date(o.day), "derived_from": o.derived_from,
                                     "factor": o.factor} for o in obs]}) for obs in ep.obs]


def build_memories(ep, free_ans, onto_ans):
    mem = {a: [] for a in ARMS}
    raw_onto, invalid = [], []
    for k, (rep, day) in enumerate(zip(ep.reports, SESSION_DAYS)):
        mem["rag"] += rag_records(rep, k, len(mem["rag"]))
        mem["free"] += free_records(free_ans[k], k, day, len(mem["free"]))
        recs, bad = onto_records(onto_ans[k], k, day, len(raw_onto))
        raw_onto += recs
        invalid.append((len(recs), bad))
    for arm, rule in [("onto_append", "append"), ("onto_last", "last"), ("onto_newest", "newest"),
                      ("onto_dbr", "dbr"), ("onto_dbr_norel", "dbr")]:
        mem[arm] = revise(raw_onto, rule)
    return mem, raw_onto, invalid


def median_rag_tokens(seeds) -> float:
    return float(np.median([sum(r.tokens for k, rep in enumerate(generate(s).reports)
                                for r in rag_records(rep, k, 0)) for s in seeds]))


def conditions(mem, qnames, B0):
    for arm in ARMS:
        ordered = order(mem[arm], arm, qnames)
        yield arm, "none", fit(ordered, None)
        for fr in FRACS:
            yield arm, f"{fr:g}", fit(ordered, fr * B0)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default="llama3.2:3b")
    ap.add_argument("--api", choices=["ollama", "openai"], default="ollama")
    ap.add_argument("--url", default="http://localhost:11434")
    ap.add_argument("--episodes", type=int, default=20)
    ap.add_argument("--num-ctx", type=int, default=8192)
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()

    seeds = SEEDS[: a.episodes]
    B0 = median_rag_tokens(seeds)
    OUT.mkdir(exist_ok=True)
    (OUT / "params.json").write_text(json.dumps({"seeds": seeds, "median_rag_tokens": B0,
                                                 "fractions": FRACS}, indent=1))
    if a.dry_run:
        ep = generate(seeds[0])
        print(ep.reports[0], "\n")
        print(f"extraction prompt: ~{len(ONTO_PROMPT % ep.reports[0]) // 4} tokens")
        mem, _, _ = build_memories(ep, gold_answers(ep, "free"), gold_answers(ep, "onto"))
        q = ep.questions()
        qn = {n for n, _, _ in q}
        n = 0
        for arm, b, recs in conditions(mem, qn, B0):
            n += 1
            if b in ("none", "0.25"):
                print(f"{arm:15s} {b:5s} records={len(recs):3d} tokens={sum(r.tokens for r in recs)}")
        print(f"median RAG memory tokens: {B0:.0f}; {n} QA prompts + {2 * len(SESSION_DAYS)} extraction calls per episode")
        print(qa_prompt(render(fit(order(mem['onto_dbr'], 'onto_dbr', qn), 0.25 * B0)), [x[0] for x in q])[:2500])
        return

    tag = re.sub(r"[^A-Za-z0-9]+", "-", a.model).strip("-")
    rows, ext_rows, mem_rows, t0, calls = [], [], [], time.time(), 0
    for s in seeds:
        ep = generate(s)
        free_ans, onto_ans = [], []
        for k, rep in enumerate(ep.reports):
            for kind, prompt, store in (("free", FREE_PROMPT % rep, free_ans), ("onto", ONTO_PROMPT % rep, onto_ans)):
                t1 = time.time()
                ans = ask(a.api, a.url, a.model, SYSTEM_EXTRACT, prompt, a.num_ctx, max_tokens=MAX_TOKENS["extract"])
                calls += 1
                store.append(ans)
                ext_rows.append({"model": a.model, "seed": s, "session": k + 1, "kind": kind,
                                 "seconds": round(time.time() - t1, 1), "answer_chars": len(ans),
                                 "failed": int(ans == "")})
        mem, raw_onto, invalid = build_memories(ep, free_ans, onto_ans)
        # extraction quality of the ontology prompt against the gold observations of each session
        for k, (nv, nb) in enumerate(invalid):
            gold = {(o.setting, o.value) for o in ep.obs[k]}
            got = {(r.setting, r.value) for r in raw_onto if r.session == k}
            for row in ext_rows:
                if row["seed"] == s and row["session"] == k + 1 and row["kind"] == "onto":
                    row.update({"valid": nv, "invalid": nb, "gold": len(gold),
                                "true_pos": len(gold & got), "extracted": len(got)})
                if row["seed"] == s and row["session"] == k + 1 and row["kind"] == "free":
                    row["triples"] = sum(1 for r in mem["free"] if r.session == k)
        q = ep.questions()
        names = [n for n, _, _ in q]
        qn = set(names)
        for arm in ARMS:
            if arm == "rag" or arm == "free":
                continue
            for n, cur, stale in q:
                vals = {r.value for r in mem[arm] if r.setting == n and r.kind == "fact"}
                mem_rows.append({"model": a.model, "seed": s, "arm": arm, "setting": n,
                                 "current_active": int(cur in vals), "stale_active": int(bool(vals & stale)),
                                 "other_active": int(bool(vals - stale - {cur})),
                                 "has_rule": int(any(r.kind == "rule" and r.setting == n for r in mem[arm]))})
        cache = {}
        for arm, b, recs in conditions(mem, qn, B0):
            prompt = qa_prompt(render(recs), names)
            h = hashlib.sha1(prompt.encode()).hexdigest()
            if h not in cache:
                cache[h] = parse(ask(a.api, a.url, a.model, SYSTEM_QA, prompt, a.num_ctx,
                                     max_tokens=MAX_TOKENS["qa"]), len(names))
                calls += 1
            for i, ((n, cur, stale), y) in enumerate(zip(q, cache[h])):
                outcome = ("correct" if y == cur else "null" if y is None
                           else "stale" if y in stale else "wrong")
                rows.append({"model": a.model, "seed": s, "arm": arm, "budget": b, "setting": n,
                             "kind": "goal" if i < len(ep.goals) else "derived", "truth": cur, "answer": y,
                             "outcome": outcome, "correct": int(outcome == "correct"),
                             "memory_tokens": sum(r.tokens for r in recs), "n_records": len(recs)})
        print(f"episode {s} done ({time.time() - t0:.0f}s, {calls} model calls)", flush=True)

    for name, data in ((f"llm_raw_{tag}.csv", rows), (f"extract_{tag}.csv", ext_rows), (f"memory_{tag}.csv", mem_rows)):
        keys = list(dict.fromkeys(k for r in data for k in r))
        with open(OUT / name, "w", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, keys)
            w.writeheader()
            w.writerows(data)
    print(f"wrote results for {a.model}")


if __name__ == "__main__":
    sys.exit(main())
