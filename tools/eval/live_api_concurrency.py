from __future__ import annotations

import argparse
import concurrent.futures
import json
import statistics
import time
import uuid
from pathlib import Path

import requests


TERMINAL = {
    "completed", "refused", "failed", "expired", "cancelled", "rejected",
    # The worker has finished this turn and is deliberately waiting for the
    # user's next message; it is terminal for load/queue accounting.
    "clarification_pending",
}


def run_guest(api: str, origin: str, question: str, timeout: float) -> dict[str, object]:
    started = time.perf_counter()
    session = requests.Session()
    headers = {"Origin": origin, "x-tab-id": str(uuid.uuid4())}
    try:
        created = session.post(
            f"{api}/v1/session", headers=headers, json={"action": "chat_session"}, timeout=15
        )
        created.raise_for_status()
        csrf = created.json()["csrf_token"]
        accepted = session.post(
            f"{api}/v1/ask",
            headers={**headers, "x-csrf-token": csrf},
            json={"idempotency_key": str(uuid.uuid4()), "message": question},
            timeout=15,
        )
        if accepted.status_code == 429:
            return {"accepted": False, "controlled_rejection": True, "http_status": 429,
                    "elapsed_ms": round((time.perf_counter() - started) * 1000)}
        accepted.raise_for_status()
        request_id = str(accepted.json().get("request_id") or "")
        deadline = time.monotonic() + timeout
        payload: dict[str, object] = {}
        polls = 0
        while time.monotonic() < deadline:
            response = session.get(f"{api}/v1/requests/{request_id}", headers=headers, timeout=15)
            response.raise_for_status()
            payload = response.json()
            polls += 1
            if str(payload.get("status")) in TERMINAL:
                break
            time.sleep(0.5)
        status = str(payload.get("status") or "timeout")
        return {
            "question": question,
            "accepted": True,
            "controlled_rejection": False,
            "http_status": accepted.status_code,
            "request_id": request_id,
            "status": status,
            "terminal": status in TERMINAL,
            "polls": polls,
            "elapsed_ms": round((time.perf_counter() - started) * 1000),
        }
    except Exception as exc:
        return {
            "question": question,
            "accepted": False,
            "controlled_rejection": False,
            "error": f"{type(exc).__name__}: {exc}",
            "elapsed_ms": round((time.perf_counter() - started) * 1000),
        }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--api", default="https://apipl.tuanpq.com")
    parser.add_argument("--origin", default="https://pl.tuanpq.com")
    parser.add_argument("--concurrency", type=int, default=10)
    parser.add_argument("--timeout", type=float, default=90)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    questions = [
        "Xe máy vượt đèn đỏ phạt bao nhiêu?",
        "Bốc đầu xe máy bị xử lý thế nào?",
        "Ô tô vượt tốc độ trên 20 đến 35 km/h bị phạt bao nhiêu?",
        "Thông tư 65/2024/TT-BCA có hiệu lực từ ngày nào?",
        "Xe ưu tiên gồm những loại nào?",
        "Say rượu lái xe bị phạt thế nào?",
        "Điều kiện để phục hồi điểm GPLX hạng A1 là gì?",
        "Đăng ký xe trực tuyến toàn trình có phải đưa xe kiểm tra không?",
        "Khi nào xe phía trước được báo hiệu cho xe sau vượt?",
        "Xe máy trên 5 năm kiểm định khí thải cần giấy tờ gì?",
    ]
    started = time.perf_counter()
    with concurrent.futures.ThreadPoolExecutor(max_workers=args.concurrency) as pool:
        futures = [
            pool.submit(run_guest, args.api, args.origin, questions[index % len(questions)], args.timeout)
            for index in range(args.concurrency)
        ]
        rows = [future.result() for future in futures]
    elapsed = round((time.perf_counter() - started) * 1000)
    latencies = sorted(int(row["elapsed_ms"]) for row in rows)
    failures = [
        row for row in rows
        if not row.get("controlled_rejection") and (not row.get("accepted") or not row.get("terminal"))
    ]
    report = {
        "concurrency": args.concurrency,
        "wall_time_ms": elapsed,
        "accepted": sum(bool(row.get("accepted")) for row in rows),
        "controlled_rejections": sum(bool(row.get("controlled_rejection")) for row in rows),
        "terminal": sum(bool(row.get("terminal")) for row in rows),
        "failures": failures,
        "latency_p50_ms": statistics.median(latencies),
        "latency_p95_ms": latencies[max(0, min(len(latencies) - 1, round(0.95 * len(latencies) + 0.5) - 1))],
        "rows": rows,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({key: value for key, value in report.items() if key != "rows"}, ensure_ascii=False, indent=2))
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
