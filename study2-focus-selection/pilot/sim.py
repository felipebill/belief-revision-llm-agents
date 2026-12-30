"""Episode generator for the Study 2 pilot (focus and selection).

An episode is a software project observed at the end of one year (day 365). The project
has N_FACTS configuration or API facts (for example ``http.timeout_ms``), grouped in
components of three similar facts. Each fact has a version history: an initial value and,
for some facts, one or two later changes. The agent must answer what the CURRENT value of
each goal fact is.

Evidence about each fact is spread over five sources of different reliability. Each source
holds at most one item per fact, and an item carries the value the source states, the date
of the item and its rendered text:

  code   the implementation; covers most facts; current value, rare errors; long items
  ci     test and CI logs; covers few facts; recent and almost always current
  docs   documentation; covers almost all facts; often not updated after a change
  prs    pull-request descriptions; the value in force on the day of the PR
  chat   team chat; recent, but often proposes values that were never applied

All of this is ground truth known to the generator, so every answer can be scored as
correct, stale (an earlier version of the fact) or wrong (any other value).
"""
from __future__ import annotations

from dataclasses import dataclass, field
import datetime as dt

import numpy as np

N_GROUPS = 12          # components; one goal fact per component
PER_GROUP = 3          # facts per component (the other two are distractors)
N_FACTS = N_GROUPS * PER_GROUP
DAY_END = 365
START = dt.date(2026, 1, 1)
SOURCES = ["code", "ci", "docs", "prs", "chat"]

COMPONENTS = ["http", "cache", "auth", "db", "queue", "upload", "search", "billing",
              "mailer", "scheduler", "metrics", "export"]
SUFFIXES = [["timeout_ms", "retry_max", "pool_size"], ["ttl_s", "max_entries", "shards"],
            ["token_ttl_min", "max_attempts", "hash_rounds"], ["pool_max", "stmt_timeout_ms", "replicas"],
            ["prefetch", "max_retries", "visibility_s"], ["max_mb", "chunk_kb", "parallel"],
            ["page_size", "max_hits", "fuzz_dist"], ["grace_days", "retry_hours", "invoice_day"],
            ["batch_size", "rate_per_min", "bounce_limit"], ["tick_s", "max_jobs", "lease_s"],
            ["flush_s", "buffer_kb", "sample_pct"], ["row_limit", "zip_level", "workers"]]


@dataclass
class Item:
    iid: int
    fact: int
    source: str
    value: int
    day: int
    text: str
    tokens: int


@dataclass
class Episode:
    seed: int
    names: list[str]
    history: list[list[tuple[int, int]]]       # per fact: [(day, value), ...] ascending
    goals: list[int]                            # goal facts (one per component)
    items: list[Item] = field(default_factory=list)

    def current(self, f: int) -> int:
        return self.history[f][-1][1]

    def value_at(self, f: int, day: int) -> int:
        v = self.history[f][0][1]
        for d, x in self.history[f]:
            if d <= day:
                v = x
        return v

    def stale_values(self, f: int) -> set[int]:
        return {x for _, x in self.history[f][:-1]} - {self.current(f)}

    def siblings(self, f: int) -> list[int]:
        g = f // PER_GROUP
        return [g * PER_GROUP + k for k in range(PER_GROUP) if g * PER_GROUP + k != f]


def date(day: int) -> str:
    return (START + dt.timedelta(days=int(day))).isoformat()


def _render(src: str, name: str, value: int, day: int, rng) -> str:
    comp, key = name.split(".", 1)
    head = f"[{src} | {date(day)}]"
    if src == "code":
        lines = [f"# src/{comp}/settings.py (last modified {date(day)})",
                 f"import os", f"from .base import Settings", "",
                 f"class {comp.capitalize()}Settings(Settings):",
                 f'    """Runtime settings of the {comp} component."""',
                 f"    {key.upper()} = int(os.environ.get(\"{comp.upper()}_{key.upper()}\", {value}))",
                 f"    def validate(self):", f"        assert self.{key.upper()} > 0",
                 f"        return True"]
        return head + "\n" + "\n".join(lines)
    if src == "ci":
        return (f"{head}\nci/test_{comp}.py::test_{key} PASSED  "
                f"(effective {name}={value}, build #{int(rng.integers(1000, 9999))})")
    if src == "docs":
        return (f"{head}\ndocs/{comp}.md: The setting `{name}` controls the {comp} component. "
                f"Its value is {value}. Operators should not change it without reviewing the "
                f"{comp} runbook, since other components depend on it.")
    if src == "prs":
        return (f"{head}\nPR #{int(rng.integers(100, 999))} \"Tune {comp} settings\": this PR sets "
                f"`{name}` to {value} after the load tests of the {comp} component.")
    return f"{head}\n#dev-chat: I think `{name}` should be {value} now, can someone confirm?"


def generate(seed: int) -> Episode:
    rng = np.random.default_rng(seed)
    names = [f"{c}.{s}" for c, ss in zip(COMPONENTS, SUFFIXES) for s in ss]
    history = []
    for f in range(N_FACTS):
        vals = rng.choice(np.arange(2, 400), size=4, replace=False).tolist()
        h = [(0, vals[0])]
        if rng.random() < 0.6:                       # changed once
            d1 = int(rng.integers(60, 280))
            h.append((d1, vals[1]))
            if rng.random() < 0.35:                  # changed twice
                h.append((int(rng.integers(d1 + 20, 340)), vals[2]))
        history.append(h)
    goals = [g * PER_GROUP + int(rng.integers(PER_GROUP)) for g in range(N_GROUPS)]
    ep = Episode(seed, names, history, goals)

    def wrong(f):
        bad = {x for _, x in history[f]}
        while True:
            v = int(rng.integers(2, 400))
            if v not in bad:
                return v

    for f in range(N_FACTS):
        last = history[f][-1][0]
        cand = []
        if rng.random() < 0.75:   # code: current value, dated at the last change
            cand.append(("code", ep.current(f) if rng.random() > 0.03 else wrong(f),
                         min(DAY_END, last + int(rng.integers(0, 5)))))
        if rng.random() < 0.35:   # ci: recent run
            cand.append(("ci", ep.current(f) if rng.random() > 0.05 else wrong(f),
                         int(rng.integers(330, DAY_END))))
        if rng.random() < 0.9:    # docs: updated after the last change only sometimes
            if len(history[f]) > 1 and rng.random() < 0.6:
                d = int(rng.integers(max(0, history[f][-2][0]), last))  # before the last change
            else:
                d = int(rng.integers(last, DAY_END))
            cand.append(("docs", ep.value_at(f, d) if rng.random() > 0.05 else wrong(f), d))
        if rng.random() < 0.6:    # prs: value in force on the day of the PR
            d = int(rng.integers(0, DAY_END))
            cand.append(("prs", ep.value_at(f, d) if rng.random() > 0.05 else wrong(f), d))
        if rng.random() < 0.6:    # chat: recent; often a proposal that was never applied
            d = int(rng.integers(DAY_END - 90, DAY_END))
            cand.append(("chat", wrong(f) if rng.random() < 0.4 else ep.value_at(f, d), d))
        for src, v, d in cand:
            text = _render(src, ep.names[f], v, d, rng)
            ep.items.append(Item(len(ep.items), f, src, v, d, text, max(1, len(text) // 4)))
    return ep
