"""Benchmark Gemini-backed recovery of colloquial Vietnamese traffic intents."""
from __future__ import annotations

import argparse
import json
import time
import urllib.request
from pathlib import Path

from scripts.generate_gold_provisional_9router import parse_router_wire
from scripts.run_natural_policy_9router import active_key
from traffic_rag.query_understanding.rf15_planner import extract_situation
from traffic_rag.query_understanding.rf15_slot_assistant import _prompt, validate_slot_assist_response


CASES = (
    ("say rồi lái xe có sao không", "alcohol_violation"),
    ("uống vài lon chạy về có bị gì không", "alcohol_violation"),
    ("có tí men trong người mà chạy xe thì sao", "alcohol_violation"),
    ("tôi chở đông người quá có bị phạt không", "over_passenger_limit"),
    ("cong ba đứa bạn trên xe có sao không", "over_passenger_limit"),
    ("rẽ mà quên bật đèn báo thì bị gì", "missing_turn_signal"),
    ("đổi hướng không báo trước có bị phạt không", "missing_turn_signal"),
    ("đèn đang đỏ mà tôi đi luôn thì sao", "red_light"),
    ("chạy nhanh hơn biển báo thì phạt sao", "speeding"),
    ("phóng hơi quá tốc độ có bị giữ bằng không", "speeding"),
    ("chưa thi bằng mà chạy xe có sao không", "no_driver_license"),
    ("không có giấy phép mà vẫn lái thì phạt gì", "no_driver_license"),
    ("đi lộn chiều đường có bị phạt không", "wrong_way"),
    ("chạy ngược dòng xe bị xử lý sao", "wrong_way"),
    ("xe máy chạy vào cao tốc thì sao", "enter_expressway"),
    ("tạt sang làn khác không đúng chỗ có bị phạt không", "wrong_lane_change"),
    ("đậu xe ngay phần đường đang chạy có sao không", "stopping_parking"),
    ("độ xe xong chưa khai báo thì sao", "modification_declaration"),
    ("đi xe máy không đội nón bị phạt không", "helmet_violation"),
    ("nấu phở như thế nào", None),
)


def call(base_url: str, key: str, model: str, prompt: str) -> tuple[dict, dict]:
    payload = {"model": model, "temperature": 0, "response_format": {"type": "json_object"}, "messages": [{"role": "user", "content": prompt}]}
    request = urllib.request.Request(base_url.rstrip("/") + "/chat/completions", data=json.dumps(payload, ensure_ascii=False).encode(), headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"})
    with urllib.request.urlopen(request, timeout=180) as response:
        return parse_router_wire(response.read().decode())


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--router-db", type=Path, default=Path(r"C:\Users\phamt\AppData\Roaming\9router\db\data.sqlite"))
    parser.add_argument("--base-url", default="http://127.0.0.1:20128/v1")
    parser.add_argument("--model", default="ag/gemini-3.8-flash-high")
    parser.add_argument("--out", type=Path, default=Path("data/laws/workspace_v2/eval/llm_intent_recovery_v1.json"))
    args = parser.parse_args()
    key = active_key(args.router_db)
    rows = []
    for index, (question, expected) in enumerate(CASES, 1):
        started = time.perf_counter()
        try:
            raw, usage = call(args.base_url, key, args.model, _prompt(query=question, situation=extract_situation(question)))
            value = validate_slot_assist_response(raw)
            predicted = [item["type"] for item in value["candidate_actions"]]
            passed = expected in predicted if expected else not predicted
            error = None
        except Exception as exc:
            value, usage, predicted, passed, error = {}, {}, [], False, str(exc)
        rows.append({"id": index, "question": question, "expected": expected, "predicted": predicted, "pass": passed, "latency_ms": round((time.perf_counter()-started)*1000, 1), "usage": usage, "response": value, "error": error})
        print(f"{index}/{len(CASES)} {'pass' if passed else 'FAIL'}", flush=True)
    result = {"schema_version": "llm-intent-recovery-v1", "model": args.model, "case_count": len(rows), "passed": sum(row["pass"] for row in rows), "results": rows}
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"cases": len(rows), "passed": result["passed"], "errors": sum(bool(row["error"]) for row in rows), "tokens": sum(int((row["usage"] or {}).get("total_tokens") or 0) for row in rows)}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
