"""Queue and quota helpers."""

from __future__ import annotations

import asyncio
import itertools
from dataclasses import dataclass, field
from typing import Any

from traffic_rag.queue.service import AdmissionQueue, QueuedRequest, QueueFull, QuotaExceeded, SessionQuota


@dataclass(order=True)
class QueuedWork:
    priority: int
    sequence: int
    request_id: str = field(compare=False)
    query_sha256: str = field(compare=False)
    payload: dict[str, Any] = field(compare=False, repr=False)


class BoundedPriorityQueue:
    def __init__(self, capacity: int) -> None:
        if capacity < 1:
            raise ValueError("capacity must be >= 1")
        self.capacity = capacity
        self._queue: asyncio.PriorityQueue[QueuedWork] = asyncio.PriorityQueue(maxsize=capacity)
        self._sequence = itertools.count()

    @property
    def full(self) -> bool:
        return self._queue.full()

    async def put(self, *, request_id: str, query_sha256: str, payload: dict[str, Any], priority: int = 100) -> None:
        if self._queue.full():
            raise QueueFull("queue capacity reached")
        await self._queue.put(
            QueuedWork(
                priority=priority,
                sequence=next(self._sequence),
                request_id=request_id,
                query_sha256=query_sha256,
                payload=dict(payload),
            )
        )

    async def get(self) -> QueuedWork:
        return await self._queue.get()

    def safe_snapshot(self) -> dict[str, int]:
        return {"capacity": self.capacity, "size": self._queue.qsize()}


__all__ = [
    "AdmissionQueue",
    "BoundedPriorityQueue",
    "QueuedRequest",
    "QueuedWork",
    "QueueFull",
    "QuotaExceeded",
    "SessionQuota",
]
