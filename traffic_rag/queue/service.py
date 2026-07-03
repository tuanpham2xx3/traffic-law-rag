"""Bounded admission queue and quota primitives."""

from __future__ import annotations

import asyncio
import heapq
import itertools
import time
from dataclasses import dataclass, field
from typing import Any


class QueueFull(RuntimeError):
    pass


class QuotaExceeded(RuntimeError):
    pass


@dataclass
class TokenBucket:
    rate_per_minute: int
    burst: int
    monotonic: Any = time.monotonic
    tokens: float = field(init=False)
    updated_at: float = field(init=False)

    def __post_init__(self) -> None:
        if self.rate_per_minute <= 0 or self.burst <= 0:
            raise ValueError("rate_per_minute and burst must be positive")
        self.tokens = float(self.burst)
        self.updated_at = float(self.monotonic())

    def consume(self, amount: int = 1) -> bool:
        now = float(self.monotonic())
        refill = (now - self.updated_at) * (self.rate_per_minute / 60.0)
        self.tokens = min(float(self.burst), self.tokens + max(0.0, refill))
        self.updated_at = now
        if self.tokens >= amount:
            self.tokens -= amount
            return True
        return False


@dataclass(frozen=True)
class QueuedRequest:
    request_id: str
    session_hash: str
    payload: dict[str, Any]
    created_at: float
    priority: int = 100


class AdmissionQueue:
    def __init__(self, *, capacity: int, max_wait_seconds: int) -> None:
        if capacity <= 0:
            raise ValueError("capacity must be positive")
        self.capacity = capacity
        self.max_wait_seconds = max_wait_seconds
        self._queue: asyncio.PriorityQueue[tuple[int, int, QueuedRequest]] = asyncio.PriorityQueue(maxsize=capacity)
        self._cancelled: set[str] = set()
        self._sequence = itertools.count()

    @property
    def depth(self) -> int:
        return self._queue.qsize()

    def estimated_wait_seconds(self) -> float:
        return float(self.depth)

    def position_for_priority(self, priority: int) -> int:
        return sum(1 for queued_priority, _sequence, _item in self._queue._queue if queued_priority <= priority) + 1

    async def admit(self, item: QueuedRequest) -> None:
        if self._queue.full() or self.estimated_wait_seconds() >= self.max_wait_seconds:
            raise QueueFull("admission queue is full")
        self._queue.put_nowait((item.priority, next(self._sequence), item))

    async def next(self) -> QueuedRequest:
        while True:
            _priority, _sequence, item = await self._queue.get()
            if item.request_id in self._cancelled:
                self._cancelled.discard(item.request_id)
                self._queue.task_done()
                continue
            return item

    def task_done(self) -> None:
        self._queue.task_done()

    def acknowledge_cancel(self, request_id: str) -> None:
        self._cancelled.discard(request_id)

    def cancel(self, request_id: str) -> None:
        # asyncio.Queue has no public removal API. This synchronous method runs
        # on the owning event loop, so removing from its internal deque is
        # atomic with respect to admit()/next() (neither yields mid-operation).
        for index, (_priority, _sequence, item) in enumerate(self._queue._queue):
            if item.request_id == request_id:
                del self._queue._queue[index]
                heapq.heapify(self._queue._queue)
                self._queue.task_done()
                self._queue._wakeup_next(self._queue._putters)
                return
        # Preserve a tombstone for cancel-before-admit and already-dequeued races.
        self._cancelled.add(request_id)


@dataclass
class SessionQuota:
    rpm_limit: int = 6
    daily_limit: int = 30
    monotonic: Any = time.monotonic
    _minute_start: float = field(init=False)
    _minute_count: int = 0
    _daily_count: int = 0

    def __post_init__(self) -> None:
        self._minute_start = float(self.monotonic())

    def check_and_increment(self) -> None:
        now = float(self.monotonic())
        if now - self._minute_start >= 60:
            self._minute_start = now
            self._minute_count = 0
        if self._minute_count >= self.rpm_limit or self._daily_count >= self.daily_limit:
            raise QuotaExceeded("session quota exceeded")
        self._minute_count += 1
        self._daily_count += 1
