"""Local uvicorn deploy & API smoke check on 127.0.0.1:8011 (zero secrets logged)."""

from __future__ import annotations

import json
import os
import secrets
import socket
import subprocess
import sys
import time
import urllib.parse
from pathlib import Path
from typing import Any

import httpx


REPO_ROOT = Path(__file__).resolve().parents[3]
OUT_DIR = Path(__file__).resolve().parent


def _port_open(host: str, port: int) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.settimeout(0.5)
        return sock.connect_ex((host, port)) == 0


def main() -> int:
    host = "127.0.0.1"
    port = 8011
    base_url = f"http://{host}:{port}"
    temp_db = OUT_DIR / "_smoke_runtime.sqlite3"
    for suffix in ("", "-wal", "-shm"):
        Path(str(temp_db) + suffix).unlink(missing_ok=True)

    env = dict(os.environ)
    env.update(
        {
            "TRAFFIC_RAG_ROOT": str(REPO_ROOT),
            "TRAFFIC_RAG_CORPUS_DIR": str(REPO_ROOT / "data" / "laws" / "runtime" / "corpus" / "current"),
            "TRAFFIC_RAG_STATE_DB_PATH": str(temp_db),
            "TRAFFIC_RAG_FRONTEND_DIST": str(REPO_ROOT / "frontend" / "dist"),
            "TRAFFIC_RAG_DRY_RUN_AUTH": "true",
            "TRAFFIC_RAG_SESSION_SECRET": secrets.token_urlsafe(48),
            "TRAFFIC_RAG_RF15_ENABLED": "true",
            "TRAFFIC_RAG_PARSER_V2_MODE": "serve",
            "TRAFFIC_RAG_PARSER_V2_CANARY_PERCENT": "100",
            "TRAFFIC_RAG_PARSER_V2_KILL_SWITCH": "false",
            "TRAFFIC_RAG_RF15_LEGAL_CANDIDATE_MODE": "serve",
            "TRAFFIC_RAG_ROLE_AWARE_NUMERIC_GUARD": "true",
            "TRAFFIC_RAG_RERANKER_ENABLED": "true",
            "TRAFFIC_RAG_RERANKER_MODEL_PATH": str(REPO_ROOT / "models" / "legal-reranker-int8" / "model-int8.onnx"),
            "TRAFFIC_RAG_RERANKER_MAX_LATENCY_MS": "15000",
            "TRAFFIC_RAG_CLAIM_EVIDENCE_UNION_ENABLED": "true",
            "TRAFFIC_RAG_ARTICLE_CLAUSE_EXPANSION_ENABLED": "true",
            "TRAFFIC_RAG_PDF_BASE_URL": "https://pdf.example.invalid/corpus",
        }
    )

    cmd = [
        sys.executable,
        "-B",
        "-m",
        "uvicorn",
        "traffic_rag.api.local_main:app",
        "--host",
        host,
        "--port",
        str(port),
    ]
    proc = subprocess.Popen(
        cmd,
        cwd=str(REPO_ROOT),
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
    )

    report: dict[str, Any] = {"host": host, "port": port}
    try:
        ready_payload: dict[str, Any] | None = None
        deadline = time.monotonic() + 60.0
        with httpx.Client(timeout=45.0, headers={"Host": "apihoidapgiaothong.pqt69.site"}) as client:
            while time.monotonic() < deadline:
                if proc.poll() is not None:
                    out = proc.stdout.read() if proc.stdout else ""
                    raise RuntimeError(f"uvicorn exited prematurely ({proc.returncode}): {out[-500:]}")
                try:
                    r = client.get(f"{base_url}/health/ready")
                    if r.status_code == 200 and r.json().get("ok"):
                        ready_payload = r.json()
                        break
                except Exception:
                    pass
                time.sleep(0.5)

            if not ready_payload:
                raise RuntimeError("uvicorn did not become ready within 60s")

            live_resp = client.get(f"{base_url}/health/live")
            report["health_live_status"] = live_resp.status_code
            report["health_live"] = live_resp.json()
            report["health_ready_status"] = 200
            report["health_ready"] = {
                "ok": ready_payload.get("ok"),
                "warmed": ready_payload.get("warmed"),
                "runtime_version": ((ready_payload.get("runtime") or {}).get("runtime") or {}).get("version"),
                "retriever_variant": ((ready_payload.get("runtime") or {}).get("runtime") or {}).get("retriever_variant"),
            }

            chat_query = "GPLX hạng A1 cấp trước ngày Luật mới có hiệu lực, nếu chưa đổi hoặc cấp lại, được tiếp tục lái loại xe nào?"
            t0 = time.perf_counter()
            chat_resp = client.post(
                f"{base_url}/api/chat",
                json={"request_id": "smoke-live-chat-1", "query": chat_query},
            )
            chat_latency_ms = round((time.perf_counter() - t0) * 1000.0, 2)
            chat_json = chat_resp.json()
            citations = [str(c) for c in (chat_json.get("citations") or [])]
            report["live_chat"] = {
                "http_status": chat_resp.status_code,
                "ok": chat_json.get("ok"),
                "status": chat_json.get("status"),
                "source_verdict": chat_json.get("source_verdict"),
                "citations": citations,
                "answer_preview": str(chat_json.get("answer") or "")[:180],
                "provider_attempts": ((chat_json.get("meta") or {}).get("gemini") or {}).get("provider_attempts"),
                "model_id": ((chat_json.get("meta") or {}).get("gemini") or {}).get("model_id"),
                "latency_ms": chat_latency_ms,
            }

            check_ids = list(dict.fromkeys([*citations, "ND-168-2024::dieu_6::khoan_6::diem_a::0103"]))
            resolve_resp = client.post(
                f"{base_url}/v1/citations/resolve",
                json={"citation_ids": check_ids},
            )
            resolve_json = resolve_resp.json()
            resolved_items = resolve_json.get("citations") or []
            report["citation_viewer_wiring"] = {
                "http_status": resolve_resp.status_code,
                "requested_count": len(check_ids),
                "resolved_count": len(resolved_items),
                "missing": resolve_json.get("missing") or [],
                "viewer_links": [
                    {
                        "id": item.get("id"),
                        "viewer_route": f"/viewer?citation={urllib.parse.quote(str(item.get('id') or ''), safe='')}",
                        "pdf_url": item.get("pdf_url"),
                        "verified": item.get("verified"),
                    }
                    for item in resolved_items
                ],
            }
    finally:
        if proc.poll() is None:
            proc.terminate()
            try:
                proc.wait(timeout=10)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait(timeout=5)
        for suffix in ("", "-wal", "-shm"):
            Path(str(temp_db) + suffix).unlink(missing_ok=True)

    # Confirm port 8011 is closed after termination
    time.sleep(0.3)
    report["port_closed_after_shutdown"] = not _port_open(host, port)
    report["uvicorn_exit_code"] = proc.returncode

    (OUT_DIR / "smoke_check.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if report.get("port_closed_after_shutdown") else 1


if __name__ == "__main__":
    raise SystemExit(main())
