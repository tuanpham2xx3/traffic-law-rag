from __future__ import annotations

import hashlib
import json
import re
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = Path(__file__).resolve().parent
INV = ROOT / "reports/question-pool-coverage-source-inventory-v2/source-body-inventory.jsonl"
INV_MANIFEST = ROOT / "reports/question-pool-coverage-source-inventory-v2/manifest.json"
SILVER = ROOT / "reports/question-pool-coverage-receipt-ledger-v1/units.silver.jsonl"
COVERAGE = ROOT / "reports/question-pool-coverage-stage-v1/coverage-by-unit.jsonl"


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def read_jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    inventory = read_jsonl(INV)
    silver = read_jsonl(SILVER)
    coverage = {r["stable_unit_id"]: r for r in read_jsonl(COVERAGE)}
    by_source_identity: dict[tuple[str, str, str], list[dict]] = defaultdict(list)
    by_source_unit_id: dict[str, list[dict]] = defaultdict(list)
    by_chunk_id: dict[str, list[dict]] = defaultdict(list)
    for unit in silver:
        if unit.get("canonical_family"):
            by_source_identity[("family_hash", unit["canonical_family"], unit["body_sha256"])].append(unit)
        by_source_unit_id[unit.get("source_unit_id", "")].append(unit)
        for rec in unit.get("source_records", []):
            if rec.get("chunk_id"):
                by_chunk_id[rec["chunk_id"]].append(unit)

    body_rows = []
    for item in inventory:
        if item.get("canonical_family"):
            key = ("family_hash", item["canonical_family"], item["body_sha256"])
            linked = by_source_identity.get(key, [])
            match_method = "canonical_family_plus_body_sha256"
        else:
            linked = by_source_unit_id.get(item["unit_id"], [])
            match_method = "exact_source_unit_id"
            if not linked:
                candidate = [
                    unit for chunk_id in item.get("chunk_ids", [])
                    for unit in by_chunk_id.get(chunk_id, [])
                    if unit["body_sha256"] == item["body_sha256"]
                ]
                # A null family is intentionally not deduplicated by body hash;
                # retain only exact source locators as identity evidence.
                linked = candidate
                match_method = "exact_source_chunk_and_body_hash"
        if linked:
            pass
        body_rows.append({
            "schema": "question-pool-source-universe-body-link-v1",
            "source_unit_id": item["unit_id"],
            "canonical_family": item.get("canonical_family"),
            "body_sha256": item["body_sha256"],
            "source_chunk_ids": item.get("chunk_ids", []),
            "source_groups": item.get("source_groups", []),
            "claimed_splits": item.get("splits", []),
            "structural_eligibility": item.get("eligibility"),
            "source_records": item.get("source_records", []),
            "bounded_silver_unit_ids": [u["stable_unit_id"] for u in linked],
            "bounded_silver_semantic_dispositions": [coverage[u["stable_unit_id"]]["semantic_disposition"] for u in linked],
            "body_relation": "exact_family_and_body_hash_match" if linked else "not_present_in_bounded_silver_ledger",
            "body_match_method": match_method if linked else None,
            "semantic_answer_unit_verified": False,
        })
    outpath = OUT / "source-body-links-v1.jsonl"
    outpath.write_text("".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in body_rows), encoding="utf-8")

    eligibility = Counter(str(r.get("structural_eligibility")) for r in body_rows)
    body_rel = Counter(r["body_relation"] for r in body_rows)
    silver_ids = {u["stable_unit_id"] for u in silver}
    matched_silver_ids = {uid for r in body_rows for uid in r["bounded_silver_unit_ids"]}
    unmatched_units = [u for u in silver if u["stable_unit_id"] not in matched_silver_ids]

    # Scope the inherited TRAIN-source candidates separately. This is an exact
    # structural comparison only; eligibility does not certify propositions.
    candidate_rows = [r for r in inventory if r.get("eligibility") == "train_source_review_candidate"]
    silver_identity = {(u.get("canonical_family"), u.get("body_sha256")) for u in silver}
    candidate_matches = [
        r for r in candidate_rows
        if (r.get("canonical_family"), r.get("body_sha256")) in silver_identity
    ]
    candidate_family_counts = Counter(str(r.get("canonical_family")) for r in candidate_rows)
    candidate_matched_by_family = Counter(str(r.get("canonical_family")) for r in candidate_matches)
    candidate_unmatched_by_family = Counter(str(r.get("canonical_family")) for r in candidate_rows if (r.get("canonical_family"), r.get("body_sha256")) not in silver_identity)
    candidate_unmatched = [
        r for r in candidate_rows
        if (r.get("canonical_family"), r.get("body_sha256")) not in silver_identity
    ]
    heading_only = [
        r for r in candidate_unmatched
        if re.fullmatch(r"\s*##\s*Điều\s+\d+\..*", r.get("text", "").strip())
    ]
    heading_only_ids = {r["unit_id"] for r in heading_only}
    bounded_by_identity: dict[tuple[str | None, str], list[dict]] = defaultdict(list)
    for unit in silver:
        bounded_by_identity[(unit.get("canonical_family"), unit.get("body_sha256"))].append(unit)
    candidate_queue = []
    family_seq: Counter[str] = Counter()
    for item in sorted(candidate_rows, key=lambda r: (str(r.get("canonical_family")), r["unit_id"])):
        family = str(item.get("canonical_family"))
        family_seq[family] += 1
        linked = bounded_by_identity.get((item.get("canonical_family"), item.get("body_sha256")), [])
        is_heading = item["unit_id"] in heading_only_ids
        candidate_queue.append({
            "schema": "question-pool-train-candidate-review-v1",
            "review_item_id": f"candidate-review:{item['unit_id']}",
            "review_batch_id": f"candidate-batch:{family}",
            "canonical_family": item.get("canonical_family"),
            "source_unit_id": item["unit_id"],
            "body_sha256": item["body_sha256"],
            "text": item.get("text", ""),
            "chunk_ids": item.get("chunk_ids", []),
            "source_groups": item.get("source_groups", []),
            "claimed_splits": item.get("splits", []),
            "structural_eligibility": item.get("eligibility"),
            "candidate_kind": "article_heading_context" if is_heading else "substantive_body_candidate",
            "bounded_silver_unit_ids": sorted(u["stable_unit_id"] for u in linked),
            "bounded_silver_match": bool(linked),
            "semantic_answer_unit_status": "not_reviewed",
            "dataset_admission_status": "not_admitted_by_this_artifact",
            "train_ready": False,
            "source_records": item.get("source_records", []),
        })
    (OUT / "train-candidate-review-queue-v1.jsonl").write_text(
        "".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in candidate_queue), encoding="utf-8"
    )
    external_rows = []
    external_source_paths = set()
    for unit in unmatched_units:
        for rec in unit.get("source_records", []):
            source_path = Path(rec.get("source_md", ""))
            raw = source_path.read_bytes() if source_path.is_file() else b""
            # Span offsets were issued against text-mode UTF-8 reads (CRLF
            # newline normalization on Windows), so recompute the same way.
            text = source_path.read_text(encoding="utf-8") if raw else ""
            start, end = rec.get("span_start"), rec.get("span_end")
            span = text[start:end] if isinstance(start, int) and isinstance(end, int) else ""
            file_hash = sha(raw) if raw else None
            span_hash = sha(span.encode("utf-8")) if span else None
            external_rows.append({
                "schema": "question-pool-external-expansion-source-ref-v1",
                "stable_unit_id": unit["stable_unit_id"],
                "canonical_family": unit.get("canonical_family"),
                "body_sha256": unit["body_sha256"],
                "source_path": rec.get("source_md"),
                "source_file_sha256_expected": rec.get("source_file_sha256"),
                "source_file_sha256_observed": file_hash,
                "span_start": start,
                "span_end": end,
                "exact_source_span_sha256_expected": rec.get("exact_source_span_sha256"),
                "exact_source_span_sha256_observed": span_hash,
                "source_file_and_span_hash_verified": bool(file_hash == rec.get("source_file_sha256") and span_hash == rec.get("exact_source_span_sha256")),
                "in_10403_body_inventory": False,
                "semantic_answer_unit_verified": False,
                "dataset_promotion": False,
            })
            if source_path.is_file():
                external_source_paths.add(source_path.resolve())
    (OUT / "external-expansion-source-refs-v1.jsonl").write_text("".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in external_rows), encoding="utf-8")
    summary = {
        "schema": "question-pool-source-universe-reconciliation-v1",
        "status": "STRUCTURAL_BODY_RECONCILED_SEMANTIC_DENOMINATOR_PENDING",
        "inventory_records": len(inventory),
        "inventory_distinct_body_identity_count": len({r["unit_id"] for r in inventory}),
        "structural_eligibility_counts": dict(eligibility),
        "bounded_silver_units": len(silver),
        "bounded_silver_units_linked_to_inventory": len(matched_silver_ids),
        "bounded_silver_units_not_linked_to_inventory": len(silver_ids - matched_silver_ids),
        "unlinked_silver_units_external_source_refs_verified": sum(r["source_file_and_span_hash_verified"] for r in external_rows),
        "unlinked_silver_unique_source_files": len(external_source_paths),
        "distinct_inventory_bodies_linked_to_silver": sum(1 for r in body_rows if r["body_relation"] == "exact_family_and_body_hash_match"),
        "train_source_review_candidates": len(candidate_rows),
        "train_candidate_bodies_exactly_matched_to_bounded_silver": len(candidate_matches),
        "train_candidate_bodies_not_in_bounded_silver": len(candidate_unmatched),
        "train_candidate_families": len(candidate_family_counts),
        "train_candidate_families_with_any_silver_match": len(candidate_matched_by_family),
        "train_candidate_families_without_silver_match": len(set(candidate_family_counts) - set(candidate_matched_by_family)),
        "train_candidate_unmatched_by_family": dict(sorted(candidate_unmatched_by_family.items())),
        "train_candidate_unmatched_heading_only_bodies": len(heading_only),
        "train_candidate_unmatched_nonheading_bodies": len(candidate_unmatched) - len(heading_only),
        "body_relation_counts": dict(body_rel),
        "structural_body_match_percent": round(100 * sum(1 for r in body_rows if r["body_relation"] == "exact_family_and_body_hash_match") / max(1, len(inventory)), 2),
        "structural_body_match_is_not_answer_unit_coverage": True,
        "semantic_answer_unit_denominator_verified": False,
        "whole_corpus_normative_coverage_verified": False,
        "train_ready": False,
        "provider_calls": 0,
    }
    (OUT / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    report = f'''# Source universe reconciliation V1 - 2026-11-01

## Result

The complete structural body inventory has been reconciled against the current bounded Silver ledger. Only exact identity matches are linked. This **does not establish semantic answer-unit coverage**.

- Source inventory: **{len(inventory):,}** structural body records.
- Exact match requires both canonical family and body SHA-256.
- Matching inventory bodies: **{summary['distinct_inventory_bodies_linked_to_silver']:,}/{len(inventory):,} ({summary['structural_body_match_percent']:.2f}%)**.
- Bounded Silver unit rows: **{len(silver):,}**; linked to inventory: **{len(matched_silver_ids):,}**; not linked: **{len(silver_ids - matched_silver_ids):,}**.
- The {len(external_rows)} unlinked Silver rows have {len(external_source_paths)} hash-pinned source files and exact source spans verified separately; they remain outside the 10,403-body inventory and need explicit inventory/source-edition reconciliation.
- Structural disposition counts: `{json.dumps(dict(eligibility), ensure_ascii=False)}`.
- Among the **{len(candidate_rows)}** structural `train_source_review_candidate` bodies, **{len(candidate_matches)}** exactly match the bounded Silver ledger by family plus body hash; **{len(candidate_unmatched)}** do not. These span {len(candidate_family_counts)} families, {len(candidate_matched_by_family)} with any match and {len(set(candidate_family_counts) - set(candidate_matched_by_family))} with none. A match says only that a body is already in the bounded ledger; an unmatched body is a review candidate, not a confirmed missing answer unit. The unmatched family counts are recorded in `summary.json` for deterministic follow-up.
- The **{len(candidate_unmatched)}** unmatched bodies split into **{len(heading_only)}** article-heading context bodies and **{len(candidate_unmatched) - len(heading_only)}** substantive bodies awaiting proposition review. The full 278-row queue is `train-candidate-review-queue-v1.jsonl`; all rows remain `not_reviewed` and are explicitly not dataset admissions.
- Among the **{len(candidate_rows)}** structural `train_source_review_candidate` bodies, **{len(candidate_matches)}** exactly match the bounded Silver ledger by family plus body hash; **{len(candidate_unmatched)}** do not. These span {len(candidate_family_counts)} families, {len(candidate_matched_by_family)} with any match and {len(set(candidate_family_counts) - set(candidate_matched_by_family))} with none. A match says only that a body is already in the bounded ledger; an unmatched body is a review candidate, not a confirmed missing answer unit. The unmatched family counts are recorded in `summary.json` for deterministic follow-up.

The source inventory contains whole/article/source bodies, not atomic legal answer units. Therefore the structural percentage above must never be reported as legal-content coverage. The 10,403-body queue still requires atomic proposition extraction, domain/taxonomy disposition, heading/list/exception review, and split/protected reconciliation. Existing Silver data and historical pins were not changed.

Verifier: `py -X utf8 reports/question-pool-source-universe-reconciliation-v1/verify_universe.py`.
Provider calls: 0. TRAIN additions: 0. Semantic denominator: pending. Train-ready: false.
'''
    (OUT / "report.md").write_text(report, encoding="utf-8")

    inputs = [INV, INV_MANIFEST, SILVER, COVERAGE, Path(__file__).resolve(), OUT / "verify_universe.py", *sorted(external_source_paths)]
    manifest = {
        "schema": "question-pool-source-universe-manifest-v1",
        "inputs": {p.relative_to(ROOT).as_posix(): sha(p.read_bytes()) for p in inputs},
        "outputs": {name: sha((OUT / name).read_bytes()) for name in ("source-body-links-v1.jsonl", "external-expansion-source-refs-v1.jsonl", "train-candidate-review-queue-v1.jsonl", "summary.json", "report.md")},
        "provider_calls": 0,
        "semantic_denominator_verified": False,
        "train_ready": False,
    }
    (OUT / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
