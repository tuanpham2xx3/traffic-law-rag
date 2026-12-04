"""Create a read-only, component-isolated source review packet for missing eval topics."""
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
OUT = ROOT / "reports/train431-question-roles-v1/03-topic-gap-source-review-v2"
PATTERNS = {
    "fees_finance": re.compile(r"lệ phí|phí\b|mức thu|kinh phí|chi phí|giá dịch vụ|thu phí|nộp.*phí", re.I),
    "registration_plates": re.compile(r"đăng ký xe|biển số|cấp biển|chứng nhận đăng ký|đổi biển|sang tên|đăng ký phương tiện", re.I),
    "licensing_points_training": re.compile(r"giấy phép lái xe|điểm giấy phép|phục hồi điểm|đào tạo lái xe|sát hạch|hạng giấy phép", re.I),
    "road_infrastructure": re.compile(r"kết cấu hạ tầng|hành lang an toàn|lộ giới|bảo trì đường|đầu tư xây dựng đường|đường cao tốc", re.I),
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
    parser.add_argument("--per-topic", type=int, default=20)
    args = parser.parse_args()
    out = args.output.resolve()
    if out.exists():
        raise FileExistsError(f"immutable_output_exists:{out}")
    if not 1 <= args.per_topic <= 100:
        raise ValueError("per_topic_out_of_range")

    units = read_jsonl(R6 / "02-answer-units/answer-units.jsonl")
    components = read_jsonl(R6 / "03-components/components.jsonl")
    memberships = read_jsonl(R6 / "03-components/unit-membership.jsonl")
    member_by_unit = {r["unit_id"]: r for r in memberships}
    component_by_id = {r["component_id"]: r for r in components}
    train_families = {r.get("canonical_family") for r in read_jsonl(TRAIN) if r.get("canonical_family")}
    old = read_json(OLD_SPLIT)
    old_eval = {r.get("canonical_family") for r in old if r.get("split") in {"gold_blocked", "heldout", "validation", "test"} and r.get("canonical_family")}
    noncandidate_components = {r["component_id"] for r in components if r.get("disposition") != "candidate"}
    overlap_components = {r["component_id"] for r in components if r.get("disposition") == "candidate"
                          and set(r.get("families", [])) & (train_families | old_eval)}
    blocked_components = noncandidate_components | overlap_components
    available = [u for u in units if u.get("disposition") == "eligible"
                 and member_by_unit[u["unit_id"]]["component_disposition"] == "candidate"
                 and member_by_unit[u["unit_id"]]["component_id"] not in blocked_components]
    selected: list[dict[str, Any]] = []
    counts = {}
    for topic, pattern in PATTERNS.items():
        hits = [u for u in available if pattern.search((u.get("heading_context", "") + " " + u.get("inherited_clause_context", "") + " " + u.get("quote", "")))]
        hits.sort(key=lambda u: (u.get("priority") != "A", u["instrument_id"], u["family"], u["unit_id"]))
        # Ensure independent, readable examples across components/families.
        chosen, seen_families, seen_components = [], set(), set()
        for unit in hits:
            cid = member_by_unit[unit["unit_id"]]["component_id"]
            if unit["family"] in seen_families or cid in seen_components:
                continue
            chosen.append(unit)
            seen_families.add(unit["family"])
            seen_components.add(cid)
            if len(chosen) >= args.per_topic:
                break
        counts[topic] = {"lexical_hits": len(hits), "distinct_component_family_candidates": len(chosen),
                         "requested_review_packet_size": min(args.per_topic, len(chosen))}
        for unit in chosen:
            member = member_by_unit[unit["unit_id"]]
            component = component_by_id[member["component_id"]]
            selected.append({
                "audit_topic_hypothesis": topic,
                "unit_id": unit["unit_id"], "component_id": member["component_id"],
                "family": unit["family"], "instrument_id": unit["instrument_id"],
                "article": unit.get("article"), "clause": unit.get("clause"), "point": unit.get("point"),
                "appendix": unit.get("appendix"), "physical_pages": unit.get("physical_pages"),
                "source_id": unit["source_id"], "source_md": unit["source_md"],
                "source_sha256": unit["source_sha256"], "quote_sha256": unit["quote_sha256"],
                "heading_context": unit.get("heading_context", ""),
                "inherited_clause_context": unit.get("inherited_clause_context", ""),
                "quote": unit.get("quote", ""), "raw_quote": unit.get("raw_quote", ""),
                "unit_disposition": unit.get("disposition"), "semantic_reviewed": unit.get("semantic_reviewed"),
                "component_families": component.get("families", []),
                "train431_exact_family_overlap": False, "old_evaluation_exact_family_overlap": False,
                "authoring_authorized": False,
            })
    out.mkdir(parents=True)
    write_jsonl(out / "candidate-source-review.jsonl", selected)
    report = {"schema": "train431-missing-topic-source-audit-v1", "gate": "HOLD_SOURCE_SEMANTIC_REVIEW",
              "passed": False, "locked_test_content_read": False,
              "structural_units": len(units), "candidate_components": sum(c.get("disposition") == "candidate" for c in components),
              "noncandidate_components_quarantined_or_excluded": len(noncandidate_components),
              "candidate_components_blocked_by_train_or_old_eval": len(overlap_components),
              "candidate_components_remaining_after_component_exclusion": sum(c.get("disposition") == "candidate" for c in components) - len(overlap_components),
              "available_candidate_units_after_component_exclusion": len(available),
              "per_topic": counts, "review_packet_rows": len(selected),
              "authoring_authorized": False, "questions_created": 0, "pool_labels_created": 0,
              "interpretation": "Regex is used only to find review candidates. It does not certify topic, fact, legal risk, amendment effect, answerability, or split readiness.",
              "remaining_blockers": ["independent source/context review", "semantic duplicate closure against TRAIN431 and evaluation families", "sealed test replacement-component identity remains unavailable", "new component split freeze", "question and 50-candidate pool authoring after gates"]}
    (out / "STATUS.json").write_text(json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    inputs = {"answer_units": sha(R6 / "02-answer-units/answer-units.jsonl"),
              "components": sha(R6 / "03-components/components.jsonl"),
              "memberships": sha(R6 / "03-components/unit-membership.jsonl"),
              "train431_pairs": sha(TRAIN), "historical_split_registry": sha(OLD_SPLIT),
              "candidate_builder": sha(Path(__file__))}
    output_hashes = {p.name: sha(p) for p in out.iterdir() if p.is_file()}
    (out / "manifest.json").write_text(json.dumps({"schema": "train431-missing-topic-source-audit-manifest-v1",
        "input_hashes": inputs, "output_hashes": output_hashes, "test_content_read": False,
        "provider_calls": 0, "optimizer_steps": 0}, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))

if __name__ == "__main__":
    main()
