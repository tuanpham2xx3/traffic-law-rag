"""Safe monitoring, alerting, and retention helpers for production."""

from __future__ import annotations

import hashlib
import json
import shutil
import time
import urllib.error
import urllib.parse
import urllib.request
from collections import deque
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Protocol


ALERT_SUPPRESSION_SECONDS = 600
CRITICAL_ESCALATION_SECONDS = 300
ALERT_BUFFER_LIMIT = 100
TELEGRAM_TIMEOUT_SECONDS = 5
SAFE_RETENTION_SECONDS = 30 * 24 * 60 * 60
FEEDBACK_RETENTION_SECONDS = 90 * 24 * 60 * 60

SECRET_MARKERS = ("SECRET", "TOKEN", "KEY", "PASSWORD", "CREDENTIAL", "GEMINI", "TELEGRAM", "CLOUDFLARE")
FORBIDDEN_PAYLOAD_KEYS = {"query", "prompt", "answer", "raw_query", "raw_prompt", "raw_answer", "provider_payload", "gemini_key"}
SAFE_MEMORY_COUNTER_NAMES = {
    "selected",
    "stale",
    "invalid_omitted",
    "compaction_succeeded",
    "compaction_degraded",
    "conflict_retried",
    "conflict_retry_exhausted",
    "rebuild_enqueued",
    "rebuild_succeeded",
    "rebuild_failed",
    "rebuild_dead_letter",
    "checkpoints_purged",
    "missing",
    "status_not_active",
    "invalid_payload",
    "corpus_identity_missing",
    "corpus_mismatch",
    "verifier_identity_missing",
    "verifier_mismatch",
    "schema_mismatch",
    "key_version_missing",
    "key_version_mismatch",
}
SAFE_CLARIFICATION_COUNTER_NAMES = {
    "clarification_started",
    "clarification_answered",
    "clarification_completed",
    "clarification_cancelled",
    "clarification_expired",
    "clarification_max_rounds",
    "unknown_slot_selected",
    "resolved_query_admitted",
    "intake_state_resolved",
    "intake_rule_resolved",
    "intake_local_similarity_resolved",
    "intake_generic_clarification",
    "intake_classifier_calls",
    "intake_classifier_cache_hits",
    "intake_classifier_errors",
    "intake_classifier_low_confidence",
}


@dataclass(frozen=True)
class SafeMetricsSnapshot:
    """Non-identifying metrics safe for protected operations views."""

    timestamp: float
    environment: str
    release_id: str
    ready: bool
    queue_depth: int
    queue_capacity: int
    estimated_queue_wait_seconds: float
    disk_usage_percent: float
    session_quota_active: int
    request_status_counts: dict[str, int]
    cache_entries: int
    active_alerts: int
    runtime: dict[str, Any] = field(default_factory=dict)
    overload_counters: dict[str, int] = field(default_factory=dict)
    memory_counters: dict[str, int] = field(default_factory=dict)
    clarification_counters: dict[str, int] = field(default_factory=dict)
    backup_health: dict[str, Any] = field(default_factory=dict)
    sqlite_file_bytes: dict[str, int] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        return {
            "timestamp": self.timestamp,
            "environment": self.environment,
            "release_id": self.release_id,
            "ready": self.ready,
            "queue": {
                "depth": self.queue_depth,
                "capacity": self.queue_capacity,
                "estimated_wait_seconds": self.estimated_queue_wait_seconds,
            },
            "disk": {"usage_percent": round(self.disk_usage_percent, 3)},
            "session_quota_active": self.session_quota_active,
            "request_status_counts": dict(sorted(self.request_status_counts.items())),
            "cache_entries": self.cache_entries,
            "active_alerts": self.active_alerts,
            "runtime": _safe_runtime(self.runtime),
            "overload_counters": dict(sorted(self.overload_counters.items())),
            "memory_counters": dict(sorted(self.memory_counters.items())),
            "clarification_counters": dict(sorted(self.clarification_counters.items())),
            "backup_health": _safe_backup_health(self.backup_health),
            "sqlite": dict(sorted(self.sqlite_file_bytes.items())),
        }


@dataclass(frozen=True)
class AlertEvent:
    severity: str
    event_code: str
    timestamp: float
    environment: str
    release_id: str
    metric: str
    current: float | int | str
    threshold: float | int | str
    suggested_action: str
    safe_trace_id: str = ""

    @property
    def fingerprint(self) -> str:
        return hashlib.sha256(
            f"{self.environment}:{self.release_id}:{self.severity}:{self.event_code}:{self.metric}".encode("utf-8")
        ).hexdigest()[:24]

    def safe_payload(self) -> dict[str, Any]:
        payload = {
            "severity": self.severity,
            "event_code": self.event_code,
            "timestamp": self.timestamp,
            "environment": self.environment,
            "release_id": self.release_id,
            "safe_trace_id": self.safe_trace_id,
            "metric": self.metric,
            "current": self.current,
            "threshold": self.threshold,
            "suggested_action": self.suggested_action,
            "fingerprint": self.fingerprint,
        }
        assert_safe_payload(payload)
        return payload


@dataclass(frozen=True)
class AlertDelivery:
    sent: bool
    suppressed: bool = False
    recovered: bool = False
    error_class: str = ""


class AlertTransport(Protocol):
    def send(self, event: AlertEvent, *, recovery: bool = False) -> AlertDelivery:
        ...


class MemoryAlertTransport:
    def __init__(self) -> None:
        self.deliveries: list[dict[str, Any]] = []

    def send(self, event: AlertEvent, *, recovery: bool = False) -> AlertDelivery:
        self.deliveries.append({"recovery": recovery, "payload": event.safe_payload()})
        return AlertDelivery(sent=True, recovered=recovery)


class TelegramTransport:
    """Outbound-only Telegram sender that records no request body."""

    def __init__(self, *, bot_token: str, chat_id: str, timeout_seconds: int = TELEGRAM_TIMEOUT_SECONDS) -> None:
        self.bot_token = bot_token
        self.chat_id = chat_id
        self.timeout_seconds = timeout_seconds

    def send(self, event: AlertEvent, *, recovery: bool = False) -> AlertDelivery:
        payload = event.safe_payload()
        label = "RECOVERY" if recovery else str(payload["severity"])
        text = (
            f"[{label}] {payload['event_code']}\n"
            f"env={payload['environment']} release={payload['release_id']}\n"
            f"metric={payload['metric']} current={payload['current']} threshold={payload['threshold']}\n"
            f"trace={payload['safe_trace_id'] or '-'} fingerprint={payload['fingerprint']}\n"
            f"action={payload['suggested_action']}"
        )
        try:
            body = urllib.parse.urlencode({"chat_id": self.chat_id, "text": text}).encode("utf-8")
            request = urllib.request.Request(
                f"https://api.telegram.org/bot{self.bot_token}/sendMessage",
                data=body,
                method="POST",
            )
            with urllib.request.urlopen(request, timeout=self.timeout_seconds) as response:
                return AlertDelivery(sent=200 <= int(response.status) < 300, recovered=recovery)
        except urllib.error.HTTPError as exc:
            return AlertDelivery(sent=False, recovered=recovery, error_class=f"http_{exc.code}")
        except TimeoutError:
            return AlertDelivery(sent=False, recovered=recovery, error_class="timeout")
        except OSError as exc:
            return AlertDelivery(sent=False, recovered=recovery, error_class=exc.__class__.__name__)


class AlertDispatcher:
    """Duplicate-suppressing dispatcher that never blocks request handling."""

    def __init__(
        self,
        *,
        transport: AlertTransport,
        monotonic: Any = time.time,
        suppression_seconds: int = ALERT_SUPPRESSION_SECONDS,
        critical_escalation_seconds: int = CRITICAL_ESCALATION_SECONDS,
    ) -> None:
        self.transport = transport
        self.monotonic = monotonic
        self.suppression_seconds = suppression_seconds
        self.critical_escalation_seconds = critical_escalation_seconds
        self._last_sent: dict[str, float] = {}
        self._active: set[str] = set()
        self.buffer: deque[AlertEvent] = deque(maxlen=ALERT_BUFFER_LIMIT)

    def dispatch(self, event: AlertEvent) -> AlertDelivery:
        now = float(self.monotonic())
        last = self._last_sent.get(event.fingerprint, 0.0)
        window = self.critical_escalation_seconds if event.severity == "CRITICAL" else self.suppression_seconds
        if now - last < window:
            return AlertDelivery(sent=False, suppressed=True)
        self.buffer.append(event)
        delivery = self.transport.send(event)
        self._last_sent[event.fingerprint] = now
        self._active.add(event.fingerprint)
        return delivery

    def recover(self, event: AlertEvent) -> AlertDelivery:
        if event.fingerprint not in self._active:
            return AlertDelivery(sent=False, suppressed=True)
        self._active.remove(event.fingerprint)
        return self.transport.send(event, recovery=True)


class UsageAlertMonitor:
    """Translate secret-safe API-usage snapshots into alert transitions.

    Project labels are hashed before they enter an event. Callers may poll this
    monitor from an operations/background job; duplicate suppression and
    delivery remain owned by ``AlertDispatcher``.
    """

    _LEVELS = {
        "notice": ("NOTICE", 70),
        "warning": ("WARNING", 85),
        "critical": ("CRITICAL", 90),
    }

    def __init__(
        self,
        *,
        dispatcher: AlertDispatcher,
        environment: str,
        release_id: str,
        clock: Any = time.time,
    ) -> None:
        self.dispatcher = dispatcher
        self.environment = environment
        self.release_id = release_id
        self.clock = clock
        self._active: dict[tuple[str, str], AlertEvent] = {}

    def refresh(self, statuses: list[dict[str, Any]]) -> list[AlertDelivery]:
        deliveries: list[AlertDelivery] = []
        seen: set[tuple[str, str]] = set()
        for status in statuses:
            project_ref = hashlib.sha256(
                str(status.get("project_id", "")).encode("utf-8")
            ).hexdigest()[:12]
            model_id = str(status.get("model_id", "unknown"))
            model_ref = hashlib.sha256(model_id.encode("utf-8")).hexdigest()[:12]
            scope = (project_ref, model_ref)
            seen.add(scope)
            level = str(status.get("alert_level", "normal")).casefold()
            previous = self._active.get(scope)
            if level not in self._LEVELS:
                if previous is not None:
                    deliveries.append(self.dispatcher.recover(previous))
                    self._active.pop(scope, None)
                continue

            severity, threshold = self._LEVELS[level]
            utilization = status.get("utilization")
            ratios = utilization if isinstance(utilization, dict) else {}
            dimension, ratio = max(
                ((str(name), float(value)) for name, value in ratios.items()),
                key=lambda item: item[1],
                default=("unknown", 0.0),
            )
            event = AlertEvent(
                severity=severity,
                event_code=f"api_usage_{level}",
                timestamp=float(self.clock()),
                environment=self.environment,
                release_id=self.release_id,
                metric=f"api_usage.{model_ref}.{project_ref}.{dimension}",
                current=round(ratio * 100, 3),
                threshold=threshold,
                suggested_action="Inspect protected API usage and rebalance provider projects.",
            )
            if previous is not None and previous.fingerprint != event.fingerprint:
                deliveries.append(self.dispatcher.recover(previous))
            deliveries.append(self.dispatcher.dispatch(event))
            self._active[scope] = event

        for scope in set(self._active) - seen:
            deliveries.append(self.dispatcher.recover(self._active.pop(scope)))
        return deliveries


def build_safe_metrics(
    *,
    store: Any,
    queue: Any,
    runtime_health: dict[str, Any],
    state_dir: Path,
    session_quota_active: int = 0,
    environment: str = "production",
    release_id: str = "local",
    overload_counters: dict[str, int] | None = None,
    memory_counters: dict[str, int] | None = None,
    clarification_counters: dict[str, int] | None = None,
    backup_health: dict[str, Any] | None = None,
) -> SafeMetricsSnapshot:
    usage = shutil.disk_usage(state_dir if state_dir.exists() else state_dir.parent)
    used_percent = (usage.used / usage.total) * 100 if usage.total else 0.0
    status_counts = store.request_status_counts() if hasattr(store, "request_status_counts") else {}
    sqlite_file_bytes = store.db_file_sizes() if hasattr(store, "db_file_sizes") else {}
    return SafeMetricsSnapshot(
        timestamp=time.time(),
        environment=environment,
        release_id=release_id,
        ready=bool(runtime_health.get("ready")),
        queue_depth=int(getattr(queue, "depth", 0)),
        queue_capacity=int(getattr(queue, "capacity", 0)),
        estimated_queue_wait_seconds=float(queue.estimated_wait_seconds()) if hasattr(queue, "estimated_wait_seconds") else 0.0,
        disk_usage_percent=used_percent,
        session_quota_active=session_quota_active,
        request_status_counts=status_counts,
        cache_entries=int(store.count_rows("verified_answer_cache")) if hasattr(store, "count_rows") else 0,
        active_alerts=int(store.count_active_alerts()) if hasattr(store, "count_active_alerts") else 0,
        runtime=runtime_health,
        overload_counters=dict(overload_counters or {}),
        memory_counters={
            str(name): max(0, int(value))
            for name, value in (memory_counters or {}).items()
            if str(name) in SAFE_MEMORY_COUNTER_NAMES
        },
        clarification_counters={
            str(name): max(0, int(value))
            for name, value in (clarification_counters or {}).items()
            if str(name) in SAFE_CLARIFICATION_COUNTER_NAMES
        },
        backup_health=dict(backup_health or {}),
        sqlite_file_bytes=sqlite_file_bytes,
    )


def evaluate_alerts(metrics: SafeMetricsSnapshot) -> list[AlertEvent]:
    events: list[AlertEvent] = []
    common = {
        "timestamp": metrics.timestamp,
        "environment": metrics.environment,
        "release_id": metrics.release_id,
        "safe_trace_id": "",
    }
    if metrics.disk_usage_percent >= 90:
        events.append(
            AlertEvent(
                **common,
                severity="CRITICAL",
                event_code="disk_critical",
                metric="disk_usage_percent",
                current=round(metrics.disk_usage_percent, 3),
                threshold=90,
                suggested_action="Stop promotion, clean safe artifacts, or roll back release storage.",
            )
        )
    elif metrics.disk_usage_percent >= 70:
        events.append(
            AlertEvent(
                **common,
                severity="WARNING",
                event_code="disk_warning",
                metric="disk_usage_percent",
                current=round(metrics.disk_usage_percent, 3),
                threshold=70,
                suggested_action="Review disk growth and safe-retention cleanup.",
            )
        )
    if metrics.queue_depth > 20:
        events.append(
            AlertEvent(
                **common,
                severity="WARNING",
                event_code="queue_depth_high",
                metric="queue_depth",
                current=metrics.queue_depth,
                threshold=20,
                suggested_action="Check provider latency, quota cooldowns, and public admission pressure.",
            )
        )
    if not metrics.ready:
        events.append(
            AlertEvent(
                **common,
                severity="CRITICAL",
                event_code="runtime_not_ready",
                metric="ready",
                current="false",
                threshold="true",
                suggested_action="Check corpus release, runtime warmup, and rollback health.",
            )
        )
    backup = _safe_backup_health(metrics.backup_health)
    if backup.get("backup_fresh") is False:
        events.append(
            AlertEvent(
                **common,
                severity="CRITICAL",
                event_code="backup_stale_or_missing",
                metric="backup.latest_backup_age_seconds",
                current=backup.get("latest_backup_age_seconds") if backup.get("latest_backup_age_seconds") is not None else "missing",
                threshold=36 * 60 * 60,
                suggested_action="Run BE-13 backup job and verify encrypted R2 manifest evidence.",
            )
        )
    if backup.get("restore_drill_fresh") is False:
        events.append(
            AlertEvent(
                **common,
                severity="WARNING",
                event_code="restore_drill_stale_or_missing",
                metric="backup.latest_restore_drill_age_seconds",
                current=backup.get("latest_restore_drill_age_seconds") if backup.get("latest_restore_drill_age_seconds") is not None else "missing",
                threshold=8 * 24 * 60 * 60,
                suggested_action="Run BE-13 isolated restore drill and refresh safe evidence.",
            )
        )
    return events


def assert_safe_payload(payload: dict[str, Any]) -> None:
    text = json.dumps(payload, ensure_ascii=False, sort_keys=True)
    upper = text.upper()
    if any(marker in upper for marker in SECRET_MARKERS):
        raise ValueError("alert payload contains secret marker")
    if FORBIDDEN_PAYLOAD_KEYS & set(payload):
        raise ValueError("alert payload contains forbidden raw-content key")


def _safe_runtime(runtime: dict[str, Any]) -> dict[str, Any]:
    allowed = {
        "ready",
        "retrieval_build_count",
        "retriever_variant",
        "router_variant",
        "rollback_retriever_variant",
        "corpus_schema_version",
    }
    return {key: value for key, value in runtime.items() if key in allowed}


def _safe_backup_health(payload: dict[str, Any]) -> dict[str, Any]:
    allowed = {
        "ok",
        "latest_backup_age_seconds",
        "latest_restore_drill_age_seconds",
        "backup_fresh",
        "restore_drill_fresh",
        "alerts",
    }
    safe = {key: value for key, value in payload.items() if key in allowed}
    assert_safe_payload({"backup_health": safe})
    return safe
