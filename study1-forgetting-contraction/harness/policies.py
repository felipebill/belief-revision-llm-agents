"""Context blocks and the policies that decide which of them leave the context.

A policy receives the block list after each tool result and before the next request and
returns the ids to remove. The harness replaces the content of a removed block by a
placeholder, so every condition shares the same mechanism and differs only in the choice.
"""
from dataclasses import dataclass


@dataclass
class Block:
    id: int
    step: int
    kind: str          # system, task, action, result
    role: str          # system, user, assistant
    content: str
    call: str = ""     # for results: the tool call that produced the block
    tokens: int = 0    # estimate, len/4; exact prompt totals come from the server
    removed: bool = False

    def render(self):
        return f"[Removed from context. Repeat to see the current content: {self.call}]" if self.removed \
            else self.content


def estimate(text):
    return max(1, len(text) // 4)


class FullHistory:
    """C1: nothing is removed."""
    name = "C1"

    def select(self, blocks, prompt_tokens):
        return []


class DropOldest:
    """C2: above the budget, mask the oldest tool results until the context is at most kappa*B."""
    name = "C2"

    def __init__(self, budget, kappa=0.8, keep_recent=3):
        self.budget, self.kappa, self.keep = budget, kappa, keep_recent

    def select(self, blocks, prompt_tokens):
        if prompt_tokens <= self.budget:
            return []
        results = [b for b in blocks if b.kind == "result"]
        candidates = [b for b in results[:len(results) - self.keep] if not b.removed]
        out, size = [], prompt_tokens
        for b in candidates:
            if size <= self.kappa * self.budget:
                break
            out.append(b.id)
            size -= max(0, b.tokens - 30)   # a placeholder costs about 30 tokens
        return out


def remove(blocks, ids):
    """Apply a removal and return the event to log: position, tokens removed (X), tokens kept after it (S)."""
    ids = set(ids)
    first = next(i for i, b in enumerate(blocks) if b.id in ids)
    event = {"blocks": sorted(ids), "position": first,
             "X": sum(b.tokens for b in blocks if b.id in ids),
             "S": sum(estimate(b.render()) for b in blocks[first:] if b.id not in ids)}
    for b in blocks:
        if b.id in ids:
            b.removed = True
    return event
