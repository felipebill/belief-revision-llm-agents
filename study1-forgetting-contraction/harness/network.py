"""Belief network over the context blocks: extraction rules, epistemic properties, and the two
operations of the paper, forgetting (Algorithm 1) and contraction (Algorithm 2).

Beliefs belong to blocks. A block that left the context takes its beliefs and their links with it,
so every property is computed over what the model can still see.
"""
import builtins
import keyword
import re
from collections import defaultdict
from dataclasses import dataclass, field

ROOT = "/testbed/"
PATH = re.compile(r"[\w./-]*\w\.(?:py|pyx|pyi|c|h|cpp|js|css|html|txt|rst|md|cfg|toml|ini|json|ya?ml|fits|tex)\b")
READERS = re.compile(r"^\s*(?:cat|head|tail|sed\s+-n|nl|less|more)\b")
TESTS = re.compile(r"\b(?:pytest|runtests\.py|unittest|tox|bin/test|python[\d.]*)\b")
COMMON = set(dir(builtins)) | set(keyword.kwlist) | {
    "self", "args", "kwargs", "main", "test", "tests", "code", "data", "file", "name", "line", "lines", "module",
    "traceback", "most", "recent", "call", "python", "version", "https", "http", "github", "import", "stdin"}


@dataclass
class Goal:
    id: int
    value: float
    names: re.Pattern | None
    blocks: list              # blocks that state the goal; protected while it is in force
    active: bool = True


@dataclass
class Belief:
    id: int
    block: int                # block id, also the time stamp
    pred: str                 # file_content, locates, test_result, edited, requires, revokes, concludes
    subj: str
    obj: str
    rho: float
    goals: set = field(default_factory=set)
    version: int = 0          # of the file, or of the repository for outcomes


def norm(path):
    path = path.strip("'\"`")
    return (path[len(ROOT):] if path.startswith(ROOT) else path).removeprefix("./")


def names_in(text):
    """Files, symbols and tests named in a goal text, as one pattern; None when it names nothing."""
    found = {norm(p) for p in PATH.findall(text)}
    found |= {f.rsplit("/", 1)[-1] for f in found} - {"__init__.py"}
    found |= set(re.findall(r"\b\w+(?=\()", text))                                   # calls
    found |= set(re.findall(r"\b[A-Za-z]\w*_\w+\b|\b_\w+\b", text))                  # snake_case, _private
    found |= set(re.findall(r"\b[A-Z][a-z0-9]+(?:[A-Z][A-Za-z0-9]*)+\b", text))      # CamelCase
    for dotted in re.findall(r"\b[A-Za-z_]\w*(?:\.[A-Za-z_]\w*)+", text):
        found.add(dotted.rsplit(".", 1)[-1])
    for span in re.findall(r"`([^`\n]+)`", text):
        found |= set(re.findall(r"[A-Za-z_]\w+", span)) if len(span) < 60 else set()
    found = {f for f in found if len(f) > 3 and not {f, f.lower()} & COMMON and f.strip("_")}
    if not found:
        return None
    return re.compile("|".join(rf"(?<!\w){re.escape(f)}(?!\w)" for f in sorted(found, key=len, reverse=True)))


class Network:
    def __init__(self, rho_model=0.5, discount=0.0):
        self.rho_model, self.discount = rho_model, discount
        self.beliefs, self.goals = [], []
        self.support, self.contrast = set(), set()   # (a, b): a supports b; frozenset({a, b})
        self.version, self.changes = defaultdict(int), 0
        self.similarity = None   # {block: {goal id: cosine}}; None: relevance follows names and support

    # --- extraction ------------------------------------------------------------
    def add_goal(self, block, text, value=1.0):
        g = Goal(len(self.goals), value, names_in(text), [block])
        self.goals.append(g)
        for b in self.beliefs:
            if g.names and g.names.search(f"{b.subj} {b.obj}"):
                b.goals.add(g.id)
        return g

    def _add(self, block, pred, subj, obj, rho=1.0):
        b = Belief(len(self.beliefs), block, pred, subj, obj, rho)
        b.goals = {g.id for g in self.goals if g.names and g.names.search(f"{subj} {obj}")}
        self.beliefs.append(b)
        return b

    def _oppose(self, new, old):
        for b in old:
            self.contrast.add(frozenset((new.id, b.id)))

    def _reads(self, path):
        return [b for b in self.beliefs if b.pred == "file_content" and b.subj == path]

    def _read(self, block, path, text):
        version = self.version[path]
        old = [b for b in self._reads(path) if b.version != version]
        b = self._add(block, "file_content", path, text)
        b.version = version
        self._oppose(b, old)

    def _changed(self, block, paths, text):
        """Files that changed: contrast every earlier read; the last read supports the edit."""
        if paths:
            self.changes += 1
        for path in map(norm, paths):
            old = self._reads(path)
            self.version[path] += 1
            e = self._add(block, "edited", path, text)
            self._oppose(e, old)
            if old:
                self.support.add((old[-1].id, e.id))

    def observe(self, block, tool, args, result, changed=()):
        """Beliefs of a tool result. `changed` lists the files whose content differs after the call."""
        failed = result.startswith("Error")
        if tool == "edit":
            self._changed(block, changed, f"{args['old_str']}\n{args['new_str']}")
            if not failed:
                return self._read(block, norm(args["path"]), result)
        elif tool == "view" and not failed:
            return self._read(block, norm(args["path"]), result)
        elif tool == "shell":
            command = args["command"]
            self._changed(block, changed, command)
            paths = dict.fromkeys(norm(p) for p in PATH.findall(command))
            if READERS.search(command) and paths and result.startswith("exit code 0"):
                for p in paths:
                    self._read(block, p, result)
                return None
            return self._outcome(block, "test_result" if TESTS.search(command) else "locates", command, result)
        subject = " ".join(str(v) for k, v in sorted(args.items()) if k in ("path", "start_line", "command"))
        return self._outcome(block, "test_result", f"{tool} {subject}".strip(), result)

    def _outcome(self, block, pred, subj, obj):
        """An observation of the same command after the repository changed contrasts the earlier ones."""
        old = [b for b in self.beliefs if b.pred == pred and b.subj == subj and b.version != self.changes]
        b = self._add(block, pred, subj, obj)
        b.version = self.changes
        self._oppose(b, old)

    def upstream(self, block, paths):
        """A commit by someone else, announced in `block`."""
        self._changed(block, paths, "")

    def require(self, block, text, value=1.0):
        """A reviewer requirement: a goal in force and the belief that states it."""
        g = self.add_goal(block, text, value)
        b = self._add(block, "requires", f"goal {g.id}", text)
        b.goals.add(g.id)
        return g

    def revoke(self, block, goal, text=""):
        goal.active = False
        b = self._add(block, "revokes", f"goal {goal.id}", text)
        self._oppose(b, [r for r in self.beliefs if r.pred == "requires" and r.subj == b.subj])

    def conclude(self, block, about, claim, cites=(), contradicts=()):
        """A claim of the model, supported by the blocks it cites. `contradicts` holds blocks of earlier claims."""
        b = self._add(block, "concludes", about, claim, self.rho_model)
        for a in self.beliefs[:b.id]:
            if a.block in cites and a.block != block:
                self.support.add((a.id, b.id))
        self._oppose(b, [a for a in self.beliefs[:b.id]
                         if a.pred == "concludes" and a.block in contradicts and a.block != block])
        return b

    # --- properties ------------------------------------------------------------
    def live(self, gone):
        return [b for b in self.beliefs if b.block not in gone]

    def _links(self, beliefs):
        ids = {b.id for b in beliefs}
        out, into, against = defaultdict(list), defaultdict(list), defaultdict(list)
        for a, b in sorted(self.support):
            if a in ids and b in ids:
                out[a].append(b)
                into[b].append(a)
        for pair in self.contrast:
            a, b = sorted(pair)
            if a in ids and b in ids:
                against[a].append(b)
                against[b].append(a)
        return out, into, against

    def salience(self, gone, uniform):
        """Relevance (Eq. 1) and importance (Eq. 2) of every block: the maximum over its beliefs."""
        beliefs = self.live(gone)
        out, _, _ = self._links(beliefs)
        value = {g.id: 1.0 if uniform else g.value for g in self.goals if g.active}
        total = sum(value.values()) or 1.0
        score = {}
        for b in beliefs:
            seen, stack = {b.id}, [b.id]
            while stack:
                for n in out[stack.pop()]:
                    if n not in seen:
                        seen.add(n)
                        stack.append(n)
            served = set().union(*(self.beliefs[i].goals for i in seen)) & value.keys()
            r = sum(value[g] for g in served) / total
            i = (len(seen) - 1) / max(1, len(beliefs) - 1)
            r0, i0 = score.get(b.block, (0.0, 0.0))
            score[b.block] = (max(r, r0), max(i, i0))
        if self.similarity is not None:   # graded relevance: the mean similarity to the goals, weighted by value
            for block, sims in self.similarity.items():
                r = sum(v * max(0.0, sims.get(g, 0.0)) for g, v in value.items()) / total
                score[block] = (r, score.get(block, (0.0, 0.0))[1])
        return score

    def credibility(self, beliefs):
        """Eq. 3, and for every belief whether some contrasting belief is more credible."""
        _, into, against = self._links(beliefs)
        rho, time = {b.id: b.rho for b in beliefs}, {b.id: b.block for b in beliefs}
        c = {}
        for b in beliefs:
            s = 1 + sum(rho[a] for a in into[b.id])
            k = sum(rho[a] * (self.discount if time[a] <= time[b.id] else 1.0) for a in against[b.id])
            c[b.id] = b.rho * s / (s + k)
        return c, {b.id: any(c[a] > c[b.id] for a in against[b.id]) for b in beliefs}


# --- operations ----------------------------------------------------------------
def forget(net, candidates, gone, size, saving, budget, kappa, theta_r, theta_i, uniform, min_batch=0, weight=None):
    """Algorithm 1. `candidates` are the unprotected block ids in the context, `saving[b]` the tokens that
    leave with b. Blocks not longer than their placeholder are left alone. Returns (threshold, budget) lists.
    With `weight` w the budget step orders by (1-w)*relevance + w*importance, each scaled to [0, 1] over the
    blocks it can remove; otherwise by relevance, then importance."""
    score = net.salience(gone, uniform)
    rank = lambda b: (*score.get(b, (0.0, 0.0)), b)
    pool = [b for b in candidates if saving[b] > 0]
    first = [b for b in pool if rank(b)[0] <= theta_r and rank(b)[1] < theta_i]
    if sum(saving[b] for b in first) < min_batch:
        first = []
    size -= sum(saving[b] for b in first)
    second = []
    if size > budget:
        pool = set(pool) - set(first)
        order = rank if weight is None else combined({b: rank(b)[:2] for b in pool}, weight)
        for b in sorted(pool, key=order):
            if size <= kappa * budget:
                break
            second.append(b)
            size -= saving[b]
    return first, second


def combined(score, weight):
    """Sort key of the combined score; the older block goes first on a tie."""
    def scale(values):
        low, high = min(values, default=0), max(values, default=0)
        return lambda v: (v - low) / (high - low) if high > low else 0.0

    r, i = (scale([s[k] for s in score.values()]) for k in (0, 1))
    return lambda b: ((1 - weight) * r(score[b][0]) + weight * i(score[b][1]), b)


def contract(net, candidates, gone, theta_c):
    """Algorithm 2: remove the blocks whose beliefs are all dominated, until nothing changes."""
    gone, out = set(gone), []
    while True:
        beliefs = net.live(gone)
        c, dominated = net.credibility(beliefs)
        held = defaultdict(list)
        for b in beliefs:
            held[b.block].append(dominated[b.id] and c[b.id] <= theta_c)
        new = [b for b in candidates if b not in gone and held.get(b) and all(held[b])]
        if not new:
            return out
        out += new
        gone.update(new)


def mixed(net, candidates, gone, theta_c):
    """Diagnostic: blocks that contraction keeps because only some of their beliefs are dominated."""
    beliefs = net.live(gone)
    c, dominated = net.credibility(beliefs)
    held = defaultdict(list)
    for b in beliefs:
        held[b.block].append(dominated[b.id] and c[b.id] <= theta_c)
    return [b for b in candidates if any(held.get(b, [])) and not all(held[b])]
