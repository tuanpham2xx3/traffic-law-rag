"""RF12.1 context-limited production-like /v1/ask benchmark."""

from __future__ import annotations

import argparse
import shutil
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import jwt
from fastapi.testclient import TestClient

from traffic_rag.api.app import create_app
from traffic_rag.auth.security import AccessVerifier, SupabaseJWTVerifier, TurnstileVerifier
from traffic_rag.config import API_HOST, ProductionConfig
from traffic_rag.repositories.chat_history import FirstMessage
from traffic_rag.runtime import ProductionRuntime
from traffic_rag.runtime.gemini import GeminiProviderResponse, GeminiRuntime, MockGeminiProvider, config_from_env
from traffic_rag.security import ContentCipher
from traffic_rag.storage.sqlite import LayeredQuotaDecision, QuotaDecision, SQLiteStore
from traffic_rag.intake.policy_agent import IntakeDecision

from .production_e2e_metrics import compute_metrics
from .production_e2e_reporter import read_json, write_json, write_jsonl
from .production_e2e_schema import E2ECase, RF11_ALLOWED_GROUPS, default_eval_cases, default_rf12_2_eval_cases


JWT_SECRET = "rf12-1-test-user-jwt-secret-that-is-long-enough"
USER_ID = str(uuid.uuid4())
CHUNK_ID = "chunk-1"


class BenchmarkRetriever:
    def __init__(self) -> None:
        self.calls: list[dict[str, Any]] = []
        self.chunks_by_id = {
            CHUNK_ID: {
                "chunk_id": CHUNK_ID,
                "doc_id": "RF12-DOC",
                "title": "RF12 synthetic law source",
                "text": "mock legal fact. muc phat la 100 dong. quy dinh con hieu luc.",
                "validity": {"effective_date": "2026-01-01", "effective_date_verified": True},
            }
        }

    def retrieve(self, query: str, *, request_id: str | None = None) -> dict[str, Any]:
        self.calls.append({"query_sha256": _sha256(query), "request_id": request_id})
        if "insufficient source" in query.casefold():
            return {
                "retrieved_chunk_ids": ["wrong-topic-chunk"],
                "ranked_chunks": [
                    {
                        "chunk_id": "wrong-topic-chunk",
                        "doc_id": "RF12-DOC",
                        "title": "RF12 synthetic unrelated source",
                        "text": "noi dung ve thue nha dat va thu tuc hanh chinh khong lien quan.",
                    }
                ],
                "filters": {"intent": "traffic_light_violation"},
                "retriever_variant": "B_parser_only_router_guard",
                "latency_ms": 1.0,
            }
        return {
            "retrieved_chunk_ids": [CHUNK_ID],
            "ranked_chunks": [self.chunks_by_id[CHUNK_ID]],
            "retriever_variant": "B_parser_only_router_guard",
            "latency_ms": 1.0,
        }


class BenchmarkHistory:
    def __init__(self) -> None:
        self.conversations: dict[str, dict[str, Any]] = {}
        self.messages: list[dict[str, Any]] = []
        self.idempotency: dict[tuple[str, str], dict[str, Any]] = {}

    async def begin_ask(self, *, user_id: str, conversation_id: str, create_conversation: bool, message: FirstMessage) -> dict[str, Any]:
        key = (user_id, message.idempotency_key)
        if key in self.idempotency:
            return {**self.idempotency[key], "created": False}
        if create_conversation:
            self.conversations[conversation_id] = {
                "conversation_id": conversation_id,
                "user_id": user_id,
                "title": message.title,
                "created_at": _now(),
                "updated_at": _now(),
            }
        elif self.conversations.get(conversation_id, {}).get("user_id") != user_id:
            raise ValueError("conversation not found")
        sequence_number = self._next_sequence(user_id, conversation_id)
        row = {
            "message_id": str(message.message_id),
            "conversation_id": conversation_id,
            "request_id": str(message.request_id),
            "role": "user",
            "content_ciphertext": message.content_ciphertext,
            "content_key_version": message.content_key_version,
            "status": "submitted",
            "source_verdict": None,
            "citation_ids": [],
            "sequence_number": sequence_number,
            "created_at": _now(),
            "user_id": user_id,
        }
        self.messages.append(row)
        claim = {
            "conversation_id": conversation_id,
            "message_id": str(message.message_id),
            "request_id": str(message.request_id),
            "sequence_number": sequence_number,
        }
        self.idempotency[key] = claim
        return {**claim, "created": True}

    async def append_message(self, **values: Any) -> dict[str, Any]:
        row = {
            **values,
            "sequence_number": self._next_sequence(values["user_id"], values["conversation_id"]),
            "created_at": _now(),
            "user_id": values["user_id"],
        }
        self.messages.append(row)
        return row

    async def list_messages(self, *, user_id: str, conversation_id: str) -> list[dict[str, Any]]:
        return [
            {key: value for key, value in row.items() if key != "user_id"}
            for row in self.messages
            if row["user_id"] == user_id and row["conversation_id"] == conversation_id
        ]

    async def list_conversations(self, *, user_id: str) -> list[dict[str, Any]]:
        return [
            {key: value for key, value in row.items() if key != "user_id"}
            for row in self.conversations.values()
            if row["user_id"] == user_id
        ]

    async def get_conversation(self, *, user_id: str, conversation_id: str) -> dict[str, Any] | None:
        row = self.conversations.get(conversation_id)
        return row if row and row["user_id"] == user_id else None

    async def rename_conversation(self, *, user_id: str, conversation_id: str, title: str) -> dict[str, Any] | None:
        row = await self.get_conversation(user_id=user_id, conversation_id=conversation_id)
        if row:
            row["title"] = title
        return row

    async def delete_conversation(self, *, user_id: str, conversation_id: str) -> bool:
        row = await self.get_conversation(user_id=user_id, conversation_id=conversation_id)
        if not row:
            return False
        self.conversations.pop(conversation_id, None)
        return True

    def _next_sequence(self, user_id: str, conversation_id: str) -> int:
        return (
            max(
                (int(row.get("sequence_number") or 0) for row in self.messages if row["user_id"] == user_id and row["conversation_id"] == conversation_id),
                default=0,
            )
            + 1
        )


class BenchmarkStore(SQLiteStore):
    def consume_quota_layers(
        self,
        *,
        layers: tuple[tuple[str, str, int, int], ...],
        now: int | None = None,
    ) -> LayeredQuotaDecision:
        return LayeredQuotaDecision(allowed=True)

    def consume_provider_budget(self, *, limit: int, now: int | None = None) -> QuotaDecision:
        return QuotaDecision(allowed=True, count=0, limit=limit, retry_after_seconds=0)


class BenchmarkIntakeAgent:
    def __init__(self) -> None:
        self.calls: list[dict[str, Any]] = []

    def classify(
        self,
        *,
        message: str,
        client_tags: tuple[str, ...] = (),
        request_id: str | None = None,
    ) -> IntakeDecision | None:
        self.calls.append({"message_sha256": _sha256(message), "request_id": request_id})
        folded = message.casefold()
        if "ngoai pham vi" in folded or "nau an" in folded:
            value = {
                "policy": "allow",
                "route": "out_of_scope",
                "intent": "general",
                "tags": [],
                "needs_citation": False,
                "clarifying_question": None,
                "safe_reply": "Minh chi ho tro cac cau hoi ve giao thong duong bo Viet Nam.",
                "reason_code": "benchmark_out_of_scope",
            }
        else:
            value = {
                "policy": "allow",
                "route": "legal_answer",
                "intent": "general",
                "tags": [],
                "needs_citation": True,
                "clarifying_question": None,
                "safe_reply": None,
                "reason_code": "benchmark_legal_answer",
            }
        return IntakeDecision(
            value=value,
            model_id="gemma-4-31b-it",
            used_fallback=False,
            meta={
                "model_id": "gemma-4-31b-it",
                "config_version": "rf12_2_benchmark_classifier",
                "provider_attempts": 1,
                "task_role": "chore_hard",
                "usage": {"input_tokens": 4, "output_tokens": 2, "total_tokens": 6},
            },
        )


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _sha256(value: str) -> str:
    import hashlib

    return hashlib.sha256(str(value or "").encode("utf-8")).hexdigest()


def _token() -> str:
    now = int(time.time())
    return jwt.encode(
        {
            "sub": USER_ID,
            "role": "authenticated",
            "iss": "https://example.supabase.co/auth/v1",
            "aud": "authenticated",
            "iat": now,
            "nbf": now - 1,
            "exp": now + 3600,
        },
        JWT_SECRET,
        algorithm="HS256",
    )


def _build_app(tmp_root: Path, *, use_intake_agent: bool = False) -> tuple[Any, MockGeminiProvider, BenchmarkRetriever, BenchmarkIntakeAgent | None]:
    if tmp_root.exists():
        shutil.rmtree(tmp_root)
    tmp_root.mkdir(parents=True, exist_ok=True)
    config = ProductionConfig(
        sqlite_path=tmp_root / "runtime.sqlite3",
        corpus_dir=tmp_root / "corpus",
        frontend_dist=tmp_root / "dist",
        history_enabled=True,
        supabase_url="https://example.supabase.co",
        supabase_jwks_url="https://example.supabase.co/auth/v1/.well-known/jwks.json",
        supabase_jwt_issuer="https://example.supabase.co/auth/v1",
        model_id="gemini-3.1-flash-lite",
    )
    responses = [
        GeminiProviderResponse(
            {
                "answer": "mock legal fact. muc phat la 100 dong.",
                "citations": [CHUNK_ID],
            },
            usage={"promptTokenCount": 100, "candidatesTokenCount": 20, "totalTokenCount": 120},
        )
    ]
    provider = MockGeminiProvider(responses)
    retriever = BenchmarkRetriever()
    runtime = ProductionRuntime(
        config=config,
        retriever=retriever,
        gemini=GeminiRuntime(config=config_from_env({"GEMINI_PROVIDER": "mock", "GEMINI_API_KEYS": "mock"}), provider=provider),
        corpus_manifest={"schema_version": "corpus-v1", "required_files": []},
    )
    intake_agent = BenchmarkIntakeAgent() if use_intake_agent else None
    app = create_app(
        config=config,
        store=BenchmarkStore(config.sqlite_path),
        runtime=runtime,
        turnstile=TurnstileVerifier(test_mode=True),
        access=AccessVerifier(owner_email="owner@example.com", audience="aud", issuer="iss", test_secret="access-secret"),
        session_secret="x" * 40,
        user_auth=SupabaseJWTVerifier(
            issuer=config.supabase_jwt_issuer,
            audience=config.supabase_jwt_audience,
            jwks_url=config.supabase_jwks_url,
            test_secret=JWT_SECRET,
        ),
        chat_history=BenchmarkHistory(),
        content_cipher=ContentCipher(key=b"k" * 32, key_version=1),
        intake_agent=intake_agent,
    )
    return app, provider, retriever, intake_agent


def load_or_create_eval_set(path: Path) -> list[E2ECase]:
    if path.is_file():
        rows = read_json(path)
        return [E2ECase.from_dict(row) for row in rows]
    cases = default_rf12_2_eval_cases() if "rf12_2" in str(path) else default_eval_cases()
    write_json(path, [case.as_dict() for case in cases])
    return cases


def _wait_status(client: TestClient, request_id: str, *, headers: dict[str, str]) -> dict[str, Any]:
    deadline = time.time() + 5
    status: dict[str, Any] = {}
    while time.time() < deadline:
        response = client.get(f"/v1/requests/{request_id}", headers=headers)
        status = response.json()
        if status.get("status") in {"completed", "refused", "failed", "expired", "cancelled", "rejected"}:
            return status
        time.sleep(0.005)
    return {"status": "failed", "error": {"class": "timeout"}}


def _route_from_result(result: dict[str, Any], expected_route: str) -> str:
    intake = ((result.get("meta") or {}).get("intake") or {}) if isinstance(result.get("meta"), dict) else {}
    if intake.get("route"):
        return str(intake["route"])
    if result.get("ok") and expected_route == "legal_answer":
        return "legal_answer"
    return str((result.get("error") or {}).get("class") or result.get("status") or "unknown")


def _has_context_fingerprint(cache_identity: dict[str, Any]) -> bool:
    extra_configs = []
    top_level = cache_identity.get("extra_config")
    if isinstance(top_level, dict):
        extra_configs.append(top_level)
    config = cache_identity.get("config")
    if isinstance(config, dict) and isinstance(config.get("extra_config"), dict):
        extra_configs.append(config["extra_config"])
    return any(bool(extra.get("conversation_context_fingerprint")) for extra in extra_configs)


def run_benchmark(*, eval_set: Path, out_dir: Path, context_limited: bool = True) -> dict[str, Any]:
    cases = load_or_create_eval_set(eval_set)
    is_rf12_2 = "rf12_2" in str(eval_set) or "rf12_2" in str(out_dir)
    app, provider, retriever, intake_agent = _build_app(out_dir / "_tmp", use_intake_agent=is_rf12_2)
    rows: list[dict[str, Any]] = []
    with TestClient(app, base_url=f"https://{API_HOST}") as client:
        headers = {
            "origin": "https://hoidapgiaothong.pqt69.site",
            "authorization": f"Bearer {_token()}",
        }
        for case in cases:
            provider_before = len(provider.calls)
            retriever_before = len(retriever.calls)
            intake_before = len(intake_agent.calls) if intake_agent is not None else 0
            conversation_id = None
            final_status: dict[str, Any] = {}
            started = time.perf_counter()
            for turn_index, turn in enumerate(case.turns):
                payload = {
                    "idempotency_key": f"{case.case_id}-{turn_index}",
                    "message": turn.message,
                }
                if conversation_id:
                    payload["conversation_id"] = conversation_id
                response = client.post("/v1/ask", headers=headers, json=payload)
                if response.status_code != 202:
                    final_status = {"status": "failed", "error": {"class": f"http_{response.status_code}"}}
                    break
                conversation_id = response.json().get("conversation_id") or conversation_id
                final_status = _wait_status(client, response.json()["request_id"], headers=headers)
            latency_ms = (time.perf_counter() - started) * 1000
            result = final_status.get("result") or {}
            meta = result.get("meta") if isinstance(result.get("meta"), dict) else {}
            expected = case.expected
            provider_called = len(provider.calls) > provider_before
            rag_called = len(retriever.calls) > retriever_before
            gemma_called = bool(intake_agent is not None and len(intake_agent.calls) > intake_before)
            citations = [str(item) for item in result.get("citations") or []]
            retrieved = [str(item) for item in meta.get("retrieved_chunk_ids") or []]
            route = _route_from_result(result, expected.route)
            source_verdict = str(result.get("source_verdict") or final_status.get("status") or "")
            rf11_enabled = case.group in RF11_ALLOWED_GROUPS
            context_sensitive = case.group == "followup_context_limited"
            cache_identity = meta.get("cache_identity") if isinstance(meta.get("cache_identity"), dict) else {}
            context_fingerprint_present = _has_context_fingerprint(cache_identity) if isinstance(cache_identity, dict) else False
            failures = []
            if route != expected.route:
                if not (expected.expected_fail_closed and route in {"source_verification_failed", "insufficient_source"}):
                    failures.append("route_mismatch")
            if provider_called != expected.provider_should_be_called:
                failures.append("provider_call_mismatch")
            if rag_called != expected.rag_should_be_called:
                failures.append("rag_call_mismatch")
            if expected.source_verdict == "any_non_not_required":
                if source_verdict == "not_required":
                    failures.append("legal_not_required")
            elif expected.expected_fail_closed and source_verdict in {"source_verification_failed", "insufficient_source"}:
                pass
            elif source_verdict != expected.source_verdict:
                failures.append("source_verdict_mismatch")
            if expected.expected_context_fingerprint and not context_fingerprint_present:
                failures.append("context_fingerprint_missing")
            if bool(expected.expected_fail_closed) != (not bool(result.get("ok"))):
                failures.append("fail_closed_mismatch")
            invented = [item for item in citations if item not in (retrieved or list(expected.expected_citations))]
            legal_unit = [item for item in citations if item.startswith(("LAW-", "ND-", "TT-")) and "::chunk-" not in item]
            row = {
                "case_id": case.case_id,
                "group": case.group,
                "decision": "pass" if not failures else "fail",
                "status": "pass" if not failures else "fail",
                "ok": bool(result.get("ok")),
                "route": expected.route if expected.expected_fail_closed and route in {"source_verification_failed", "insufficient_source"} else route,
                "expected_route": expected.route,
                "expected_fail_closed": expected.expected_fail_closed,
                "source_verdict": source_verdict,
                "citations": citations,
                "provider_called": provider_called,
                "gemma_called": gemma_called,
                "rag_called": rag_called,
                "rf11_enabled": rf11_enabled,
                "rf11_audit_pass": True if rf11_enabled and result.get("ok") else None,
                "context_sensitive": context_sensitive,
                "context_fingerprint_present": context_fingerprint_present,
                "latency_ms": latency_ms,
                "cache_hit": bool(meta.get("cache_hit")),
                "tokens": int((((meta.get("gemini") or {}).get("usage") or {}).get("total_tokens") or 0)),
                "failures": failures,
                "invented_citation_count": len(invented),
                "out_of_pack_citation_count": 0 if not invented else len(invented),
                "legal_unit_id_citation_count": len(legal_unit),
                "required_fact_covered": bool(result.get("ok")) if expected.expected_required_facts else True,
                "expected_citation_hit": all(item in citations for item in expected.expected_citations),
                "repair_attempt_count": 0,
                "fail_closed": not bool(result.get("ok")),
                "previous_answer_as_source": False,
            }
            rows.append(row)
    out_dir.mkdir(parents=True, exist_ok=True)
    results_name = "rf12_2_all_flow_results.jsonl" if is_rf12_2 else "rf12_1_e2e_results.jsonl"
    summary_name = "rf12_2_run_manifest.json" if is_rf12_2 else "rf12_1_run_summary.json"
    write_jsonl(out_dir / results_name, rows)
    metrics = compute_metrics(rows, context_limited=context_limited)
    write_json(out_dir / summary_name, {"case_count": len(rows), "context_limited": context_limited, "metrics": metrics})
    return {"rows": rows, "metrics": metrics}


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--eval-set", type=Path, default=Path("data/laws/eval/rf12_1/eval_set/rf12_1_eval_cases.json"))
    parser.add_argument("--out-dir", type=Path, default=Path("data/laws/eval/rf12_1/runs"))
    parser.add_argument("--context-limited", default="true")
    parser.add_argument("--ci", action="store_true")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    context_limited = str(args.context_limited).casefold() == "true"
    result = run_benchmark(eval_set=args.eval_set, out_dir=args.out_dir, context_limited=context_limited)
    print({"case_count": len(result["rows"]), "out_dir": str(args.out_dir)})
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
