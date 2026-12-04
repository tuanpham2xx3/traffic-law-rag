"""Create an immutable v4 repair of the source-relative next50 follow-on draft.

Only the independently identified answer-unit locator errors and two narrowly
scoped question/fact wording issues are changed. The v3 edition and all review
receipts remain untouched. No provider calls and no TRAIN admission occur here.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

H = Path("reports/reranker-balanced-v1/source-expansion-v1/tvpl-crosscheck-v1/amendment-harness-v1")
PARENT = H / "source-relative-question-next50-followon-draft-v3"
REVIEW = H / "source-relative-question-next50-followon-review-agent-v3"
OUT = H / "source-relative-question-next50-followon-draft-v4"
LOCATOR_FIXES = {
    "next50-062", "next50-064", "next50-068", "next50-070",
    "next50-072", "next50-077", "next50-079",
}


def sha_bytes(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def sha(path: Path) -> str:
    return sha_bytes(path.read_bytes())


def write_json(path: Path, value: Any) -> None:
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def run(root: Path) -> dict[str, Any]:
    parent = root / PARENT
    review = root / REVIEW
    out = root / OUT
    if out.exists():
        raise FileExistsError(out)
    for path in (parent / "manifest.json", parent / "questions.jsonl",
                 review / "manifest.json", review / "reviews.jsonl"):
        if not path.is_file():
            raise FileNotFoundError(path)

    lines = (parent / "questions.jsonl").read_bytes().splitlines()
    questions = [json.loads(line) for line in lines]
    if len(questions) != 50 or len({q["case"]["id"] for q in questions}) != 50:
        raise ValueError("v3_question_count_or_id_set_invalid")
    review_rows = [json.loads(line) for line in (review / "reviews.jsonl").read_text(encoding="utf-8").splitlines() if line.strip()]
    review_by_id = {r["id"]: r for r in review_rows}
    if len(review_by_id) != 50 or set(review_by_id) != {q["case"]["id"] for q in questions}:
        raise ValueError("v3_independent_review_set_mismatch")

    replacements: dict[str, dict[str, str]] = {
        "next50-066": {
            "query": "Theo mục này, những doanh nghiệp bảo hiểm nào được nêu là đối tượng đóng góp?",
            "fact": "Đối tượng đóng góp được nêu là các doanh nghiệp bảo hiểm được phép triển khai bảo hiểm bắt buộc trách nhiệm dân sự của chủ xe cơ giới.",
        },
        "next50-099": {
            "query": "Đối với các bộ, cơ quan ngang bộ, cơ quan thuộc Chính phủ và địa phương, kinh phí bảo đảm cho Cơ sở dữ liệu được thực hiện theo căn cứ nào?",
        },
    }
    output_lines: list[bytes] = []
    changed: list[str] = []
    for raw, q in zip(lines, questions, strict=True):
        case = q["case"]
        identifier = case["id"]
        changed_fields: list[str] = []
        if identifier in LOCATOR_FIXES:
            expected = q["packet"]["source"]["chunk_id"].rsplit("::", 1)[0]
            if q["packet"].get("answer_unit_id") == expected:
                raise ValueError(f"expected_locator_issue_not_present:{identifier}")
            q["packet"]["answer_unit_id"] = expected
            changed_fields.append("answer_unit_id")
        if identifier in replacements:
            patch = replacements[identifier]
            if "query" in patch:
                case["query"] = patch["query"]
                changed_fields.append("query")
            if "fact" in patch:
                if len(case["required_facts"]) != 1:
                    raise ValueError(f"unexpected_fact_count:{identifier}")
                case["required_facts"][0]["fact"] = patch["fact"]
                changed_fields.append("required_facts[0].fact")
        if changed_fields:
            changed.append(identifier)
            output_lines.append(json.dumps(q, ensure_ascii=False, separators=(",", ":")).encode("utf-8"))
        else:
            output_lines.append(raw)

    out.mkdir(parents=True)
    qpath = out / "questions.jsonl"
    qpath.write_bytes(b"\n".join(output_lines) + b"\n")
    notes = {
        "revision": "source-relative-question-next50-followon-draft-v4",
        "parent": str(PARENT.as_posix()),
        "purpose": "Repair seven answer-unit locators flagged by independent review and narrow two questions/facts to the visible passage scope.",
        "changes": {
            "answer_unit_locator_ids": sorted(LOCATOR_FIXES),
            "question_or_fact_ids": sorted(replacements),
            "all_other_question_rows_byte_preserved": True,
        },
        "prior_revision_disposition": "v3 remains immutable; v3 review findings are not inherited for changed rows until re-review.",
        "train_admitted": False,
        "provider_calls": 0,
        "reviewer": "Codex /root; revision only, semantic review pending",
        "current_law_certified": False,
    }
    write_json(out / "revision-notes.json", notes)
    summary = {
        "schema": "source-relative-next50-followon-draft-v4",
        "gate": "DRAFT_V4_REPAIR_PENDING_REVIEW_AND_NEGATIVE_REJUDGE",
        "questions": 50,
        "changed_question_rows": len(changed),
        "changed_ids": changed,
        "locator_repairs": len(LOCATOR_FIXES),
        "semantic_scope_narrowings": 2,
        "provider_calls": 0,
        "train_admitted": False,
        "current_law_certified": False,
    }
    write_json(out / "summary.json", summary)
    manifest = {
        "schema": "source-relative-next50-followon-draft-manifest-v3",
        "inputs": {
            str((parent / "manifest.json").resolve()): sha(parent / "manifest.json"),
            str((parent / "questions.jsonl").resolve()): sha(parent / "questions.jsonl"),
            str((review / "manifest.json").resolve()): sha(review / "manifest.json"),
            str((review / "reviews.jsonl").resolve()): sha(review / "reviews.jsonl"),
            str((root / "tools/data/revise_source_relative_next50_followon_v4.py").resolve()): sha(root / "tools/data/revise_source_relative_next50_followon_v4.py"),
        },
        "outputs": {p.name: sha(p) for p in out.iterdir() if p.is_file() and p.name != "manifest.json"},
        "provider_calls": 0,
        "train_admitted": False,
        "current_law_certified": False,
    }
    write_json(out / "manifest.json", manifest)
    return summary


if __name__ == "__main__":
    repo = Path(__file__).resolve().parents[2]
    print(json.dumps(run(repo), ensure_ascii=False, indent=2))
