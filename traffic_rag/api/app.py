"""FastAPI production application factory."""

from __future__ import annotations

import asyncio
import hashlib
import hmac
import json
import os
import sys
import time
import unicodedata
import uuid
from contextlib import asynccontextmanager, suppress
from dataclasses import replace
from datetime import datetime, timedelta, timezone
from typing import Any

import httpx
from fastapi import Cookie, Depends, FastAPI, Header, HTTPException, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from starlette.background import BackgroundTask

from traffic_rag.auth.security import (
    AccessVerifier,
    AccessPrincipal,
    AuthError,
    AuthUnavailable,
    SessionSigner,
    SupabaseJWTVerifier,
    SupabasePrincipal,
    TurnstileVerifier,
    require_exact_origin,
    route_zone_for_host,
    verify_csrf,
    trusted_cloudflare_client_ip,
)
from traffic_rag.auth.demo_identity import (
    DemoIdentityError,
    DemoIpIdentityResolver,
)
from traffic_rag.config import HistoryBackend, ProductionConfig, load_production_config
from traffic_rag.backup import BackupManifestError, backup_health_from_file, evaluate_backup_health
from traffic_rag.commercial import (
    CommercialCatalog,
    CommercialCatalogError,
    PromotionValidationInput,
    load_commercial_catalog,
    validate_promotion,
    validate_promotion_id,
)
from traffic_rag.queue.service import AdmissionQueue, QueuedRequest, QueueFull
from traffic_rag.runtime import ProductionRuntime, create_runtime, sha256_text
from traffic_rag.runtime.rf15_rollout import (
    RF15CandidateEligibility,
    RF15DecisionContext,
    RF15Mode as RF15RolloutMode,
    RF15RolloutConfig,
    decide_rf15_rollout,
)
from traffic_rag.runtime.rf15_rollout_integration import (
    RF15QueryAssessment,
    assess_rf15_query,
)
from traffic_rag.runtime.gemini import GeminiRuntimeError
from traffic_rag.runtime.live_canary_capture import record_live_canary_router_access
from traffic_rag.integrations.supabase import SupabaseError, SupabaseRestClient
from traffic_rag.intake import (
    ClarificationDecision,
    ClarificationDecisionType,
    IntentCatalog,
    ORIGINAL_MESSAGE_SLOT,
    PendingClarification,
    evaluate_clarification,
    load_intent_catalog,
)
from traffic_rag.intake.policy_agent import IntakeAgent, build_intake_agent
from traffic_rag.query_understanding.rf15_flags import RF15Flags
from traffic_rag.query_understanding.rf15_planner import extract_situation, plan_situation
from traffic_rag.query_understanding.rf15_multi_planner import build_legal_answer_plan
from traffic_rag.query_understanding.rf15_continuation import (
    RF15_PENDING_INTENT,
    resolve_reply as resolve_rf15_reply,
    resumed_query as rf15_resumed_query,
    storage_slots as rf15_storage_slots,
)
from traffic_rag.query_understanding.rf15_slot_assistant import needs_situation_assist
from traffic_rag.repositories.analytics import (
    AnalyticsRepository,
    FeedbackAlreadySubmitted,
    FeedbackInput,
    InteractionUsage,
)
from traffic_rag.repositories.chat_history import ChatHistoryRepository, ChatHistoryStore, FirstMessage
from traffic_rag.repositories.demo_chat_history import DemoChatHistoryRepository
from traffic_rag.repositories.clarification import ClarificationRecord, ClarificationRepository
from traffic_rag.repositories.demo_clarification import DemoClarificationRepository
from traffic_rag.runtime.conversation_memory import (
    COMPACTOR_VERSION,
    MemoryEligibilityReason,
    MemoryIdentity,
    build_deterministic_memory,
    evaluate_memory_eligibility,
    memory_context_message,
    normalize_active_memory,
)
from traffic_rag.runtime.citations import (
    CitationResolutionError,
    CitationResolver,
    MalformedCitationId,
)
from traffic_rag.repositories.conversation_memory import (
    ConversationMemoryConflict,
    ConversationMemoryRepository,
    ConversationMemoryWrite,
    MemoryRebuildJob,
)
from traffic_rag.repositories.rf15_telemetry import RF15TelemetryRepository
from traffic_rag.runtime.source_verification import VERIFIER_VERSION
from traffic_rag.runtime.rf15_telemetry_integration import (
    RELEASE_FINGERPRINT_SEMANTICS,
    RF15TelemetrySetupError,
    build_rf15_observation,
    build_rf15_release_fingerprints,
)
from traffic_rag.security import ContentCipher
from traffic_rag.storage.sqlite import SessionInactive, SQLiteStore, StorageError
from traffic_rag.monitoring import (
    AlertDispatcher,
    AlertTransport,
    TelegramTransport,
    UsageAlertMonitor,
    build_safe_metrics,
    evaluate_alerts,
)


FEEDBACK_CATEGORIES = {
    "incorrect",
    "outdated_law",
    "wrong_citation",
    "unclear",
    "irrelevant",
    "helpful",
}

CLIENT_TAG_ALLOWLIST = {
    "motorbike",
    "car",
    "truck",
    "driver_points",
    "fine",
    "payment",
    "vehicle_docs",
    "inspection",
    "alcohol",
    "speeding",
    "red_light",
    "helmet",
    "license",
    "registration",
}
CLIENT_TAG_LABELS = {
    "motorbike": "xe máy",
    "car": "ô tô",
    "truck": "xe tải",
    "driver_points": "điểm giấy phép lái xe",
    "fine": "mức phạt",
    "payment": "nộp phạt",
    "vehicle_docs": "giấy tờ xe",
    "inspection": "đăng kiểm",
    "alcohol": "nồng độ cồn",
    "speeding": "tốc độ",
    "red_light": "đèn đỏ",
    "helmet": "mũ bảo hiểm",
    "license": "giấy phép lái xe",
    "registration": "đăng ký xe",
}
MAX_CLIENT_TAGS = 8
MAX_CLIENT_TAG_LENGTH = 40
SMALLTALK_GREETING_NORMALIZED = {
    "xin chao",
    "chao",
    "chao ban",
    "alo",
    "cam on",
    "cam on ban",
    "ok",
    "oke",
}
LEGAL_SIGNAL_NORMALIZED = (
    "phat",
    "xu phat",
    "muc phat",
    "nop phat",
    "tru diem",
    "diem lai xe",
    "gplx",
    "bang lai",
    "toc do",
    "nong do con",
    "den do",
    "mu bao hiem",
    "dang kiem",
    "giay to",
    "quy dinh",
    "nghi dinh",
    "dieu ",
    "khoan ",
)
PAYMENT_PROCEDURE_SIGNALS = (
    "nop phat",
    "dong phat",
    "tra phat",
    "nop tien phat",
    "dong tien phat",
)
RF15_INTERNAL_PAYLOAD_KEYS = frozenset(
    {
        "_rf15_decision_context",
        "_rf15_resume",
        "rf15_decision",
        "rf15_rollout",
    }
)
RF15_API_OWNER_HMAC_DOMAIN = b"traffic-rag:rf15:api-owner:v1\0"


def _rf15_mode_value(config: RF15RolloutConfig) -> str:
    mode = config.mode
    return mode.value if isinstance(mode, RF15RolloutMode) else str(mode)


def _rf15_assignment_owner_hmac(
    *,
    assignment_secret: str,
    principal: SupabasePrincipal | None,
    session: dict[str, Any],
    session_hash: str,
) -> str:
    """Derive an RF15-only subject from a server-owned identity hash.

    Demo traffic starts from the IP+device owner HMAC. Authenticated traffic
    starts from a SHA-256 projection of the verified principal, and anonymous
    legacy traffic falls back to the signed session hash. Raw identity, IP and
    cookie material never enter the rollout decision or its safe metadata.
    """

    try:
        secret = assignment_secret.encode("utf-8")
    except (AttributeError, UnicodeEncodeError):
        return ""
    if not secret:
        return ""

    owner_hash = str(session.get("owner_hash") or "").strip().casefold()
    if len(owner_hash) != 64 or any(char not in "0123456789abcdef" for char in owner_hash):
        if principal is not None:
            owner_hash = sha256_text(str(principal.user_id))
        else:
            owner_hash = sha256_text(session_hash)
    return hmac.new(
        secret,
        RF15_API_OWNER_HMAC_DOMAIN + owner_hash.encode("ascii"),
        hashlib.sha256,
    ).hexdigest()


def _rf15_provider_calls_forecast(assessment: RF15QueryAssessment) -> int:
    """Return a conservative root-call forecast without inspecting user text."""

    if assessment.answer_leaf_count == 0 and assessment.policy_leaf_count > 0:
        return 0
    return max(1, assessment.answer_leaf_count)


def _rf15_provider_capacity_available(
    *,
    store: SQLiteStore,
    config: ProductionConfig,
    required_calls: int,
) -> bool:
    if required_calls <= 0:
        return True
    try:
        global_status = store.provider_budget_status(
            limit=config.provider_daily_request_budget
        )
        rf15_status = store.provider_budget_status(
            limit=config.rf15_provider_daily_request_budget
        )
    except Exception:
        return False
    return (
        global_status.allowed
        and rf15_status.allowed
        and global_status.count + required_calls <= global_status.limit
        and rf15_status.count + required_calls <= rf15_status.limit
    )


def _build_rf15_decision_context(
    *,
    config: ProductionConfig,
    store: SQLiteStore,
    message: str,
    principal: SupabasePrincipal | None,
    session: dict[str, Any],
    session_hash: str,
) -> RF15DecisionContext:
    """Create the request's only RF15 decision, failing closed on every seam."""

    try:
        rollout_config = config.build_rf15_rollout_config()
    except Exception:
        rollout_config = RF15RolloutConfig(
            mode="invalid",
            canary_percent=0.0,
            kill_switch=False,
            config_version="rf15-invalid-config",
            rollout_step="rf15:invalid",
            config_fingerprint="",
        )
    try:
        preliminary = assess_rf15_query(
            message,
            max_candidate_leaves=config.rf15_candidate_max_leaves,
            provider_budget_reserved=True,
        )
    except Exception:
        preliminary = RF15QueryAssessment(
            eligibility=RF15CandidateEligibility(
                reviewed_scope=False,
                planner_ready=False,
                within_contract_bounds=False,
            ),
            multi_plan_decision="planner_error",
            situation_plan_action="planner_error",
            scope_classification="unknown",
            scope_disposition=None,
            scope_reason_code="planner_error",
            issue_count=0,
            case_count=0,
            answer_leaf_count=0,
            policy_leaf_count=0,
            evidence_profile_count=0,
        )

    mode = _rf15_mode_value(rollout_config)
    assignment_secret = ""
    assignment_owner_hmac = ""
    if mode != RF15RolloutMode.OFF.value and rollout_config.kill_switch is not True:
        assignment_secret = os.environ.get(config.rf15_assignment_secret_env, "")
        assignment_owner_hmac = _rf15_assignment_owner_hmac(
            assignment_secret=assignment_secret,
            principal=principal,
            session=session,
            session_hash=session_hash,
        )

    budget_reserved = True
    assignment_secret_valid = False
    try:
        assignment_secret_valid = len(assignment_secret.encode("utf-8")) >= 32
    except UnicodeEncodeError:
        assignment_secret_valid = False

    if (
        mode == RF15RolloutMode.SHADOW.value
        and rollout_config.kill_switch is not True
        and preliminary.eligibility.candidate_eligible
        and assignment_secret_valid
        and assignment_owner_hmac
    ):
        try:
            shadow_quota = store.consume_quota_layers(
                layers=(
                    (
                        "rf15:shadow:daily",
                        "global",
                        86_400,
                        config.rf15_shadow_daily_request_budget,
                    ),
                )
            )
            budget_reserved = shadow_quota.allowed
        except Exception:
            budget_reserved = False
    elif mode in {
        RF15RolloutMode.CANARY.value,
        RF15RolloutMode.SERVE.value,
    } and rollout_config.kill_switch is not True:
        budget_reserved = _rf15_provider_capacity_available(
            store=store,
            config=config,
            required_calls=_rf15_provider_calls_forecast(preliminary),
        )

    eligibility = replace(
        preliminary.eligibility,
        provider_budget_reserved=budget_reserved,
    )
    return decide_rf15_rollout(
        config=rollout_config,
        eligibility=eligibility,
        owner_hmac=assignment_owner_hmac,
        assignment_secret=assignment_secret,
    )


def _attach_rf15_rollout_metadata(
    result: dict[str, Any],
    decision: object,
) -> dict[str, Any]:
    """Backstop early runtime returns with the immutable safe decision fields."""

    if not isinstance(decision, RF15DecisionContext):
        return result
    meta = dict(result.get("meta") or {})
    if not isinstance(meta.get("rf15_rollout"), dict):
        meta["rf15_rollout"] = decision.to_safe_dict()
        return {**result, "meta": meta}
    return result


def _rf15_readiness_summary(config: ProductionConfig) -> dict[str, Any]:
    """Expose only deployment-safe RF15 configuration identity."""

    try:
        rollout = config.build_rf15_rollout_config()
        configured_mode = _rf15_mode_value(rollout)
        valid = rollout.is_valid
    except Exception:
        configured_mode = str(getattr(config.rf15_mode, "value", "invalid"))
        valid = False
    effective_mode = (
        configured_mode
        if valid and config.rf15_kill_switch is not True
        else RF15RolloutMode.OFF.value
    )
    fingerprint = str(config.rf15_config_fingerprint or "").casefold()
    if len(fingerprint) != 64 or any(
        char not in "0123456789abcdef" for char in fingerprint
    ):
        fingerprint = ""
    return {
        "configured_mode": configured_mode,
        "effective_mode": effective_mode,
        "kill_switch_active": config.rf15_kill_switch is True,
        "config_version": str(config.rf15_config_version),
        "rollout_step": str(config.rf15_rollout_step),
        "config_fingerprint": fingerprint,
    }


def _safe_int(value: Any) -> int:
    try:
        return max(0, int(value or 0))
    except (TypeError, ValueError):
        return 0


def _normalize_plain_text(value: str) -> str:
    decomposed = unicodedata.normalize("NFD", str(value or "").casefold())
    stripped = "".join(ch for ch in decomposed if unicodedata.category(ch) != "Mn")
    return " ".join(stripped.replace("đ", "d").split())


def _validate_client_tags(payload: dict[str, Any]) -> list[str]:
    raw = payload.get("client_tags")
    if raw in (None, ""):
        return []
    if not isinstance(raw, list) or len(raw) > MAX_CLIENT_TAGS:
        raise _safe_http_error(422, "invalid client tags")
    tags: list[str] = []
    seen: set[str] = set()
    for item in raw:
        if not isinstance(item, str):
            raise _safe_http_error(422, "invalid client tags")
        tag = item.strip().casefold().replace("-", "_")
        if not tag or len(tag) > MAX_CLIENT_TAG_LENGTH or tag not in CLIENT_TAG_ALLOWLIST:
            raise _safe_http_error(422, "invalid client tags")
        if tag not in seen:
            tags.append(tag)
            seen.add(tag)
    return tags


def _is_deterministic_smalltalk(message: str) -> bool:
    normalized = _normalize_plain_text(message)
    if normalized not in SMALLTALK_GREETING_NORMALIZED:
        return False
    return not any(signal in normalized for signal in LEGAL_SIGNAL_NORMALIZED)


def _smalltalk_answer(*, applied_tags: list[str]) -> str:
    tag_note = ""
    if applied_tags:
        labels = ", ".join(_client_tag_label(tag) for tag in applied_tags[:MAX_CLIENT_TAGS])
        tag_note = f"\n\nMình đang ghi nhận ngữ cảnh bạn chọn: {labels}."
    return (
        "Chào bạn, mình là trợ lý hỏi đáp về giao thông đường bộ Việt Nam. "
        "Bạn có thể hỏi về mức phạt, điểm giấy phép lái xe, xe máy, ô tô, nộp phạt, "
        "giấy tờ xe, đăng kiểm, nồng độ cồn, tốc độ hoặc đèn tín hiệu."
        f"{tag_note}\n\nBạn muốn hỏi nhóm nào trước?"
    )


def _is_payment_procedure_question(message: str, *, applied_tags: list[str]) -> bool:
    normalized = _normalize_plain_text(message)
    if "payment" in applied_tags and any(token in normalized for token in ("o dau", "nhu the nao", "cach", "huong dan", "lam sao")):
        return True
    return any(signal in normalized for signal in PAYMENT_PROCEDURE_SIGNALS)


def _procedure_payment_answer(*, applied_tags: list[str]) -> str:
    tag_note = ""
    if applied_tags:
        labels = ", ".join(_client_tag_label(tag) for tag in applied_tags[:MAX_CLIENT_TAGS])
        tag_note = f"\n\nNgữ cảnh đang áp dụng: {labels}."
    return (
        "Với câu hỏi nộp phạt, bạn nên xem đúng thông tin trên biên bản hoặc quyết định xử phạt trước. "
        "Thông thường người vi phạm có thể nộp theo một trong các kênh được ghi trong hồ sơ xử phạt: "
        "Cổng Dịch vụ công, ngân hàng/kho bạc hoặc đơn vị được cơ quan xử phạt hướng dẫn.\n\n"
        "Nếu bạn muốn mình chỉ đúng hơn, gửi thêm: bạn bị lập biên bản trực tiếp hay phạt nguội, "
        "loại xe, tỉnh/thành và trên giấy tờ đang ghi cơ quan nào xử lý. "
        "Mình sẽ hướng dẫn tiếp theo ngữ cảnh đó."
        f"{tag_note}"
    )


def _client_tag_label(tag: str) -> str:
    return CLIENT_TAG_LABELS.get(tag, tag)


def _message_with_client_tags(message: str, tags: list[str]) -> str:
    if not tags:
        return message
    labels = ", ".join(_client_tag_label(tag) for tag in tags[:MAX_CLIENT_TAGS])
    return f"Ngữ cảnh người dùng đã chọn: {labels}.\n\nCâu hỏi: {message}"


def _direct_intake_result(
    *,
    request_id: str,
    answer: str,
    applied_tags: list[str],
    route: str,
    reason_code: str,
    task_role: str,
    policy: str = "allow",
    intake_provider: str = "local_rule",
    gemini_meta: dict[str, Any] | None = None,
) -> dict[str, Any]:
    provider_meta = dict(gemini_meta or {})
    return {
        "ok": True,
        "request_id": request_id,
        "status": "completed",
        "stage": "completed",
        "answer": answer,
        "citations": [],
        "source_verdict": "not_required",
        "safe_trace_id": sha256_text(f"{request_id}:{route}")[:24],
        "meta": {
            "cache_hit": False,
            "applied_tags": list(applied_tags),
            "intake": {
                "route": route,
                "policy": policy,
                "reason_code": reason_code,
                "provider": intake_provider,
            },
            "gemini": {
                "model_id": provider_meta.get("model_id"),
                "config_version": provider_meta.get("config_version"),
                "provider_error_class": provider_meta.get("provider_error_class"),
                "key_rotation_count": provider_meta.get("key_rotation_count", 0),
                "provider_attempts": provider_meta.get("provider_attempts", 0),
                "task_role": task_role,
                "cache_hit": False,
                "latency_ms": provider_meta.get("latency_ms", 0),
                "latency_ms_by_stage": provider_meta.get("latency_ms_by_stage", {}),
                "usage": provider_meta.get("usage") or {
                    "input_tokens": 0,
                    "output_tokens": 0,
                    "thought_tokens": 0,
                    "total_tokens": 0,
                    "cached_tokens": 0,
                },
            },
        },
        "error": None,
    }


def _backup_monitoring_payload(config: ProductionConfig) -> dict[str, Any]:
    try:
        health = backup_health_from_file(config.backup_health_path or (config.app_root / "state" / "backup-health.json"))
        alerts = evaluate_backup_health(
            health,
            max_backup_age_seconds=config.backup_max_age_seconds,
            max_restore_drill_age_seconds=config.restore_drill_max_age_seconds,
        )
    except BackupManifestError:
        return {
            "ok": False,
            "latest_backup_age_seconds": None,
            "latest_restore_drill_age_seconds": None,
            "backup_fresh": False,
            "restore_drill_fresh": False,
            "alerts": ["backup_health_invalid"],
        }
    return {
        "ok": not alerts,
        "latest_backup_age_seconds": health.age_seconds,
        "latest_restore_drill_age_seconds": health.restore_drill_age_seconds,
        "backup_fresh": "backup_missing_or_unverified" not in alerts and "backup_stale" not in alerts,
        "restore_drill_fresh": "restore_drill_missing" not in alerts and "restore_drill_stale" not in alerts,
        "alerts": list(alerts),
    }


def _clarification_response_payload(
    *,
    request_id: str,
    conversation_id: str,
    clarification_id: str,
    decision: ClarificationDecision,
) -> dict[str, Any]:
    return {
        "request_id": request_id,
        "conversation_id": conversation_id,
        "status": "needs_clarification",
        "clarification": {
            "clarification_id": clarification_id,
            "round": max(1, int(decision.round_count or 1)),
            "intent": decision.intent or "unknown",
            "slot": decision.missing_slot or "",
            "question": decision.question or "",
            "choices": [
                {"value": choice.value, "label": choice.label}
                for choice in decision.choices
            ],
            "catalog_version": decision.catalog_version,
        },
    }


def _rf15_clarification_response_payload(
    *, request_id: str, conversation_id: str, clarification_id: str, pending: dict[str, Any]
) -> dict[str, Any]:
    missing_slots = [str(slot) for slot in pending.get("missing_slots") or ()]
    question = (
        "Bạn đã vượt quá tốc độ giới hạn bao nhiêu km/h?"
        if missing_slots == ["speed_excess_kmh"]
        else "Bạn vui lòng bổ sung dữ kiện pháp lý còn thiếu."
    )
    return {
        "request_id": request_id,
        "conversation_id": conversation_id,
        "status": "needs_clarification",
        "clarification": {
            "clarification_id": clarification_id,
            "round": 1,
            "intent": RF15_PENDING_INTENT,
            "slot": missing_slots[0] if missing_slots else "",
            "question": question,
            "choices": [],
            "catalog_version": "rf15-mi-v2",
            "case_id": str(pending.get("case_id") or ""),
            "issue_id": str(pending.get("issue_id") or ""),
        },
    }


def _encrypt_clarification_slots(
    *,
    content_cipher: ContentCipher,
    user_id: str,
    conversation_id: str,
    clarification_id: str,
    slots: dict[str, str],
) -> str:
    return content_cipher.encrypt(
        json.dumps(slots, ensure_ascii=False, sort_keys=True),
        aad=f"{user_id}:{conversation_id}:{clarification_id}:clarification_slots",
    )


def _decrypt_clarification_slots(
    *,
    content_cipher: ContentCipher,
    user_id: str,
    conversation_id: str,
    record: ClarificationRecord,
) -> dict[str, str]:
    plaintext = content_cipher.decrypt(
        record.collected_slots_ciphertext,
        aad=f"{user_id}:{conversation_id}:{record.clarification_id}:clarification_slots",
    )
    payload = json.loads(plaintext or "{}")
    return {str(key): str(value) for key, value in payload.items()} if isinstance(payload, dict) else {}


def _missing_slots_for_decision(
    *, catalog: IntentCatalog, intent: str | None, slots: dict[str, str]
) -> tuple[str, ...]:
    if intent == RF15_PENDING_INTENT:
        return tuple(slot for slot in str(slots.get("__rf15_missing_slots") or "").split(",") if slot)
    if not intent:
        return ()
    intent_config = catalog.intent(intent)
    if intent_config is None:
        return ()
    return tuple(slot for slot in intent_config.slot_order if slot in intent_config.required_slots and slot not in slots)


def _clarification_slots_for_storage(
    *,
    decision_slots: dict[str, str],
    existing_slots: dict[str, str] | None = None,
    original_message: str | None = None,
) -> dict[str, str]:
    slots = dict(decision_slots)
    original = str((existing_slots or {}).get(ORIGINAL_MESSAGE_SLOT) or original_message or "").strip()
    if original:
        slots[ORIGINAL_MESSAGE_SLOT] = original[:2000]
    return slots


def _interaction_usage_from_result(
    *,
    request_id: str,
    user_id: str,
    conversation_id: str,
    status: str,
    result: dict[str, Any],
) -> InteractionUsage:
    meta = result.get("meta") if isinstance(result.get("meta"), dict) else {}
    gemini = meta.get("gemini") if isinstance(meta.get("gemini"), dict) else {}
    usage = gemini.get("usage") if isinstance(gemini.get("usage"), dict) else {}
    latency_value = gemini.get("latency_ms")
    if latency_value is None:
        by_stage = gemini.get("latency_ms_by_stage") if isinstance(gemini.get("latency_ms_by_stage"), dict) else {}
        latency_value = by_stage.get("gemini_generate")
    latency_ms = None
    try:
        if latency_value is not None:
            latency_ms = max(0, int(float(latency_value)))
    except (TypeError, ValueError):
        latency_ms = None
    return InteractionUsage(
        user_id=user_id,
        request_id=request_id,
        conversation_id=conversation_id,
        model_id=str(gemini.get("model_id") or ""),
        response_status=status,
        task_role=str(gemini.get("task_role") or "rag"),
        prompt_tokens=_safe_int(usage.get("input_tokens")),
        output_tokens=_safe_int(usage.get("output_tokens")),
        thought_tokens=_safe_int(usage.get("thought_tokens")),
        total_tokens=_safe_int(usage.get("total_tokens")),
        cached_tokens=_safe_int(usage.get("cached_tokens")),
        provider_attempts=_safe_int(gemini.get("provider_attempts")),
        latency_ms=latency_ms,
        cache_hit=bool(meta.get("cache_hit") or gemini.get("cache_hit")),
    )


def _content_expiry(config: ProductionConfig) -> str:
    return (
        datetime.now(timezone.utc) + timedelta(seconds=config.chat_content_ttl_seconds)
    ).isoformat()


def _request_snapshot(status: dict[str, Any], *, include_result: bool = True) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "request_id": status["request_id"],
        "status": status["status"],
        "stage": status.get("stage") or status["status"],
        "queue": status.get("queue") or {
            "position": None,
            "estimated_wait_seconds": None,
        },
        "updated_at": status.get("updated_at"),
    }
    if include_result:
        payload["result"] = status.get("result") or {}
    return payload


def _memory_identity(runtime: ProductionRuntime | None) -> MemoryIdentity:
    fingerprint = str(getattr(runtime, "corpus_fingerprint", "") or "")
    return MemoryIdentity(
        corpus_fingerprint=fingerprint,
        verifier_version=VERIFIER_VERSION,
    )


async def _server_owned_recent_context(
    *,
    chat_history: ChatHistoryStore,
    memory_repository: ConversationMemoryRepository | None,
    content_cipher: ContentCipher,
    user_id: str,
    conversation_id: str,
    exclude_message_id: str | None,
    runtime: ProductionRuntime | None = None,
    context_enabled: bool = True,
    rebuild_enabled: bool = True,
    memory_counters: dict[str, int] | None = None,
) -> list[dict[str, Any]]:
    rows = await _decrypted_history_rows(
        chat_history=chat_history,
        content_cipher=content_cipher,
        user_id=user_id,
        conversation_id=conversation_id,
    )
    active_memory = None
    if memory_repository is not None and context_enabled:
        try:
            active_memory_row = await memory_repository.get_active_memory(
                user_id=user_id,
                conversation_id=conversation_id,
            )
            if active_memory_row is not None:
                memory_payload = json.loads(
                    content_cipher.decrypt(
                        str(active_memory_row["memory_ciphertext"]),
                        aad=f"{user_id}:{conversation_id}:conversation_memory",
                    )
                )
                eligibility = evaluate_memory_eligibility(
                    active_memory_row,
                    memory_payload,
                    _memory_identity(runtime),
                )
                if eligibility.usable:
                    active_memory = eligibility.memory
                    if memory_counters is not None:
                        memory_counters["selected"] = memory_counters.get("selected", 0) + 1
                else:
                    reason = eligibility.reason.value
                    if memory_counters is not None:
                        memory_counters[reason] = memory_counters.get(reason, 0) + 1
                    if (
                        rebuild_enabled
                        and eligibility.reason
                        in {
                            MemoryEligibilityReason.CORPUS_MISMATCH,
                            MemoryEligibilityReason.VERIFIER_MISMATCH,
                            MemoryEligibilityReason.SCHEMA_MISMATCH,
                        }
                    ):
                        identity = _memory_identity(runtime)
                        stale_reason = {
                            MemoryEligibilityReason.CORPUS_MISMATCH: "stale_corpus",
                            MemoryEligibilityReason.VERIFIER_MISMATCH: "stale_verifier",
                            MemoryEligibilityReason.SCHEMA_MISMATCH: "incompatible_schema",
                        }[eligibility.reason]
                        await memory_repository.enqueue_stale_rebuild(
                            user_id=user_id,
                            conversation_id=conversation_id,
                            memory_id=str(active_memory_row["memory_id"]),
                            memory_version=int(active_memory_row["memory_version"]),
                            stale_reason=stale_reason,
                            idempotency_key=sha256_text(
                                f"{active_memory_row['memory_id']}:{reason}:"
                                f"{identity.corpus_fingerprint}:{identity.verifier_version}"
                            )[:64],
                            target_corpus_fingerprint=identity.corpus_fingerprint,
                            target_verifier_version=identity.verifier_version,
                        )
                        if memory_counters is not None:
                            memory_counters["rebuild_enqueued"] = (
                                memory_counters.get("rebuild_enqueued", 0) + 1
                            )
        except Exception:
            if memory_counters is not None:
                memory_counters["invalid_omitted"] = memory_counters.get("invalid_omitted", 0) + 1
    context: list[dict[str, Any]] = []
    if active_memory is not None:
        memory_message = memory_context_message(active_memory)
        if memory_message is not None:
            context.append(memory_message)
    for row in rows:
        if exclude_message_id and str(row.get("message_id") or "") == exclude_message_id:
            continue
        if active_memory is not None and _safe_int(row.get("sequence_number")) <= active_memory.covered_until_sequence:
            continue
        context.append(row)
    return context


async def _compact_conversation_memory(
    *,
    chat_history: ChatHistoryStore,
    memory_repository: ConversationMemoryRepository,
    content_cipher: ContentCipher,
    config: ProductionConfig,
    runtime: ProductionRuntime | None,
    user_id: str,
    conversation_id: str,
) -> bool:
    rows = await _decrypted_history_rows(
        chat_history=chat_history,
        content_cipher=content_cipher,
        user_id=user_id,
        conversation_id=conversation_id,
    )
    active_memory = await memory_repository.get_active_memory(
        user_id=user_id,
        conversation_id=conversation_id,
    )
    previous_memory = None
    expected_head_id = None
    expected_previous_version = None
    if active_memory is not None:
        previous_payload = json.loads(
            content_cipher.decrypt(
                str(active_memory["memory_ciphertext"]),
                aad=f"{user_id}:{conversation_id}:conversation_memory",
            )
        )
        previous_memory = normalize_active_memory(active_memory, previous_payload)
        if previous_memory is not None:
            expected_head_id = previous_memory.memory_id
            expected_previous_version = previous_memory.memory_version
    elif await memory_repository.get_latest_memory(
        user_id=user_id, conversation_id=conversation_id
    ) is not None:
        # A disputed/stale head must be rebuilt by the lifecycle worker.
        return False
    invalidations = await memory_repository.list_active_invalidations(
        user_id=user_id, conversation_id=conversation_id
    )
    invalidated_ids = {str(item.get("source_message_id") or "") for item in invalidations}
    if invalidated_ids:
        rows = [row for row in rows if str(row.get("message_id") or "") not in invalidated_ids]
    candidate = build_deterministic_memory(
        rows,
        previous_memory=previous_memory,
        message_threshold=config.memory_compaction_message_threshold,
        token_threshold=config.memory_compaction_token_threshold,
    )
    if not candidate.should_compact:
        return False
    memory_id = str(uuid.uuid4())
    ciphertext = content_cipher.encrypt(
        json.dumps(candidate.payload, ensure_ascii=False, sort_keys=True, separators=(",", ":")),
        aad=f"{user_id}:{conversation_id}:conversation_memory",
    )
    await memory_repository.write_memory(
        ConversationMemoryWrite(
            memory_id=memory_id,
            user_id=user_id,
            conversation_id=conversation_id,
            compactor_version=COMPACTOR_VERSION,
            source_corpus_fingerprint=str(getattr(runtime, "corpus_fingerprint", "unknown") or "unknown"),
            source_verifier_version=VERIFIER_VERSION,
            covered_from_sequence=candidate.covered_from_sequence,
            covered_until_sequence=candidate.covered_until_sequence,
            memory_ciphertext=ciphertext,
            memory_key_version=content_cipher.key_version,
            memory_token_count=candidate.token_count,
            source_links=tuple((link["source_message_id"], link["relation"]) for link in candidate.source_links),
            expected_head_id=expected_head_id,
            expected_head_version=expected_previous_version,
            expected_invalidation_generation=max(
                (int(item.get("generation") or 0) for item in invalidations),
                default=0,
            ),
        )
    )
    return True


async def _rebuild_conversation_memory(
    *,
    job: MemoryRebuildJob,
    lease_owner: str,
    chat_history: ChatHistoryStore,
    memory_repository: ConversationMemoryRepository,
    content_cipher: ContentCipher,
    runtime: ProductionRuntime | None,
) -> bool:
    identity = _memory_identity(runtime)
    if not identity.corpus_fingerprint:
        raise RuntimeError("memory_runtime_identity_missing")
    rows = await _decrypted_history_rows(
        chat_history=chat_history,
        content_cipher=content_cipher,
        user_id=job.user_id,
        conversation_id=job.conversation_id,
    )
    invalidations = await memory_repository.list_active_invalidations(
        user_id=job.user_id,
        conversation_id=job.conversation_id,
    )
    invalidated_ids = {str(item.get("source_message_id") or "") for item in invalidations}
    safe_rows = [row for row in rows if str(row.get("message_id") or "") not in invalidated_ids]
    candidate = build_deterministic_memory(safe_rows, force=True)
    latest = await memory_repository.get_latest_memory(
        user_id=job.user_id,
        conversation_id=job.conversation_id,
    )
    if not candidate.should_compact or latest is None:
        await memory_repository.complete_rebuild_job(job_id=job.job_id, lease_owner=lease_owner)
        return False
    memory_id = str(uuid.uuid4())
    ciphertext = content_cipher.encrypt(
        json.dumps(candidate.payload, ensure_ascii=False, sort_keys=True, separators=(",", ":")),
        aad=f"{job.user_id}:{job.conversation_id}:conversation_memory",
    )
    await memory_repository.write_memory(
        ConversationMemoryWrite(
            memory_id=memory_id,
            user_id=job.user_id,
            conversation_id=job.conversation_id,
            mode="rebuild",
            compactor_version=COMPACTOR_VERSION,
            source_corpus_fingerprint=identity.corpus_fingerprint,
            source_verifier_version=identity.verifier_version,
            covered_from_sequence=candidate.covered_from_sequence,
            covered_until_sequence=candidate.covered_until_sequence,
            memory_ciphertext=ciphertext,
            memory_key_version=content_cipher.key_version,
            memory_token_count=candidate.token_count,
            source_links=tuple(
                (link["source_message_id"], link["relation"]) for link in candidate.source_links
            ),
            expected_head_id=str(latest["memory_id"]),
            expected_head_version=int(latest["memory_version"]),
            expected_invalidation_generation=max(
                (int(item.get("generation") or 0) for item in invalidations),
                default=0,
            ),
        )
    )
    await memory_repository.complete_rebuild_job(job_id=job.job_id, lease_owner=lease_owner)
    return True


async def _decrypted_history_rows(
    *,
    chat_history: ChatHistoryStore,
    content_cipher: ContentCipher,
    user_id: str,
    conversation_id: str,
) -> list[dict[str, Any]]:
    rows = await chat_history.list_messages(user_id=user_id, conversation_id=conversation_id)
    context: list[dict[str, Any]] = []
    for row in rows:
        role = str(row.get("role") or "")
        if role not in {"user", "assistant"}:
            continue
        try:
            content = content_cipher.decrypt(
                str(row["content_ciphertext"]),
                aad=f"{user_id}:{conversation_id}:{row['message_id']}:{role}",
            )
        except Exception:
            continue
        context.append(
            {
                "message_id": row.get("message_id"),
                "sequence_number": row.get("sequence_number"),
                "role": role,
                "content": content,
                "status": row.get("status"),
                "source_verdict": row.get("source_verdict"),
                "citation_ids": row.get("citation_ids") or [],
            }
        )
    return context


def _safe_http_error(status_code: int, detail: str, *, retry_after: int | None = None) -> HTTPException:
    headers = {"Retry-After": str(max(1, int(retry_after)))} if retry_after is not None else None
    return HTTPException(status_code=status_code, detail=detail, headers=headers)


class ProductionState:
    def __init__(
        self,
        *,
        config: ProductionConfig,
        store: SQLiteStore,
        runtime: ProductionRuntime | None,
        session_signer: SessionSigner,
        turnstile: TurnstileVerifier,
        access: AccessVerifier,
        demo_identity: DemoIpIdentityResolver | None = None,
        alert_transport: AlertTransport | None = None,
        user_auth: SupabaseJWTVerifier | None = None,
        chat_history: ChatHistoryStore | None = None,
        clarification_repository: ClarificationRepository | DemoClarificationRepository | None = None,
        memory_repository: ConversationMemoryRepository | None = None,
        analytics: AnalyticsRepository | None = None,
        content_cipher: ContentCipher | None = None,
        clarification_catalog: IntentCatalog | None = None,
        commercial_catalog: CommercialCatalog | None = None,
        intake_agent: IntakeAgent | None = None,
        rf15_telemetry: RF15TelemetryRepository | None = None,
    ) -> None:
        self.config = config
        self.store = store
        self.runtime = runtime
        self.session_signer = session_signer
        self.turnstile = turnstile
        self.access = access
        self.demo_identity = demo_identity
        self.alert_transport = alert_transport
        self.user_auth = user_auth
        self.chat_history = chat_history
        self.clarification_repository = clarification_repository
        self.memory_repository = memory_repository
        self.analytics = analytics
        self.content_cipher = content_cipher
        self.clarification_catalog = clarification_catalog
        self.commercial_catalog = commercial_catalog or load_commercial_catalog(config.commercial_catalog_path)
        self.intake_agent = intake_agent
        self.rf15_telemetry = rf15_telemetry
        self.rf15_telemetry_status = "pending"
        self.rf15_telemetry_reason = ""
        self.citation_resolver = CitationResolver(
            config.corpus_dir,
            supported_versions=config.supported_corpus_schema_versions,
        )
        self.queue = AdmissionQueue(capacity=config.queue_capacity, max_wait_seconds=config.max_queue_wait_seconds)
        self.provider_semaphore = asyncio.Semaphore(config.gemini_concurrency)
        self.worker_tasks: list[asyncio.Task[None]] = []
        self.cleanup_task: asyncio.Task[None] | None = None
        self.api_usage_alert_task: asyncio.Task[None] | None = None
        self.memory_rebuild_task: asyncio.Task[None] | None = None
        self.memory_rebuild_lease_owner = f"memory-worker-{uuid.uuid4().hex[:16]}"
        self.api_usage_alert_monitor: UsageAlertMonitor | None = None
        self.sse_connections: dict[str, int] = {}
        self.sse_network_connections: dict[str, int] = {}
        self.sse_global_connections = 0
        self.overload_counters: dict[str, int] = {
            "allowed": 0,
            "queue_full": 0,
            "provider_breaker_open": 0,
        }
        self.commercial_counters: dict[str, int] = {
            "plan_catalog_fetch": 0,
            "account_plan_fetch": 0,
            "checkout_not_available": 0,
            "promotion_validate": 0,
            "promotion_validate_invalid": 0,
        }
        self.memory_counters: dict[str, int] = {
            "selected": 0,
            "stale": 0,
            "invalid_omitted": 0,
            "compaction_succeeded": 0,
            "compaction_degraded": 0,
            "conflict_retried": 0,
            "conflict_retry_exhausted": 0,
            "rebuild_enqueued": 0,
            "rebuild_succeeded": 0,
            "rebuild_failed": 0,
        }
        self.clarification_counters: dict[str, int] = {
            "clarification_started": 0,
            "clarification_answered": 0,
            "clarification_completed": 0,
            "clarification_cancelled": 0,
            "clarification_expired": 0,
            "clarification_max_rounds": 0,
            "unknown_slot_selected": 0,
            "resolved_query_admitted": 0,
            "intake_rule_resolved": 0,
            "intake_state_resolved": 0,
            "intake_generic_clarification": 0,
            "intake_local_similarity_resolved": 0,
            "intake_classifier_calls": 0,
            "intake_classifier_cache_hits": 0,
            "intake_classifier_errors": 0,
            "intake_classifier_low_confidence": 0,
        }
        self.provider_budget_at_attempt = False

    def initialize_rf15_telemetry(self) -> None:
        """Bind and migrate aggregate telemetry after the runtime is warm."""

        if self.runtime is None:
            self._mark_rf15_telemetry_degraded(
                stage="initialize",
                reason="runtime_unavailable",
            )
            return
        try:
            fingerprints = build_rf15_release_fingerprints(
                config=self.config,
                runtime=self.runtime,
            )
            repository = self.rf15_telemetry
            if repository is None:
                repository = RF15TelemetryRepository(
                    path=self.config.sqlite_path.parent
                    / "rf15-telemetry.sqlite3",
                    fingerprints=fingerprints,
                )
            elif repository.fingerprints != fingerprints:
                raise RF15TelemetrySetupError(
                    "telemetry_repository_fingerprint_mismatch"
                )
            repository.migrate()
            repository.purge_expired()
        except RF15TelemetrySetupError as exc:
            self.rf15_telemetry = None
            self._mark_rf15_telemetry_degraded(
                stage="initialize",
                reason=exc.code,
            )
            return
        except Exception:
            self.rf15_telemetry = None
            self._mark_rf15_telemetry_degraded(
                stage="initialize",
                reason="telemetry_storage_unavailable",
            )
            return
        self.rf15_telemetry = repository
        self.rf15_telemetry_status = "ready"
        self.rf15_telemetry_reason = ""

    def record_rf15_telemetry(
        self,
        *,
        decision: object,
        result: object,
        latency_ms: float,
    ) -> None:
        """Persist exactly one scalar observation for one RF15 runtime result."""

        repository = self.rf15_telemetry
        if (
            repository is None
            or not isinstance(decision, RF15DecisionContext)
            or not isinstance(result, dict)
        ):
            return
        try:
            observation = build_rf15_observation(
                decision=decision,
                result=result,
                fingerprints=repository.fingerprints,
                latency_ms=latency_ms,
                observed_at_ms=int(time.time() * 1000),
            )
            repository.record(observation)
        except Exception:
            self._mark_rf15_telemetry_degraded(
                stage="record",
                reason="observation_rejected",
            )

    def _mark_rf15_telemetry_degraded(
        self,
        *,
        stage: str,
        reason: str,
    ) -> None:
        self.rf15_telemetry_status = "degraded"
        self.rf15_telemetry_reason = reason
        with suppress(Exception):
            self.store.record_safe_audit(
                event_code="product_reporting_degraded",
                details={
                    "kind": "rf15_telemetry",
                    "stage": stage,
                    "reason": reason,
                },
            )

    def configure_provider_budget_gate(self) -> None:
        gemini = getattr(self.runtime, "gemini", None)
        if gemini is None or not hasattr(gemini, "provider_call_gate"):
            self.provider_budget_at_attempt = False
            return

        def reserve_provider_attempt() -> None:
            decision = self.store.consume_provider_budget(
                limit=self.config.provider_daily_request_budget
            )
            if not decision.allowed:
                self.store.open_provider_breaker(
                    reason="provider_budget_exhausted",
                    retry_after_seconds=decision.retry_after_seconds,
                )
                self.store.record_safe_audit(
                    event_code="provider_breaker_open",
                    details={"reason": "provider_budget_exhausted"},
                )
                raise GeminiRuntimeError("provider_budget_exhausted")

        gemini.provider_call_gate = reserve_provider_attempt
        self.provider_budget_at_attempt = True

    async def start_workers(self) -> None:
        self.store.expire_inflight_requests()
        self.worker_tasks = [
            asyncio.create_task(self._worker_loop(), name=f"traffic-rag-worker-{index}")
            for index in range(self.config.gemini_concurrency)
        ]

    async def stop_workers(self) -> None:
        for task in self.worker_tasks:
            task.cancel()
        if self.worker_tasks:
            await asyncio.gather(*self.worker_tasks, return_exceptions=True)
        self.worker_tasks.clear()

    def run_retention_cleanup(self) -> dict[str, int]:
        deleted = self.store.cleanup_expired(
            session_ttl_seconds=self.config.session_retention_seconds,
            request_result_ttl_seconds=self.config.request_result_ttl_seconds,
            idempotency_ttl_seconds=self.config.idempotency_ttl_seconds,
            quota_ttl_seconds=self.config.quota_ttl_seconds,
            feedback_ttl_seconds=self.config.feedback_ttl_seconds,
            audit_ttl_seconds=self.config.audit_ttl_seconds,
            cache_ttl_seconds=self.config.cache_ttl_seconds,
        )
        if (
            self.rf15_telemetry is not None
            and self.rf15_telemetry_status == "ready"
        ):
            try:
                telemetry_deleted = self.rf15_telemetry.purge_expired()
            except Exception:
                self._mark_rf15_telemetry_degraded(
                    stage="cleanup",
                    reason="telemetry_storage_unavailable",
                )
            else:
                deleted.update(
                    {
                        f"rf15_telemetry_{name}": count
                        for name, count in telemetry_deleted.items()
                    }
                )
        self.store.checkpoint_wal()
        self.store.record_safe_audit(
            event_code="cleanup_completed",
            details={"deleted": deleted},
        )
        return deleted

    async def start_cleanup_loop(self) -> None:
        self.store.enforce_private_permissions()
        self.run_retention_cleanup()
        self.cleanup_task = asyncio.create_task(
            self._cleanup_loop(),
            name="traffic-rag-retention-cleanup",
        )

    async def stop_cleanup_loop(self) -> None:
        if self.cleanup_task is None:
            return
        self.cleanup_task.cancel()
        await asyncio.gather(self.cleanup_task, return_exceptions=True)
        self.cleanup_task = None

    async def _cleanup_loop(self) -> None:
        while True:
            await asyncio.sleep(self.config.cleanup_interval_seconds)
            with suppress(Exception):
                self.run_retention_cleanup()

    def configure_api_usage_alerts(self) -> None:
        transport = self.alert_transport
        if transport is None:
            bot_token = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
            chat_id = os.environ.get("TELEGRAM_ALERT_CHAT_ID", "").strip()
            if not bot_token or not chat_id:
                self.api_usage_alert_monitor = None
                return
            transport = TelegramTransport(bot_token=bot_token, chat_id=chat_id)
        self.api_usage_alert_monitor = UsageAlertMonitor(
            dispatcher=AlertDispatcher(transport=transport),
            environment="production" if self.config.is_production else "test",
            release_id=os.environ.get("TRAFFIC_RAG_RELEASE_ID", "local"),
        )

    async def start_api_usage_alert_loop(self) -> None:
        self.configure_api_usage_alerts()
        if self.api_usage_alert_monitor is None:
            return
        self.api_usage_alert_task = asyncio.create_task(
            self._api_usage_alert_loop(),
            name="traffic-rag-api-usage-alerts",
        )

    async def stop_api_usage_alert_loop(self) -> None:
        if self.api_usage_alert_task is None:
            return
        self.api_usage_alert_task.cancel()
        await asyncio.gather(self.api_usage_alert_task, return_exceptions=True)
        self.api_usage_alert_task = None

    async def _api_usage_alert_loop(self) -> None:
        while True:
            gemini = getattr(self.runtime, "gemini", None) if self.runtime else None
            if gemini is not None and hasattr(gemini, "usage_status"):
                with suppress(Exception):
                    statuses = await asyncio.to_thread(gemini.usage_status)
                    if self.api_usage_alert_monitor is not None:
                        await asyncio.to_thread(
                            self.api_usage_alert_monitor.refresh,
                            statuses,
                        )
            await asyncio.sleep(self.config.api_usage_alert_interval_seconds)

    async def start_memory_rebuild_loop(self) -> None:
        if (
            not self.config.memory_rebuild_enabled
            or self.memory_repository is None
            or self.chat_history is None
            or self.content_cipher is None
        ):
            return
        self.memory_rebuild_task = asyncio.create_task(
            self._memory_rebuild_loop(),
            name="traffic-rag-memory-rebuild",
        )

    async def stop_memory_rebuild_loop(self) -> None:
        if self.memory_rebuild_task is None:
            return
        self.memory_rebuild_task.cancel()
        await asyncio.gather(self.memory_rebuild_task, return_exceptions=True)
        self.memory_rebuild_task = None

    async def _memory_rebuild_loop(self) -> None:
        assert self.memory_repository is not None
        assert self.chat_history is not None
        assert self.content_cipher is not None
        while True:
            try:
                jobs = await self.memory_repository.claim_rebuild_jobs(
                    lease_owner=self.memory_rebuild_lease_owner,
                    limit=min(10, self.config.memory_rebuild_job_limit_per_user),
                    lease_seconds=self.config.memory_rebuild_lease_seconds,
                )
                for job in jobs:
                    try:
                        rebuilt = await _rebuild_conversation_memory(
                            job=job,
                            lease_owner=self.memory_rebuild_lease_owner,
                            chat_history=self.chat_history,
                            memory_repository=self.memory_repository,
                            content_cipher=self.content_cipher,
                            runtime=self.runtime,
                        )
                        if rebuilt:
                            self.memory_counters["rebuild_succeeded"] += 1
                            self.store.record_safe_audit(
                                event_code="memory_rebuild_succeeded",
                                actor_hash=sha256_text(job.user_id),
                                details={"trigger_kind": job.trigger_kind},
                            )
                    except ConversationMemoryConflict:
                        self.memory_counters["conflict_retried"] += 1
                        await self.memory_repository.fail_rebuild_job(
                            job_id=job.job_id,
                            lease_owner=self.memory_rebuild_lease_owner,
                            error_code="memory_version_conflict",
                            retryable=True,
                            max_attempts=self.config.memory_rebuild_max_attempts,
                            retry_delay_seconds=1,
                        )
                    except Exception:
                        self.memory_counters["rebuild_failed"] += 1
                        with suppress(Exception):
                            await self.memory_repository.fail_rebuild_job(
                                job_id=job.job_id,
                                lease_owner=self.memory_rebuild_lease_owner,
                                error_code="memory_rebuild_failed",
                                retryable=True,
                                max_attempts=self.config.memory_rebuild_max_attempts,
                                retry_delay_seconds=5,
                            )
                        self.store.record_safe_audit(
                            event_code="memory_rebuild_failed",
                            actor_hash=sha256_text(job.user_id),
                            details={"trigger_kind": job.trigger_kind},
                        )
                if jobs:
                    purged = await self.memory_repository.purge_expired_checkpoints(
                        keep_count=self.config.memory_checkpoint_keep_count,
                        max_age_days=self.config.memory_checkpoint_max_age_days,
                    )
                    if purged:
                        self.memory_counters["checkpoints_purged"] = (
                            self.memory_counters.get("checkpoints_purged", 0) + purged
                        )
            except asyncio.CancelledError:
                raise
            except Exception:
                self.memory_counters["rebuild_failed"] += 1
            await asyncio.sleep(1)

    async def maybe_compact_conversation_memory(
        self,
        *,
        user_id: str,
        conversation_id: str,
        assistant_message_id: str,
    ) -> None:
        if (
            not self.config.memory_compaction_enabled
            or self.chat_history is None
            or self.memory_repository is None
            or self.content_cipher is None
        ):
            return
        for attempt in range(self.config.memory_conflict_max_attempts):
            try:
                compacted = await _compact_conversation_memory(
                    chat_history=self.chat_history,
                    memory_repository=self.memory_repository,
                    content_cipher=self.content_cipher,
                    config=self.config,
                    runtime=self.runtime,
                    user_id=user_id,
                    conversation_id=conversation_id,
                )
                if compacted:
                    self.memory_counters["compaction_succeeded"] += 1
                    self.store.record_safe_audit(
                        event_code="conversation_memory_compacted",
                        actor_hash=sha256_text(str(user_id)),
                        details={"conversation_id_hash": sha256_text(str(conversation_id))},
                    )
                return
            except ConversationMemoryConflict:
                self.memory_counters["conflict_retried"] += 1
                if attempt + 1 < self.config.memory_conflict_max_attempts:
                    await asyncio.sleep(0)
                    continue
                self.memory_counters["conflict_retry_exhausted"] += 1
                self.store.record_safe_audit(
                    event_code="memory_conflict_retry_exhausted",
                    actor_hash=sha256_text(str(user_id)),
                    details={"conversation_id_hash": sha256_text(str(conversation_id))},
                )
            except Exception:
                self.memory_counters["compaction_degraded"] += 1
                self.store.record_safe_audit(
                    event_code="memory_compaction_degraded",
                    actor_hash=sha256_text(str(user_id)),
                    details={
                        "conversation_id_hash": sha256_text(str(conversation_id)),
                        "message_id_hash": sha256_text(assistant_message_id),
                    },
                )
                return

    async def _worker_loop(self) -> None:
        while True:
            item = await self.queue.next()
            try:
                if asyncio.get_running_loop().time() - item.created_at > self.config.max_queue_wait_seconds:
                    self.store.transition_request(
                        request_id=item.request_id,
                        from_statuses=("accepted",),
                        to_status="expired",
                        error_class="queue_expired",
                    )
                    continue
                if not self.store.transition_request(
                    request_id=item.request_id,
                    from_statuses=("accepted",),
                    to_status="processing",
                ):
                    continue
                self.store.update_request_stage(
                    request_id=item.request_id,
                    from_statuses=("processing",),
                    stage="retrieving",
                )
                session = self.store.get_session(item.session_hash)
                if not session or session.get("revoked_at") or float(session["expires_at"]) <= time.time():
                    self.store.transition_request(
                        request_id=item.request_id,
                        from_statuses=("processing",),
                        to_status="cancelled",
                        error_class="session_inactive",
                    )
                    continue
                budget = None
                if not self.provider_budget_at_attempt:
                    budget = self.store.consume_provider_budget(
                        limit=self.config.provider_daily_request_budget
                    )
                if budget is not None and not budget.allowed:
                    self.overload_counters["provider_breaker_open"] += 1
                    self.store.transition_request(
                        request_id=item.request_id,
                        from_statuses=("processing",),
                        to_status="failed",
                        result={
                            "ok": False,
                            "error": {
                                "class": "provider_budget_exhausted",
                                "retry_after": budget.retry_after_seconds,
                            },
                        },
                        error_class="provider_budget_exhausted",
                    )
                    continue
                call_task: asyncio.Task[Any] | None = None
                try:
                    async with self.provider_semaphore:
                        if self.runtime is None:
                            raise RuntimeError("runtime unavailable")
                        self.store.update_request_stage(
                            request_id=item.request_id,
                            from_statuses=("processing",),
                            stage="generating",
                        )
                        runtime_started = time.perf_counter()
                        call_task = asyncio.create_task(
                            asyncio.to_thread(
                                self.runtime.answer,
                                {
                                    "request_id": item.request_id,
                                    "message": _message_with_client_tags(
                                        str(item.payload["message"]),
                                        list(item.payload.get("client_tags") or []),
                                    ),
                                    "context": item.payload.get("context") or [],
                                    "_rf15_resume": item.payload.get("rf15_resume") or {},
                                    "_rf15_decision_context": item.payload.get(
                                        "rf15_decision"
                                    ),
                                },
                            )
                        )
                        done, _ = await asyncio.wait(
                            {call_task},
                            timeout=self.config.request_timeout_seconds,
                        )
                        if not done:
                            self.store.transition_request(
                                request_id=item.request_id,
                                from_statuses=("processing",),
                                to_status="expired",
                                error_class="request_timeout",
                            )
                            with suppress(Exception):
                                await asyncio.shield(call_task)
                            continue
                        result = call_task.result()
                        result = _attach_rf15_rollout_metadata(
                            result,
                            item.payload.get("rf15_decision"),
                        )
                        self.record_rf15_telemetry(
                            decision=item.payload.get("rf15_decision"),
                            result=result,
                            latency_ms=(
                                time.perf_counter() - runtime_started
                            )
                            * 1000.0,
                        )
                        with suppress(Exception):
                            record_live_canary_router_access(self.config, result)
                        self.store.update_request_stage(
                            request_id=item.request_id,
                            from_statuses=("processing",),
                            stage="verifying_answer",
                        )
                except asyncio.CancelledError:
                    if call_task is not None and not call_task.done():
                        with suppress(Exception):
                            await asyncio.shield(call_task)
                    raise
                except Exception:
                    self.store.transition_request(
                        request_id=item.request_id,
                        from_statuses=("processing",),
                        to_status="failed",
                        error_class="runtime_error",
                    )
                    continue
                error_class = str((result.get("error") or {}).get("class") or "")
                if error_class in {"rate_limit", "quota_exceeded", "all_keys_exhausted"}:
                    retry_after = 60 if error_class == "rate_limit" else 300
                    self.store.open_provider_breaker(
                        reason=error_class,
                        retry_after_seconds=retry_after,
                    )
                    self.store.record_safe_audit(
                        event_code="provider_breaker_open",
                        details={"reason": error_class},
                    )
                user_id = item.payload.get("user_id")
                conversation_id = item.payload.get("conversation_id")
                rf15_pending = dict(((result.get("meta") or {}).get("rf15_mi") or {}).get("pending_clarification") or {})
                if (
                    result.get("ok")
                    and rf15_pending
                    and self.clarification_repository is not None
                    and self.content_cipher is not None
                    and user_id
                    and conversation_id
                    and item.payload.get("message_id")
                ):
                    try:
                        clarification_id = str(uuid.uuid4())
                        pending_record = await self.clarification_repository.create_pending(
                            clarification_id=clarification_id,
                            user_id=str(user_id),
                            conversation_id=str(conversation_id),
                            original_message_id=str(item.payload["message_id"]),
                            intent=RF15_PENDING_INTENT,
                            intent_catalog_version="rf15-mi-v2",
                            collected_slots_ciphertext=_encrypt_clarification_slots(
                                content_cipher=self.content_cipher,
                                user_id=str(user_id),
                                conversation_id=str(conversation_id),
                                clarification_id=clarification_id,
                                slots=rf15_storage_slots(
                                    original_message=str(item.payload["message"]), pending=rf15_pending
                                ),
                            ),
                            collected_slots_key_version=self.content_cipher.key_version,
                            missing_slots=tuple(str(slot) for slot in rf15_pending.get("missing_slots") or ()),
                            current_slot=str((rf15_pending.get("missing_slots") or [""])[0]),
                            round_count=1,
                            expires_in_seconds=self.config.clarification_ttl_seconds,
                        )
                        result = {
                            **result,
                            **_rf15_clarification_response_payload(
                                request_id=item.request_id,
                                conversation_id=str(conversation_id),
                                clarification_id=pending_record.clarification_id,
                                pending=rf15_pending,
                            ),
                        }
                        self.clarification_counters["clarification_started"] += 1
                    except Exception:
                        self.store.record_safe_audit(
                            event_code="rf15_pending_persist_degraded",
                            actor_hash=sha256_text(str(user_id)),
                            details={"request_id": item.request_id},
                        )
                if result.get("ok") and result.get("status") == "needs_clarification":
                    target = "clarification_pending"
                elif result.get("ok"):
                    target = "completed"
                elif error_class in {"source_verification_failed", "bad_request", "out_of_scope"}:
                    target = "refused"
                else:
                    target = "failed"
                if self.chat_history is not None and self.content_cipher is not None:
                    answer = result.get("answer") if result.get("ok") else None
                    if user_id and conversation_id and isinstance(answer, str) and answer:
                        message_id = str(uuid.uuid4())
                        aad = f"{user_id}:{conversation_id}:{message_id}:assistant"
                        try:
                            await self.chat_history.append_message(
                                user_id=user_id,
                                conversation_id=conversation_id,
                                message_id=message_id,
                                request_id=item.request_id,
                                role="assistant",
                                content_ciphertext=self.content_cipher.encrypt(answer, aad=aad),
                                content_key_version=self.content_cipher.key_version,
                                status="completed",
                                model_id=self.config.model_id,
                                task_role="rag",
                                source_verdict=result.get("source_verdict"),
                                citation_ids=list(result.get("citations") or []),
                                content_expires_at=_content_expiry(self.config),
                            )
                            result = {
                                **result,
                                "message_id": message_id,
                                "assistant_message_id": message_id,
                            }
                            await self.maybe_compact_conversation_memory(
                                user_id=str(user_id),
                                conversation_id=str(conversation_id),
                                assistant_message_id=message_id,
                            )
                        except Exception:
                            self.store.record_safe_audit(
                                event_code="history_write_degraded",
                                actor_hash=sha256_text(str(user_id)),
                                details={"stage": "assistant"},
                            )
                self.store.transition_request(
                    request_id=item.request_id,
                    from_statuses=("processing",),
                    to_status=target,
                    result=result,
                    error_class=error_class,
                )
                if self.analytics is not None and user_id and conversation_id:
                    usage_projection = _interaction_usage_from_result(
                        request_id=item.request_id,
                        user_id=str(user_id),
                        conversation_id=str(conversation_id),
                        status=target,
                        result=result,
                    )
                    try:
                        await self.analytics.record_interaction_usage(usage_projection)
                    except Exception:
                        retry_id, dropped = self.store.enqueue_product_reporting_retry(
                            kind="interaction_usage",
                            dedupe_key=item.request_id,
                            payload={
                                "request_id": item.request_id,
                                "user_id_hash": sha256_text(str(user_id)),
                                "conversation_id": str(conversation_id),
                                "model_id": usage_projection.model_id,
                                "response_status": target,
                                "task_role": usage_projection.task_role,
                                "prompt_tokens": usage_projection.prompt_tokens,
                                "output_tokens": usage_projection.output_tokens,
                                "thought_tokens": usage_projection.thought_tokens,
                                "total_tokens": usage_projection.total_tokens,
                                "cached_tokens": usage_projection.cached_tokens,
                                "provider_attempts": usage_projection.provider_attempts,
                                "latency_ms": usage_projection.latency_ms,
                                "cache_hit": usage_projection.cache_hit,
                            },
                        )
                        self.store.record_safe_audit(
                            event_code="product_reporting_degraded",
                            actor_hash=sha256_text(str(user_id)),
                            details={
                                "kind": "interaction_usage",
                                "queued": bool(retry_id),
                                "dropped": dropped,
                            },
                        )
            finally:
                self.queue.acknowledge_cancel(item.request_id)
                self.queue.task_done()


def create_app(
    *,
    config: ProductionConfig | None = None,
    store: SQLiteStore | None = None,
    runtime: ProductionRuntime | None = None,
    turnstile: TurnstileVerifier | None = None,
    access: AccessVerifier | None = None,
    session_secret: str | None = None,
    alert_transport: AlertTransport | None = None,
    user_auth: SupabaseJWTVerifier | None = None,
    chat_history: ChatHistoryStore | None = None,
    clarification_repository: ClarificationRepository | DemoClarificationRepository | None = None,
    memory_repository: ConversationMemoryRepository | None = None,
    analytics: AnalyticsRepository | None = None,
    content_cipher: ContentCipher | None = None,
    clarification_catalog: IntentCatalog | None = None,
    commercial_catalog: CommercialCatalog | None = None,
    intake_agent: IntakeAgent | None = None,
    demo_identity: DemoIpIdentityResolver | None = None,
    demo_identity_secret: str | None = None,
    rf15_telemetry: RF15TelemetryRepository | None = None,
) -> FastAPI:
    config = (config or load_production_config()).validate()
    store = store or SQLiteStore(config.sqlite_path)
    session_secret = session_secret or os.environ.get(config.session_signing_secret_env, "")
    local_sandbox_turnstile = (
        os.environ.get("TRAFFIC_RAG_SANDBOX_TURNSTILE_TEST_MODE") == "true"
        and config.bind_host in {"127.0.0.1", "localhost"}
        and config.public_host.endswith(".example.test")
    )
    if config.is_production and turnstile is not None and turnstile.test_mode and not local_sandbox_turnstile:
        raise AuthError("test Turnstile verifier is forbidden in production")
    if config.is_production and access is not None and access.test_secret:
        raise AuthError("test Access verifier is forbidden in production")
    if config.history_backend == HistoryBackend.SUPABASE:
        user_auth = user_auth or SupabaseJWTVerifier(
            issuer=config.supabase_jwt_issuer,
            audience=config.supabase_jwt_audience,
            jwks_url=config.supabase_jwks_url,
            jwks_ttl_seconds=config.supabase_jwks_ttl_seconds,
            clock_skew_seconds=config.auth_clock_skew_seconds,
            request_timeout_seconds=config.auth_request_timeout_seconds,
        )
        service_role_key = os.environ.get(config.supabase_service_role_key_env, "")
        supabase_client: SupabaseRestClient | None = None
        needs_supabase_client = (
            chat_history is None
            or clarification_repository is None
            or memory_repository is None
            or analytics is None
        )
        if needs_supabase_client and service_role_key:
            supabase_client = SupabaseRestClient(
                url=config.supabase_url,
                service_role_key=service_role_key,
                timeout_seconds=config.auth_request_timeout_seconds,
            )
        if chat_history is None:
            if supabase_client is None:
                raise AuthError("Supabase service credential is required for history")
            chat_history = ChatHistoryRepository(supabase_client)
        if analytics is None and supabase_client is not None:
            analytics = AnalyticsRepository(supabase_client)
        if clarification_repository is None and supabase_client is not None:
            clarification_repository = ClarificationRepository(supabase_client)
        if memory_repository is None and supabase_client is not None:
            memory_repository = ConversationMemoryRepository(supabase_client)
        content_cipher = content_cipher or ContentCipher.from_base64(
            os.environ.get(config.chat_encryption_key_env, ""),
            key_version=config.chat_encryption_key_version,
        )
    elif config.history_backend == HistoryBackend.SQLITE_DEMO:
        content_cipher = content_cipher or ContentCipher.from_base64(
            os.environ.get(config.chat_encryption_key_env, ""),
            key_version=config.chat_encryption_key_version,
        )
        chat_history = chat_history or DemoChatHistoryRepository(
            path=config.demo_history_path,
            cipher=content_cipher,
            ttl_seconds=config.demo_history_ttl_seconds,
        )
        if config.clarification_enabled and clarification_repository is None:
            clarification_repository = DemoClarificationRepository(
                path=config.demo_history_path,
                cipher=content_cipher,
                ttl_seconds=config.clarification_ttl_seconds,
                max_rounds=config.clarification_max_rounds,
            )
    if config.is_demo:
        demo_identity = demo_identity or DemoIpIdentityResolver(
            secret=demo_identity_secret
            or os.environ.get(config.demo_identity_secret_env, ""),
            mode=config.demo_identity_mode,
            ipv6_prefix_length=config.demo_ipv6_prefix_length,
        )
    if config.clarification_enabled and clarification_catalog is None:
        clarification_catalog = load_intent_catalog(config.clarification_catalog_path)
    if intake_agent is None and os.environ.get("TRAFFIC_RAG_GEMMA_INTAKE_ENABLED", "").casefold() in {
        "1",
        "true",
        "yes",
        "on",
    }:
        intake_agent = build_intake_agent()
    state = ProductionState(
        config=config,
        store=store,
        runtime=runtime,
        session_signer=SessionSigner(session_secret),
        turnstile=turnstile
        or TurnstileVerifier(
            secret=os.environ.get(config.turnstile_secret_env, ""),
            connect_timeout_seconds=config.turnstile_connect_timeout_seconds,
            total_timeout_seconds=config.turnstile_verify_timeout_seconds,
            max_age_seconds=config.turnstile_max_age_seconds,
            clock_skew_seconds=config.auth_clock_skew_seconds,
        ),
        access=access
        or AccessVerifier(
            owner_email=os.environ.get(config.access_owner_email_env, ""),
            audience=os.environ.get(config.access_audience_env, ""),
            issuer=os.environ.get(config.access_issuer_env, ""),
            jwks_url=config.access_jwks_url,
            jwks_ttl_seconds=config.access_jwks_ttl_seconds,
            clock_skew_seconds=config.auth_clock_skew_seconds,
            request_timeout_seconds=config.auth_request_timeout_seconds,
        ),
        demo_identity=demo_identity,
        alert_transport=alert_transport,
        user_auth=user_auth,
        chat_history=chat_history,
        clarification_repository=clarification_repository,
        memory_repository=memory_repository,
        analytics=analytics,
        content_cipher=content_cipher,
        clarification_catalog=clarification_catalog,
        commercial_catalog=commercial_catalog,
        intake_agent=intake_agent,
        rf15_telemetry=rf15_telemetry,
    )

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        state.store.migrate()
        if isinstance(state.chat_history, DemoChatHistoryRepository):
            state.chat_history.migrate()
            state.chat_history.purge_expired()
        if isinstance(state.clarification_repository, DemoClarificationRepository):
            state.clarification_repository.migrate()
            await state.clarification_repository.expire_pending(
                max_age_seconds=config.clarification_ttl_seconds
            )
        await state.start_cleanup_loop()
        if state.runtime is None:
            state.runtime = create_runtime(config)
        if not state.runtime.ready:
            state.runtime.warm()
        state.initialize_rf15_telemetry()
        state.configure_provider_budget_gate()
        await state.start_workers()
        await state.start_api_usage_alert_loop()
        await state.start_memory_rebuild_loop()
        try:
            yield
        finally:
            await state.stop_memory_rebuild_loop()
            await state.stop_api_usage_alert_loop()
            await state.stop_cleanup_loop()
            await state.stop_workers()

    app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)
    app.state.production = state
    app.mount(
        "/assets",
        StaticFiles(directory=config.frontend_dist / "assets", check_dir=False),
        name="frontend-assets",
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[config.allowed_origin],
        allow_credentials=True,
        allow_methods=["GET", "POST", "PATCH", "DELETE"],
        allow_headers=["Authorization", "X-CSRF-Token", "Content-Type"],
    )

    @app.middleware("http")
    async def host_and_size_guard(request: Request, call_next):
        try:
            zone = route_zone_for_host(config, request.headers.get("host", ""))
        except AuthError:
            return JSONResponse({"detail": "not found"}, status_code=404)
        request.state.zone = zone
        if zone == "public" and request.url.path.startswith(("/v1", "/ops")):
            return JSONResponse({"detail": "not found"}, status_code=404)
        if zone == "api" and request.url.path.startswith("/ops"):
            return JSONResponse({"detail": "not found"}, status_code=404)
        if zone == "ops" and request.url.path.startswith("/v1"):
            return JSONResponse({"detail": "not found"}, status_code=404)
        content_length = request.headers.get("content-length")
        if content_length and int(content_length) > config.max_body_bytes:
            return JSONResponse({"detail": "request too large"}, status_code=413)
        return await call_next(request)

    @app.middleware("http")
    async def no_store_guard(request: Request, call_next):
        response = await call_next(request)
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        if request.url.path.startswith("/v1/") and request.url.path != "/v1/plans":
            response.headers["Cache-Control"] = "no-store"
        return response

    def _require_api(request: Request) -> None:
        if getattr(request.state, "zone", "") != "api":
            raise _safe_http_error(404, "not found")

    def _require_ops(request: Request) -> None:
        if getattr(request.state, "zone", "") != "ops":
            raise _safe_http_error(404, "not found")

    def _require_commercial_admin(principal: AccessPrincipal) -> None:
        if principal.role != "owner":
            raise _safe_http_error(403, "forbidden")

    def _commercial_admin_reason(payload: dict[str, Any]) -> tuple[str, str]:
        reason = payload.get("reason")
        if not isinstance(reason, str):
            raise _safe_http_error(422, "reason_required")
        normalized = " ".join(reason.strip().split())
        if len(normalized) < 8 or len(normalized) > 500:
            raise _safe_http_error(422, "reason_required")
        return normalized, sha256_text(normalized)

    def _session_from_cookie(
        cookie_value: str | None,
        *,
        allow_revoked: bool = False,
    ) -> dict[str, Any]:
        if not cookie_value:
            raise _safe_http_error(401, "session required")
        try:
            session_hash = state.session_signer.verify(cookie_value)
        except AuthError:
            raise _safe_http_error(401, "invalid session")
        session = state.store.get_session(session_hash)
        if (
            not session
            or (session.get("revoked_at") and not allow_revoked)
            or float(session["expires_at"]) <= time.time()
        ):
            raise _safe_http_error(401, "invalid session")
        return session

    def _demo_principal_from_request(
        request: Request,
        *,
        cookie_value: str | None,
        session: dict[str, Any] | None = None,
    ) -> tuple[SupabasePrincipal, dict[str, Any]]:
        if not config.is_demo or state.demo_identity is None:
            raise _safe_http_error(503, "demo identity unavailable", retry_after=5)
        active_session = session or _session_from_cookie(cookie_value)
        try:
            identity = state.demo_identity.resolve(
                peer_host=request.client.host if request.client else None,
                cf_connecting_ip=request.headers.get("cf-connecting-ip"),
                device_cookie=request.cookies.get(config.demo_device_cookie_name),
            )
        except DemoIdentityError:
            raise _safe_http_error(403, "trusted client identity required")
        stored_owner = str(active_session.get("owner_hash") or "")
        stored_abuse = str(active_session.get("abuse_key") or "")
        if (
            not stored_owner
            or not stored_abuse
            or not hmac.compare_digest(stored_owner, identity.owner_hash)
            or not hmac.compare_digest(stored_abuse, identity.abuse_key)
        ):
            raise _safe_http_error(401, "demo identity changed")
        return SupabasePrincipal(user_id=identity.owner_hash, role="demo"), active_session

    def _state_change_session(
        *,
        origin: str | None,
        csrf_token: str | None,
        cookie_value: str | None,
        allow_revoked: bool = False,
    ) -> dict[str, Any]:
        try:
            require_exact_origin(config, origin)
        except AuthError:
            raise _safe_http_error(403, "forbidden")
        session = _session_from_cookie(cookie_value, allow_revoked=allow_revoked)
        try:
            verify_csrf(expected_hash=str(session["csrf_hash"]), token=csrf_token or "")
        except AuthError:
            raise _safe_http_error(403, "forbidden")
        return session

    def _require_user_state_change_origin(*, origin: str | None) -> None:
        try:
            require_exact_origin(config, origin)
        except AuthError:
            raise _safe_http_error(403, "forbidden")

    def _canonical_request_id(value: str) -> str:
        try:
            parsed = uuid.UUID(value)
        except (ValueError, AttributeError):
            raise _safe_http_error(404, "not found")
        if str(parsed) != value:
            raise _safe_http_error(404, "not found")
        return value

    def _canonical_uuid(value: str) -> str:
        return _canonical_request_id(value)

    def _commercial_entitlements_for_user(user_id: str) -> tuple[dict[str, Any], dict[str, Any]]:
        account_plan = _resolved_account_plan_for_user(user_id)
        entitlements = account_plan.get("entitlements")
        if not isinstance(entitlements, dict):
            raise _safe_http_error(503, "commercial catalog unavailable", retry_after=30)
        return account_plan, entitlements

    def _require_boolean_entitlement(user_id: str, entitlement_key: str, detail: str) -> dict[str, Any]:
        account_plan, entitlements = _commercial_entitlements_for_user(user_id)
        if not bool(entitlements.get(entitlement_key)):
            raise _safe_http_error(403, detail)
        return account_plan

    def _history_cutoff(entitlements: dict[str, Any]) -> datetime:
        days = _safe_int(entitlements.get("conversations_history_days"))
        return datetime.now(timezone.utc) - timedelta(days=max(0, days))

    def _consume_demo_history_quota(
        request: Request,
        *,
        principal: SupabasePrincipal,
        mutation: bool,
    ) -> None:
        if not config.is_demo:
            return
        _verified, session = _demo_principal_from_request(
            request,
            cookie_value=request.cookies.get(config.session_cookie_name),
        )
        if not hmac.compare_digest(_verified.user_id, principal.user_id):
            raise _safe_http_error(401, "demo identity changed")
        suffix = "mutation" if mutation else "read"
        owner_limit = (
            config.demo_history_mutation_rpm
            if mutation
            else config.demo_history_read_rpm
        )
        network_limit = (
            config.demo_network_history_mutation_rpm
            if mutation
            else config.demo_network_history_read_rpm
        )
        try:
            quota = state.store.consume_quota_layers(
                layers=(
                    (f"demo:history:{suffix}:owner", principal.user_id, 60, owner_limit),
                    (
                        f"demo:history:{suffix}:network",
                        str(session["abuse_key"]),
                        60,
                        network_limit,
                    ),
                )
            )
        except StorageError:
            raise _safe_http_error(503, "history admission unavailable", retry_after=5)
        if not quota.allowed:
            raise _safe_http_error(
                429,
                "history rate limited",
                retry_after=quota.retry_after_seconds,
            )

    def _checkout_price_snapshot(
        *,
        user_id: str,
        target_plan_code: str,
        billing_interval: str,
        promotion_id: str | None,
    ) -> tuple[dict[str, Any], str | None]:
        try:
            price = state.commercial_catalog.current_public_price(
                plan_code=target_plan_code,
                billing_interval=billing_interval,
            )
        except CommercialCatalogError as exc:
            reason = str(exc)
            if reason == "unsupported_billing_interval":
                raise _safe_http_error(400, "unsupported_billing_interval")
            if reason == "plan_not_supported":
                raise _safe_http_error(404, "plan_not_supported")
            raise _safe_http_error(503, "commercial catalog unavailable", retry_after=30)

        price_before = int(price.get("amount_minor") or 0)
        snapshot: dict[str, Any] = {
            "price_before": {
                "amount_minor": price_before,
                "currency": str(price.get("currency") or ""),
                "billing_interval": billing_interval,
            },
            "discount": {"amount_minor": 0},
            "price_after": {
                "amount_minor": price_before,
                "currency": str(price.get("currency") or ""),
                "billing_interval": billing_interval,
            },
            "promotion": None,
        }
        if not promotion_id:
            return snapshot, None

        result = validate_promotion_id(
            store=state.store,
            catalog=state.commercial_catalog,
            user_id=user_id,
            promotion_id=promotion_id,
            target_plan_code=target_plan_code,
            billing_interval=billing_interval,
        )
        if not result.get("valid"):
            reason = str(result.get("reason") or "not_eligible")
            detail = "promotion_expired" if reason == "expired" else f"promotion_{reason}"
            raise _safe_http_error(409, detail)
        safe_promotion_id = str(result.get("promotion_id") or promotion_id)
        snapshot = {
            "price_before": {
                "amount_minor": int((result.get("price_before") or {}).get("amount_minor") or price_before),
                "currency": str(price.get("currency") or ""),
                "billing_interval": billing_interval,
            },
            "discount": {
                "amount_minor": int((result.get("discount") or {}).get("amount_minor") or 0),
            },
            "price_after": {
                "amount_minor": int((result.get("price_after") or {}).get("amount_minor") or price_before),
                "currency": str(price.get("currency") or ""),
                "billing_interval": billing_interval,
            },
            "promotion": {
                "promotion_id": safe_promotion_id,
                "display_label": result.get("display_label"),
                "expires_at": result.get("expires_at"),
            },
        }
        return snapshot, safe_promotion_id

    def _row_datetime(row: dict[str, Any], *keys: str) -> datetime | None:
        for key in keys:
            value = row.get(key)
            if not value:
                continue
            if isinstance(value, datetime):
                return value.astimezone(timezone.utc)
            if isinstance(value, str):
                try:
                    return datetime.fromisoformat(value.replace("Z", "+00:00")).astimezone(timezone.utc)
                except ValueError:
                    continue
        return None

    def _within_history_window(row: dict[str, Any], cutoff: datetime, *keys: str) -> bool:
        timestamp = _row_datetime(row, *keys)
        return timestamp is None or timestamp >= cutoff

    def _validate_feedback_payload(payload: Any) -> tuple[str, str, list[str]]:
        if not isinstance(payload, dict) or set(payload) != {"request_id", "rating", "categories"}:
            raise _safe_http_error(422, "invalid feedback")
        request_id_value = payload.get("request_id")
        rating = payload.get("rating")
        categories = payload.get("categories")
        if not isinstance(request_id_value, str):
            raise _safe_http_error(404, "not found")
        request_id = _canonical_request_id(request_id_value)
        if rating not in {"like", "dislike"}:
            raise _safe_http_error(422, "invalid feedback")
        if not isinstance(categories, list) or len(categories) > 6:
            raise _safe_http_error(422, "invalid feedback")
        if (
            any(not isinstance(item, str) for item in categories)
            or any(item not in FEEDBACK_CATEGORIES for item in categories)
            or len(set(categories)) != len(categories)
        ):
            raise _safe_http_error(422, "invalid feedback")
        return request_id, str(rating), list(categories)

    def _validate_product_feedback_payload(payload: Any) -> tuple[str | None, str | None, str, list[str], str | None]:
        allowed = {"message_id", "request_id", "rating", "categories", "comment"}
        if not isinstance(payload, dict) or set(payload) - allowed:
            raise _safe_http_error(422, "invalid feedback")
        message_id_value = payload.get("message_id")
        request_id_value = payload.get("request_id")
        message_id = None
        request_id = None
        if message_id_value is not None:
            if not isinstance(message_id_value, str):
                raise _safe_http_error(404, "not found")
            message_id = _canonical_uuid(message_id_value)
        if request_id_value is not None:
            if not isinstance(request_id_value, str):
                raise _safe_http_error(404, "not found")
            request_id = _canonical_request_id(request_id_value)
        if not message_id and not request_id:
            raise _safe_http_error(422, "invalid feedback")
        rating = payload.get("rating")
        if rating not in {"like", "dislike"}:
            raise _safe_http_error(422, "invalid feedback")
        categories = payload.get("categories") or []
        if not isinstance(categories, list) or len(categories) > 6:
            raise _safe_http_error(422, "invalid feedback")
        if (
            any(not isinstance(item, str) for item in categories)
            or any(item not in FEEDBACK_CATEGORIES for item in categories)
            or len(set(categories)) != len(categories)
        ):
            raise _safe_http_error(422, "invalid feedback")
        comment_value = payload.get("comment")
        comment = None
        if comment_value is not None:
            if not isinstance(comment_value, str) or len(comment_value) > 1000:
                raise _safe_http_error(422, "invalid feedback")
            comment = comment_value.strip() or None
        return message_id, request_id, str(rating), list(categories), comment

    @app.get("/health/live")
    async def health_live() -> dict[str, bool]:
        return {"ok": True}

    @app.get("/health/ready")
    async def health_ready() -> dict[str, Any]:
        runtime_health = state.runtime.health() if state.runtime else {"ready": False}
        return {
            "ok": bool(runtime_health.get("ready")),
            "warmed": bool(runtime_health.get("ready")),
            "runtime": runtime_health,
            "rf15": _rf15_readiness_summary(config),
        }

    @app.get("/v1/citations/{citation_id}")
    async def citation_detail_endpoint(request: Request, citation_id: str) -> dict[str, Any]:
        _require_api(request)
        try:
            detail = state.citation_resolver.resolve(citation_id)
        except MalformedCitationId:
            raise _safe_http_error(400, "invalid citation id")
        except CitationResolutionError:
            raise _safe_http_error(503, "citation corpus unavailable", retry_after=30)
        if detail is None:
            raise _safe_http_error(404, "citation not found")
        return detail.as_dict()

    @app.post("/v1/citations/resolve")
    async def citation_batch_endpoint(request: Request) -> dict[str, Any]:
        _require_api(request)
        payload = await request.json()
        if not isinstance(payload, dict) or set(payload) != {"citation_ids"}:
            raise _safe_http_error(422, "invalid citation request")
        citation_ids = payload.get("citation_ids")
        if not isinstance(citation_ids, list) or len(citation_ids) > 50:
            raise _safe_http_error(422, "invalid citation request")
        if any(not isinstance(item, str) for item in citation_ids):
            raise _safe_http_error(400, "invalid citation id")
        try:
            details, missing = state.citation_resolver.resolve_many(citation_ids)
        except MalformedCitationId:
            raise _safe_http_error(400, "invalid citation id")
        except CitationResolutionError:
            raise _safe_http_error(503, "citation corpus unavailable", retry_after=30)
        return {
            "citations": [detail.as_dict() for detail in details],
            "missing": missing,
            "corpus_version": state.citation_resolver.corpus_version,
        }

    @app.get("/v1/plans")
    async def plan_catalog_endpoint(request: Request, response: Response) -> dict[str, Any]:
        _require_api(request)
        try:
            state.commercial_counters["plan_catalog_fetch"] += 1
            payload = state.commercial_catalog.public_catalog()
            response.headers["Cache-Control"] = f"public, max-age={int(payload['cache']['max_age_seconds'])}"
            return payload
        except CommercialCatalogError:
            raise _safe_http_error(503, "commercial catalog unavailable", retry_after=30)

    def _resolved_account_plan_for_user(user_id: str | None) -> dict[str, Any]:
        try:
            if not user_id:
                return state.commercial_catalog.account_plan(plan_code="free", status="active")
            subscriptions = state.store.current_user_subscriptions(user_id=user_id)
            if len(subscriptions) > 1:
                raise _safe_http_error(409, "subscription_conflict")
            subscription = subscriptions[0] if subscriptions else None
            return state.commercial_catalog.account_plan(
                plan_code=str((subscription or {}).get("plan_code") or "free"),
                status=str((subscription or {}).get("status") or "active"),
                current_period_end=(subscription or {}).get("current_period_end"),
            )
        except CommercialCatalogError:
            raise _safe_http_error(503, "commercial catalog unavailable", retry_after=30)

    if config.dry_run_auth:
        @app.post("/api/chat", deprecated=True)
        async def legacy_chat(request: Request) -> JSONResponse:
            _require_api(request)
            payload = await request.json()
            if state.runtime is None:
                raise _safe_http_error(503, "runtime unavailable")
            result = state.runtime.answer(payload)
            status = 200 if result.get("ok") else 400
            if (result.get("error") or {}).get("class") in {"rate_limit", "quota_exceeded", "all_keys_exhausted"}:
                status = 503
            return JSONResponse(result, status_code=status)

        @app.get("/api/chat/stream", deprecated=True)
        async def legacy_chat_stream(request: Request, query: str) -> StreamingResponse:
            _require_api(request)

            async def events():
                if state.runtime is None:
                    yield "event: error\ndata: {\"ok\":false}\n\n"
                    return
                result = state.runtime.answer({"query": query})
                event = "answer" if result.get("ok") else "error"
                yield f"event: {event}\ndata: " + json.dumps(result, ensure_ascii=False, sort_keys=True) + "\n\n"

            return StreamingResponse(events(), media_type="text/event-stream")

    @app.post("/v1/session")
    async def create_session_endpoint(request: Request, response: Response, origin: str | None = Header(default=None)):
        _require_api(request)
        try:
            require_exact_origin(config, origin)
        except AuthError:
            raise _safe_http_error(403, "forbidden")
        identity = None
        if config.is_demo:
            if state.demo_identity is None:
                raise _safe_http_error(503, "demo identity unavailable", retry_after=5)
            try:
                identity = state.demo_identity.resolve(
                    peer_host=request.client.host if request.client else None,
                    cf_connecting_ip=request.headers.get("cf-connecting-ip"),
                    device_cookie=request.cookies.get(config.demo_device_cookie_name),
                )
            except DemoIdentityError:
                raise _safe_http_error(403, "trusted client identity required")
            try:
                session_attempt = state.store.consume_quota_layers(
                    layers=(
                        (
                            "demo:session_attempt",
                            identity.abuse_key,
                            300,
                            config.demo_session_attempts_per_5m,
                        ),
                    )
                )
            except StorageError:
                raise _safe_http_error(503, "session admission unavailable", retry_after=5)
            if not session_attempt.allowed:
                raise _safe_http_error(
                    429,
                    "session rate limited",
                    retry_after=session_attempt.retry_after_seconds,
                )
        payload = await request.json()
        if payload.get("action") != "chat_session":
            raise _safe_http_error(400, "invalid action")
        try:
            await state.turnstile.verify(
                token=str(payload.get("turnstile_token") or ""),
                expected_action="chat_session",
                expected_hostname=config.public_host,
                remote_ip=None
                if config.is_demo
                else trusted_cloudflare_client_ip(
                    peer_host=request.client.host if request.client else None,
                    header_value=request.headers.get("cf-connecting-ip"),
                ),
            )
        except AuthUnavailable:
            raise _safe_http_error(503, "verification unavailable", retry_after=5)
        except AuthError:
            raise _safe_http_error(403, "turnstile rejected")
        bundle = state.session_signer.issue(lifetime_seconds=config.session_lifetime_seconds)
        state.store.create_session(
            session_hash=bundle.session_hash,
            csrf_hash=bundle.csrf_hash,
            expires_at=bundle.expires_at,
            owner_hash=identity.owner_hash if identity else None,
            abuse_key=identity.abuse_key if identity else None,
        )
        response.set_cookie(
            config.session_cookie_name,
            bundle.cookie_value,
            max_age=config.session_lifetime_seconds,
            secure=True,
            httponly=True,
            samesite="lax",
            path="/",
        )
        if identity is not None:
            response.set_cookie(
                config.demo_device_cookie_name,
                identity.device_cookie_value,
                max_age=config.demo_device_cookie_lifetime_seconds,
                secure=True,
                httponly=True,
                samesite="lax",
                path="/",
            )
        return {"csrf_token": bundle.csrf_token, "expires_at": bundle.expires_at}

    @app.post("/v1/ask")
    async def ask_endpoint(
        request: Request,
        response: Response,
        origin: str | None = Header(default=None),
        authorization: str | None = Header(default=None),
        x_csrf_token: str | None = Header(default=None),
        session_cookie: str | None = Cookie(default=None, alias=config.session_cookie_name),
    ):
        _require_api(request)
        payload = await request.json()
        if any(name in payload for name in RF15_INTERNAL_PAYLOAD_KEYS):
            raise _safe_http_error(422, "invalid ask")
        principal: SupabasePrincipal | None = None
        session: dict[str, Any]
        issued_session_cookie: str | None = None

        def _with_issued_session_cookie(api_response: JSONResponse) -> JSONResponse:
            if issued_session_cookie is not None:
                api_response.set_cookie(
                    config.session_cookie_name,
                    issued_session_cookie,
                    max_age=config.session_lifetime_seconds,
                    secure=True,
                    httponly=True,
                    samesite="lax",
                    path="/",
                )
            return api_response

        if config.history_enabled:
            if state.chat_history is None or state.content_cipher is None:
                raise _safe_http_error(503, "history unavailable")
            if config.is_demo:
                session = _state_change_session(
                    origin=origin,
                    csrf_token=x_csrf_token,
                    cookie_value=session_cookie,
                )
                principal, session = _demo_principal_from_request(
                    request,
                    cookie_value=session_cookie,
                    session=session,
                )
            else:
                if state.user_auth is None:
                    raise _safe_http_error(503, "history unavailable")
                try:
                    principal = await state.user_auth.verify(authorization)
                except AuthError:
                    raise _safe_http_error(401, "authentication required")
                try:
                    require_exact_origin(config, origin)
                except AuthError:
                    raise _safe_http_error(403, "forbidden")
                try:
                    session = _session_from_cookie(session_cookie)
                except HTTPException:
                    bundle = state.session_signer.issue(lifetime_seconds=config.session_lifetime_seconds)
                    state.store.create_session(
                        session_hash=bundle.session_hash,
                        csrf_hash=bundle.csrf_hash,
                        expires_at=bundle.expires_at,
                    )
                    issued_session_cookie = bundle.cookie_value
                    session = state.store.get_session(bundle.session_hash)
                    if not session:
                        raise _safe_http_error(503, "session unavailable")
            if any(name in payload for name in ("user_id", "model_id", "task_role")):
                raise _safe_http_error(422, "invalid ask")
        else:
            session = _state_change_session(
                origin=origin,
                csrf_token=x_csrf_token,
                cookie_value=session_cookie,
            )
        message = str(payload.get("message") or payload.get("query") or "")
        client_tags = _validate_client_tags(payload)
        raw_context = payload.get("context") or []
        if not message.strip():
            raise _safe_http_error(400, "message required")
        context: list[dict[str, Any]] = []
        if config.history_enabled:
            if raw_context not in (None, []) and raw_context != []:
                raise _safe_http_error(422, "client context disabled")
        else:
            context = raw_context
            if not isinstance(context, list) or len(context) > config.max_context_messages:
                raise _safe_http_error(400, "invalid context")
            if sum(len(str(item.get("content") or "")) for item in context if isinstance(item, dict)) > config.max_context_chars:
                raise _safe_http_error(400, "context too large")
            if any(not isinstance(item, dict) or item.get("role") not in {"user", "assistant"} for item in context):
                raise _safe_http_error(400, "invalid context role")
        session_hash = str(session["session_hash"])
        request_id = str(uuid.uuid4())
        idempotency_key = str(payload.get("idempotency_key") or "")
        if config.history_enabled and (not idempotency_key or len(idempotency_key) > 128):
            raise _safe_http_error(422, "invalid idempotency key")
        idempotency_hash = sha256_text(idempotency_key or request_id)
        try:
            request_id, created = state.store.claim_request_for_active_session(
                session_hash=session_hash,
                idempotency_hash=idempotency_hash,
                request_id=request_id,
            )
        except SessionInactive:
            raise _safe_http_error(401, "invalid session")
        if not created:
            existing = state.store.get_request_status(request_id)
            if existing and existing["status"] == "rejected":
                error_class = str(existing.get("error_class") or "")
                retry_after = int(
                    ((existing.get("result") or {}).get("error") or {}).get("retry_after") or 1
                )
                detail = "queue full" if error_class == "queue_full" else "rate limited"
                raise _safe_http_error(429, detail, retry_after=retry_after)
            if existing and existing["status"] == "clarification_pending":
                return _with_issued_session_cookie(JSONResponse(existing.get("result") or {}, status_code=200))
            snapshot = _request_snapshot(existing, include_result=False) if existing else {
                "request_id": request_id,
                "status": "accepted",
                "stage": "accepted",
                "queue": {
                    "position": None,
                    "estimated_wait_seconds": None,
                },
            }
            return _with_issued_session_cookie(JSONResponse(
                {
                    **snapshot,
                    "request_id": request_id,
                    "event_url": f"/v1/requests/{request_id}/events",
                    "conversation_id": payload.get("conversation_id"),
                },
                status_code=202,
            ))
        conversation_id: str | None = None
        active_clarification_to_complete: str | None = None
        rf15_resume: dict[str, str] = {}
        rf15_decision: RF15DecisionContext | None = None
        if principal is not None and state.chat_history is not None and state.content_cipher is not None:
            raw_conversation_id = payload.get("conversation_id")
            create_conversation = raw_conversation_id in (None, "")
            try:
                if create_conversation:
                    new_chat_quota = state.store.consume_quota_layers(
                        layers=(
                            (
                                "user:new_conversation",
                                sha256_text(principal.user_id),
                                60,
                                config.new_conversations_per_minute,
                            ),
                        )
                    )
                    if not new_chat_quota.allowed:
                        state.store.transition_request(
                            request_id=request_id,
                            from_statuses=("accepted",),
                            to_status="rejected",
                            error_class="new_conversation_rate_limited",
                        )
                        raise _safe_http_error(
                            429,
                            "new conversation rate limited",
                            retry_after=new_chat_quota.retry_after_seconds,
                        )
                conversation_id = (
                    str(uuid.uuid4())
                    if create_conversation
                    else _canonical_uuid(str(raw_conversation_id))
                )
                message_id = str(uuid.uuid4())
                aad = f"{principal.user_id}:{conversation_id}:{message_id}:user"
                product_claim = await state.chat_history.begin_ask(
                    user_id=principal.user_id,
                    conversation_id=conversation_id,
                    create_conversation=create_conversation,
                    message=FirstMessage(
                        idempotency_key=idempotency_key,
                        request_id=request_id,
                        message_id=message_id,
                        content_ciphertext=state.content_cipher.encrypt(message, aad=aad),
                        content_key_version=state.content_cipher.key_version,
                        title=message.strip()[:160] if create_conversation else None,
                        content_expires_at=_content_expiry(config),
                    ),
                )
                conversation_id = str(product_claim["conversation_id"])
                context = await _server_owned_recent_context(
                    chat_history=state.chat_history,
                    memory_repository=state.memory_repository,
                    content_cipher=state.content_cipher,
                    user_id=principal.user_id,
                    conversation_id=conversation_id,
                    exclude_message_id=str(product_claim.get("message_id") or message_id),
                    runtime=state.runtime,
                    context_enabled=config.memory_context_enabled,
                    rebuild_enabled=config.memory_rebuild_enabled,
                    memory_counters=state.memory_counters,
                )
                claimed_request_id = str(product_claim.get("request_id") or request_id)
                if claimed_request_id != request_id:
                    state.store.transition_request(
                        request_id=request_id,
                        from_statuses=("accepted",),
                        to_status="cancelled",
                        error_class="duplicate_user_idempotency",
                    )
                    return _with_issued_session_cookie(JSONResponse(
                        {
                            "request_id": claimed_request_id,
                            "event_url": f"/v1/requests/{claimed_request_id}/events",
                            "conversation_id": conversation_id,
                            "status": "accepted",
                            "stage": "accepted",
                            "queue": {
                                "position": None,
                                "estimated_wait_seconds": None,
                            },
                        },
                        status_code=202,
                    ))
                message_id = str(product_claim.get("message_id") or message_id)
                if (
                    config.clarification_enabled
                    and state.clarification_catalog is not None
                    and state.clarification_repository is not None
                ):
                    clarification_action = str(payload.get("clarification_action") or "").casefold()
                    clarification_id = str(payload.get("clarification_id") or "")
                    if clarification_action == "cancel" and clarification_id:
                        await state.clarification_repository.cancel_pending(
                            user_id=principal.user_id,
                            conversation_id=conversation_id,
                            clarification_id=clarification_id,
                        )
                        state.clarification_counters["clarification_cancelled"] += 1
                        result = {
                            "request_id": request_id,
                            "conversation_id": conversation_id,
                            "status": "clarification_cancelled",
                        }
                        state.store.transition_request(
                            request_id=request_id,
                            from_statuses=("accepted",),
                            to_status="cancelled",
                            result=result,
                            error_class="clarification_cancelled",
                        )
                        return _with_issued_session_cookie(JSONResponse(result, status_code=200))
                    active_record = await state.clarification_repository.get_active_pending(
                        user_id=principal.user_id,
                        conversation_id=conversation_id,
                    )
                    if active_record is not None:
                        if clarification_id and clarification_id != active_record.clarification_id:
                            raise _safe_http_error(409, "clarification mismatch")
                        collected_slots = _decrypt_clarification_slots(
                            content_cipher=state.content_cipher,
                            user_id=principal.user_id,
                            conversation_id=conversation_id,
                            record=active_record,
                        )
                        pending = PendingClarification(
                            clarification_id=active_record.clarification_id,
                            intent=active_record.intent,
                            current_slot=active_record.current_slot,
                            round_count=active_record.round_count,
                            collected_slots=collected_slots,
                            version=active_record.version,
                        )
                        decision = evaluate_clarification(
                            catalog=state.clarification_catalog,
                            message=message,
                            message_id=message_id,
                            pending=pending,
                            action=clarification_action or None,
                            max_rounds=config.clarification_max_rounds,
                        )
                        if decision.type == ClarificationDecisionType.CANCELLED:
                            await state.clarification_repository.cancel_pending(
                                user_id=principal.user_id,
                                conversation_id=conversation_id,
                                clarification_id=active_record.clarification_id,
                            )
                            state.clarification_counters["clarification_cancelled"] += 1
                            result = {
                                "request_id": request_id,
                                "conversation_id": conversation_id,
                                "status": "clarification_cancelled",
                            }
                            state.store.transition_request(
                                request_id=request_id,
                                from_statuses=("accepted",),
                                to_status="cancelled",
                                result=result,
                                error_class="clarification_cancelled",
                            )
                            return _with_issued_session_cookie(JSONResponse(result, status_code=200))
                        if decision.type == ClarificationDecisionType.READY:
                            pending_breaker_open, pending_breaker_retry = (
                                state.store.provider_breaker_status()
                            )
                            if pending_breaker_open:
                                state.overload_counters["provider_breaker_open"] += 1
                                state.store.transition_request(
                                    request_id=request_id,
                                    from_statuses=("accepted",),
                                    to_status="rejected",
                                    error_class="provider_breaker_open",
                                )
                                raise _safe_http_error(
                                    503,
                                    "provider unavailable",
                                    retry_after=pending_breaker_retry,
                                )
                        rf15_ready = (
                            decision.type == ClarificationDecisionType.READY
                            and decision.intent == RF15_PENDING_INTENT
                        )
                        missing_slots = (
                            ()
                            if rf15_ready
                            else _missing_slots_for_decision(
                                catalog=state.clarification_catalog,
                                intent=decision.intent,
                                slots=decision.slots,
                            )
                        )
                        updated = await state.clarification_repository.update_pending(
                            user_id=principal.user_id,
                            conversation_id=conversation_id,
                            clarification_id=active_record.clarification_id,
                            expected_version=active_record.version,
                            collected_slots_ciphertext=_encrypt_clarification_slots(
                                content_cipher=state.content_cipher,
                                user_id=principal.user_id,
                                conversation_id=conversation_id,
                                clarification_id=active_record.clarification_id,
                                slots=_clarification_slots_for_storage(
                                    decision_slots=decision.slots,
                                    existing_slots=collected_slots,
                                ),
                            ),
                            collected_slots_key_version=state.content_cipher.key_version,
                            missing_slots=missing_slots,
                            current_slot=None if rf15_ready else decision.missing_slot,
                            round_count=decision.round_count,
                        )
                        state.clarification_counters["clarification_answered"] += 1
                        if "unknown" in decision.slots.values():
                            state.clarification_counters["unknown_slot_selected"] += 1
                        if decision.reason_code == "max_rounds_conditional":
                            state.clarification_counters["clarification_max_rounds"] += 1
                        if decision.type == ClarificationDecisionType.NEEDS_CLARIFICATION:
                            payload_result = _clarification_response_payload(
                                request_id=request_id,
                                conversation_id=conversation_id,
                                clarification_id=updated.clarification_id,
                                decision=decision,
                            )
                            state.store.transition_request(
                                request_id=request_id,
                                from_statuses=("accepted",),
                                to_status="clarification_pending",
                                result=payload_result,
                            )
                            return _with_issued_session_cookie(JSONResponse(payload_result, status_code=200))
                        message = decision.resolved_query or message
                        if decision.intent == RF15_PENDING_INTENT:
                            rf15_resume = {
                                "case_id": str(decision.slots.get("__rf15_resume_case_id") or ""),
                                "issue_id": str(decision.slots.get("__rf15_resume_issue_id") or ""),
                            }
                        active_clarification_to_complete = active_record.clarification_id
                        state.clarification_counters["intake_state_resolved"] += 1
                    else:
                        # RF15 may safely branch a reviewed scenario instead of
                        # BE-15 asking for vehicle type.  Blocking RF15 cases
                        # still use the existing durable BE-15 decision below.
                        if str(
                            getattr(config.rf15_mode, "value", config.rf15_mode)
                        ) in {
                            RF15RolloutMode.CANARY.value,
                            RF15RolloutMode.SERVE.value,
                        }:
                            rf15_decision = _build_rf15_decision_context(
                                config=config,
                                store=state.store,
                                message=message,
                                principal=principal,
                                session=session,
                                session_hash=session_hash,
                            )
                        rf15_candidate_selected = bool(
                            rf15_decision is not None
                            and rf15_decision.serve_candidate
                        )
                        rf15_flags = RF15Flags.from_env()
                        rf15 = (
                            plan_situation(message)
                            if rf15_candidate_selected
                            else None
                        )
                        rf15_multi = (
                            build_legal_answer_plan(
                                message,
                                assisted_vehicle_type=extract_situation(message).vehicle_type,
                            )
                            if rf15_candidate_selected
                            else None
                        )
                        rf15_multi_requires_runtime_policy = bool(
                            rf15_multi is not None
                            and rf15_multi.decision == "branch_cases"
                            and len(rf15_multi.issues) > 1
                        )
                        rf15_slot_assist_queued = bool(
                            rf15_candidate_selected
                            and rf15_flags.llm_slot_assistant_enabled
                            and not rf15_flags.llm_slot_assistant_shadow
                            and not rf15_flags.llm_slot_assistant_kill_switch
                            and needs_situation_assist(message, extract_situation(message))
                        )
                        decision = (
                            ClarificationDecision(
                                type=ClarificationDecisionType.READY,
                                reason_code="rf15_slot_assist_queued" if rf15_slot_assist_queued else "rf15_branch_approved",
                            )
                            if rf15_slot_assist_queued
                            or rf15_multi_requires_runtime_policy
                            or (rf15 is not None and rf15.action == "branch_scenarios")
                            else evaluate_clarification(
                                catalog=state.clarification_catalog,
                                message=message,
                                message_id=message_id,
                                max_rounds=config.clarification_max_rounds,
                            )
                        )
                        if decision.type == ClarificationDecisionType.NEEDS_CLARIFICATION:
                            new_clarification_id = str(uuid.uuid4())
                            missing_slots = _missing_slots_for_decision(
                                catalog=state.clarification_catalog,
                                intent=decision.intent,
                                slots=decision.slots,
                            )
                            pending = await state.clarification_repository.create_pending(
                                clarification_id=new_clarification_id,
                                user_id=principal.user_id,
                                conversation_id=conversation_id,
                                original_message_id=message_id,
                                intent=decision.intent or "unknown",
                                intent_catalog_version=decision.catalog_version,
                                collected_slots_ciphertext=_encrypt_clarification_slots(
                                    content_cipher=state.content_cipher,
                                    user_id=principal.user_id,
                                    conversation_id=conversation_id,
                                    clarification_id=new_clarification_id,
                                    slots=_clarification_slots_for_storage(
                                        decision_slots=decision.slots,
                                        original_message=message,
                                    ),
                                ),
                                collected_slots_key_version=state.content_cipher.key_version,
                                missing_slots=missing_slots,
                                current_slot=decision.missing_slot or "",
                                round_count=decision.round_count,
                                expires_in_seconds=config.clarification_ttl_seconds,
                            )
                            state.clarification_counters["clarification_started"] += 1
                            payload_result = _clarification_response_payload(
                                request_id=request_id,
                                conversation_id=conversation_id,
                                clarification_id=pending.clarification_id,
                                decision=decision,
                            )
                            state.store.transition_request(
                                request_id=request_id,
                                from_statuses=("accepted",),
                                to_status="clarification_pending",
                                result=payload_result,
                            )
                            return _with_issued_session_cookie(JSONResponse(payload_result, status_code=200))
                        if decision.type == ClarificationDecisionType.READY and decision.resolved_query:
                            message = decision.resolved_query
                            state.clarification_counters["intake_rule_resolved"] += 1
            except HTTPException:
                raise
            except ValueError:
                raise _safe_http_error(404, "conversation not found")
            except StorageError as exc:
                if config.is_demo and str(exc) == "conversation not found":
                    raise _safe_http_error(404, "conversation not found")
                state.store.transition_request(
                    request_id=request_id,
                    from_statuses=("accepted",),
                    to_status="failed",
                    result={
                        "ok": False,
                        "error": {"class": "history_unavailable"},
                    },
                    error_class="history_unavailable",
                )
                print(
                    json.dumps(
                        {
                            "event": "history_begin_ask_failed",
                            "request_id": request_id,
                            "exception": type(exc).__name__,
                            "supabase_status": getattr(exc, "status_code", None),
                            "supabase_code": getattr(exc, "error_code", None),
                            "supabase_detail": getattr(exc, "detail", None),
                        },
                        ensure_ascii=False,
                    ),
                    file=sys.stderr,
                )
                raise _safe_http_error(503, "history unavailable", retry_after=5)
            except Exception as exc:
                state.store.transition_request(
                    request_id=request_id,
                    from_statuses=("accepted",),
                    to_status="failed",
                    result={
                        "ok": False,
                        "error": {"class": "history_unavailable"},
                    },
                    error_class="history_unavailable",
                )
                print(
                    json.dumps(
                        {
                            "event": "history_begin_ask_failed",
                            "request_id": request_id,
                            "exception": type(exc).__name__,
                            "supabase_status": getattr(exc, "status_code", None),
                            "supabase_code": getattr(exc, "error_code", None),
                            "supabase_detail": getattr(exc, "error_detail", None),
                        },
                        ensure_ascii=False,
                    ),
                    file=sys.stderr,
                    flush=True,
                )
                raise _safe_http_error(503, "history unavailable", retry_after=5)
        if config.is_demo:
            account_plan = {
                "current_plan_code": "public_demo",
                "entitlements": {"questions_per_day": config.global_daily_limit, "priority_queue": False},
            }
        else:
            try:
                account_plan = _resolved_account_plan_for_user(principal.user_id if principal else None)
            except HTTPException as exc:
                state.store.transition_request(
                    request_id=request_id,
                    from_statuses=("accepted",),
                    to_status="rejected",
                    result={
                        "ok": False,
                        "error": {"class": str(exc.detail or "entitlement_unavailable")},
                    },
                    error_class=str(exc.detail or "entitlement_unavailable"),
                )
                raise
        entitlements = account_plan["entitlements"]
        questions_per_day = int(entitlements["questions_per_day"])
        priority_queue = bool(entitlements["priority_queue"])
        plan_code = str(account_plan["current_plan_code"])
        user_quota_key = sha256_text(principal.user_id) if principal else session_hash
        project_key = f"project${sha256_text(config.model_id)[:16]}"
        if config.is_demo:
            quota_layers = (
                ("global:rpm", "all", 60, config.global_rpm),
                ("global:daily", "all", 86_400, config.global_daily_limit),
                ("project:rpm", project_key, 60, config.per_project_rpm),
                ("project:daily", project_key, 86_400, config.per_project_daily_limit),
                ("demo:owner:rpm", str(session["owner_hash"]), 60, config.demo_owner_rpm),
                ("demo:network:rpm", str(session["abuse_key"]), 60, config.demo_network_rpm),
            )
        else:
            identity_daily_layers = (
                (("user:questions_daily", user_quota_key, 86_400, questions_per_day),)
                if principal is not None
                else (
                    ("session:daily", session_hash, 86_400, config.session_daily_limit),
                    ("user:questions_daily", user_quota_key, 86_400, questions_per_day),
                )
            )
            quota_layers = (
                ("global:rpm", "all", 60, config.global_rpm),
                ("global:daily", "all", 86_400, config.global_daily_limit),
                ("project:rpm", project_key, 60, config.per_project_rpm),
                ("project:daily", project_key, 86_400, config.per_project_daily_limit),
                ("session:rpm", session_hash, 60, config.session_rpm),
                *identity_daily_layers,
            )
        try:
            quota = state.store.consume_quota_layers(layers=quota_layers)
        except StorageError:
            state.store.transition_request(
                request_id=request_id,
                from_statuses=("accepted",),
                to_status="rejected",
                result={"ok": False, "error": {"class": "quota_unavailable"}},
                error_class="quota_unavailable",
            )
            raise _safe_http_error(503, "quota unavailable", retry_after=5)
        if not quota.allowed:
            counter = {
                "global:rpm": "rejected_global_rpm",
                "global:daily": "rejected_global_daily",
                "project:rpm": "rejected_project_rpm",
                "project:daily": "rejected_project_daily",
                "session:rpm": "rejected_session_rpm",
                "session:daily": "rejected_session_daily",
                "user:questions_daily": "rejected_plan_daily",
                "demo:owner:rpm": "rejected_demo_owner_rpm",
                "demo:network:rpm": "rejected_demo_network_rpm",
                "quota_capacity": "rejected_quota_capacity",
            }.get(quota.scope, "rejected_unknown")
            state.overload_counters[counter] = state.overload_counters.get(counter, 0) + 1
            error_payload = {
                "class": "rate_limited",
                "scope": quota.scope,
                "retry_after": quota.retry_after_seconds,
            }
            if quota.scope == "user:questions_daily":
                error_payload["plan_code"] = plan_code
            state.store.transition_request(
                request_id=request_id,
                from_statuses=("accepted",),
                to_status="rejected",
                result={
                    "ok": False,
                    "error": error_payload,
                },
                error_class="rate_limited",
            )
            state.store.record_safe_audit(
                event_code="rate_limited",
                actor_hash=user_quota_key if quota.scope == "user:questions_daily" else session_hash,
                details={"scope": quota.scope},
            )
            raise _safe_http_error(429, "rate limited", retry_after=quota.retry_after_seconds)
        state.overload_counters["allowed"] += 1
        direct_route = ""
        direct_task_role = ""
        direct_reason_code = ""
        direct_answer = ""
        direct_policy = "allow"
        direct_provider = "local_rule"
        direct_gemini_meta: dict[str, Any] | None = None
        if _is_deterministic_smalltalk(message):
            direct_route = "smalltalk"
            direct_task_role = "smalltalk"
            direct_reason_code = "deterministic_greeting"
            direct_answer = _smalltalk_answer(applied_tags=client_tags)
        elif _is_payment_procedure_question(message, applied_tags=client_tags):
            direct_route = "procedure_guidance"
            direct_task_role = "procedure_guidance"
            direct_reason_code = "deterministic_payment_procedure"
            direct_answer = _procedure_payment_answer(applied_tags=client_tags)
        elif state.intake_agent is not None:
            decision = await asyncio.to_thread(
                state.intake_agent.classify,
                message=message,
                client_tags=tuple(client_tags),
                request_id=request_id,
            )
            if decision is not None:
                intake = decision.value
                client_tags = list(dict.fromkeys([*client_tags, *intake["tags"]]))[:MAX_CLIENT_TAGS]
                direct_route = str(intake["route"])
                direct_policy = str(intake["policy"])
                direct_reason_code = str(intake["reason_code"])
                direct_task_role = "chore" if decision.used_fallback else "chore_hard"
                direct_provider = "gemma"
                direct_gemini_meta = decision.meta
                safe_reply = str(intake.get("safe_reply") or "").strip()
                if direct_policy == "refuse":
                    direct_answer = safe_reply
                elif (
                    direct_route in {"smalltalk", "onboarding", "out_of_scope"}
                    and not bool(intake["needs_citation"])
                ):
                    direct_answer = safe_reply
        if direct_answer:
            result = _direct_intake_result(
                request_id=request_id,
                answer=direct_answer,
                applied_tags=client_tags,
                route=direct_route,
                reason_code=direct_reason_code,
                task_role=direct_task_role,
                policy=direct_policy,
                intake_provider=direct_provider,
                gemini_meta=direct_gemini_meta,
            )
            if principal is not None and conversation_id and state.chat_history is not None and state.content_cipher is not None:
                message_id = str(uuid.uuid4())
                aad = f"{principal.user_id}:{conversation_id}:{message_id}:assistant"
                try:
                    await state.chat_history.append_message(
                        user_id=principal.user_id,
                        conversation_id=conversation_id,
                        message_id=message_id,
                        request_id=request_id,
                        role="assistant",
                        content_ciphertext=state.content_cipher.encrypt(direct_answer, aad=aad),
                        content_key_version=state.content_cipher.key_version,
                        status="completed",
                        model_id="local-intake",
                        task_role=direct_task_role,
                        source_verdict="not_required",
                        citation_ids=[],
                        content_expires_at=_content_expiry(config),
                    )
                    result = {
                        **result,
                        "message_id": message_id,
                        "assistant_message_id": message_id,
                    }
                except Exception:
                    state.store.record_safe_audit(
                        event_code="history_write_degraded",
                        actor_hash=sha256_text(str(principal.user_id)),
                        details={"stage": f"{direct_task_role}_assistant"},
                    )
            state.store.transition_request(
                request_id=request_id,
                from_statuses=("accepted",),
                to_status="processing",
            )
            state.store.transition_request(
                request_id=request_id,
                from_statuses=("processing",),
                to_status="completed",
                result=result,
            )
            if state.analytics is not None and principal is not None and conversation_id:
                usage_projection = _interaction_usage_from_result(
                    request_id=request_id,
                    user_id=principal.user_id,
                    conversation_id=conversation_id,
                    status="completed",
                    result=result,
                )
                try:
                    await state.analytics.record_interaction_usage(usage_projection)
                except Exception:
                    retry_id, dropped = state.store.enqueue_product_reporting_retry(
                        kind="interaction_usage",
                        dedupe_key=request_id,
                        payload={
                            "request_id": request_id,
                            "user_id_hash": sha256_text(str(principal.user_id)),
                            "conversation_id": str(conversation_id),
                            "model_id": usage_projection.model_id,
                            "response_status": "completed",
                            "task_role": usage_projection.task_role,
                            "prompt_tokens": usage_projection.prompt_tokens,
                            "output_tokens": usage_projection.output_tokens,
                            "thought_tokens": usage_projection.thought_tokens,
                            "total_tokens": usage_projection.total_tokens,
                            "cached_tokens": usage_projection.cached_tokens,
                            "provider_attempts": usage_projection.provider_attempts,
                            "latency_ms": usage_projection.latency_ms,
                            "cache_hit": usage_projection.cache_hit,
                        },
                    )
                    state.store.record_safe_audit(
                        event_code="product_reporting_degraded",
                        actor_hash=sha256_text(str(principal.user_id)),
                        details={
                            "kind": "interaction_usage",
                            "queued": bool(retry_id),
                            "dropped": dropped,
                        },
                    )
            return _with_issued_session_cookie(JSONResponse(
                {
                    "request_id": request_id,
                    "event_url": f"/v1/requests/{request_id}/events",
                    "conversation_id": conversation_id,
                    "status": "completed",
                    "stage": "completed",
                    "queue": {
                        "position": None,
                        "estimated_wait_seconds": None,
                    },
                },
                status_code=202,
            ))
        if rf15_decision is None:
            rf15_decision = _build_rf15_decision_context(
                config=config,
                store=state.store,
                message=message,
                principal=principal,
                session=session,
                session_hash=session_hash,
            )
        breaker_open, breaker_retry = state.store.provider_breaker_status()
        if breaker_open:
            state.overload_counters["provider_breaker_open"] += 1
            state.store.transition_request(
                request_id=request_id,
                from_statuses=("accepted",),
                to_status="rejected",
                error_class="provider_breaker_open",
            )
            raise _safe_http_error(503, "provider unavailable", retry_after=breaker_retry)
        queue_priority = 0 if priority_queue else 100
        queue_position = state.queue.position_for_priority(queue_priority)
        estimated_wait_seconds = min(
            config.max_queue_wait_seconds,
            max(0, int(max(0, queue_position - 1))),
        )
        try:
            await state.queue.admit(
                QueuedRequest(
                    request_id=request_id,
                    session_hash=session_hash,
                    payload={
                        "message": message,
                        "context": context,
                        "client_tags": client_tags,
                        "user_id": principal.user_id if principal else None,
                        "conversation_id": conversation_id,
                        "message_id": message_id if principal is not None else None,
                        "rf15_resume": rf15_resume,
                        "rf15_decision": rf15_decision,
                    },
                    created_at=asyncio.get_event_loop().time(),
                    priority=queue_priority,
                )
            )
        except QueueFull:
            state.overload_counters["queue_full"] += 1
            retry_after = min(60, max(1, int(state.queue.estimated_wait_seconds()) + 1))
            state.store.transition_request(
                request_id=request_id,
                from_statuses=("accepted",),
                to_status="rejected",
                result={
                    "ok": False,
                    "error": {"class": "queue_full", "retry_after": retry_after},
                },
                error_class="queue_full",
            )
            raise _safe_http_error(429, "queue full", retry_after=retry_after)
        state.store.update_request_stage(
            request_id=request_id,
            from_statuses=("accepted",),
            stage="queued",
            queue_position=queue_position,
            estimated_wait_seconds=estimated_wait_seconds,
        )
        if (
            principal is not None
            and state.clarification_repository is not None
            and active_clarification_to_complete is not None
            and conversation_id is not None
        ):
            with suppress(Exception):
                await state.clarification_repository.complete_pending(
                    user_id=principal.user_id,
                    conversation_id=conversation_id,
                    clarification_id=active_clarification_to_complete,
                    final_request_id=request_id,
                )
                state.clarification_counters["clarification_completed"] += 1
                state.clarification_counters["resolved_query_admitted"] += 1
        return _with_issued_session_cookie(JSONResponse(
            {
                "request_id": request_id,
                "event_url": f"/v1/requests/{request_id}/events",
                "conversation_id": conversation_id,
                "status": "accepted",
                "stage": "queued",
                "queue": {
                    "position": queue_position,
                    "estimated_wait_seconds": estimated_wait_seconds,
                },
            },
            status_code=202,
        ))

    @app.delete("/v1/session", status_code=204)
    async def delete_session_endpoint(
        request: Request,
        origin: str | None = Header(default=None),
        x_csrf_token: str | None = Header(default=None),
        session_cookie: str | None = Cookie(default=None, alias=config.session_cookie_name),
    ) -> Response:
        _require_api(request)
        session = _state_change_session(
            origin=origin,
            csrf_token=x_csrf_token,
            cookie_value=session_cookie,
            allow_revoked=True,
        )
        session_hash = str(session["session_hash"])
        request_ids = state.store.revoke_session_and_cancel_requests(session_hash=session_hash)
        state.store.record_safe_audit(
            event_code="session_revoked",
            actor_hash=session_hash,
            details={"status": "revoked"},
        )
        for request_id in request_ids:
            state.queue.cancel(request_id)
        response = Response(status_code=204)
        response.delete_cookie(
            config.session_cookie_name,
            path="/",
            secure=True,
            httponly=True,
            samesite="lax",
        )
        return response

    @app.post("/v1/feedback", status_code=204)
    async def feedback_endpoint(
        request: Request,
        origin: str | None = Header(default=None),
        authorization: str | None = Header(default=None),
        x_csrf_token: str | None = Header(default=None),
        session_cookie: str | None = Cookie(default=None, alias=config.session_cookie_name),
    ) -> Response:
        _require_api(request)
        session = _state_change_session(
            origin=origin,
            csrf_token=x_csrf_token,
            cookie_value=session_cookie,
        )
        if config.is_demo:
            demo_principal, _session = _demo_principal_from_request(
                request,
                cookie_value=session_cookie,
                session=session,
            )
        payload = await request.json()
        if config.is_demo:
            _message_id, _request_id, rating, categories, _comment = _validate_product_feedback_payload(payload)
            state.store.record_safe_audit(
                event_code="feedback_recorded",
                actor_hash=demo_principal.user_id,
                details={
                    "rating": rating,
                    "category_count": len(categories),
                },
            )
            return Response(status_code=204)
        if config.history_enabled and state.analytics is not None and not config.is_demo:
            if state.user_auth is None or state.content_cipher is None:
                raise _safe_http_error(503, "feedback unavailable")
            try:
                principal = await state.user_auth.verify(authorization)
            except AuthError:
                raise _safe_http_error(401, "authentication required")
            message_id, request_id, rating, categories, comment = _validate_product_feedback_payload(payload)
            if comment and not message_id:
                raise _safe_http_error(422, "invalid feedback")
            comment_ciphertext = None
            if comment and message_id:
                comment_ciphertext = state.content_cipher.encrypt(
                    comment,
                    aad=f"{principal.user_id}:{message_id}:feedback",
                )
            feedback = FeedbackInput(
                user_id=principal.user_id,
                message_id=message_id,
                request_id=request_id,
                rating=rating,
                categories=tuple(categories),
                comment_ciphertext=comment_ciphertext,
                comment_key_version=state.content_cipher.key_version if comment_ciphertext else None,
                content_expires_at=_content_expiry(config) if comment_ciphertext else None,
            )
            try:
                if state.memory_repository is not None:
                    identity = _memory_identity(state.runtime)
                    await state.analytics.upsert_feedback_with_memory_lifecycle(
                        feedback,
                        conversation_id=None,
                        trigger_identity=sha256_text(
                            f"{principal.user_id}:{message_id or request_id}:{rating}"
                        )[:64],
                        target_corpus_fingerprint=identity.corpus_fingerprint,
                        target_verifier_version=identity.verifier_version,
                    )
                    if rating == "dislike":
                        state.memory_counters["rebuild_enqueued"] += 1
                else:
                    await state.analytics.upsert_feedback(feedback)
            except FeedbackAlreadySubmitted:
                raise _safe_http_error(409, "feedback_already_submitted")
            except ValueError:
                raise _safe_http_error(422, "invalid feedback")
            except Exception:
                with suppress(Exception):
                    retry_id, dropped = state.store.enqueue_product_reporting_retry(
                        kind="feedback",
                        dedupe_key=message_id or request_id or str(uuid.uuid4()),
                        payload={
                            **feedback.retry_payload(),
                            "user_id_hash": sha256_text(principal.user_id),
                        },
                    )
                    state.store.record_safe_audit(
                        event_code="product_reporting_degraded",
                        actor_hash=sha256_text(principal.user_id),
                        details={
                            "kind": "feedback",
                            "queued": bool(retry_id),
                            "dropped": dropped,
                        },
                    )
                raise _safe_http_error(503, "feedback unavailable", retry_after=5)
            state.store.record_safe_audit(
                event_code="feedback_recorded",
                actor_hash=sha256_text(principal.user_id),
                details={"rating": rating, "category_count": len(categories)},
            )
            return Response(status_code=204)

        request_id, rating, categories = _validate_feedback_payload(payload)
        session_hash = str(session["session_hash"])
        status = state.store.get_request_status(request_id)
        if not status or status["session_hash"] != session_hash:
            raise _safe_http_error(404, "not found")
        state.store.upsert_feedback(
            session_hash=session_hash,
            request_id=request_id,
            rating=rating,
            categories=categories,
            expires_at=time.time() + config.feedback_ttl_seconds,
        )
        state.store.record_safe_audit(
            event_code="feedback_recorded",
            actor_hash=session_hash,
            details={"rating": rating, "category_count": len(categories)},
        )
        return Response(status_code=204)

    @app.get("/v1/requests/{request_id}")
    async def request_status_endpoint(
        request: Request,
        request_id: str,
        session_cookie: str | None = Cookie(default=None, alias=config.session_cookie_name),
    ):
        _require_api(request)
        request_id = _canonical_request_id(request_id)
        session = _session_from_cookie(session_cookie)
        if config.is_demo:
            _demo_principal_from_request(request, cookie_value=session_cookie, session=session)
        status = state.store.get_request_status(request_id)
        if not status or status["session_hash"] != session["session_hash"]:
            raise _safe_http_error(404, "not found")
        return _request_snapshot(status)

    @app.get("/v1/requests/{request_id}/events")
    async def request_events_endpoint(
        request: Request,
        request_id: str,
        session_cookie: str | None = Cookie(default=None, alias=config.session_cookie_name),
    ):
        _require_api(request)
        request_id = _canonical_request_id(request_id)
        session = _session_from_cookie(session_cookie)
        if config.is_demo:
            _demo_principal_from_request(request, cookie_value=session_cookie, session=session)
        status = state.store.get_request_status(request_id)
        if not status or status["session_hash"] != session["session_hash"]:
            raise _safe_http_error(404, "not found")
        session_hash = str(session["session_hash"])
        active = state.sse_connections.get(session_hash, 0)
        if active >= config.sse_per_session:
            raise _safe_http_error(429, "too many streams", retry_after=1)
        network_key = str(session.get("abuse_key") or "")
        if config.is_demo:
            network_active = state.sse_network_connections.get(network_key, 0)
            if network_active >= config.demo_network_sse_concurrency:
                raise _safe_http_error(429, "too many network streams", retry_after=1)
            if state.sse_global_connections >= config.global_sse_concurrency:
                raise _safe_http_error(429, "too many global streams", retry_after=1)
            state.sse_network_connections[network_key] = network_active + 1
            state.sse_global_connections += 1
        state.sse_connections[session_hash] = active + 1
        released = False

        def release_stream_slot() -> None:
            nonlocal released
            if released:
                return
            released = True
            remaining = state.sse_connections.get(session_hash, 1) - 1
            if remaining > 0:
                state.sse_connections[session_hash] = remaining
            else:
                state.sse_connections.pop(session_hash, None)
            if config.is_demo:
                network_remaining = state.sse_network_connections.get(network_key, 1) - 1
                if network_remaining > 0:
                    state.sse_network_connections[network_key] = network_remaining
                else:
                    state.sse_network_connections.pop(network_key, None)
                state.sse_global_connections = max(0, state.sse_global_connections - 1)

        async def events():
            deadline = asyncio.get_running_loop().time() + config.sse_max_seconds
            last_fingerprint = ""
            last_heartbeat = asyncio.get_running_loop().time()
            terminal = {"completed", "refused", "failed", "expired", "cancelled", "rejected"}
            try:
                while asyncio.get_running_loop().time() < deadline:
                    if await request.is_disconnected():
                        return
                    current = state.store.get_request_status(request_id)
                    if not current or current["session_hash"] != session_hash:
                        return
                    current_status = str(current["status"])
                    current_stage = str(current.get("stage") or current_status)
                    fingerprint = f"{current_status}:{current_stage}:{current.get('updated_at')}"
                    if fingerprint != last_fingerprint:
                        body = _request_snapshot(current, include_result=False)
                        if current_status in terminal:
                            body["result"] = current.get("result") or {}
                        data = json.dumps(body, ensure_ascii=False, sort_keys=True)
                        encoded = f"event: status\ndata: {data}\n\n".encode("utf-8")
                        if len(encoded) > config.sse_event_max_bytes:
                            yield 'event: transport_error\ndata: {"error":"event_too_large"}\n\n'
                            return
                        yield encoded.decode("utf-8")
                        last_fingerprint = fingerprint
                        if current_status in terminal:
                            return
                    now = asyncio.get_running_loop().time()
                    if now - last_heartbeat >= 15:
                        yield ": keepalive\n\n"
                        last_heartbeat = now
                    await asyncio.sleep(config.sse_poll_interval)
            finally:
                release_stream_slot()

        return StreamingResponse(
            events(),
            media_type="text/event-stream",
            headers={"X-Accel-Buffering": "no"},
            background=BackgroundTask(release_stream_slot),
        )

    async def require_ops_principal(
        request: Request,
        cf_access_jwt_assertion: str | None = Header(default=None),
    ) -> AccessPrincipal:
        _require_ops(request)
        try:
            return await state.access.verify(cf_access_jwt_assertion)
        except AuthError:
            raise _safe_http_error(403, "forbidden")

    async def require_user_principal(
        request: Request,
        authorization: str | None = Header(default=None),
        session_cookie: str | None = Cookie(default=None, alias=config.session_cookie_name),
    ) -> SupabasePrincipal:
        if config.is_demo:
            principal, _session = _demo_principal_from_request(
                request,
                cookie_value=session_cookie,
            )
            return principal
        if state.user_auth is None:
            raise _safe_http_error(503, "history unavailable")
        try:
            return await state.user_auth.verify(authorization)
        except AuthError:
            principal = await _verify_user_principal_with_supabase(authorization)
            if principal is None:
                raise _safe_http_error(401, "authentication required")
            return principal

    async def _verify_user_principal_with_supabase(authorization: str | None) -> SupabasePrincipal | None:
        if not authorization or not authorization.startswith("Bearer "):
            return None
        service_role_key = os.environ.get(config.supabase_service_role_key_env, "").strip()
        if not config.supabase_url or not service_role_key:
            return None
        try:
            async with httpx.AsyncClient(timeout=config.auth_request_timeout_seconds, follow_redirects=False) as client:
                response = await client.get(
                    f"{config.supabase_url.rstrip('/')}/auth/v1/user",
                    headers={
                        "accept": "application/json",
                        "apikey": service_role_key,
                        "authorization": authorization,
                    },
                )
            if response.status_code != 200:
                return None
            payload = response.json()
            user_id = str(uuid.UUID(str(payload.get("id") or "")))
            role = str(payload.get("role") or "authenticated")
            if role != "authenticated":
                return None
            return SupabasePrincipal(user_id=user_id, role=role)
        except Exception:
            return None

    @app.get("/v1/account/plan")
    async def account_plan_endpoint(
        request: Request,
        principal: SupabasePrincipal = Depends(require_user_principal),
    ) -> dict[str, Any]:
        _require_api(request)
        state.commercial_counters["account_plan_fetch"] += 1
        return _resolved_account_plan_for_user(principal.user_id)

    @app.post("/v1/promotions/validate")
    async def promotion_validate_endpoint(
        request: Request,
        principal: SupabasePrincipal = Depends(require_user_principal),
        origin: str | None = Header(default=None),
        x_csrf_token: str | None = Header(default=None),
        session_cookie: str | None = Cookie(default=None, alias=config.session_cookie_name),
    ) -> dict[str, Any]:
        _require_api(request)
        _state_change_session(
            origin=origin,
            csrf_token=x_csrf_token,
            cookie_value=session_cookie,
        )
        payload = await request.json()
        allowed = {"coupon_code", "target_plan_code", "billing_interval"}
        if not isinstance(payload, dict) or set(payload) - allowed:
            raise _safe_http_error(422, "invalid promotion")
        coupon_code = payload.get("coupon_code")
        target_plan_code = payload.get("target_plan_code")
        billing_interval = payload.get("billing_interval") or "month"
        if (
            not isinstance(coupon_code, str)
            or not isinstance(target_plan_code, str)
            or not isinstance(billing_interval, str)
            or not coupon_code.strip()
            or not target_plan_code.strip()
        ):
            raise _safe_http_error(422, "invalid promotion")
        target_plan_code = target_plan_code.strip()
        billing_interval = billing_interval.strip()
        state.commercial_counters["promotion_validate"] += 1
        try:
            result = validate_promotion(
                store=state.store,
                catalog=state.commercial_catalog,
                request=PromotionValidationInput(
                    user_id=principal.user_id,
                    coupon_code=coupon_code,
                    target_plan_code=target_plan_code,
                    billing_interval=billing_interval,
                ),
            )
        except CommercialCatalogError:
            raise _safe_http_error(503, "commercial catalog unavailable", retry_after=30)
        if not result.get("valid"):
            state.commercial_counters["promotion_validate_invalid"] += 1
            with suppress(Exception):
                state.store.record_safe_audit(
                    event_code="promotion_validate_failed",
                    actor_hash=sha256_text(principal.user_id),
                    details={
                        "promotion_result_reason": str(result.get("reason") or "not_eligible"),
                        "target_plan_code": target_plan_code,
                        "billing_interval": billing_interval,
                    },
                )
        return result

    @app.post("/v1/billing/checkout")
    async def checkout_endpoint(
        request: Request,
        principal: SupabasePrincipal = Depends(require_user_principal),
        origin: str | None = Header(default=None),
        x_csrf_token: str | None = Header(default=None),
        session_cookie: str | None = Cookie(default=None, alias=config.session_cookie_name),
    ) -> dict[str, Any]:
        _require_api(request)
        _state_change_session(
            origin=origin,
            csrf_token=x_csrf_token,
            cookie_value=session_cookie,
        )
        payload = await request.json()
        if not isinstance(payload, dict):
            raise _safe_http_error(422, "invalid checkout")
        target_plan_code = str(payload.get("target_plan_code") or "").strip()
        billing_interval = str(payload.get("billing_interval") or "month").strip()
        promotion_id = payload.get("promotion_id")
        idempotency_key = payload.get("idempotency_key")
        if (
            not target_plan_code
            or not billing_interval
            or (promotion_id is not None and not isinstance(promotion_id, str))
            or (idempotency_key is not None and (not isinstance(idempotency_key, str) or len(idempotency_key) > 128))
        ):
            raise _safe_http_error(422, "invalid checkout")
        try:
            state.commercial_catalog.assert_active_target_plan(
                plan_code=target_plan_code,
                billing_interval=billing_interval,
            )
        except CommercialCatalogError as exc:
            reason = str(exc)
            if reason == "unsupported_billing_interval":
                raise _safe_http_error(400, "unsupported_billing_interval")
            if reason == "plan_not_supported":
                raise _safe_http_error(404, "plan_not_supported")
            raise _safe_http_error(503, "commercial catalog unavailable", retry_after=30)
        subscriptions = state.store.current_user_subscriptions(user_id=principal.user_id)
        if len(subscriptions) > 1:
            raise _safe_http_error(409, "subscription_conflict")
        current_plan = str((subscriptions[0] if subscriptions else {}).get("plan_code") or "free")
        if current_plan == target_plan_code:
            raise _safe_http_error(409, "already_on_plan")
        promotion_id_value = promotion_id.strip() if isinstance(promotion_id, str) and promotion_id.strip() else None
        price_snapshot, applied_promotion_id = _checkout_price_snapshot(
            user_id=principal.user_id,
            target_plan_code=target_plan_code,
            billing_interval=billing_interval,
            promotion_id=promotion_id_value,
        )
        try:
            checkout, created = state.store.create_checkout_intent(
                user_id=principal.user_id,
                target_plan_code=target_plan_code,
                billing_interval=billing_interval,
                promotion_id=applied_promotion_id,
                idempotency_key=idempotency_key.strip() if isinstance(idempotency_key, str) and idempotency_key.strip() else None,
                price_snapshot=price_snapshot,
                provider="disabled",
                status="not_available",
            )
            if created:
                state.store.record_billing_event(
                    event_type="checkout_not_available",
                    user_id=principal.user_id,
                    checkout_id=str(checkout["checkout_id"]),
                    promotion_id=applied_promotion_id,
                    payload={
                        "target_plan_code": target_plan_code,
                        "billing_interval": billing_interval,
                        "checkout_status": "not_available",
                        "provider": "disabled",
                        "promotion_id": applied_promotion_id or "",
                        "catalog_version": state.commercial_catalog.version,
                    },
                )
        except StorageError:
            raise _safe_http_error(503, "checkout unavailable", retry_after=30)
        state.commercial_counters["checkout_not_available"] += 1
        return {
            **state.commercial_catalog.checkout_unavailable_payload(),
            "checkout_id": checkout["checkout_id"],
            "idempotency_replayed": not created,
        }

    @app.post("/v1/billing/webhook/{provider}")
    async def billing_provider_webhook(provider: str, request: Request) -> dict[str, Any]:
        _require_api(request)
        raise _safe_http_error(503, "billing_provider_unavailable", retry_after=300)

    @app.get("/v1/conversations")
    async def list_conversations_endpoint(
        request: Request,
        principal: SupabasePrincipal = Depends(require_user_principal),
    ):
        _require_api(request)
        if state.chat_history is None:
            raise _safe_http_error(503, "history unavailable")
        try:
            _consume_demo_history_quota(request, principal=principal, mutation=False)
            rows = await state.chat_history.list_conversations(user_id=principal.user_id)
            if not config.is_demo:
                _account_plan, entitlements = _commercial_entitlements_for_user(principal.user_id)
                cutoff = _history_cutoff(entitlements)
                rows = [
                    row
                    for row in rows
                    if _within_history_window(row, cutoff, "updated_at", "created_at")
                ]
        except HTTPException:
            raise
        except Exception:
            raise _safe_http_error(503, "history unavailable", retry_after=5)
        return {"conversations": rows, "next_cursor": None}

    @app.get("/v1/conversations/{conversation_id}/messages")
    async def list_messages_endpoint(
        request: Request,
        conversation_id: str,
        principal: SupabasePrincipal = Depends(require_user_principal),
    ):
        _require_api(request)
        if state.chat_history is None or state.content_cipher is None:
            raise _safe_http_error(503, "history unavailable")
        try:
            _consume_demo_history_quota(request, principal=principal, mutation=False)
            conversation_id = _canonical_uuid(conversation_id)
            conversation = await state.chat_history.get_conversation(
                user_id=principal.user_id,
                conversation_id=conversation_id,
            )
            if not conversation:
                raise _safe_http_error(404, "not found")
            rows = await state.chat_history.list_messages(
                user_id=principal.user_id,
                conversation_id=conversation_id,
            )
            if not config.is_demo:
                _account_plan, entitlements = _commercial_entitlements_for_user(principal.user_id)
                cutoff = _history_cutoff(entitlements)
                if not _within_history_window(conversation, cutoff, "updated_at", "created_at"):
                    raise _safe_http_error(404, "not found")
                rows = [
                    row
                    for row in rows
                    if _within_history_window(row, cutoff, "created_at")
                ]
            messages = []
            for row in rows:
                aad = (
                    f"{principal.user_id}:{conversation_id}:"
                    f"{row['message_id']}:{row['role']}"
                )
                messages.append(
                    {
                        key: value
                        for key, value in {
                            **row,
                            "content": state.content_cipher.decrypt(
                                str(row["content_ciphertext"]),
                                aad=aad,
                            ),
                        }.items()
                        if key != "content_ciphertext"
                    }
                )
        except HTTPException:
            raise
        except ValueError:
            raise _safe_http_error(404, "not found")
        except Exception:
            raise _safe_http_error(503, "history unavailable", retry_after=5)
        return {"messages": messages, "next_cursor": None}

    @app.get("/v1/conversations/{conversation_id}/export")
    async def export_conversation_endpoint(
        request: Request,
        conversation_id: str,
        principal: SupabasePrincipal = Depends(require_user_principal),
    ) -> dict[str, Any]:
        _require_api(request)
        _canonical_uuid(conversation_id)
        _require_boolean_entitlement(principal.user_id, "export_summary", "export_summary_required")
        return {
            "status": "not_available",
            "message": "T\u00ednh n\u0103ng xu\u1ea5t t\u00f3m t\u1eaft s\u1ebd \u0111\u01b0\u1ee3c m\u1edf sau.",
        }

    @app.get("/v1/law-updates")
    async def law_updates_endpoint(
        request: Request,
        principal: SupabasePrincipal = Depends(require_user_principal),
    ) -> dict[str, Any]:
        _require_api(request)
        _require_boolean_entitlement(principal.user_id, "law_update_tracking", "law_update_tracking_required")
        return {
            "status": "not_available",
            "message": "T\u00ednh n\u0103ng theo d\u00f5i c\u1eadp nh\u1eadt v\u0103n b\u1ea3n s\u1ebd \u0111\u01b0\u1ee3c m\u1edf sau.",
        }

    @app.patch("/v1/conversations/{conversation_id}")
    async def rename_conversation_endpoint(
        request: Request,
        conversation_id: str,
        principal: SupabasePrincipal = Depends(require_user_principal),
        origin: str | None = Header(default=None),
        x_csrf_token: str | None = Header(default=None),
        session_cookie: str | None = Cookie(default=None, alias=config.session_cookie_name),
    ):
        _require_api(request)
        if config.is_demo:
            session = _state_change_session(
                origin=origin,
                csrf_token=x_csrf_token,
                cookie_value=session_cookie,
            )
            _demo_principal_from_request(request, cookie_value=session_cookie, session=session)
            _consume_demo_history_quota(request, principal=principal, mutation=True)
        else:
            _require_user_state_change_origin(origin=origin)
        payload = await request.json()
        if not isinstance(payload, dict) or set(payload) != {"title"}:
            raise _safe_http_error(422, "invalid title")
        if state.chat_history is None:
            raise _safe_http_error(503, "history unavailable")
        try:
            row = await state.chat_history.rename_conversation(
                user_id=principal.user_id,
                conversation_id=_canonical_uuid(conversation_id),
                title=str(payload["title"]),
            )
        except ValueError:
            raise _safe_http_error(422, "invalid title")
        except Exception:
            raise _safe_http_error(503, "history unavailable", retry_after=5)
        if not row:
            raise _safe_http_error(404, "not found")
        return row

    @app.delete("/v1/conversations/{conversation_id}", status_code=204)
    async def delete_conversation_endpoint(
        request: Request,
        conversation_id: str,
        principal: SupabasePrincipal = Depends(require_user_principal),
        origin: str | None = Header(default=None),
        x_csrf_token: str | None = Header(default=None),
        session_cookie: str | None = Cookie(default=None, alias=config.session_cookie_name),
    ) -> Response:
        _require_api(request)
        if config.is_demo:
            session = _state_change_session(
                origin=origin,
                csrf_token=x_csrf_token,
                cookie_value=session_cookie,
            )
            _demo_principal_from_request(request, cookie_value=session_cookie, session=session)
            _consume_demo_history_quota(request, principal=principal, mutation=True)
        else:
            _require_user_state_change_origin(origin=origin)
        if state.chat_history is None:
            raise _safe_http_error(503, "history unavailable")
        try:
            deleted = await state.chat_history.delete_conversation(
                user_id=principal.user_id,
                conversation_id=_canonical_uuid(conversation_id),
            )
        except ValueError:
            raise _safe_http_error(404, "not found")
        except Exception:
            raise _safe_http_error(503, "history unavailable", retry_after=5)
        if not deleted:
            raise _safe_http_error(404, "not found")
        return Response(status_code=204)

    @app.delete("/v1/conversations", status_code=204)
    async def clear_conversations_endpoint(
        request: Request,
        principal: SupabasePrincipal = Depends(require_user_principal),
        origin: str | None = Header(default=None),
        x_csrf_token: str | None = Header(default=None),
        session_cookie: str | None = Cookie(default=None, alias=config.session_cookie_name),
    ) -> Response:
        _require_api(request)
        if not config.is_demo or not isinstance(state.chat_history, DemoChatHistoryRepository):
            raise _safe_http_error(404, "not found")
        session = _state_change_session(
            origin=origin,
            csrf_token=x_csrf_token,
            cookie_value=session_cookie,
        )
        _demo_principal_from_request(request, cookie_value=session_cookie, session=session)
        _consume_demo_history_quota(request, principal=principal, mutation=True)
        try:
            await state.chat_history.clear_conversations(user_id=principal.user_id)
            state.store.revoke_session_and_cancel_requests(
                session_hash=str(session["session_hash"]),
            )
        except StorageError:
            raise _safe_http_error(503, "history unavailable", retry_after=5)
        response = Response(status_code=204)
        response.delete_cookie(config.session_cookie_name, path="/", secure=True, httponly=True)
        response.delete_cookie(config.demo_device_cookie_name, path="/", secure=True, httponly=True)
        return response

    @app.get("/")
    async def ops_dashboard(
        request: Request,
        principal: AccessPrincipal = Depends(require_ops_principal),
    ):
        index_path = state.config.frontend_dist / "index.html"
        if not index_path.is_file():
            raise _safe_http_error(503, "ops dashboard unavailable")
        return FileResponse(index_path, headers={"Cache-Control": "no-store"})

    @app.get("/ops/health")
    async def ops_health(
        principal: AccessPrincipal = Depends(require_ops_principal),
    ):
        runtime_health = state.runtime.health() if state.runtime else {"ready": False}
        return {"ok": True, "principal": {"role": principal.role}, "runtime": runtime_health}

    @app.get("/ops/metrics")
    async def ops_metrics(
        principal: AccessPrincipal = Depends(require_ops_principal),
    ):
        runtime_health = state.runtime.health() if state.runtime else {"ready": False}
        metrics = build_safe_metrics(
            store=state.store,
            queue=state.queue,
            runtime_health=runtime_health,
            state_dir=state.config.sqlite_path.parent,
            session_quota_active=0,
            environment="production",
            release_id=os.environ.get("TRAFFIC_RAG_RELEASE_ID", "local"),
            overload_counters=state.overload_counters,
            memory_counters=state.memory_counters,
            clarification_counters=state.clarification_counters,
            backup_health=_backup_monitoring_payload(state.config),
        )
        alerts = [event.safe_payload() for event in evaluate_alerts(metrics)]
        return {
            "ok": True,
            "principal": {"role": principal.role},
            "metrics": metrics.as_dict(),
            "alerts": alerts,
        }

    @app.get("/ops/api-usage")
    async def ops_api_usage(
        principal: AccessPrincipal = Depends(require_ops_principal),
    ):
        gemini = getattr(state.runtime, "gemini", None) if state.runtime else None
        usage = gemini.usage_status() if gemini and hasattr(gemini, "usage_status") else []
        return {
            "ok": True,
            "principal": {"role": principal.role},
            "models": usage,
        }

    @app.get("/ops/rf15-telemetry")
    async def ops_rf15_telemetry(
        response: Response,
        window_seconds: int = 3_600,
        principal: AccessPrincipal = Depends(require_ops_principal),
    ):
        repository = state.rf15_telemetry
        if repository is None:
            raise _safe_http_error(503, "RF15 telemetry unavailable")
        if not 60 <= window_seconds <= 30 * 24 * 60 * 60:
            raise _safe_http_error(400, "invalid telemetry window")
        window_end_ms = int(time.time() * 1000) + 1
        window_start_ms = max(
            0,
            window_end_ms - (window_seconds * 1000),
        )
        try:
            snapshot = repository.snapshot(
                window_start_ms=window_start_ms,
                window_end_ms=window_end_ms,
            )
        except Exception:
            state._mark_rf15_telemetry_degraded(
                stage="snapshot",
                reason="telemetry_storage_unavailable",
            )
            raise _safe_http_error(503, "RF15 telemetry unavailable")
        response.headers["Cache-Control"] = "no-store"
        return {
            "ok": True,
            "principal": {"role": principal.role},
            "status": state.rf15_telemetry_status,
            "release_fingerprint_semantics": (
                RELEASE_FINGERPRINT_SEMANTICS
            ),
            "snapshot": snapshot,
        }

    @app.get("/ops/commercial/entitlements/{user_id}")
    async def ops_commercial_entitlements(
        user_id: str,
        principal: AccessPrincipal = Depends(require_ops_principal),
    ):
        account_plan, entitlements = _commercial_entitlements_for_user(user_id)
        return {
            "ok": True,
            "principal": {"role": principal.role},
            "user_id_hash": sha256_text(user_id),
            "current_plan_code": account_plan["current_plan_code"],
            "status": account_plan["status"],
            "catalog_version": account_plan["catalog_version"],
            "entitlements": entitlements,
        }

    @app.get("/ops/commercial/promotions")
    async def ops_commercial_promotions(
        include_archived: bool = False,
        principal: AccessPrincipal = Depends(require_ops_principal),
    ):
        promotions = []
        for promotion in state.store.list_promotions(include_archived=include_archived):
            counts = state.store.promotion_redemption_counts(
                promotion_id=str(promotion["promotion_id"]),
                user_id="",
                target_plan_code="",
                billing_interval="",
            )
            promotions.append(
                {
                    "promotion_id": promotion["promotion_id"],
                    "name": promotion["name"],
                    "display_label": promotion.get("display_label"),
                    "promotion_type": promotion["promotion_type"],
                    "status": promotion["status"],
                    "starts_at": promotion["starts_at"],
                    "ends_at": promotion["ends_at"],
                    "max_redemptions": promotion.get("max_redemptions"),
                    "max_redemptions_per_user": promotion.get("max_redemptions_per_user"),
                    "eligible_plan_codes": promotion.get("eligible_plan_codes") or [],
                    "eligible_billing_intervals": promotion.get("eligible_billing_intervals") or [],
                    "redemptions": {"global": counts["global"]},
                }
            )
        return {"ok": True, "principal": {"role": principal.role}, "promotions": promotions}

    @app.patch("/ops/commercial/promotions/{promotion_id}")
    async def ops_commercial_update_promotion(
        promotion_id: str,
        request: Request,
        principal: AccessPrincipal = Depends(require_ops_principal),
    ):
        _require_commercial_admin(principal)
        payload = await request.json()
        allowed = {"reason", "status", "max_redemptions", "starts_at", "ends_at"}
        if not isinstance(payload, dict) or set(payload) - allowed or "reason" not in payload:
            raise _safe_http_error(422, "invalid promotion update")
        reason, _reason_hash = _commercial_admin_reason(payload)
        try:
            updated = state.store.update_promotion_admin(
                promotion_id=promotion_id,
                actor_hash=sha256_text(principal.email),
                reason=reason,
                status=payload.get("status") if "status" in payload else None,
                max_redemptions=payload.get("max_redemptions") if "max_redemptions" in payload else None,
                starts_at=float(payload["starts_at"]) if "starts_at" in payload else None,
                ends_at=float(payload["ends_at"]) if "ends_at" in payload else None,
            )
        except (TypeError, ValueError, StorageError):
            raise _safe_http_error(422, "invalid promotion update")
        if updated is None:
            raise _safe_http_error(404, "promotion_not_found")
        return {
            "ok": True,
            "principal": {"role": principal.role},
            "promotion": {
                "promotion_id": updated["promotion_id"],
                "status": updated["status"],
                "starts_at": updated["starts_at"],
                "ends_at": updated["ends_at"],
                "max_redemptions": updated.get("max_redemptions"),
            },
        }

    @app.post("/ops/commercial/subscriptions/grant")
    async def ops_commercial_grant_subscription(
        request: Request,
        principal: AccessPrincipal = Depends(require_ops_principal),
    ):
        _require_commercial_admin(principal)
        payload = await request.json()
        allowed = {"user_id", "plan_code", "status", "current_period_end", "reason"}
        if not isinstance(payload, dict) or set(payload) - allowed:
            raise _safe_http_error(422, "invalid subscription grant")
        user_id = str(payload.get("user_id") or "").strip()
        plan_code = str(payload.get("plan_code") or "").strip()
        status = str(payload.get("status") or "active").strip()
        reason, _reason_hash = _commercial_admin_reason(payload)
        if not user_id or not plan_code or status != "active":
            raise _safe_http_error(422, "invalid subscription grant")
        try:
            state.commercial_catalog.assert_active_target_plan(plan_code=plan_code, billing_interval="month")
            subscription_id = state.store.admin_grant_subscription(
                user_id=user_id,
                plan_code=plan_code,
                current_period_end=payload.get("current_period_end"),
            )
            state.store.record_commercial_audit(
                actor_hash=sha256_text(principal.email),
                action="subscription_granted",
                target_type="user_subscription",
                target_id=sha256_text(user_id),
                reason=reason,
                before={"subscriptions": []},
                after={
                    "subscription_id_hash": sha256_text(subscription_id),
                    "plan_code": plan_code,
                    "status": status,
                    "current_period_end": payload.get("current_period_end"),
                },
            )
            state.store.record_billing_event(
                event_type="subscription_changed",
                user_id=user_id,
                subscription_id=subscription_id,
                payload={"source": "admin", "target_plan_code": plan_code, "status": status},
            )
        except CommercialCatalogError as exc:
            if str(exc) == "plan_not_supported":
                raise _safe_http_error(404, "plan_not_supported")
            raise _safe_http_error(400, str(exc) or "invalid plan")
        except StorageError:
            raise _safe_http_error(422, "invalid subscription grant")
        return {
            "ok": True,
            "principal": {"role": principal.role},
            "subscription_id_hash": sha256_text(subscription_id),
            "user_id_hash": sha256_text(user_id),
            "plan_code": plan_code,
            "status": status,
        }

    @app.post("/ops/commercial/subscriptions/revoke")
    async def ops_commercial_revoke_subscription(
        request: Request,
        principal: AccessPrincipal = Depends(require_ops_principal),
    ):
        _require_commercial_admin(principal)
        payload = await request.json()
        if not isinstance(payload, dict) or set(payload) - {"user_id", "reason"}:
            raise _safe_http_error(422, "invalid subscription revoke")
        user_id = str(payload.get("user_id") or "").strip()
        reason, _reason_hash = _commercial_admin_reason(payload)
        if not user_id:
            raise _safe_http_error(422, "invalid subscription revoke")
        try:
            revoked = state.store.cancel_current_user_subscriptions(
                user_id=user_id,
                actor_hash=sha256_text(principal.email),
                reason=reason,
            )
        except StorageError:
            raise _safe_http_error(422, "invalid subscription revoke")
        return {
            "ok": True,
            "principal": {"role": principal.role},
            "user_id_hash": sha256_text(user_id),
            "revoked": revoked,
        }

    @app.get("/ops/reports/summary")
    async def ops_reports_summary(
        principal: AccessPrincipal = Depends(require_ops_principal),
    ):
        retry_summary = state.store.product_reporting_retry_summary()
        report: dict[str, Any] = {}
        degraded = retry_summary.get("queued", 0) > 0
        if state.analytics is not None:
            try:
                report = await state.analytics.summary_report()
            except Exception:
                degraded = True
        return {
            "ok": True,
            "principal": {"role": principal.role},
            "reporting_degraded": bool(degraded),
            "retry": retry_summary,
            "summary": report,
        }

    return app


def create_fastapi_app(
    config: ProductionConfig | None = None,
    *,
    store: SQLiteStore | None = None,
    runtime: ProductionRuntime | None = None,
    turnstile: TurnstileVerifier | None = None,
    access: AccessVerifier | None = None,
    session_secret: str | None = None,
    migrate: bool = True,
    commercial_catalog: CommercialCatalog | None = None,
    demo_identity: DemoIpIdentityResolver | None = None,
    demo_identity_secret: str | None = None,
    content_cipher: ContentCipher | None = None,
    rf15_telemetry: RF15TelemetryRepository | None = None,
) -> FastAPI:
    """Compatibility alias for :func:`create_app`.

    ``migrate`` is retained for call compatibility. Migrations are deliberately
    owned by the canonical application's lifespan and cannot be bypassed.
    """
    if not migrate:
        raise ValueError("migrate=False is no longer supported; migrations run during application lifespan")
    return create_app(
        config=config,
        store=store,
        runtime=runtime,
        turnstile=turnstile,
        access=access,
        session_secret=session_secret,
        commercial_catalog=commercial_catalog,
        demo_identity=demo_identity,
        demo_identity_secret=demo_identity_secret,
        content_cipher=content_cipher,
        rf15_telemetry=rf15_telemetry,
    )
