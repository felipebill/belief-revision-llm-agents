"""Forgetting policies compared in the pilot.

All policies share the same budget B, the same reduction target kappa*B, and the same
protected set P (task statement, comments of requirements in force, K most recent
blocks), as in Section "Experimental conditions" of the Study 1 method.

  random      remove random unprotected blocks when over budget   (floor)
  oldest      drop-oldest when over budget                         (C2)
  supersede   drop older versions of the same file/test, then drop-oldest
  decay       exponential time decay with rehearsal on citation    (memory-decay baseline)
  uniform     Algorithm 1, uniform relevance                       (C4a)
  weighted    Algorithm 1, weighted relevance                      (C4b)
  dbr         Algorithm 2 (contraction) then Algorithm 1, weighted (C5, the proposed model)
"""
from __future__ import annotations

import math
import numpy as np

from sim import Episode

K_RECENT = 5
KAPPA = 0.8


def protected(ep: Episode, ctx: list[int], t: int) -> set[int]:
    active = ep.active_goals(t)
    P = set(ctx[-K_RECENT:])
    for b in ctx:
        blk = ep.blocks[b]
        if blk.kind == "task":
            P.add(b)
        if blk.kind == "comment" and blk.obj[1] in active:
            P.add(b)
    return P


def tokens(ep: Episode, ctx) -> int:
    return sum(ep.blocks[b].tokens for b in ctx)


# --------------------------------------------------------------- DBR network
def goal_values(ep: Episode, t: int, weighted: bool, w_s: float) -> dict[int, float]:
    vals = {}
    for g in ep.active_goals(t):
        kind = ep.goals[g].kind
        vals[g] = (w_s if (weighted and kind == "suggestion") else 1.0)
    return vals


def _children(ep: Episode, ctx_set: set[int]) -> dict[int, list[int]]:
    """support edges alpha => gamma restricted to the context (alpha cited by gamma)."""
    ch = {b: [] for b in ctx_set}
    for g in ctx_set:
        for s in ep.blocks[g].supports:
            if s in ctx_set:
                ch[s].append(g)
    return ch


def relevance_importance(ep: Episode, ctx: list[int], t: int, vals: dict[int, float]):
    S = set(ctx)
    ch = _children(ep, S)
    V = sum(vals.values())
    n = len(S)
    rel, imp = {}, {}
    memo: dict[int, frozenset] = {}

    def desc(b):  # descendants via support (acyclic: supports always point back in time)
        if b in memo:
            return memo[b]
        out = set()
        for c in ch[b]:
            out.add(c)
            out |= desc(c)
        memo[b] = frozenset(out)
        return memo[b]

    for b in S:
        d = desc(b)
        served = set(ep.blocks[b].goals)
        for c in d:
            served |= ep.blocks[c].goals
        served &= vals.keys()
        rel[b] = (sum(vals[g] for g in served) / V) if V > 0 else 0.0
        imp[b] = len(d) / max(1, n - 1)
    return rel, imp


def credibility(ep: Episode, ctx_set: set[int], lam: float) -> dict[int, float]:
    c = {}
    for b in ctx_set:
        blk = ep.blocks[b]
        S = 1.0 + sum(ep.blocks[s].rho for s in blk.supports if s in ctx_set)
        K = 0.0
        for a in blk.contrasts:
            if a in ctx_set:
                older = ep.blocks[a].bid <= blk.bid
                K += ep.blocks[a].rho * (lam if older else 1.0)
        c[b] = blk.rho * S / (S + K)
    return c


# --------------------------------------------------------------- policies
class Policy:
    name = "base"
    uses_network = False

    def __init__(self, **params):
        self.p = params
        self.rng = np.random.default_rng(params.get("seed", 0))
        self.events = 0         # removal events (for the cache discussion)

    def budget_order(self, ep, ctx, t, cand):  # ascending = removed first
        raise NotImplementedError

    def threshold(self, ep, ctx, t, P) -> list[int]:
        return []

    def contract(self, ep, ctx, t, P) -> list[int]:
        return ctx

    def apply(self, ep: Episode, ctx: list[int], t: int, B: float) -> list[int]:
        before = len(ctx)
        P = protected(ep, ctx, t)
        ctx = self.contract(ep, ctx, t, P)
        drop = set(self.threshold(ep, ctx, t, P))
        ctx = [b for b in ctx if b not in drop]
        if tokens(ep, ctx) > B:
            cand = [b for b in ctx if b not in P]
            order = self.budget_order(ep, ctx, t, cand)
            tok = tokens(ep, ctx)
            removed = set()
            for b in order:
                if tok <= KAPPA * B:
                    break
                removed.add(b)
                tok -= ep.blocks[b].tokens
            ctx = [b for b in ctx if b not in removed]
        if len(ctx) < before:
            self.events += 1
        return ctx


class Random(Policy):
    name = "random"

    def budget_order(self, ep, ctx, t, cand):
        return list(self.rng.permutation(cand))


class Oldest(Policy):
    name = "oldest"

    def budget_order(self, ep, ctx, t, cand):
        return sorted(cand)  # block ids increase with time


class Supersede(Oldest):
    """Supersession filter: drop an observation of a file or test once a newer version of
    the same object is in the context (the deterministic contrast rule alone, without
    credibility, goals or propagation), then drop-oldest when over budget. Isolates how
    much of C5's gain comes from version bookkeeping rather than from the DBR model."""
    name = "supersede"

    def threshold(self, ep, ctx, t, P):
        latest = {}  # object -> version of its most recent block in the context
        for b in sorted(ctx):
            o = ep.blocks[b].obj
            if o is not None and o[0] in ("file", "test"):
                latest[o] = ep.blocks[b].version
        return [b for b in ctx if b not in P and ep.blocks[b].obj in latest
                and ep.blocks[b].version != latest[ep.blocks[b].obj]]


class Decay(Policy):
    """Exponential decay with rehearsal: strength = sum_a exp(-(t-a)/tau) over the
    creation step and every step at which a later block cited it (Ebbinghaus-style
    memory with reinforcement, as in MemoryBank-like agents). Removes the weakest."""
    name = "decay"

    def strength(self, ep, b, t):
        tau = self.p["tau"]
        blk = ep.blocks[b]
        return sum(math.exp(-(t - a) / tau) for a in [blk.t] + [a for a in blk.accesses if a <= t])

    def budget_order(self, ep, ctx, t, cand):
        return sorted(cand, key=lambda b: (self.strength(ep, b, t), b))


class Forgetting(Policy):
    """Algorithm 1 of the method (threshold step + budget step)."""
    name = "uniform"
    uses_network = True
    weighted = False

    def _ri(self, ep, ctx, t):
        vals = goal_values(ep, t, self.weighted, self.p.get("w_s", 1.0))
        return relevance_importance(ep, ctx, t, vals)

    def threshold(self, ep, ctx, t, P):
        rel, imp = self._ri(ep, ctx, t)
        return [b for b in ctx if b not in P
                and rel[b] <= self.p["theta_r"] and imp[b] < self.p["theta_i"]]

    def budget_order(self, ep, ctx, t, cand):
        rel, imp = self._ri(ep, ctx, t)
        return sorted(cand, key=lambda b: (rel[b], imp[b], b))


class Weighted(Forgetting):
    name = "weighted"
    weighted = True


class DBR(Weighted):
    """C5: contraction by credibility (Algorithm 2), then weighted forgetting."""
    name = "dbr"

    def contract(self, ep, ctx, t, P):
        lam, th = self.p["lam"], self.p["theta_c"]
        ctx = list(ctx)
        while True:
            S = set(ctx)
            c = credibility(ep, S, lam)
            X = {b for b in S if b not in P and c[b] <= th and any(
                a in S and c[a] > c[b] for a in ep.blocks[b].contrasts)}
            if not X:
                return ctx
            # one belief per block, so a block is removed when its belief is in X
            ctx = [b for b in ctx if b not in X]


POLICIES = {"random": Random, "oldest": Oldest, "supersede": Supersede, "decay": Decay,
            "uniform": Forgetting, "weighted": Weighted, "dbr": DBR}
