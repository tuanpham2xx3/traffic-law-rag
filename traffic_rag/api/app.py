"""FastAPI production application factory."""

from __future__ import annotations

import asyncio
import json
import os
import time
import uuid
from contextlib import asynccontextmanager
from typing import Any

from fastapi import Cookie, FastAPI, Header, HTTPException, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, StreamingResponse

from traffic_rag.auth.security import (
    AccessVerifier,
    AuthError,
    SessionSigner,
    TurnstileVerifier,
    require_exact_origin,
    route_zone_for_host,
    verify_csrf,
)
from traffic_rag.config import ProductionConfig, load_production_config
from traffic_rag.queue.service import AdmissionQueue, QueuedRequest, QueueFull, QuotaExceeded, SessionQuota
from traffic_rag.runtime import ProductionRuntime, create_runtime, sha256_text
from traffic_rag.security import InMemorySessionManager
from traffic_rag.storage.sqlite import SQLiteStore
from traffic_rag.monitoring import build_safe_metrics, evaluate_alerts


def _safe_http_error(status_code: int, detail: str) -> HTTPException:
    return HTTPException(status_code=status_code, detail=detail)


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
    ) -> None:
        self.config = config
        self.store = store
        self.runtime = runtime
        self.session_signer = session_signer
        self.turnstile = turnstile
        self.access = access
        self.queue = AdmissionQueue(capacity=config.queue_capacity, max_wait_seconds=config.max_queue_wait_seconds)
        self.session_quotas: dict[str, SessionQuota] = {}


def create_app(
    *,
    config: ProductionConfig | None = None,
    store: SQLiteStore | None = None,
    runtime: ProductionRuntime | None = None,
    turnstile: TurnstileVerifier | None = None,
    access: AccessVerifier | None = None,
    session_secret: str | None = None,
) -> FastAPI:
    config = (config or load_production_config()).validate()
    store = store or SQLiteStore(config.sqlite_path)
    session_secret = session_secret or os.environ.get(config.session_signing_secret_env, "")
    state = ProductionState(
        config=config,
        store=store,
        runtime=runtime,
        session_signer=SessionSigner(session_secret),
        turnstile=turnstile or TurnstileVerifier(secret=os.environ.get(config.turnstile_secret_env, "")),
        access=access
        or AccessVerifier(
            owner_email=os.environ.get(config.access_owner_email_env, ""),
            audience=os.environ.get(config.access_audience_env, ""),
            issuer=os.environ.get(config.access_issuer_env, ""),
        ),
    )

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        state.store.migrate()
        if state.runtime is None:
            state.runtime = create_runtime(config)
        if not state.runtime.ready:
            state.runtime.warm()
        yield

    app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)
    app.state.production = state
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[config.allowed_origin],
        allow_credentials=True,
        allow_methods=["GET", "POST", "DELETE"],
        allow_headers=["X-CSRF-Token", "Content-Type"],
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

    def _require_api(request: Request) -> None:
        if getattr(request.state, "zone", "") != "api":
            raise _safe_http_error(404, "not found")

    def _require_ops(request: Request) -> None:
        if getattr(request.state, "zone", "") != "ops":
            raise _safe_http_error(404, "not found")

    def _session_from_cookie(cookie_value: str | None) -> dict[str, Any]:
        if not cookie_value:
            raise _safe_http_error(401, "session required")
        try:
            session_hash = state.session_signer.verify(cookie_value)
        except AuthError:
            raise _safe_http_error(401, "invalid session")
        session = state.store.get_session(session_hash)
        if not session or session.get("revoked_at") or float(session["expires_at"]) <= time.time():
            raise _safe_http_error(401, "invalid session")
        return session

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
        }

    @app.post("/api/chat")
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

    @app.get("/api/chat/stream")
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
        payload = await request.json()
        if payload.get("action") != "chat_session":
            raise _safe_http_error(400, "invalid action")
        try:
            state.turnstile.verify(
                token=str(payload.get("turnstile_token") or ""),
                expected_action="chat_session",
                expected_hostname=config.public_host,
            )
        except AuthError:
            raise _safe_http_error(403, "turnstile rejected")
        bundle = state.session_signer.issue(lifetime_seconds=config.session_lifetime_seconds)
        state.store.create_session(session_hash=bundle.session_hash, csrf_hash=bundle.csrf_hash, expires_at=bundle.expires_at)
        response.set_cookie(
            config.session_cookie_name,
            bundle.cookie_value,
            max_age=config.session_lifetime_seconds,
            secure=True,
            httponly=True,
            samesite="lax",
            path="/",
        )
        return {"csrf_token": bundle.csrf_token, "expires_at": bundle.expires_at}

    @app.post("/v1/ask")
    async def ask_endpoint(
        request: Request,
        origin: str | None = Header(default=None),
        x_csrf_token: str | None = Header(default=None),
        session_cookie: str | None = Cookie(default=None, alias=config.session_cookie_name),
    ):
        _require_api(request)
        try:
            require_exact_origin(config, origin)
        except AuthError:
            raise _safe_http_error(403, "forbidden")
        session = _session_from_cookie(session_cookie)
        try:
            verify_csrf(expected_hash=str(session["csrf_hash"]), token=x_csrf_token or "")
        except AuthError:
            raise _safe_http_error(403, "forbidden")
        payload = await request.json()
        message = str(payload.get("message") or payload.get("query") or "")
        context = payload.get("context") or []
        if not message.strip():
            raise _safe_http_error(400, "message required")
        if not isinstance(context, list) or len(context) > config.max_context_messages:
            raise _safe_http_error(400, "invalid context")
        if sum(len(str(item.get("content") or "")) for item in context if isinstance(item, dict)) > config.max_context_chars:
            raise _safe_http_error(400, "context too large")
        if any(not isinstance(item, dict) or item.get("role") not in {"user", "assistant"} for item in context):
            raise _safe_http_error(400, "invalid context role")
        session_hash = str(session["session_hash"])
        quota = state.session_quotas.setdefault(
            session_hash,
            SessionQuota(rpm_limit=config.session_rpm, daily_limit=config.session_daily_limit),
        )
        try:
            quota.check_and_increment()
        except QuotaExceeded:
            raise _safe_http_error(429, "rate limited")
        request_id = str(uuid.uuid4())
        idempotency_hash = sha256_text(str(payload.get("idempotency_key") or request_id))
        request_id = state.store.remember_idempotency(
            session_hash=session_hash,
            idempotency_hash=idempotency_hash,
            request_id=request_id,
        )
        state.store.set_request_status(request_id=request_id, session_hash=session_hash, status="accepted")
        try:
            await state.queue.admit(
                QueuedRequest(
                    request_id=request_id,
                    session_hash=session_hash,
                    payload={"message": message, "context": context},
                    created_at=asyncio.get_event_loop().time(),
                )
            )
        except QueueFull:
            raise _safe_http_error(429, "queue full")
        return JSONResponse(
            {"request_id": request_id, "event_url": f"/v1/requests/{request_id}/events"},
            status_code=202,
        )

    @app.get("/v1/requests/{request_id}")
    async def request_status_endpoint(
        request: Request,
        request_id: str,
        session_cookie: str | None = Cookie(default=None, alias=config.session_cookie_name),
    ):
        _require_api(request)
        session = _session_from_cookie(session_cookie)
        status = state.store.get_request_status(request_id)
        if not status or status["session_hash"] != session["session_hash"]:
            raise _safe_http_error(404, "not found")
        return {"request_id": request_id, "status": status["status"], "result": status["result"]}

    @app.get("/v1/requests/{request_id}/events")
    async def request_events_endpoint(
        request: Request,
        request_id: str,
        session_cookie: str | None = Cookie(default=None, alias=config.session_cookie_name),
    ):
        _require_api(request)
        session = _session_from_cookie(session_cookie)
        status = state.store.get_request_status(request_id)
        if not status or status["session_hash"] != session["session_hash"]:
            raise _safe_http_error(404, "not found")

        async def events():
            yield "event: accepted\ndata: {}\n\n"
            result = status.get("result") or {}
            if result:
                yield "event: completed\ndata: " + json.dumps(result, ensure_ascii=False, sort_keys=True) + "\n\n"

        return StreamingResponse(events(), media_type="text/event-stream")

    @app.get("/ops/health")
    async def ops_health(request: Request, cf_access_jwt_assertion: str | None = Header(default=None)):
        _require_ops(request)
        try:
            principal = state.access.verify(cf_access_jwt_assertion)
        except AuthError:
            raise _safe_http_error(403, "forbidden")
        runtime_health = state.runtime.health() if state.runtime else {"ready": False}
        return {"ok": True, "principal": {"email": principal.email, "role": principal.role}, "runtime": runtime_health}

    @app.get("/ops/metrics")
    async def ops_metrics(request: Request, cf_access_jwt_assertion: str | None = Header(default=None)):
        _require_ops(request)
        try:
            principal = state.access.verify(cf_access_jwt_assertion)
        except AuthError:
            raise _safe_http_error(403, "forbidden")
        runtime_health = state.runtime.health() if state.runtime else {"ready": False}
        metrics = build_safe_metrics(
            store=state.store,
            queue=state.queue,
            runtime_health=runtime_health,
            state_dir=state.config.sqlite_path.parent,
            session_quota_active=len(state.session_quotas),
            environment="production",
            release_id=os.environ.get("TRAFFIC_RAG_RELEASE_ID", "local"),
        )
        alerts = [event.safe_payload() for event in evaluate_alerts(metrics)]
        return {
            "ok": True,
            "principal": {"email": principal.email, "role": principal.role},
            "metrics": metrics.as_dict(),
            "alerts": alerts,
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
) -> FastAPI:
    config = (config or load_production_config()).validate()
    return create_app(
        config=config,
        store=store,
        runtime=runtime,
        turnstile=turnstile or TurnstileVerifier(test_mode=config.dry_run_auth),
        access=access,
        session_secret=session_secret or "compatibility-session-secret-000000",
    )
    store = store or SQLiteStore(config.effective_sqlite_path)
    runtime = runtime or create_runtime(config)
    sessions = InMemorySessionManager(ttl_seconds=config.session_lifetime_seconds)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        if migrate:
            store.migrate()
        if not runtime.ready:
            runtime.warm()
        yield

    app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)

    @app.middleware("http")
    async def smoke_host_guard(request: Request, call_next):
        host = str(request.headers.get("host") or "").split(":", 1)[0].casefold()
        if host not in config.allowed_hosts:
            return JSONResponse({"detail": "unknown host"}, status_code=400)
        if request.url.path.startswith("/ops") and host not in config.ops_hostnames:
            return JSONResponse({"detail": "not found"}, status_code=404)
        if request.url.path.startswith("/v1") and host not in config.api_hostnames:
            return JSONResponse({"detail": "not found"}, status_code=404)
        return await call_next(request)

    @app.get("/health/live")
    async def smoke_health_live() -> dict[str, bool]:
        return {"ok": True}

    @app.post("/v1/session")
    async def smoke_session(request: Request, response: Response) -> dict[str, Any]:
        payload = await request.json()
        if payload.get("action") != "chat_session":
            raise _safe_http_error(400, "invalid action")
        if payload.get("turnstile_token") not in {"dry-run", "test-pass"}:
            raise _safe_http_error(403, "turnstile rejected")
        session = sessions.create()
        response.set_cookie(
            config.session_cookie_name,
            session.session_id,
            max_age=config.session_lifetime_seconds,
            secure=False,
            httponly=True,
            samesite="lax",
            path="/",
        )
        store.create_session(session_hash=session.session_hash, csrf_hash=session.csrf_token, expires_at=session.expires_at)
        return {"csrf_token": session.csrf_token, "expires_at": session.expires_at}

    @app.post("/v1/ask")
    async def smoke_ask(
        request: Request,
        x_csrf_token: str | None = Header(default=None),
        session_cookie: str | None = Cookie(default=None, alias=config.session_cookie_name),
    ) -> JSONResponse:
        if not session_cookie or not x_csrf_token or not sessions.verify(session_cookie, x_csrf_token):
            raise _safe_http_error(401, "session required")
        payload = await request.json()
        message = str(payload.get("message") or payload.get("query") or "")
        if not message.strip():
            raise _safe_http_error(400, "message required")
        request_id = str(payload.get("request_id") or uuid.uuid4())
        result = runtime.answer({"request_id": request_id, "query": message, "context": payload.get("context") or []})
        status = "completed" if result["ok"] else "refused"
        store.set_request_status(
            request_id=request_id,
            session_hash=_sha(session_cookie),
            status=status,
            safe_trace_id=str(result["safe_trace_id"]),
            result=result,
            error_class="" if result["ok"] else str((result.get("error") or {}).get("class") or "runtime_error"),
        )
        return JSONResponse({"request_id": request_id, "status": status, "result": result}, status_code=200)

    @app.get("/ops/health")
    async def smoke_ops_health() -> dict[str, Any]:
        return {"ok": True, "runtime": runtime.health()}

    return app
