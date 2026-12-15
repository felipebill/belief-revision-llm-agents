"""Episode generator for the Study 3 pilot (extraction of agent output into long-term memory).

An episode is one year of a software project worked on by an agent in SESSIONS sessions.
The project has 36 integer settings in 12 components (as in the Study 2 pilot). Settings
change between sessions. In each session the agent touches some components and writes a
report: observations of settings from sources of different reliability (code, CI, docs,
pull requests, chat), each with its source and date, a few irrelevant lines, and, for some
components, a DERIVED setting computed from a base setting by a stated rule
(``http.limit = 3 x http.timeout_ms``). A derived value written in an early session becomes
wrong when its base changes later; the rule stays valid.

At the end of the year the agent must answer the current value of the 12 goal settings and
of the 4 derived settings, from what was written to memory after each session. Everything
is known to the generator, so memories and answers can be scored.
"""
from __future__ import annotations

from dataclasses import dataclass, field
import datetime as dt

import numpy as np

COMPONENTS = ["http", "cache", "auth", "db", "queue", "upload", "search", "billing",
              "mailer", "scheduler", "metrics", "export"]
SUFFIXES = [["timeout_ms", "retry_max", "pool_size"], ["ttl_s", "max_entries", "shards"],
            ["token_ttl_min", "max_attempts", "hash_rounds"], ["pool_max", "stmt_timeout_ms", "replicas"],
            ["prefetch", "max_retries", "visibility_s"], ["max_mb", "chunk_kb", "parallel"],
            ["page_size", "max_hits", "fuzz_dist"], ["grace_days", "retry_hours", "invoice_day"],
            ["batch_size", "rate_per_min", "bounce_limit"], ["tick_s", "max_jobs", "lease_s"],
            ["flush_s", "buffer_kb", "sample_pct"], ["row_limit", "zip_level", "workers"]]
PER_GROUP = 3
N_FACTS = len(COMPONENTS) * PER_GROUP
SESSION_DAYS = [60, 120, 180, 240, 300, 360]
N_DERIVED = 4
START = dt.date(2026, 1, 1)
SOURCES = ["code", "ci", "docs", "prs", "chat"]
CHATTER = ["Ran the linter; no new warnings.", "Discussed the sprint plan with the team.",
           "Reviewed open issues; nothing blocking.", "Updated local dependencies.",
           "Rebased the working branch on main.", "Pairing session on onboarding docs.",
           "CI was slow today; retried twice.", "Cleaned up stale feature branches."]


def date(day: int) -> str:
    return (START + dt.timedelta(days=int(day))).isoformat()


@dataclass
class Derived:
    name: str
    base: int       # index of the base setting
    factor: int


@dataclass
class Obs:          # one observation in a session report (gold for extraction)
    setting: str
    value: int
    source: str
    day: int
    derived_from: str | None = None
    factor: int | None = None


@dataclass
class Episode:
    seed: int
    names: list[str]
    history: list[list[tuple[int, int]]]
    goals: list[int]
    derived: list[Derived]
    reports: list[str] = field(default_factory=list)       # one text per session
    obs: list[list[Obs]] = field(default_factory=list)      # per session

    def value_at(self, f: int, day: int) -> int:
        v = self.history[f][0][1]
        for d, x in self.history[f]:
            if d <= day:
                v = x
        return v

    def current(self, f: int) -> int:
        return self.history[f][-1][1]

    def questions(self) -> list[tuple[str, int, set[int]]]:
        """(setting name, current value, stale values) for goals, then derived settings."""
        out = []
        for g in self.goals:
            out.append((self.names[g], self.current(g),
                        {x for _, x in self.history[g][:-1]} - {self.current(g)}))
        for d in self.derived:
            cur = d.factor * self.current(d.base)
            out.append((d.name, cur, {d.factor * x for _, x in self.history[d.base][:-1]} - {cur}))
        return out


def _sentence(src, name, value, day, rng):
    comp, key = name.split(".", 1)
    if src == "code":
        return f"Read src/{comp}/settings.py: `{name}` defaults to {value} (source: code, {date(day)})."
    if src == "ci":
        return f"CI run #{int(rng.integers(1000, 9999))} used `{name}` = {value} (source: ci, {date(day)})."
    if src == "docs":
        return f"docs/{comp}.md says `{name}` is {value} (source: docs, {date(day)})."
    if src == "prs":
        return f"PR #{int(rng.integers(100, 999))} set `{name}` to {value} (source: prs, {date(day)})."
    return f"In chat, a colleague suggested `{name}` = {value} (source: chat, {date(day)})."


def generate(seed: int) -> Episode:
    rng = np.random.default_rng(seed)
    names = [f"{c}.{s}" for c, ss in zip(COMPONENTS, SUFFIXES) for s in ss]
    history = []
    for f in range(N_FACTS):
        vals = rng.choice(np.arange(2, 400), size=4, replace=False).tolist()
        h = [(0, vals[0])]
        if rng.random() < 0.6:
            d1 = int(rng.integers(30, 280))
            h.append((d1, vals[1]))
            if rng.random() < 0.35:
                h.append((int(rng.integers(d1 + 20, 350)), vals[2]))
        history.append(h)
    goals = [g * PER_GROUP + int(rng.integers(PER_GROUP)) for g in range(len(COMPONENTS))]
    # derived settings: bases are goal settings that change at least once, when possible
    changing = [g for g in goals if len(history[g]) > 1]
    pool = changing if len(changing) >= N_DERIVED else goals
    bases = rng.choice(pool, N_DERIVED, replace=False).tolist()
    derived = [Derived(f"{names[b].split('.')[0]}.limit", int(b), int(rng.integers(2, 6))) for b in bases]
    ep = Episode(seed, names, history, goals, derived)

    def wrong(f):
        bad = {x for _, x in history[f]}
        while True:
            v = int(rng.integers(2, 400))
            if v not in bad:
                return v

    for k, day in enumerate(SESSION_DAYS):
        comps = sorted(rng.choice(len(COMPONENTS), 6, replace=False).tolist())
        lines, obs = [f"## Session {k + 1} report ({date(day)})", ""], []
        for c in comps:
            for f in range(c * PER_GROUP, c * PER_GROUP + PER_GROUP):
                if f not in goals and rng.random() < 0.5:
                    continue
                for src in rng.choice(SOURCES, int(rng.integers(1, 3)), replace=False):
                    src = str(src)
                    if src == "code":
                        d, v = day - int(rng.integers(0, 5)), ep.value_at(f, day)
                        v = v if rng.random() > 0.03 else wrong(f)
                    elif src == "ci":
                        d = day - int(rng.integers(0, 10))
                        v = ep.value_at(f, d) if rng.random() > 0.05 else wrong(f)
                    elif src == "docs":   # often not updated after the last change
                        d = int(rng.integers(0, day))
                        v = ep.value_at(f, d) if rng.random() > 0.05 else wrong(f)
                    elif src == "prs":
                        d = int(rng.integers(0, day))
                        v = ep.value_at(f, d) if rng.random() > 0.05 else wrong(f)
                    else:                 # chat: recent, often a proposal never applied
                        d = day - int(rng.integers(0, 20))
                        v = wrong(f) if rng.random() < 0.4 else ep.value_at(f, d)
                    lines.append("- " + _sentence(src, names[f], v, d, rng))
                    obs.append(Obs(names[f], v, src, d))
            for dv in derived:
                if dv.base // PER_GROUP == c:
                    bv = ep.value_at(dv.base, day)
                    lines.append(f"- Derived `{dv.name}` = {dv.factor} x `{names[dv.base]}` = "
                                 f"{dv.factor * bv} (rule: `{dv.name}` is always {dv.factor} times "
                                 f"`{names[dv.base]}`; computed {date(day)}).")
                    obs.append(Obs(dv.name, dv.factor * bv, "code", day, names[dv.base], dv.factor))
        for s in rng.choice(CHATTER, 2, replace=False):
            lines.append(f"- {s}")
        order = [0, 1] + (2 + rng.permutation(len(lines) - 2)).tolist()
        ep.reports.append("\n".join(lines[i] for i in order))
        ep.obs.append(obs)
    return ep
