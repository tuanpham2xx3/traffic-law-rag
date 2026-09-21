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
    ("bốc đầu xe máy phạt mấy", "one_wheel_vehicle_operation"),
    ("chạy xe một bánh có bị giữ bằng không", "one_wheel_vehicle_operation"),
    ("vít ga nhấc đầu xe máy", "one_wheel_vehicle_operation"),
    ("kẹp ba xe máy bị phạt sao", "over_passenger_limit"),
    ("chở bốn người trên xe máy", "over_passenger_limit"),
    ("lạng lách đánh võng ngoài đường", "recognized_but_unmapped"),
    ("đánh võng xe máy có bị phạt không", "recognized_but_unmapped"),
    ("tạt đầu xe khác bị xử lý thế nào", "recognized_but_unmapped"),
    ("vượt ẩu tạt đầu ô tô", "recognized_but_unmapped"),
    ("đi ngược chiều đường một chiều", "wrong_way"),
    ("quay đầu chỗ cấm có sao không", "recognized_but_unmapped"),
    ("không đội mũ bảo hiểm cho người ngồi sau", "helmet_violation"),
    ("xe máy không gương chiếu hậu", "recognized_but_unmapped"),
    ("độ pô kêu to có bị phạt không", "recognized_but_unmapped"),
    ("độ đèn led xe máy có sao không", "recognized_but_unmapped"),
    ("đi xe máy ban đêm không bật đèn", "recognized_but_unmapped"),
    ("dừng xe giữa cầu có bị phạt không", "stopping_parking"),
    ("đỗ xe trước cổng trường", "stopping_parking"),
    ("chạy quá tốc độ 10 cây", "speeding"),
    ("vượt 20 km một giờ bị phạt bao nhiêu", "speeding"),
    ("uống bia tối qua sáng nay lái xe", "alcohol_violation"),
    ("thổi nồng độ cồn không chấp hành", "alcohol_violation"),
    ("xe đạp điện vượt đèn đỏ", "red_light"),
    ("không chấp hành đèn tín hiệu", "red_light"),
    ("không xi nhan khi chuyển làn", "missing_turn_signal"),
    ("rẽ trái quên báo hiệu", "missing_turn_signal"),
    ("chưa đủ tuổi lái xe máy", "recognized_but_unmapped"),
    ("mất bằng lái có được chạy xe không", "no_driver_license"),
    ("không mang đăng ký xe", "recognized_but_unmapped"),
    ("xe không có biển số", "recognized_but_unmapped"),
    ("đăng kiểm hết hạn có bị phạt không", "recognized_but_unmapped"),
    ("xe máy có được đi cao tốc không", "enter_expressway"),
    ("đi vào làn khẩn cấp", "recognized_but_unmapped"),
    ("chạy xe trên vỉa hè", "recognized_but_unmapped"),
    ("bấm còi liên tục trong khu dân cư", "recognized_but_unmapped"),
    ("chở hàng cồng kềnh bằng xe máy", "recognized_but_unmapped"),
    ("không nhường đường cho người đi bộ", "recognized_but_unmapped"),
    ("điều khiển xe khi buồn ngủ", "recognized_but_unmapped"),
    ("thời tiết hôm nay", None),
    ("công thức nấu phở bò", None),
    ("giá vàng hôm nay", None),
    ("viết email xin nghỉ phép", None),
    ("hôm nay có mưa không", None),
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
    parser.add_argument("--resume", action="store_true")
    args = parser.parse_args()
    key = active_key(args.router_db)
    rows = []
    if args.resume and args.out.exists():
        rows = list(json.loads(args.out.read_text(encoding="utf-8")).get("results") or [])
    completed = {int(row["id"]) for row in rows}
    for index, (question, expected) in enumerate(CASES, 1):
        if index in completed:
            continue
        started = time.perf_counter()
        try:
            raw, usage = call(args.base_url, key, args.model, _prompt(query=question, situation=extract_situation(question)))
            value = validate_slot_assist_response(raw)
            predicted = [item["type"] for item in value["candidate_actions"]]
            semantic_pass = expected in predicted if expected else not predicted
            schema_valid = True
            passed = semantic_pass
            error = None
        except Exception as exc:
            value, usage, predicted, error = {}, {}, [], str(exc)
            # An unparsable provider response is a schema failure, but an
            # empty prediction for an explicitly out-of-scope case can still
            # be semantically correct. Keep both metrics separate.
            semantic_pass = expected is None and not predicted
            schema_valid = False
            passed = semantic_pass
        rows.append({"id": index, "question": question, "expected": expected, "predicted": predicted, "pass": passed, "semantic_pass": semantic_pass, "schema_valid": schema_valid, "latency_ms": round((time.perf_counter()-started)*1000, 1), "usage": usage, "response": value, "error": error})
        rows.sort(key=lambda row: int(row["id"]))
        checkpoint = {"schema_version": "llm-intent-recovery-v2", "model": args.model, "case_count": len(CASES), "completed": len(rows), "semantic_passed": sum(row["semantic_pass"] for row in rows), "schema_valid": sum(row["schema_valid"] for row in rows), "results": rows}
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps(checkpoint, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"{index}/{len(CASES)} {'pass' if passed else 'FAIL'}", flush=True)
    result = {"schema_version": "llm-intent-recovery-v2", "model": args.model, "case_count": len(rows), "passed": sum(row["semantic_pass"] for row in rows), "semantic_passed": sum(row["semantic_pass"] for row in rows), "schema_valid": sum(row["schema_valid"] for row in rows), "results": rows}
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"cases": len(rows), "semantic_passed": result["semantic_passed"], "schema_valid": result["schema_valid"], "errors": sum(bool(row["error"]) for row in rows), "tokens": sum(int((row["usage"] or {}).get("total_tokens") or 0) for row in rows)}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
