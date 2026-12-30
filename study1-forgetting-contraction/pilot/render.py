"""Render an episode's blocks as text, for the optional LLM stage.

Each file holds two configuration keys whose values change at every new version
(edit or upstream commit). Reads show the values of the version read; conclusions
repeat the values of the reads they cite; stale blocks therefore carry wrong values.
Text is padded with filler code lines to about SCALE x the block's simulated tokens,
so that the relative sizes of blocks are kept while prompts stay small enough for a
local model.
"""
from __future__ import annotations

import zlib

from sim import Episode, Block

SCALE = 0.08          # rendered tokens / simulated tokens
KEYS = ["TIMEOUT", "MAX_RETRIES", "BATCH_SIZE", "PORT", "CACHE_TTL", "POOL_SIZE"]


def fname(f: int) -> str:
    return f"src/module_{f:02d}.py"


def keys_of(f: int) -> list[str]:
    return [KEYS[f % len(KEYS)], KEYS[(f + 2) % len(KEYS)]]


def value(seed: int, f: int, key: str, version: int) -> int:
    h = zlib.crc32(f"{seed}/{f}/{key}/{version}".encode())
    return 10 + h % 990


def _filler(n_tokens: int, salt: int) -> str:
    lines, i = [], 0
    while len(lines) * 9 < n_tokens:
        lines.append(f"def helper_{salt}_{i}(x):\n    return x * {i % 7 + 2}")
        i += 1
    return "\n".join(lines)


def render_block(ep: Episode, b: Block, seed: int) -> str:
    n = max(10, int(b.tokens * SCALE))
    g = ep.goals
    if b.kind == "task":
        return (f"[task] Fix the issue in {', '.join(fname(f) for f in g[0].files)}. "
                "Answer questions using only the context.")
    if b.kind == "comment":
        gg = g[b.obj[1]]
        return f"[review R{gg.gid}, {gg.kind}] Please update {', '.join(fname(f) for f in gg.files)}."
    if b.kind == "revoke":
        target = next(x for x in g if x.comment_block in b.contrasts)
        return f"[review] Disregard requirement R{target.gid}."
    if b.kind in ("read", "commit", "edit"):
        f = b.obj[1]
        vals = "\n".join(f"{k} = {value(seed, f, k, b.version)}" for k in keys_of(f))
        head = {"read": f"[read] {fname(f)}",
                "commit": f"[upstream commit changed {fname(f)}]",
                "edit": f"[edit applied to {fname(f)}]"}[b.kind]
        body = _filler(n - 20, b.bid) if b.kind == "read" else ""
        return f"{head}\n{vals}\n{body}".strip()
    if b.kind == "conclusion":
        parts = []
        for s in b.supports:
            sb = ep.blocks[s]
            f = sb.obj[1]
            k = keys_of(f)[0]
            parts.append(f"{k} in {fname(f)} is {value(seed, f, k, sb.version)}")
        return "[assistant note] I checked that " + "; ".join(parts) + "."
    if b.kind == "search":
        return f"[search results]\n{_filler(n, b.bid)}"
    if b.kind == "test":
        return f"[test run {b.version} for R{b.obj[1]}] 3 passed, 1 failed"
    return f"[assistant note] Thinking about next steps. {_filler(n, b.bid)}"


def render_context(ep: Episode, ctx: list[int], seed: int) -> str:
    return "\n\n".join(render_block(ep, ep.blocks[b], seed) for b in sorted(ctx))
