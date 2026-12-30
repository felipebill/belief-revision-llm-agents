"""Synthetic context simulator for the Study 1 pilot (no LLM).

An episode is a sequence of context blocks produced by a scripted agent that
works on one issue plus reviewer requirements (the MR suite in miniature).
Each block carries one belief. The generator knows the ground truth (which
blocks serve which goals, which are superseded), so retention of useful content
and elimination of obsolete content can be measured exactly.

Policies (policies.py) see only what the harness would see at run time:
- the extracted belief network (goal links, support, contrast), possibly noisy;
- block ages, token sizes and citation events;
never the ground-truth labels used by the metrics.
"""
from __future__ import annotations

from dataclasses import dataclass, field
import numpy as np

# ---------------------------------------------------------------- parameters
N_FILES = 30
T_STEPS = 80
TOKENS = {  # (median, lognormal sigma)
    "read": (1400, 0.6), "search": (600, 0.5), "edit": (300, 0.4),
    "conclusion": (350, 0.4), "test": (800, 0.5), "think": (250, 0.4),
    "comment": (150, 0.3), "revoke": (100, 0.3), "commit": (200, 0.3),
    "task": (600, 0.2),
}
ACTIONS = ["read", "search", "edit", "conclusion", "test", "think"]
ACTION_P = np.array([0.40, 0.12, 0.12, 0.16, 0.10, 0.10])
P_READ_RELEVANT = 0.55      # reads of a file the target goal touches
P_SEARCH_RELEVANT = 0.40
RHO_MODEL = 0.7             # source reliability of model-written claims
P_DETECT_CONCLUSION = 0.8   # model-based extraction finds that an edit contrasts a conclusion


@dataclass
class Goal:
    gid: int
    kind: str          # issue | blocking | suggestion
    files: list[int]
    start: int
    end: int | None = None      # step at which it leaves G (revoked or achieved)
    revoked: bool = False
    comment_block: int | None = None


@dataclass
class Block:
    bid: int
    t: int
    kind: str
    tokens: int
    rho: float
    obj: tuple | None = None    # ('file', f) | ('test', g) | ('req', g)
    version: int = 0
    true_goals: set = field(default_factory=set)   # ground truth: goals served directly
    goals: set = field(default_factory=set)        # extracted (possibly noisy)
    supports: list = field(default_factory=list)   # blocks this one is supported by (cites)
    contrasts: set = field(default_factory=set)    # extracted contrast edges (symmetric)
    accesses: list = field(default_factory=list)   # steps at which a later block cited it


@dataclass
class Episode:
    goals: list[Goal]
    blocks: list[Block]
    # per-step: list of block ids appended at that step
    steps: list[list[int]]

    # ---------------- ground truth (used only by metrics)
    def active_goals(self, t: int) -> set[int]:
        return {g.gid for g in self.goals if g.start <= t and (g.end is None or g.end > t)}

    sup_at: list = field(default_factory=list)   # step at which each block becomes obsolete

    def __post_init__(self):
        INF = 10**9
        self.sup_at = [INF] * len(self.blocks)
        for b in self.blocks:
            if b.obj is None:
                continue
            if b.obj[0] == "req":
                g = self.goals[b.obj[1]]
                if g.revoked:
                    self.sup_at[b.bid] = g.end
                continue
            later = [o.t for o in self.blocks
                     if o.obj == b.obj and o.bid > b.bid and o.version != b.version]
            if later:
                self.sup_at[b.bid] = min(later)
        for b in self.blocks:  # conclusions: obsolete once a premise is (supports are earlier)
            if b.kind == "conclusion":
                self.sup_at[b.bid] = min(self.sup_at[s] for s in b.supports)

    def superseded(self, b: Block, t: int) -> bool:
        """True when, by step t, b describes a state of the world that no longer holds."""
        return self.sup_at[b.bid] <= t

    def useful(self, b: Block, t: int) -> bool:
        return (not self.superseded(b, t)) and bool(b.true_goals & self.active_goals(t))


def _tok(rng, kind):
    med, s = TOKENS[kind]
    return int(max(30, rng.lognormal(np.log(med), s)))


def generate(seed: int, noise: float = 0.0) -> Episode:
    """Generate one episode. `noise` is the extraction error rate eps:
    each true goal link is dropped with prob eps, a spurious goal link is added to an
    unlinked block with prob eps, and contrast with conclusions is detected with
    prob P_DETECT_CONCLUSION * (1 - eps). Deterministic rules (file versions, test
    runs, revocations) are always exact, as in the method."""
    rng = np.random.default_rng(seed)
    # noise uses its own stream so that the same seed gives the same episode at every eps
    nrng = np.random.default_rng(seed + 10_000_019)

    files = rng.permutation(N_FILES)
    goals = [Goal(0, "issue", list(files[0:3]), 0)]
    nxt = 3

    def new_goal(kind, start, nf):
        nonlocal nxt
        g = Goal(len(goals), kind, list(files[nxt:nxt + nf]), start)
        nxt += nf
        goals.append(g)
        return g

    # review rounds
    r1 = [new_goal("blocking", 20, 2), new_goal("suggestion", 20, 1), new_goal("suggestion", 20, 2)]
    r2 = [new_goal("blocking", 40, 2), new_goal("suggestion", 40, 1)]
    revoked = r1[int(rng.integers(0, 2))]          # a blocking or suggestion from round 1
    revoked.end, revoked.revoked = 55, True
    achieved = r1[2]
    achieved.end = 65
    distractors = [int(f) for f in files[nxt:]]
    commit_step, commit_goal = 50, goals[int(rng.integers(0, 2))]

    blocks: list[Block] = []
    steps: list[list[int]] = [[] for _ in range(T_STEPS + 1)]
    version = {f: 0 for f in range(N_FILES)}
    test_runs: dict[int, int] = {}

    def add(t, kind, rho=1.0, obj=None, ver=0, true_goals=(), supports=()):
        b = Block(len(blocks), t, kind, _tok(rng, kind), rho, obj, ver, set(true_goals))
        b.supports = list(supports)
        for s in b.supports:
            blocks[s].accesses.append(t)
        # deterministic contrast: same object, different version
        if obj is not None and obj[0] in ("file", "test"):
            for o in blocks:
                if o.obj == obj and o.version != ver:
                    b.contrasts.add(o.bid)
                    o.contrasts.add(b.bid)
        blocks.append(b)
        steps[t].append(b.bid)
        return b

    def file_goals(f, t):
        # ground truth is time-independent: a read of f serves every goal that touches f,
        # including goals that arrive later; whether the goal is active is checked at use
        return {g.gid for g in goals if f in g.files}

    add(0, "task", true_goals={0})  # system prompt + task statement; protected
    for t in range(1, T_STEPS + 1):
        # scripted events -------------------------------------------------
        for g in goals:
            if g.start == t and g.kind != "issue":
                g.comment_block = add(t, "comment", obj=("req", g.gid), true_goals={g.gid}).bid
            if g.revoked and g.end == t:
                rb = add(t, "revoke")
                rb.contrasts.add(g.comment_block)
                blocks[g.comment_block].contrasts.add(rb.bid)
        if t == commit_step:
            f = int(commit_goal.files[0])
            version[f] += 1
            add(t, "commit", obj=("file", f), ver=version[f], true_goals=file_goals(f, t))
        # agent action ----------------------------------------------------
        active = [g for g in goals if g.start <= t and (g.end is None or g.end > t)]
        tgt = active[int(rng.integers(0, len(active)))]
        a = ACTIONS[int(rng.choice(len(ACTIONS), p=ACTION_P))]
        read_of = {}
        for b in blocks:
            if b.kind in ("read", "commit", "edit") and b.obj and b.obj[1] in tgt.files:
                read_of[b.obj[1]] = b.bid  # latest observation per file
        if a == "edit" and not read_of:
            a = "read"
        if a == "conclusion" and not read_of:
            a = "read"
        if a == "read":
            if rng.random() < P_READ_RELEVANT:
                f = int(rng.choice(tgt.files))
            else:
                f = int(rng.choice(distractors))
            add(t, "read", obj=("file", f), ver=version[f], true_goals=file_goals(f, t))
        elif a == "search":
            tg = {tgt.gid} if rng.random() < P_SEARCH_RELEVANT else set()
            add(t, "search", true_goals=tg)
        elif a == "edit":
            f = int(rng.choice(list(read_of)))
            version[f] += 1
            e = add(t, "edit", obj=("file", f), ver=version[f], true_goals=file_goals(f, t),
                    supports=[read_of[f]])
            # model-based extraction may detect that the edit contrasts conclusions citing f
            for c in blocks:
                if c.kind == "conclusion" and any(
                        blocks[s].obj == ("file", f) and blocks[s].version != version[f]
                        for s in c.supports):
                    if nrng.random() < P_DETECT_CONCLUSION * (1 - noise):
                        c.contrasts.add(e.bid)
                        e.contrasts.add(c.bid)
        elif a == "conclusion":
            k = int(min(len(read_of), rng.integers(1, 4)))
            sup = list(rng.choice(list(read_of.values()), size=k, replace=False))
            add(t, "conclusion", rho=RHO_MODEL, true_goals={tgt.gid}, supports=[int(s) for s in sup])
        elif a == "test":
            test_runs[tgt.gid] = test_runs.get(tgt.gid, 0) + 1
            add(t, "test", obj=("test", tgt.gid), ver=test_runs[tgt.gid], true_goals={tgt.gid})
        else:
            add(t, "think", rho=RHO_MODEL)

    # extracted goal links (noisy copy of the truth) ---------------------------
    for b in blocks:
        if b.kind in ("task", "comment", "revoke"):
            b.goals = set(b.true_goals)   # structured, exact
            continue
        b.goals = {g for g in b.true_goals if nrng.random() >= noise}
        if not b.true_goals and b.kind in ("read", "search", "think") and nrng.random() < noise:
            cand = [g.gid for g in goals if g.start <= b.t]
            b.goals = {int(nrng.choice(cand))}
    return Episode(goals, blocks, steps)
