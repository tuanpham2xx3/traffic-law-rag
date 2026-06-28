"""Checkpointed Phase 10 rollout state machine."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


PLANNED = "planned"
PREFLIGHT_PASSED = "preflight_passed"
SHADOW_PASSED = "shadow_passed"
ROLLOUT_PAUSED = "rollout_paused"
ROLLBACK_REQUIRED = "rollback_required"
ROLLED_BACK = "rolled_back"
RUNTIME_PROMOTED = "runtime_promoted"


class RolloutTransitionError(ValueError):
    """Raised when a rollout attempts an unsafe state transition."""


def canary_state(percent: int) -> str:
    return f"canary_{int(percent)}_passed"


@dataclass(frozen=True)
class RolloutEvent:
    sequence: int
    occurred_at: str
    previous_state: str
    state: str
    action: str
    actor: str
    reason: str
    config_fingerprint: str
    traffic_percent: int


class RolloutController:
    """Persisted controller that only advances one approved checkpoint."""

    def __init__(
        self,
        *,
        traffic_ladder: tuple[int, ...] = (1, 5, 10, 25, 50, 100),
        config_fingerprint: str,
        actor: str = "phase10-gate",
        events_path: Path | None = None,
    ) -> None:
        if not traffic_ladder or traffic_ladder[-1] != 100:
            raise ValueError("traffic ladder must end at 100")
        if tuple(sorted(set(traffic_ladder))) != traffic_ladder:
            raise ValueError("traffic ladder must be strictly increasing")
        self.traffic_ladder = traffic_ladder
        self.config_fingerprint = str(config_fingerprint)
        self.actor = str(actor)
        self.events_path = events_path
        self.events: list[RolloutEvent] = []
        self.state = PLANNED
        self.traffic_percent = 0
        self._paused_from: str | None = None
        if events_path and events_path.exists():
            self._load(events_path)

    def _allowed_next_state(self) -> str:
        if self.state == PLANNED:
            return PREFLIGHT_PASSED
        if self.state == PREFLIGHT_PASSED:
            return SHADOW_PASSED
        if self.state == SHADOW_PASSED:
            return canary_state(self.traffic_ladder[0])
        for index, percent in enumerate(self.traffic_ladder):
            current = canary_state(percent)
            if self.state != current:
                continue
            if percent == 100:
                return RUNTIME_PROMOTED
            return canary_state(self.traffic_ladder[index + 1])
        raise RolloutTransitionError(f"state cannot be promoted: {self.state}")

    def promote(
        self,
        *,
        checks_passed: bool,
        observation_complete: bool,
        owner_approved: bool = False,
        reason: str = "gate passed",
    ) -> RolloutEvent:
        if not checks_passed:
            raise RolloutTransitionError("promotion requires passing checks")
        if not observation_complete:
            raise RolloutTransitionError("promotion requires a complete observation window")
        next_state = self._allowed_next_state()
        if next_state in {canary_state(100), RUNTIME_PROMOTED} and not owner_approved:
            raise RolloutTransitionError("100% traffic and runtime promotion require owner approval")
        next_percent = self.traffic_percent
        if next_state.startswith("canary_"):
            next_percent = int(next_state.split("_")[1])
        elif next_state == RUNTIME_PROMOTED:
            next_percent = 100
        return self._record(next_state, "promote", reason, next_percent)

    def pause(self, *, reason: str) -> RolloutEvent:
        if self.state == ROLLOUT_PAUSED:
            return self.events[-1]
        if self.state in {ROLLED_BACK, RUNTIME_PROMOTED}:
            raise RolloutTransitionError(f"cannot pause state: {self.state}")
        self._paused_from = self.state
        return self._record(ROLLOUT_PAUSED, "pause", reason, self.traffic_percent)

    def resume(self, *, checks_passed: bool, reason: str = "pause condition cleared") -> RolloutEvent:
        if self.state != ROLLOUT_PAUSED or self._paused_from is None:
            raise RolloutTransitionError("rollout is not paused")
        if not checks_passed:
            raise RolloutTransitionError("resume requires passing checks")
        target = self._paused_from
        self._paused_from = None
        return self._record(target, "resume", reason, self.traffic_percent)

    def require_rollback(self, *, reason: str) -> RolloutEvent:
        if self.state in {ROLLBACK_REQUIRED, ROLLED_BACK}:
            return self.events[-1]
        return self._record(ROLLBACK_REQUIRED, "rollback_required", reason, self.traffic_percent)

    def rollback(self, *, reason: str = "rollback executed") -> RolloutEvent:
        if self.state == ROLLED_BACK:
            return self.events[-1]
        return self._record(ROLLED_BACK, "rollback", reason, 0)

    def snapshot(self) -> dict[str, Any]:
        return {
            "state": self.state,
            "traffic_percent": self.traffic_percent,
            "config_fingerprint": self.config_fingerprint,
            "paused_from": self._paused_from,
            "event_count": len(self.events),
        }

    def _record(self, state: str, action: str, reason: str, traffic_percent: int) -> RolloutEvent:
        event = RolloutEvent(
            sequence=len(self.events) + 1,
            occurred_at=datetime.now(timezone.utc).isoformat(),
            previous_state=self.state,
            state=state,
            action=action,
            actor=self.actor,
            reason=str(reason),
            config_fingerprint=self.config_fingerprint,
            traffic_percent=int(traffic_percent),
        )
        self.events.append(event)
        self.state = state
        self.traffic_percent = int(traffic_percent)
        self._persist()
        return event

    def _persist(self) -> None:
        if self.events_path is None:
            return
        self.events_path.parent.mkdir(parents=True, exist_ok=True)
        with self.events_path.open("w", encoding="utf-8", newline="\n") as stream:
            for event in self.events:
                stream.write(json.dumps(asdict(event), sort_keys=True) + "\n")

    def _load(self, path: Path) -> None:
        rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
        previous_state = PLANNED
        previous_traffic = 0
        for expected, row in enumerate(rows, start=1):
            event = RolloutEvent(**row)
            if event.sequence != expected:
                raise ValueError("rollout event sequence is corrupted")
            if event.config_fingerprint != self.config_fingerprint:
                raise ValueError("rollout config fingerprint mismatch")
            if event.actor != self.actor:
                raise ValueError("rollout operator mismatch")
            if event.previous_state != previous_state:
                raise ValueError("rollout event state chain is corrupted")
            if event.traffic_percent < 0 or event.traffic_percent > 100:
                raise ValueError("rollout event traffic percent is invalid")
            if event.action in {"pause", "rollback_required"} and event.traffic_percent != previous_traffic:
                raise ValueError("rollout event traffic chain is corrupted")
            if event.action == "rollback" and event.traffic_percent != 0:
                raise ValueError("rollout rollback traffic must be zero")
            self.events.append(event)
            previous_state = event.state
            previous_traffic = event.traffic_percent
        if self.events:
            latest = self.events[-1]
            self.state = latest.state
            self.traffic_percent = latest.traffic_percent
            if latest.state == ROLLOUT_PAUSED:
                self._paused_from = latest.previous_state
