from __future__ import annotations

import hashlib
import json
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = Path(__file__).resolve().parent


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read_jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def main() -> int:
    errors = []
    manifest = json.loads((OUT / "manifest.json").read_text(encoding="utf-8"))
    summary = json.loads((OUT / "summary.json").read_text(encoding="utf-8"))
    for rel, expected in manifest["inputs"].items():
        p = ROOT / rel
        if not p.is_file() or sha(p) != expected:
            errors.append(f"input_hash_mismatch:{rel}")
    for rel, expected in manifest["outputs"].items():
        p = OUT / rel
        if not p.is_file() or sha(p) != expected:
            errors.append(f"output_hash_mismatch:{rel}")

    inventory = read_jsonl(ROOT / "reports/question-pool-coverage-source-inventory-v2/source-body-inventory.jsonl")
    silver = read_jsonl(ROOT / "reports/question-pool-coverage-receipt-ledger-v1/units.silver.jsonl")
    links = read_jsonl(OUT / "source-body-links-v1.jsonl")
    external = read_jsonl(OUT / "external-expansion-source-refs-v1.jsonl")
    candidate_queue = read_jsonl(OUT / "train-candidate-review-queue-v1.jsonl")
    by_key: dict[tuple[str, str, str], list[str]] = defaultdict(list)
    by_source_id: dict[str, list[str]] = defaultdict(list)
    by_chunk: dict[str, list[dict]] = defaultdict(list)
    for unit in silver:
        if unit.get("canonical_family"):
            by_key[("family_hash", unit["canonical_family"], unit["body_sha256"])].append(unit["stable_unit_id"])
        by_source_id[unit.get("source_unit_id", "")].append(unit["stable_unit_id"])
        for rec in unit.get("source_records", []):
            if rec.get("chunk_id"):
                by_chunk[rec["chunk_id"]].append(unit)
    if len(inventory) != 10403 or len(links) != len(inventory):
        errors.append(f"inventory_record_count_mismatch:{len(inventory)}:{len(links)}")
    seen = set()
    for source, link in zip(inventory, links):
        key = source["unit_id"]
        if link.get("source_unit_id") != source.get("unit_id") or link.get("body_sha256") != source.get("body_sha256"):
            errors.append(f"source_row_identity_mismatch:{source.get('unit_id')}")
        if key in seen:
            errors.append(f"duplicate_source_body_identity:{source.get('unit_id')}")
        seen.add(key)
        if source.get("canonical_family"):
            expected_ids = sorted(by_key.get(("family_hash", source["canonical_family"], source["body_sha256"]), []))
        else:
            expected_ids = sorted(by_source_id.get(source["unit_id"], []))
            if not expected_ids:
                expected_ids = sorted({
                    unit["stable_unit_id"]
                    for chunk_id in source.get("chunk_ids", [])
                    for unit in by_chunk.get(chunk_id, [])
                    if unit["body_sha256"] == source["body_sha256"]
                })
        if sorted(link.get("bounded_silver_unit_ids", [])) != expected_ids:
            errors.append(f"silver_link_mismatch:{source.get('unit_id')}")
        expected_relation = "exact_family_and_body_hash_match" if expected_ids else "not_present_in_bounded_silver_ledger"
        if link.get("body_relation") != expected_relation or link.get("semantic_answer_unit_verified") is not False:
            errors.append(f"body_relation_or_scope_overclaim:{source.get('unit_id')}")
    def ids_for(source: dict) -> list[str]:
        if source.get("canonical_family"):
            return by_key.get(("family_hash", source["canonical_family"], source["body_sha256"]), [])
        ids = by_source_id.get(source["unit_id"], [])
        if not ids:
            ids = [
                unit["stable_unit_id"]
                for chunk_id in source.get("chunk_ids", [])
                for unit in by_chunk.get(chunk_id, [])
                if unit["body_sha256"] == source["body_sha256"]
            ]
        return ids
    match_count = sum(bool(ids_for(r)) for r in inventory)
    candidate_rows = [r for r in inventory if r.get("eligibility") == "train_source_review_candidate"]
    candidate_identity = {(u.get("canonical_family"), u.get("body_sha256")) for u in silver}
    candidate_match_count = sum((r.get("canonical_family"), r.get("body_sha256")) in candidate_identity for r in candidate_rows)
    candidate_unmatched = [r for r in candidate_rows if (r.get("canonical_family"), r.get("body_sha256")) not in candidate_identity]
    candidate_matched_families = {
        r.get("canonical_family") for r in candidate_rows
        if (r.get("canonical_family"), r.get("body_sha256")) in candidate_identity
    }
    candidate_families = {r.get("canonical_family") for r in candidate_rows}
    if len(candidate_queue) != len(candidate_rows) or len(candidate_queue) != 278:
        errors.append("train_candidate_review_queue_count_mismatch")
    queue_by_id = {r.get("source_unit_id"): r for r in candidate_queue}
    if len(queue_by_id) != len(candidate_queue):
        errors.append("duplicate_train_candidate_review_queue_ids")
    for source in candidate_rows:
        item = queue_by_id.get(source["unit_id"])
        if not item:
            errors.append(f"missing_train_candidate_review_item:{source['unit_id']}")
            continue
        expected_matches = sorted(u["stable_unit_id"] for u in silver if u.get("canonical_family") == source.get("canonical_family") and u.get("body_sha256") == source.get("body_sha256"))
        expected_kind = "article_heading_context" if __import__("re").fullmatch(r"\s*##\s*Điều\s+\d+\..*", source.get("text", "").strip()) else "substantive_body_candidate"
        if item.get("text") != source.get("text") or item.get("body_sha256") != source.get("body_sha256"):
            errors.append(f"candidate_review_source_mismatch:{source['unit_id']}")
        if item.get("bounded_silver_unit_ids") != expected_matches or item.get("bounded_silver_match") is not bool(expected_matches):
            errors.append(f"candidate_review_silver_match_mismatch:{source['unit_id']}")
        if item.get("candidate_kind") != expected_kind or item.get("semantic_answer_unit_status") != "not_reviewed" or item.get("dataset_admission_status") != "not_admitted_by_this_artifact" or item.get("train_ready") is not False:
            errors.append(f"candidate_review_scope_overclaim:{source['unit_id']}")
    expected_heading_count = sum(
        __import__("re").fullmatch(r"\s*##\s*Điều\s+\d+\..*", r.get("text", "").strip()) is not None
        for r in candidate_unmatched
    )
    if summary.get("train_candidate_unmatched_heading_only_bodies") != expected_heading_count:
        errors.append("candidate_heading_context_count_mismatch")
    matched_silver_ids = {uid for r in links for uid in r["bounded_silver_unit_ids"]}
    if summary.get("distinct_inventory_bodies_linked_to_silver") != match_count:
        errors.append("summary_match_count_mismatch")
    if summary.get("train_source_review_candidates") != len(candidate_rows):
        errors.append("train_candidate_count_mismatch")
    if summary.get("train_candidate_bodies_exactly_matched_to_bounded_silver") != candidate_match_count:
        errors.append("train_candidate_silver_match_count_mismatch")
    if summary.get("train_candidate_bodies_not_in_bounded_silver") != len(candidate_unmatched):
        errors.append("train_candidate_unmatched_count_mismatch")
    if summary.get("train_candidate_families") != len(candidate_families) or summary.get("train_candidate_families_with_any_silver_match") != len(candidate_matched_families):
        errors.append("train_candidate_family_count_mismatch")
    if summary.get("train_candidate_families_without_silver_match") != len(candidate_families - candidate_matched_families):
        errors.append("train_candidate_unmatched_family_count_mismatch")
    if summary.get("train_candidate_unmatched_by_family") != dict(sorted(Counter(str(r.get("canonical_family")) for r in candidate_unmatched).items())):
        errors.append("train_candidate_unmatched_family_breakdown_mismatch")
    if summary.get("bounded_silver_units_linked_to_inventory") != len(matched_silver_ids):
        errors.append("summary_linked_silver_count_mismatch")
    if len(external) != len(silver) - len(matched_silver_ids):
        errors.append("external_source_ref_count_mismatch")
    for ref in external:
        source = Path(ref["source_path"])
        if not source.is_file() or sha(source) != ref["source_file_sha256_expected"]:
            errors.append(f"external_source_hash_mismatch:{ref['stable_unit_id']}")
            continue
        text = source.read_text(encoding="utf-8")
        span = text[ref["span_start"]:ref["span_end"]]
        if hashlib.sha256(span.encode("utf-8")).hexdigest() != ref["exact_source_span_sha256_expected"]:
            errors.append(f"external_source_span_hash_mismatch:{ref['stable_unit_id']}")
        if ref["in_10403_body_inventory"] is not False or ref["semantic_answer_unit_verified"] is not False:
            errors.append(f"external_ref_scope_overclaim:{ref['stable_unit_id']}")
    if summary.get("semantic_answer_unit_denominator_verified") is not False or summary.get("whole_corpus_normative_coverage_verified") is not False:
        errors.append("semantic_scope_overclaim")
    if manifest.get("provider_calls") != 0 or manifest.get("train_ready") is not False:
        errors.append("provider_or_train_status_mismatch")
    if errors:
        print(json.dumps({"status": "FAIL", "errors": errors[:100], "error_count": len(errors)}, ensure_ascii=False, indent=2))
        return 1
    print(json.dumps({
        "status": "PASS_STRUCTURAL_BODY_LINKS_ONLY",
        "source_inventory_records": len(inventory),
        "exact_family_body_matches": match_count,
        "train_source_review_candidates": len(candidate_rows),
        "train_candidates_matched_to_bounded_silver": candidate_match_count,
        "train_candidates_not_in_bounded_silver": len(candidate_unmatched),
        "train_candidate_families": len(candidate_families),
        "train_candidate_families_with_match": len(candidate_matched_families),
        "candidate_review_queue_rows": len(candidate_queue),
        "distinct_source_body_match_percent": round(100 * match_count / len(inventory), 2),
        "silver_units_linked": len(matched_silver_ids),
        "semantic_answer_unit_denominator_verified": False,
        "provider_calls": 0,
        "train_ready": False,
    }, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
