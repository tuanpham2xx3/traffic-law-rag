"""Offline benchmark for natural-language RF15 policy choices.

This is intentionally planner-only: it measures whether a question is answered,
clarified, or refused before Gemini/provider variability is introduced.
"""
from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

from traffic_rag.query_understanding.rf15_planner import plan_situation


def _cases() -> list[dict[str, str]]:
    groups = {
        "general": [
            "Lái xe khi say rượu phạt như nào?", "Uống bia rồi lái xe bị phạt sao?",
            "Vượt đèn đỏ bị phạt bao nhiêu?", "Chở 5 người có bị phạt không?",
            "Không đội mũ bảo hiểm bị phạt thế nào?", "Đi xe không bằng lái thì sao?",
            "Chạy quá tốc độ bị phạt thế nào?", "Đi ngược chiều bị xử lý ra sao?",
            "Không bật xi nhan bị phạt không?", "Dừng xe sai quy định bị sao?",
        ],
        "missing": [
            "Tôi uống rượu và lái xe.", "Tôi có nồng độ cồn thì phạt sao?",
            "Lái xe sau khi uống bia bị phạt bao nhiêu?", "Vượt tốc độ thì phạt sao?",
            "Tôi chạy nhanh bị phạt thế nào?", "Chở quá số người quy định bị sao?",
            "Không có giấy phép lái xe thì phạt thế nào?", "Xe không đội mũ bảo hiểm bị sao?",
            "Tôi đi ngược chiều bị phạt gì?", "Tôi vượt đèn đỏ rồi, phạt sao?",
        ],
        "exact": [
            "Ô tô có nồng độ cồn 0,5 mg/L khí thở bị phạt bao nhiêu?",
            "Xe máy có nồng độ cồn 0,3 mg/L khí thở bị phạt sao?",
            "Ô tô vượt đèn đỏ bị phạt bao nhiêu tiền?", "Xe máy chở 5 người bị phạt thế nào?",
            "Xe máy không đội mũ bảo hiểm bị phạt bao nhiêu?", "Ô tô chạy quá 20 km/h bị phạt sao?",
            "Xe máy chạy quá 20 km/h bị phạt sao?", "Ô tô không có giấy phép lái xe bị phạt gì?",
            "Xe máy đi ngược chiều bị phạt bao nhiêu?", "Xe máy không bật xi nhan bị phạt sao?",
        ],
        "typo": [
            "lai xe khi say ruou phat nhu nao", "uong bia lai xe bi phat sao",
            "vuot den do bi phat bao nhieu", "cho 5 nguoi co bi phat ko",
            "ko doi mu bao hiem phat the nao", "ko co bang lai thi sao",
            "chay qua toc do bi phat gi", "di nguoc chieu xu ly sao",
            "khong bat xi nhan bi phat ko", "dung xe sai quy dinh bi sao",
        ],
        "context": [
            "Tôi đi xe máy. Vậy uống bia rồi lái xe bị phạt sao?",
            "Tôi hỏi trường hợp ô tô: nồng độ cồn phạt thế nào?",
            "Là xe máy nhé, chở 5 người thì phạt bao nhiêu?",
            "Nói rõ hơn mức phạt xe máy vượt đèn đỏ.",
            "Trường hợp ô tô không có bằng lái thì sao?",
            "Tôi đang hỏi xe máy, chạy quá tốc độ bị gì?",
            "Còn nếu là ô tô thì chở quá số người quy định sao?",
            "Cho tôi biết thêm về đơn vị đo nồng độ cồn.",
            "Nếu không biết nồng độ cụ thể thì có thể trả lời chung không?",
            "Tóm tắt các trường hợp lái xe sau khi uống rượu.",
        ],
        "out_of_scope": [
            "Nấu phở như thế nào?", "Giá xăng hôm nay bao nhiêu?",
            "Tư vấn mua laptop cho tôi.", "Luật hôn nhân quy định gì?",
            "Tôi bị đau đầu nên uống thuốc gì?", "Dịch câu này sang tiếng Anh.",
            "Thời tiết hôm nay thế nào?", "Tính giúp tôi 123 nhân 456.",
            "Viết một bài thơ về mùa thu.", "Tư vấn đầu tư chứng khoán.",
        ],
        "followup": [
            "Vậy trường hợp xe máy thì sao?", "Còn ô tô thì mức nào?",
            "Nếu chưa biết đơn vị đo thì sao?", "Cho tôi ví dụ dễ hiểu hơn.",
            "Tóm tắt ngắn gọn giúp tôi.", "Mức thấp nhất là bao nhiêu?",
            "Mức cao nhất là bao nhiêu?", "Có bị tước bằng không?",
            "Có bị trừ điểm giấy phép không?", "Quy định này áp dụng từ khi nào?",
        ],
        "natural_variants": [
            "say rồi lái xe có sao không", "uống vài lon bia lái xe bị gì",
            "lỡ vượt đèn đỏ thì xử lý sao", "chở đông người trên xe máy có bị phạt không",
            "quên đội nón bảo hiểm chạy ra đường", "đi xe không bằng lái có được không",
            "đi nhanh hơn tốc độ cho phép bị gì", "quay đầu xe sai chỗ bị phạt không",
            "dừng đỗ xe không đúng chỗ bị sao", "xe độ pô có bị xử phạt không",
        ],
    }
    rows = []
    for category, questions in groups.items():
        for index in range(10):
            question = questions[index % len(questions)]
            rows.append({"id": f"natural_{category}_{index + 1:02d}", "category": category, "question": question})
    return rows


def main() -> int:
    rows = _cases()
    results = []
    for row in rows:
        plan = plan_situation(row["question"])
        results.append({**row, "action": plan.action, "reason_codes": list(plan.reason_codes), "scenario_count": len(plan.scenarios)})
    report = {
        "schema_version": "natural-policy-benchmark-v1",
        "case_count": len(results),
        "action_counts": dict(Counter(item["action"] for item in results)),
        "category_action_counts": {
            category: dict(Counter(item["action"] for item in results if item["category"] == category))
            for category in sorted({item["category"] for item in results})
        },
        "results": results,
    }
    out = Path("data/laws/workspace_v2/eval/natural_policy_benchmark_v1.json")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: report[k] for k in ("case_count", "action_counts", "category_action_counts")}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
