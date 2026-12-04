"""Create a read-only, nine-topic source-review packet for TRAIN431 eval-v2.

Lexical matching only proposes source units; this tool never certifies a topic,
authorizes questions, reads locked-test content, or changes data/splits.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
from collections import Counter
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
R6 = ROOT / "reports/all33-coverage-v2-r6"
TRAIN = ROOT / "reports/train431-learning-curve-v1/01-harness-preflight/bundle-v4/S431/train-pairs.jsonl"
OLD_SPLIT = ROOT / "reports/train332-freeze-v1/split-decisions.json"
CURRENT_VALIDATION = ROOT / "reports/train432-ready-to-train-v1/13-frozen-context-evaluation-v2/validation.jsonl"
OUT = ROOT / "reports/train431-question-roles-v1/03-topic-gap-source-review-v4"

# Broad discovery terms intentionally favor recall. Independent review must
# correct false positives and missing topic assignments.
PATTERNS = {
    "registration_plates": re.compile(r"đăng ký xe|biển số|cấp biển|chứng nhận đăng ký|đổi biển|sang tên|đăng ký phương tiện", re.I),
    "inspection_technical": re.compile(r"đăng kiểm|kiểm định|cơ sở đăng kiểm|kiểm tra an toàn kỹ thuật|khí thải|chu kỳ kiểm định", re.I),
    "fees_finance": re.compile(r"lệ phí|phí\b|mức thu|kinh phí|chi phí|giá dịch vụ|thu phí|nộp.*phí|quỹ bảo hiểm", re.I),
    "road_infrastructure": re.compile(r"kết cấu hạ tầng|hành lang an toàn|lộ giới|bảo trì đường|đầu tư xây dựng đường|đường cao tốc|kết nối giao thông", re.I),
    "transport_business": re.compile(r"kinh doanh vận tải|đơn vị kinh doanh vận tải|phù hiệu|giấy phép kinh doanh vận tải|vận tải hành khách|vận tải hàng hóa", re.I),
    "sanctions_violations": re.compile(r"xử phạt|phạt tiền|mức phạt|vi phạm hành chính|tước quyền sử dụng|trừ điểm giấy phép", re.I),
    "licensing_points_training": re.compile(r"giấy phép lái xe|điểm giấy phép|phục hồi điểm|đào tạo lái xe|sát hạch|hạng giấy phép", re.I),
    "traffic_rules_safety": re.compile(r"người điều khiển|người tham gia giao thông|nhường đường|tốc độ|nồng độ cồn|đèn tín hiệu|làn đường|chở người|an toàn giao thông", re.I),
    "amendment_validity": re.compile(r"sửa đổi|bổ sung|bãi bỏ|thay thế|hiệu lực thi hành|chuyển tiếp|ngày có hiệu lực", re.I),
}


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def write_jsonl(path: Path, rows: list[dict[str, Any]]) -> None:
    path.write_text("".join(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n" for row in rows), encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=OUT)
    parser.add_argument("--per-topic", type=int, default=15)
    args = parser.parse_args()
    out = args.output.resolve()
    if out.exists():
        raise FileExistsError(f"immutable_output_exists:{out}")
    if not 1 <= args.per_topic <= 50:
        raise ValueError("per_topic_out_of_range")

    units_path = R6 / "02-answer-units/answer-units.jsonl"
    components_path = R6 / "03-components/components.jsonl"
    memberships_path = R6 / "03-components/unit-membership.jsonl"
    units = read_jsonl(units_path)
    components = read_jsonl(components_path)
    memberships = read_jsonl(memberships_path)
    member_by_unit = {r["unit_id"]: r for r in memberships}
    component_by_id = {r["component_id"]: r for r in components}

    train_families = {r.get("canonical_family") for r in read_jsonl(TRAIN) if r.get("canonical_family")}
    old = read_json(OLD_SPLIT)
    old_eval = {r.get("canonical_family") for r in old if r.get("split") in {"gold_blocked", "heldout", "validation", "test"} and r.get("canonical_family")}
    val_families: set[str] = set()
    for row in read_jsonl(CURRENT_VALIDATION):
        vscope = row.get("version_scope", {})
        instrument = vscope.get("instrument_id")
        evidence = row.get("positive_evidence") or [{}]
        headings = " ".join(str(q) for q in evidence[0].get("parent_quotes", []))
        article_match = re.search(r"\bĐiều\s+(\d+)\b", headings, re.I)
        if instrument and article_match:
            val_families.add(f"{instrument}::dieu_{int(article_match.group(1))}")

    protected_families = train_families | old_eval | val_families
    noncandidate_components = {r["component_id"] for r in components if r.get("disposition") != "candidate"}
    overlap_components = {r["component_id"] for r in components
                          if r.get("disposition") == "candidate" and set(r.get("families", [])) & protected_families}
    blocked_components = noncandidate_components | overlap_components
    available = [u for u in units if u.get("disposition") == "eligible"
                 and member_by_unit[u["unit_id"]]["component_disposition"] == "candidate"
                 and member_by_unit[u["unit_id"]]["component_id"] not in blocked_components]

    selected: list[dict[str, Any]] = []
    per_topic: dict[str, dict[str, int]] = {}
    for topic, pattern in PATTERNS.items():
        hits = [u for u in available if pattern.search(" ".join((u.get("heading_context", ""), u.get("inherited_clause_context", ""), u.get("quote", ""))))]
        hits.sort(key=lambda u: (u.get("priority") != "A", u["instrument_id"], u["family"], u["unit_id"]))
        chosen: list[dict[str, Any]] = []
        seen_families: set[str] = set()
        seen_components: set[str] = set()
        for unit in hits:
            member = member_by_unit[unit["unit_id"]]
            component_id = member["component_id"]
            if unit["family"] in seen_families or component_id in seen_components:
                continue
            chosen.append(unit)
            seen_families.add(unit["family"])
            seen_components.add(component_id)
            if len(chosen) >= args.per_topic:
                break
        per_topic[topic] = {"lexical_hits": len(hits), "distinct_component_family_candidates": len(chosen)}
        for unit in chosen:
            member = member_by_unit[unit["unit_id"]]
            component = component_by_id[member["component_id"]]
            selected.append({
                "topic_hypothesis": topic,
                "unit_id": unit["unit_id"], "component_id": member["component_id"],
                "family": unit["family"], "instrument_id": unit["instrument_id"],
                "article": unit.get("article"), "clause": unit.get("clause"), "point": unit.get("point"),
                "appendix": unit.get("appendix"), "physical_pages": unit.get("physical_pages"),
                "source_id": unit["source_id"], "source_md": unit["source_md"],
                "source_sha256": unit["source_sha256"], "quote_sha256": unit["quote_sha256"],
                "heading_context": unit.get("heading_context", ""),
                "inherited_clause_context": unit.get("inherited_clause_context", ""),
                "quote": unit.get("quote", ""), "raw_quote": unit.get("raw_quote", ""),
                "r6_topic": unit.get("topic"), "unit_disposition": unit.get("disposition"),
                "semantic_reviewed": unit.get("semantic_reviewed"),
                "component_families": component.get("families", []),
                "train431_exact_family_overlap": False, "known_eval_exact_family_overlap": False,
                "authoring_authorized": False,
            })

    out.mkdir(parents=True)
    write_jsonl(out / "candidate-source-review.jsonl", selected)
    report = {
        "schema": "train431-all-topic-source-audit-v1", "gate": "HOLD_SOURCE_SEMANTIC_AND_PDF_REVIEW",
        "passed": False, "locked_test_content_read": False,
        "structural_units": len(units), "eligible_candidate_components": sum(c.get("disposition") == "candidate" for c in components),
        "components_blocked_by_train_or_known_eval": len(overlap_components),
        "noncandidate_components_quarantined_or_excluded": len(noncandidate_components),
        "remaining_candidate_components": sum(c.get("disposition") == "candidate" for c in components) - len(overlap_components),
        "available_units_after_component_exclusion": len(available),
        "known_eval_protection": {"train_families": len(train_families), "historical_eval_families": len(old_eval), "current_validation_article_families": len(val_families)},
        "per_topic": per_topic, "review_rows": len(selected),
        "questions_created": 0, "pool_labels_created": 0, "authoring_authorized": False,
        "remaining_gates": ["independent topic and source-context review", "PDF page visual checks for scanned pages", "semantic duplicate closure", "locked-test opaque component protection", "new split freeze", "question and candidate-pool review"],
        "interpretation": "Broad lexical discovery only; rows are not confirmed topics/facts, evaluation slots, or legal-current claims. No locked-test IDs, queries, evidence, or labels were read/exported."
    }
    (out / "STATUS.json").write_text(json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    inputs = {"answer_units": sha(units_path), "components": sha(components_path), "memberships": sha(memberships_path),
              "train431_pairs": sha(TRAIN), "historical_split_registry": sha(OLD_SPLIT),
              "current_validation": sha(CURRENT_VALIDATION), "candidate_builder": sha(Path(__file__))}
    outputs = {p.name: sha(p) for p in out.iterdir() if p.is_file()}
    (out / "manifest.json").write_text(json.dumps({"schema": "train431-all-topic-source-audit-manifest-v1",
        "input_hashes": inputs, "output_hashes": outputs, "locked_test_content_read": False,
        "provider_calls": 0, "optimizer_steps": 0}, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
