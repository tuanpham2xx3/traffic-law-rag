"""Repair the final independently held equipment-fine target, preserving v2."""
import json
from copy import deepcopy

from tools.data.build_train432_replacement_questions_v2 import FACTS, REPAIRS, FLOW, build


def main() -> None:
    repairs, facts = deepcopy(REPAIRS), deepcopy(FACTS)
    sid = "fb78363d070251e2a2a6d0b6"
    repairs[sid] = {
        "query": "Theo khoản 1 Điều 15 Nghị định 168/2024/NĐ-CP, điều khiển xe thô sơ không có bộ phận phát âm thanh cảnh báo như còi, chuông bị phạt bao nhiêu?",
        "expected_answer": "Phạt tiền từ 100.000 đồng đến 200.000 đồng.",
    }
    facts[sid] = ["Điều khiển xe thô sơ không có bộ phận phát âm thanh cảnh báo (còi, chuông) bị phạt tiền từ 100.000 đồng đến 200.000 đồng."]
    print(json.dumps(build(FLOW / "03-replacement-questions-v3", repairs, facts, [FLOW / "03-replacement-questions-v2/questions.jsonl"]), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
