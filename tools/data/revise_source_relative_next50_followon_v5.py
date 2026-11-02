"""Create a v5 derivative that compresses next50-086 to four answer facts."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

H = Path("reports/reranker-balanced-v1/source-expansion-v1/tvpl-crosscheck-v1/amendment-harness-v1")
PARENT = H / "source-relative-question-next50-followon-draft-v4"
PARENT_REVIEW = H / "source-relative-question-next50-followon-review-agent-v4-combined-v1"
OUT = H / "source-relative-question-next50-followon-draft-v5"
TARGET = "next50-086"


def sha_bytes(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def sha(path: Path) -> str:
    return sha_bytes(path.read_bytes())


def write_json(path: Path, value: Any) -> None:
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def run(root: Path) -> dict[str, Any]:
    parent = root / PARENT
    review = root / PARENT_REVIEW
    out = root / OUT
    if out.exists():
        raise FileExistsError(out)
    for p in (parent / "manifest.json", parent / "questions.jsonl", review / "manifest.json", review / "reviews.jsonl"):
        if not p.is_file():
            raise FileNotFoundError(p)
    lines = (parent / "questions.jsonl").read_bytes().splitlines()
    questions = [json.loads(line) for line in lines]
    if len(questions) != 50 or sum(q["case"]["id"] == TARGET for q in questions) != 1:
        raise ValueError("v4_question_set_invalid")

    facts = [
        {
            "fact": "Sát hạch được tổ chức riêng; phần lý thuyết theo hình thức hỏi–đáp, trắc nghiệm trên giấy và có thời gian 30 phút.",
            "quote": "tổ chức sát hạch riêng. Sát hạch lý thuyết bằng hình thức hỏi - đáp; sử dụng phương pháp trắc nghiệm trên giấy; thời gian thi là 30 phút.",
        },
        {
            "fact": "Hai sát hạch viên lần lượt sát hạch từng thí sinh; mỗi thí sinh chọn ngẫu nhiên một đề trong bộ đề.",
            "quote": "02 sát hạch viên thực hiện nhiệm vụ, sát hạch lần lượt cho từng thí sinh; mỗi thí sinh chọn ngẫu nhiên 01 đề sát hạch trong bộ đề;",
        },
        {
            "fact": "Một sát hạch viên đọc câu hỏi và quan sát thí sinh, người còn lại đánh dấu lựa chọn; sát hạch viên chấm điểm, ký xác nhận vào bài thi và biên bản tổng hợp rồi thông báo kết quả.",
            "quote": "01 sát hạch viên đọc câu hỏi và quan sát thí sinh, 01 sát hạch viên đánh dấu nhân (x) vào ô tương ứng mà thí sinh chọn trên bài sát hạch lý thuyết. Sát hạch viên\nchấm điểm, ký tên xác nhận vào bài sát hạch lý thuyết, biên bản tổng hợp kết quả sát hạch lái xe và thông báo kết quả sát hạch cho thí sinh.",
        },
        {
            "fact": "Nếu sát hạch qua phiên dịch, người phiên dịch phải dịch đúng, đủ câu hỏi của sát hạch viên và câu trả lời của thí sinh; cơ sở đào tạo lái xe hoặc người dự sát hạch thuê phiên dịch.",
            "quote": "Trường hợp thực hiện\nnội dung sát hạch thông qua người phiên dịch, người phiên dịch phải dịch đúng, đủ câu hỏi của sát hạch viên và câu trả lời của thí sinh; cơ sở đào tạo lái xe hoặc\nngười dự sát hạch thuê người phiên dịch.",
        },
    ]

    changed = False
    output_lines: list[bytes] = []
    for raw, q in zip(lines, questions, strict=True):
        if q["case"]["id"] != TARGET:
            output_lines.append(raw)
            continue
        passage = q["packet"]["source"]["passage"]
        if any(f["quote"] not in passage for f in facts):
            raise ValueError("v5_quote_not_exact_contiguous_in_visible_passage")
        q["case"]["required_facts"] = facts
        q["author"] = "Codex /root; answer facts grouped to satisfy the current 4-fact question contract"
        output_lines.append(json.dumps(q, ensure_ascii=False, separators=(",", ":")).encode("utf-8"))
        changed = True
    if not changed:
        raise ValueError("target_question_not_updated")
    if any(not 1 <= len(q["case"].get("required_facts", [])) <= 4 for q in questions):
        raise ValueError("question_fact_count_outside_contract")

    out.mkdir(parents=True)
    qpath = out / "questions.jsonl"
    qpath.write_bytes(b"\n".join(output_lines) + b"\n")
    notes = {
        "revision": "source-relative-question-next50-followon-draft-v5",
        "parent": PARENT.as_posix(),
        "changes": {
            "id": TARGET,
            "change": "Grouped seven detailed answer facts into four broader fact units without dropping any of the four queried aspects; retained exact contiguous quotes.",
            "all_other_rows_byte_preserved": True,
        },
        "reason": "The shared validator accepts 1–4 required facts per question; v4 row 086 had seven and failed that contract.",
        "v4_review_disposition": "The v4 row is retained as history; this changed row requires independent review and negative re-judgment.",
        "provider_calls": 0,
        "train_admitted": False,
        "current_law_certified": False,
    }
    write_json(out / "revision-notes.json", notes)
    summary = {
        "schema": "source-relative-next50-followon-draft-v5",
        "gate": "DRAFT_V5_PENDING_CHANGED_ROW_REVIEW_AND_NEGATIVE_REJUDGE",
        "questions": 50,
        "changed_rows": [TARGET],
        "fact_count_range": [min(len(q["case"]["required_facts"]) for q in questions), max(len(q["case"]["required_facts"]) for q in questions)],
        "provider_calls": 0,
        "train_admitted": False,
        "current_law_certified": False,
    }
    write_json(out / "summary.json", summary)
    manifest = {
        "schema": "source-relative-next50-followon-draft-manifest-v4",
        "inputs": {
            str((parent / "manifest.json").resolve()): sha(parent / "manifest.json"),
            str((parent / "questions.jsonl").resolve()): sha(parent / "questions.jsonl"),
            str((review / "manifest.json").resolve()): sha(review / "manifest.json"),
            str((review / "reviews.jsonl").resolve()): sha(review / "reviews.jsonl"),
            str((root / "tools/data/revise_source_relative_next50_followon_v5.py").resolve()): sha(root / "tools/data/revise_source_relative_next50_followon_v5.py"),
        },
        "outputs": {p.name: sha(p) for p in out.iterdir() if p.is_file() and p.name != "manifest.json"},
        "provider_calls": 0,
        "train_admitted": False,
    }
    write_json(out / "manifest.json", manifest)
    return summary


if __name__ == "__main__":
    repo = Path(__file__).resolve().parents[2]
    print(json.dumps(run(repo), ensure_ascii=False, indent=2))
