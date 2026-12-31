"""Context blocks and the policies that decide which of them leave the context.

After every tool result and before the next request the harness calls `act`, which changes the blocks
and returns the events to log. A removed block is replaced by a placeholder; summaries (C3, C6) drop
the blocks they replace.
"""
import json
import re
from dataclasses import dataclass
from pathlib import Path

import network


@dataclass
class Block:
    id: int
    step: int
    kind: str          # system, task, summary, claim, call, result, review
    role: str          # system, user, assistant
    content: str
    call: str = ""     # for results: the tool call that produced the block
    tokens: int = 0    # estimate, len/4; exact prompt totals come from the server
    removed: bool = False   # replaced by a placeholder
    dropped: bool = False   # replaced by a summary
    msg: int = -1      # blocks with the same value are parts of one message

    def placeholder(self):
        if self.kind == "result":
            return f"[Removed from context. Repeat to see the current content: {self.call}]"
        # text of the model leaves no trace: with a marker in its place, the model starts to write the marker
        return "" if self.kind == "claim" else "[Removed.]"

    def render(self):
        return self.placeholder() if self.removed else self.content


def estimate(text):
    return max(1, len(text) // 4) if text else 0


def messages(blocks):
    out, last = [], None
    for b in blocks:
        if b.dropped:
            continue
        if b.msg == last and b.msg >= 0:
            out[-1]["content"] += b.render()
        else:
            out.append({"role": b.role, "content": b.render()})
        last = b.msg
    for m in out:   # a removed reply that had no action
        m["content"] = m["content"] or "..."
    return out


def remove(blocks, ids, **info):
    """Apply a removal and return the event to log: position, tokens removed (X), tokens kept after it (S)."""
    ids = set(ids)
    first = next(i for i, b in enumerate(blocks) if b.id in ids)
    event = {"blocks": sorted(ids), "position": first,
             "X": sum(b.tokens for b in blocks if b.id in ids),
             "S": sum(estimate(b.render()) for b in blocks[first:] if b.id not in ids and not b.dropped), **info}
    for b in blocks:
        if b.id in ids:
            b.removed = True
    return event


def recent_step(blocks, keep):
    """Step from which everything is kept: the one of the `keep`-th latest tool result."""
    results = [b for b in blocks if b.kind == "result"]
    return 0 if len(results) < keep else results[-keep].step if keep else blocks[-1].step + 1


class FullHistory:
    """C1: nothing is removed."""
    name = "C1"
    needs_changes = False   # whether the harness has to report changed files
    needs_embeddings = False

    def params(self):
        return {k: v for k, v in vars(self).items() if isinstance(v, (int, float, str))}

    def start(self, task_block, issue):
        """The run starts; the task is in the context."""

    def observe(self, block, tool, args, changed):
        """A tool result entered the context."""

    def claimed(self, block, blocks, ask):
        """The model wrote text beside its action."""

    def act(self, blocks, size, ask, insert):
        return []


class DropOldest(FullHistory):
    """C2: above the budget, mask the oldest tool results until the context is at most kappa*B."""
    name = "C2"

    def __init__(self, budget, kappa=0.8, keep_recent=2):
        self.budget, self.kappa, self.keep_recent = budget, kappa, keep_recent

    def select(self, blocks, size):
        if size <= self.budget:
            return []
        cut, out = recent_step(blocks, self.keep_recent), []
        for b in blocks:
            if size <= self.kappa * self.budget:
                break
            saving = b.tokens - estimate(b.placeholder())
            if b.kind == "result" and not b.removed and b.step < cut and saving > 0:
                out.append(b.id)
                size -= saving
        return out

    def act(self, blocks, size, ask, insert):
        ids = self.select(blocks, size)
        return [remove(blocks, ids, reason="budget")] if ids else []


SUMMARY = """STOP working on the issue. The conversation above will be deleted and replaced by your next message. Write a report for the engineer who takes over, in at most 200 words of plain text.
{guideline}
Write only the report, without any ACTION."""
OPENING = "Done so far:"   # the reply is started for the model, which otherwise often goes on with the task

FIXED_GUIDELINE = """State: what was done, what was found (file paths, function names, line numbers), which files were changed and how, and what remains to be done."""


class Summarize(FullHistory):
    """C3: above the budget, a summary by the same model replaces everything before the recent steps.
    C6: the same with a guideline learned on the tuning split (optimize_guideline.py)."""

    def __init__(self, budget, keep_recent=2, guideline=FIXED_GUIDELINE, name="C3", max_tokens=400):
        self.budget, self.keep_recent, self.guideline, self.name = budget, keep_recent, guideline.strip(), name
        self.max_tokens = max_tokens

    def act(self, blocks, size, ask, insert):
        cut = recent_step(blocks, self.keep_recent)
        # the last summary is always replaced, although it was written in a recent step
        old = [b for b in blocks if not b.dropped and (b.kind == "summary" or b.kind not in ("system", "task")
                                                       and b.step < cut)]
        if size <= self.budget or not any(b.kind != "summary" for b in old):
            return []
        # the request extends the context the server has in cache
        prompt = messages([b for b in blocks if b.kind in ("system", "task", "summary") or b.step < cut])
        prompt += [{"role": "user", "content": SUMMARY.format(guideline=self.guideline)},
                   {"role": "assistant", "content": OPENING}]
        text, _ = ask(prompt, "summary", self.max_tokens)
        text = re.split(r"^\W*ACTION:", text, maxsplit=1, flags=re.M)[0].strip()   # often added against the instruction
        if not text:
            return []
        first = blocks.index(old[0])
        event = {"blocks": [b.id for b in old], "position": first, "X": sum(b.tokens for b in old),
                 "S": sum(estimate(b.render()) for b in blocks if b.step >= cut and b.kind != "summary"),
                 "reason": "summary"}
        for b in old:
            b.dropped = True
        task = next(b for b in blocks if b.kind == "task")
        new = insert(blocks.index(task) + 1, "summary", "user",
                     f"\n\nSummary of your work so far (the older messages were removed):\n{OPENING} {text}", task.msg)
        return [{**event, "summary": new.id, "added": new.tokens}]


CLAIMS = """A software agent wrote the TEXT below while fixing a bug. List the factual claims it makes about the code or the bug, at most 3. Plans, intentions and questions are not claims; if there are only those, return an empty list.
For each claim give: "about", the file or symbol it is about; "claim", the claim in a few words; "cites", the numbers of the observations it is based on; "contradicts", the numbers of the earlier claims that it says are wrong, usually none.

OBSERVATIONS
{observations}

EARLIER CLAIMS
{claims}

TEXT
{text}"""

_IDS = {"type": "array", "items": {"type": "integer"}, "maxItems": 5}
CLAIMS_SCHEMA = {"type": "object", "required": ["claims"], "properties": {"claims": {
    "type": "array", "maxItems": 3, "items": {
        "type": "object", "required": ["about", "claim", "cites", "contradicts"], "properties": {
            "about": {"type": "string"}, "claim": {"type": "string"}, "cites": _IDS, "contradicts": _IDS}}}}}


PIECE = 2000   # characters; a block is as relevant as its most relevant piece


class Forgetting(FullHistory):
    """C4a (uniform relevance), C4b (weighted relevance) and C5 (C4b after contraction).

    relevance="names": 1 for what names something of the goal or supports it. relevance="cosine": similarity of the
    embeddings of the block and of the goal; claims are then extracted only for the contraction of C5.
    relevance="combined": the budget step orders by the mean of cosine and importance, both scaled to [0, 1];
    importance needs the claims, so they are extracted."""
    needs_changes = True

    def __init__(self, budget, name="C4a", kappa=0.8, keep_recent=2, theta_r=0.0, theta_i=0.1, theta_c=0.5,
                 rho_model=0.5, discount=0.0, suggestion=0.3, min_batch=0, relevance="names",
                 weight=0.5):
        self.name, self.budget, self.kappa, self.keep_recent = name, budget, kappa, keep_recent
        self.theta_r, self.theta_i, self.theta_c, self.min_batch = theta_r, theta_i, theta_c, min_batch
        self.rho_model, self.discount, self.suggestion = rho_model, discount, suggestion
        self.net = network.Network(rho_model, discount)
        self.weight = weight if relevance == "combined" else None
        if relevance not in ("names", "cosine", "combined"):
            raise ValueError(f"unknown relevance {relevance}")
        self.relevance, self.needs_embeddings = relevance, relevance != "names"
        self.goal_texts, self.goal_vectors, self.contradicted = {}, {}, set()
        if self.needs_embeddings:
            self.net.similarity = {}

    def start(self, task_block, issue):
        self.goal_texts[self.net.add_goal(task_block.id, issue).id] = issue

    def review(self, block, text, blocking):
        """A reviewer requirement (merge-request suite). Returns the goal, to be revoked later."""
        goal = self.net.require(block.id, text, 1.0 if blocking else self.suggestion)
        self.goal_texts[goal.id] = text
        return goal

    def compare(self, blocks, ask):
        """Similarity to every goal of the blocks that do not have it yet."""
        goals = [g for g in self.goal_texts if g not in self.goal_vectors]
        if goals:
            self.goal_vectors.update(zip(goals, ask([f"search_query: {self.goal_texts[g]}" for g in goals],
                                                    "embedding", 0)[0]))
            self.net.similarity.clear()
        new = [b for b in blocks if b.id not in self.net.similarity]
        pieces = [(b.id, b.content[i:i + PIECE]) for b in new for i in range(0, len(b.content), PIECE)]
        if not pieces:
            return
        for (block, _), v in zip(pieces, ask([f"search_document: {t}" for _, t in pieces], "embedding", 0)[0]):
            sims = self.net.similarity.setdefault(block, {})
            for g, w in self.goal_vectors.items():
                sims[g] = max(sims.get(g, -1.0), sum(x * y for x, y in zip(v, w)))

    def observe(self, block, tool, args, changed):
        self.net.observe(block.id, tool, args, block.content, changed)

    def claimed(self, block, blocks, ask):
        if self.relevance == "cosine" and self.name in ("C4a", "C4b"):
            return
        seen = [b for b in blocks if b.kind == "result" and not b.removed][-12:]
        claims = {b.block: b for b in self.net.live({b.id for b in blocks if b.removed}) if b.pred == "concludes"}
        prompt = CLAIMS.format(
            observations="\n".join(f"{b.id}: {b.call[:120]}" for b in seen) or "none",
            claims="\n".join(f"{k}: {b.obj[:160]}" for k, b in list(claims.items())[-8:]) or "none",
            text=block.content.strip()[:2000])
        text, _ = ask([{"role": "user", "content": prompt}], "extraction", 400, CLAIMS_SCHEMA)
        try:
            found = json.loads(text)["claims"]
        except (ValueError, KeyError, TypeError):   # cut at the token limit
            return
        ids = {b.id for b in seen}
        for c in found:
            self.net.conclude(block.id, c["about"], c["claim"], ids & set(c["cites"]),
                              claims.keys() & set(c["contradicts"]))

    def act(self, blocks, size, ask, insert):
        cut = recent_step(blocks, self.keep_recent)
        in_force = {b for g in self.net.goals if g.active for b in g.blocks}
        by_id = {b.id: b for b in blocks}
        free = [b.id for b in blocks if b.kind in ("result", "claim", "review") and not b.removed
                and b.step < cut and b.id not in in_force]
        saving = {b: by_id[b].tokens - estimate(by_id[b].placeholder()) for b in free}
        gone, events = {b.id for b in blocks if b.removed}, []

        def take(ids, reason, **info):
            nonlocal size
            if ids:
                events.append(remove(blocks, ids, reason=reason, **info))
                gone.update(ids)
                size -= sum(saving[i] for i in ids)

        if self.name in ("C5", "C8"):
            ids = network.contract(self.net, free, gone, self.theta_c)
            self.contradicted.update(ids)
            take(ids, "contraction", mixed=network.mixed(self.net, free, gone | set(ids), self.theta_c))
        free = [b for b in free if b not in gone]
        if self.needs_embeddings:   # also below the budget: the threshold step must not see the names rule
            self.compare([by_id[b] for b in free if saving[b] > 0], ask)
        low, over = network.forget(self.net, free, gone, size, saving, self.budget, self.kappa, self.theta_r,
                                   self.theta_i, self.name == "C4a", self.min_batch, self.weight)
        take(low, "threshold")
        note = self.leaving([by_id[b] for b in sorted(over)], gone, blocks, ask, insert)
        take(over, "budget")
        return events + note

    def leaving(self, out, gone, blocks, ask, insert):
        """Hook for C7 and C8, before the budget step removes the blocks `out`."""
        return []


NOTES_GUIDELINE = """State only what these parts show and may still be needed: file paths, function names, line numbers, results of commands, causes that were ruled out, and which files were changed and how. Do not say what remains to be done, nor that something was not done."""

NOTES_OPENING = "The removed parts showed:"

NOTES = """STOP working on the issue. The parts of your history shown below are about to be deleted. The rest of your history stays. Write the notes that replace these parts, in at most {words} words of plain text.
{guideline}
{more}Write only the notes, without any ACTION.

ISSUE
{issue}

NOTES SO FAR
{notes}

PARTS TO BE DELETED
{parts}"""


class EpistemicSummary(Forgetting):
    """C7: forgetting whose budget step summarizes, among the blocks it removes, those of importance >= keep_i.
    C8: the same after contraction; the notes are also told which claims were contradicted.

    Blocks that stay are verbatim; the rest leaves a placeholder, as in C4b. One block of notes is kept and
    rewritten, not appended to."""

    def __init__(self, budget, name="C7", keep_i=0.0, max_tokens=400, guideline=NOTES_GUIDELINE, **kw):
        super().__init__(budget, name=name, **kw)
        self.keep_i, self.max_tokens, self.guideline = keep_i, max_tokens, guideline.strip()

    def leaving(self, out, gone, blocks, ask, insert):
        score = self.net.salience(gone, False)
        out = [b for b in out if score.get(b.id, (0.0, 0.0))[1] >= self.keep_i]
        if not out:
            return []
        old = [b for b in blocks if b.kind == "summary" and not b.dropped]
        wrong = [b.content.strip() for b in blocks if b.kind == "claim" and b.id in self.contradicted]
        more = "These statements were contradicted by later evidence; do not repeat them as facts:\n" + "\n".join(
            f"- {w[:300]}" for w in wrong) + "\n" if wrong else ""
        parts = "\n\n".join(f"[{b.call or 'your remark'}]\n{b.content.strip()}" for b in out)
        text, _ = ask([{"role": "user", "content": NOTES.format(
            words=self.max_tokens // 2, guideline=self.guideline, more=more, parts=parts,
            issue="\n".join(self.goal_texts.values())[:3000],
            notes="\n".join(b.content.strip() for b in old) or "none")},
            {"role": "assistant", "content": NOTES_OPENING}], "summary", self.max_tokens)
        text = re.split(r"^\W*ACTION:", text, maxsplit=1, flags=re.M)[0].strip()
        if not text:   # the blocks leave as in C4b, and the earlier notes stay
            return []
        for b in old:
            b.dropped = True
        task = next(b for b in blocks if b.kind == "task")
        new = insert(blocks.index(task) + 1, "summary", "user",
                     f"\n\nNotes on the removed parts of your work:\n{NOTES_OPENING} {text}", task.msg)
        return [{"blocks": [b.id for b in old], "summarized": [b.id for b in out], "position": blocks.index(new),
                 "X": sum(b.tokens for b in old), "S": 0, "reason": "summary", "summary": new.id, "added": new.tokens}]


CONDITIONS = ["C1", "C2", "C3", "C4a", "C4b", "C5", "C6", "C7", "C8"]


def make(name, budget=None, guideline=None, **kw):
    """The policy of a condition. `kw` overrides its parameters."""
    if name == "C1":
        return FullHistory()
    if not budget:
        raise ValueError(f"{name} needs a budget")
    if name == "C2":
        return DropOldest(budget, **kw)
    if name == "C3":
        return Summarize(budget, **kw)
    if name == "C6":
        if not guideline:
            raise ValueError("C6 needs the guideline written by optimize_guideline.py")
        return Summarize(budget, guideline=Path(guideline).read_text(encoding="utf-8"), name="C6", **kw)
    return (EpistemicSummary if name in ("C7", "C8") else Forgetting)(budget, name=name, **kw)
