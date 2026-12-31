"""Learn the summary guideline of C6 on the tuning split, after the utility step of ACON.

It pairs runs of the same task and seed that full history (C1) solved and the summarization with the current
guideline (C3) did not, asks a model what the summaries lost, and asks it to rewrite the guideline from those
answers. Compare the candidates by running C6 with each of them on the tuning split.

    python optimize_guideline.py --full c1-tuning --compressed c3-tuning --out guidelines
"""
import argparse
import csv
import json
from pathlib import Path

import ollama_client
from policies import FIXED_GUIDELINE

HERE = Path(__file__).parent

FEEDBACK = """An agent had to fix the issue below. With its full history it succeeded. When its history was replaced by summaries, it failed.

ISSUE
{issue}

ACTIONS OF THE SUCCESSFUL RUN
{good}

RUN WITH SUMMARIES
{bad}

In at most 100 words: which information that the agent needed was missing, wrong or useless in the summaries? If the failure has another cause, say so."""

REWRITE = """These instructions tell an agent how to summarize its own history while it fixes a bug:

{guideline}

Reports on runs that failed with these summaries:

{reports}

Rewrite the instructions so that such failures are avoided. They must hold for any repository: no names from the reports. Write only the new instructions, in at most 120 words."""


def events(path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]


def outline(path, limit=6000):
    """The actions of a run with the start of each result, and its summaries in full."""
    out = []
    for e in events(path):
        if e["event"] != "block" or e["kind"] in ("system", "task"):
            continue
        cap = {"summary": 2000, "call": 300, "claim": 300, "action": 400}.get(e["kind"], 150)
        out.append(f"[{e['kind']}] {e['content'].strip()[:cap]}")
    text = "\n".join(out)
    return text if len(text) <= limit else f"{text[:limit // 2]}\n...\n{text[-limit // 2:]}"


def pairs(full, compressed, tuning):
    good, bad = (json.loads((d / "resolved.eval.json").read_text(encoding="utf-8")) for d in (full, compressed))
    for run in sorted(good.keys() & bad.keys()):
        if run.rsplit(".", 1)[0] not in tuning:
            raise SystemExit(f"{run} is not in the tuning split")
        if good[run] and not bad[run] and any(e["event"] == "block" and e["kind"] == "summary"
                                              for e in events(compressed / f"{run}.jsonl")):
            yield run


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--full", required=True, help="evaluated run id of C1")
    ap.add_argument("--compressed", required=True, help="evaluated run id of C3 or of an earlier C6")
    ap.add_argument("--guideline", help="current guideline file; default: the fixed one of C3")
    ap.add_argument("--candidates", type=int, default=3)
    ap.add_argument("--max-pairs", type=int, default=12)
    ap.add_argument("--model", default="qwen3.5:4b")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    with open(HERE / "tasks.csv", encoding="utf-8") as f:
        tuning = {r["instance_id"] for r in csv.DictReader(f) if r["split"] == "tuning"}
    full, compressed = HERE / "runs" / a.full, HERE / "runs" / a.compressed
    used = list(pairs(full, compressed, tuning))[:a.max_pairs]
    if not used:
        raise SystemExit("no task solved with full history and failed with summaries: nothing to learn from")
    current = Path(a.guideline).read_text(encoding="utf-8") if a.guideline else FIXED_GUIDELINE

    def ask(prompt, seed, temperature):
        options = {"num_ctx": 65536, "num_predict": 400, "temperature": temperature, "seed": seed}
        return ollama_client.chat(a.model, [{"role": "user", "content": prompt}], options, False)[0].strip()

    reports = []
    for run in used:
        issue = next(e["content"] for e in events(full / f"{run}.jsonl") if e.get("kind") == "task")
        reports.append(ask(FEEDBACK.format(issue=issue[:3000], good=outline(full / f"{run}.jsonl"),
                                           bad=outline(compressed / f"{run}.jsonl")), 1, 0))
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    texts = []
    for seed in range(1, a.candidates + 1):
        texts.append(ask(REWRITE.format(guideline=current, reports="\n\n".join(f"- {r}" for r in reports)), seed, 0.7))
        (out / f"guideline-{seed}.txt").write_text(texts[-1] + "\n", encoding="utf-8", newline="\n")
    (out / "log.json").write_text(json.dumps({"full": a.full, "compressed": a.compressed, "model": a.model,
                                              "start": current, "runs": used, "reports": reports,
                                              "candidates": texts}, indent=1), encoding="utf-8", newline="\n")
    print(len(used), "pairs;", *texts, sep="\n\n")


if __name__ == "__main__":
    main()
