"""Focus and selection policies of the Study 2 pilot.

Experiment A (selection). Retrieval is fixed: for each goal fact, every source is searched,
and each search also returns, with probability 1/2, the item that the same source holds
about each sibling fact of the same component (similar names, as in a real search). The
resulting pool is the same for every policy. A selection policy orders the pool, and the
context receives the items in that order while they fit in the token budget (an item that
does not fit is skipped and the next one is tried).

Experiment B (focus). There is no token budget, but each episode has a budget of tool
calls (two per goal fact). A call names a source and a goal fact and returns the source's
item about the fact, if any, and the sibling items as above. A focus policy decides which
calls to make; the context receives everything retrieved.

DBR quantities. The agent does not know the true reliability of the sources. It has a
prior rho_hat per source (a practitioner's belief, CODE > CI > DOCS > PRS > CHAT) perturbed
per episode by Gaussian noise (sd 0.1). Credibility of an item i about fact f, following
Paglieri's DBR, combines the reliability of its source with the support and contrast that
other items about f give it:

    S_i = sum of rho_hat over items stating the same value (i included)
    K_i = sum of rho_hat over items stating another value, weighted by LAMBDA when the
          contrasting item is older than i (older evidence contrasts less)
    c_i = rho_hat_i * S_i / (S_i + K_i)

Relevance is 1 for the goal facts of the task and 0 for the sibling facts. Selection admits
an item only if its credibility is at least THETA_C times the highest credibility among the
items about the same fact; items below are contracted (contrasted by more credible
evidence). LAMBDA, THETA_C and the priors are fixed a priori (no tuning).
"""
from __future__ import annotations

import numpy as np

from sim import Episode, Item, SOURCES

PRIOR = {"code": 0.9, "ci": 0.85, "docs": 0.6, "prs": 0.5, "chat": 0.3}
PRIOR_SD = 0.1
LAMBDA = 0.5
THETA_C = 0.5
SIM_BIAS = {"docs": 0.8, "prs": 0.7, "chat": 0.6, "code": 0.5, "ci": 0.4}  # text search favours prose
SIM_SD = 0.2
CALLS_PER_GOAL = 2

SELECTION = ["retrieval", "recency", "majority", "prior", "dbr_norel", "dbr"]
FOCUS = ["f_random", "f_fixed", "f_rag", "f_dbr"]
LABEL = {"full": "Full pool (no budget)", "retrieval": "Retrieval order (top-k)",
         "recency": "Most recent wins", "majority": "Majority vote", "prior": "Source prior only",
         "dbr_norel": "DBR credibility, no relevance", "dbr": "DBR (relevance + credibility)",
         "f_random": "Random source", "f_fixed": "Fixed order (docs, code)",
         "f_rag": "Unified index (RAG top-2)", "f_dbr": "DBR focus (credibility-driven)"}


class Ctx:
    """Per-episode, policy-independent random draws (priors, similarity, sibling hits)."""

    def __init__(self, ep: Episode):
        rng = np.random.default_rng(ep.seed + 7_000_003)
        self.rho = {s: float(np.clip(PRIOR[s] + rng.normal(0, PRIOR_SD), 0.05, 0.99)) for s in SOURCES}
        self.by = {}  # (fact, source) -> item
        for it in ep.items:
            self.by[(it.fact, it.source)] = it
        self.sim = {it.iid: SIM_BIAS[it.source] + rng.normal(0, SIM_SD) for it in ep.items}
        # which sibling items a search for a goal fact also returns
        self.sib_hit = {(g, s, f): bool(rng.random() < 0.5)
                        for g in ep.goals for s in SOURCES for f in ep.siblings(g)}
        self.rng = np.random.default_rng(ep.seed + 9_000_011)


def search(ep: Episode, c: Ctx, goal: int, source: str) -> list[Item]:
    out = []
    if (goal, source) in c.by:
        out.append(c.by[(goal, source)])
    for f in ep.siblings(goal):
        if (f, source) in c.by and c.sib_hit[(goal, source, f)]:
            out.append(c.by[(f, source)])
    return out


def pool(ep: Episode, c: Ctx) -> list[Item]:
    """Experiment A: all sources searched for every goal; retrieval order by similarity."""
    seen, out = set(), []
    for g in ep.goals:
        found = [it for s in SOURCES for it in search(ep, c, g, s)]
        for it in sorted(found, key=lambda it: -c.sim[it.iid]):
            if it.iid not in seen:
                seen.add(it.iid)
                out.append(it)
    return out


def credibility(items: list[Item], c: Ctx) -> dict[int, float]:
    cred = {}
    for i in items:
        S = K = 0.0
        for j in items:
            if j.fact != i.fact:
                continue
            if j.value == i.value:
                S += c.rho[j.source]
            else:
                K += c.rho[j.source] * (LAMBDA if j.day < i.day else 1.0)
        cred[i.iid] = c.rho[i.source] * S / (S + K)
    return cred


def round_robin(items: list[Item], score: dict[int, float]) -> list[Item]:
    """Best item of every fact first (facts ordered by that score), then second-best, ..."""
    per = {}
    for it in items:
        per.setdefault(it.fact, []).append(it)
    for f in per:
        per[f].sort(key=lambda it: (-score[it.iid], -it.day, it.iid))
    out, layer = [], 0
    while True:
        lay = [v[layer] for v in per.values() if len(v) > layer]
        if not lay:
            return out
        out += sorted(lay, key=lambda it: (-score[it.iid], -it.day, it.iid))
        layer += 1


def order(ep: Episode, c: Ctx, items: list[Item], policy: str) -> list[Item]:
    if policy in ("retrieval", "full"):
        return list(items)
    if policy == "recency":
        return round_robin(items, {it.iid: it.day for it in items})
    if policy == "majority":
        cnt = {}
        for it in items:
            cnt[(it.fact, it.value)] = cnt.get((it.fact, it.value), 0) + 1
        return round_robin(items, {it.iid: cnt[(it.fact, it.value)] + it.day / 1e4 for it in items})
    if policy == "prior":
        return round_robin(items, {it.iid: c.rho[it.source] for it in items})
    cred = credibility(items, c)
    top = {}
    for it in items:
        top[it.fact] = max(top.get(it.fact, 0.0), cred[it.iid])
    admitted = [it for it in items if cred[it.iid] >= THETA_C * top[it.fact]]
    if policy == "dbr_norel":
        return round_robin(admitted, cred)
    if policy == "dbr":
        goals = set(ep.goals)
        return round_robin([it for it in admitted if it.fact in goals], cred)
    raise ValueError(policy)


def fit(items: list[Item], budget: float | None) -> list[Item]:
    if budget is None:
        return list(items)
    out, used = [], 0
    for it in items:
        if used + it.tokens <= budget:
            out.append(it)
            used += it.tokens
    return out


def select(ep: Episode, c: Ctx, policy: str, budget: float | None) -> list[Item]:
    return fit(order(ep, c, pool(ep, c), policy), budget)


def focus(ep: Episode, c: Ctx, policy: str) -> list[Item]:
    calls = CALLS_PER_GOAL * len(ep.goals)
    got: dict[int, Item] = {}
    rng = np.random.default_rng(ep.seed + 13_000_027)  # same draws for every focus policy

    def call(g, s):
        nonlocal calls
        calls -= 1
        for it in search(ep, c, g, s):
            got.setdefault(it.iid, it)

    if policy == "f_random":
        for g in ep.goals:
            for s in rng.choice(SOURCES, CALLS_PER_GOAL, replace=False):
                call(g, str(s))
    elif policy == "f_fixed":
        for g in ep.goals:
            for s in ("docs", "code"):
                call(g, s)
    elif policy == "f_rag":  # unified index: top-2 items about the goal across all sources
        for g in ep.goals:
            cand = [c.by[(g, s)] for s in SOURCES if (g, s) in c.by]
            for it in sorted(cand, key=lambda it: -c.sim[it.iid])[:CALLS_PER_GOAL]:
                call(g, it.source)
            calls -= CALLS_PER_GOAL - min(CALLS_PER_GOAL, len(cand))
    elif policy == "f_dbr":
        by_rho = sorted(SOURCES, key=lambda s: -c.rho[s])
        tried = {g: [] for g in ep.goals}

        def next_call(g):
            for s in by_rho:
                if s not in tried[g]:
                    tried[g].append(s)
                    call(g, s)
                    return True
            return False

        for g in ep.goals:  # first, one credible item per goal
            while calls > 0 and not any(it.fact == g for it in got.values()):
                if not next_call(g):
                    break
        while calls > 0:   # then spend the rest where the evidence is least credible
            items = list(got.values())
            cred = credibility(items, c)
            best = {g: max([cred[it.iid] for it in items if it.fact == g], default=0.0)
                    for g in ep.goals if len(tried[g]) < len(SOURCES)}
            if not best:
                break
            g = min(best, key=lambda g: (best[g], g))
            next_call(g)
    else:
        raise ValueError(policy)
    return list(got.values())
