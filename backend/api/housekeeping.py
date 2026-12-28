"""Forget what the privacy page says is forgotten, even when nobody visits.

Conversations and addresses only live in memory. Every hour, those older than a day are deleted.
"""

import asyncio
import logging
import time
from collections.abc import Sequence

from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.graph.state import CompiledStateGraph

from backend.api.ratelimit import SlidingWindowLimiter

log = logging.getLogger(__name__)

DAY_SECONDS = 24 * 3600.0
EVERY_SECONDS = 3600.0


async def forget_old_sessions(
    graph: CompiledStateGraph, last_seen: dict[str, float], now: float
) -> None:
    """Delete the conversations nobody has continued for a day."""
    for session_id in [s for s, seen in last_seen.items() if now - seen >= DAY_SECONDS]:
        del last_seen[session_id]
        if isinstance(graph.checkpointer, BaseCheckpointSaver):
            await graph.checkpointer.adelete_thread(session_id)


async def clean_forever(
    graph: CompiledStateGraph,
    last_seen: dict[str, float],
    limiters: Sequence[SlidingWindowLimiter],
    every: float = EVERY_SECONDS,
) -> None:
    while True:
        await asyncio.sleep(every)
        try:
            await forget_old_sessions(graph, last_seen, time.monotonic())
        except Exception:  # one failure must not end the cleaning
            log.exception("old conversations not deleted, trying again later")
        for limiter in limiters:
            limiter.prune()
