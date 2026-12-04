"""Discover additional, source-only candidates for underfilled eval topics.

Exact terms are retrieval hints, not legal/topic judgments. This utility does
not read the current locked test and cannot authorize questions or split slots.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
R6 = ROOT / "reports/all33-coverage-v2-r6"
TRAIN = ROOT / "reports/train431-learning-curve-v1/01-harness-preflight/bundle-v4/S431/train-pairs.jsonl"
OLD_SPLIT = ROOT / "reports/train332-freeze-v1/split-decisions.json"
VALIDATION = ROOT / "reports/train432-ready-to-train-v1/13-frozen-context-evaluation-v2/validation.jsonl"
PACKETS = [
    ROOT / "reports/train431-question-roles-v1/03-topic-gap-source-review-v4/candidate-source-review.jsonl",
    ROOT / "reports/train431-question-roles-v1/03-topic-gap-source-review-v5/candidate-source-review.jsonl",
]
OUT = ROOT / "reports/train431-question-roles-v1/03-topic-gap-source-review-v6"
PATTERNS = {
    "registration_plates": re.compile(
        r"đăng ký xe|biển số xe|cấp biển số xe|thu hồi đăng ký xe|"
        r"sang tên đổi chủ|đăng ký lần đầu", re.I),
    "licensing_points_training": re.compile(
        r"điểm giấy phép lái xe|phục hồi điểm|trừ điểm giấy phép|"
        r"đào tạo lái xe|sát hạch lái xe|hạng giấy phép lái xe", re.I),
    "sanctions_violations": re.compile(
        r"xử phạt vi phạm hành chính|phạt tiền|mức phạt|tước quyền sử dụng|"
        r"trừ điểm giấy phép|biên bản vi phạm hành chính", re.I),
    "amendment_validity": re.compile(
        r"sửa đổi, bổ sung|bãi bỏ|thay thế|quy định chuyển tiếp|"
        r"có hiệu lực thi hành|ngày có hiệu lực", re.I),
}


def read_jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write_jsonl(path: Path, rows: list[dict]) -> None:
    path.write_text("".join(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n" for row in rows), encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=OUT)
    parser.add_argument("--per-topic", type=int, default=35)
    args = parser.parse_args()
    out = args.output.resolve()
    if out.exists():
        raise SystemExit(f"Refusing to overwrite immutable packet: {out}")
    if not 1 <= args.per_topic <= 100:
        raise SystemExit("per_topic_out_of_range")

    units = read_jsonl(R6 / "02-answer-units/answer-units.jsonl")
    components = read_jsonl(R6 / "03-components/components.jsonl")
    members = read_jsonl(R6 / "03-components/unit-membership.jsonl")
    member_by_unit = {row["unit_id"]: row for row in members}
    component_by_id = {row["component_id"]: row for row in components}
    train_families = {row.get("canonical_family") for row in read_jsonl(TRAIN) if row.get("canonical_family")}
    old_rows = json.loads(OLD_SPLIT.read_text(encoding="utf-8"))
    old_eval = {row.get("canonical_family") for row in old_rows
                if row.get("split") in {"gold_blocked", "heldout", "validation", "test"} and row.get("canonical_family")}
    validation_families = set()
    for row in read_jsonl(VALIDATION):
        instrument = row.get("version_scope", {}).get("instrument_id")
        evidence = row.get("positive_evidence") or [{}]
        parent = " ".join(str(value) for value in evidence[0].get("parent_quotes", []))
        if instrument and parent.startswith("Điều "):
            digits = "".join(char for char in parent[5:].split(".")[0] if char.isdigit())
            if digits:
                validation_families.add(f"{instrument}::dieu_{int(digits)}")
    protected = train_families | old_eval | validation_families
    blocked_components = {
        component["component_id"] for component in components
        if component.get("disposition") != "candidate"
        or set(component.get("families", [])) & protected
    }
    prior_ids = {row["unit_id"] for packet in PACKETS for row in read_jsonl(packet)}
    eligible = [row for row in units
                if row.get("disposition") == "eligible"
                and member_by_unit[row["unit_id"]].get("component_disposition") == "candidate"
                and member_by_unit[row["unit_id"]]["component_id"] not in blocked_components
                and row["unit_id"] not in prior_ids]

    selected: list[dict] = []
    topic_stats = {}
    for topic, pattern in PATTERNS.items():
        hits = [row for row in eligible if pattern.search(" ".join((row.get("heading_context", ""),
                                                                       row.get("inherited_clause_context", ""),
                                                                       row.get("quote", ""))))]
        hits.sort(key=lambda row: (row.get("priority") != "A", row["instrument_id"], row["family"], row["unit_id"]))
        chosen, seen = [], set()
        for unit in hits:
            component_id = member_by_unit[unit["unit_id"]]["component_id"]
            if component_id in seen:
                continue
            chosen.append(unit)
            seen.add(component_id)
            if len(chosen) >= args.per_topic:
                break
        topic_stats[topic] = {"lexical_hits_after_protection": len(hits),
                              "distinct_components_selected": len(chosen),
                              "instrument_ids": sorted({u["instrument_id"] for u in chosen})}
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
                "train431_exact_family_overlap": False, "known_eval_exact_family_overlap": False,
                "authoring_authorized": False,
            })

    out.mkdir(parents=True)
    write_jsonl(out / "candidate-source-review.jsonl", selected)
    summary = {
        "schema": "train431-semantic-topic-source-audit-v1",
        "gate": "HOLD_INDEPENDENT_REVIEW_AND_TEST_COMPONENT_ISOLATION_REQUIRED",
        "passed": False, "candidate_rows": len(selected), "topics": topic_stats,
        "protected_families": {"safe_train431": len(train_families), "known_historical_eval": len(old_eval), "current_validation": len(validation_families)},
        "current_locked_test_component_identity": "UNAVAILABLE; not read or inferred",
        "locked_test_content_read": False, "provider_calls": 0, "optimizer_steps": 0,
        "questions_created": 0, "candidate_pools_created": 0, "authoring_authorized": False,
        "interpretation": "Specific legal phrases expand source discovery beyond structural-topic labels. Matches are lexical hypotheses only and require full source/PDF, answerability, semantic-overlap, protected-component, and independent review.",
        "next_action": "PDF-bind and independently review this packet; keep all rows out of question authoring until an evaluation-v2 split can prove separation from every protected component without exposing locked-test content.",
    }
    (out / "STATUS.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    input_paths = [R6 / "02-answer-units/answer-units.jsonl", R6 / "03-components/components.jsonl",
                   R6 / "03-components/unit-membership.jsonl", TRAIN, OLD_SPLIT, VALIDATION,
                   *PACKETS, Path(__file__)]
    manifest = {"schema": "train431-semantic-topic-source-audit-manifest-v1",
                "input_hashes": {str(path.relative_to(ROOT)): sha(path) for path in input_paths},
                "output_hashes": {path.name: sha(path) for path in out.iterdir() if path.is_file()},
                "locked_test_content_read": False, "provider_calls": 0, "optimizer_steps": 0}
    (out / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
