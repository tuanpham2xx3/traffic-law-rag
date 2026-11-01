"""Build a hash-bound, read-only document coverage and quota report.

Counts are based on currently admitted positive TRAIN rows. The 37-source
inventory is reported separately from semantic eligibility: structural units
are not treated as answerable propositions.
"""
from __future__ import annotations

import argparse
import hashlib
import html
import json
import re
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[2]
SOURCE_ROOT = ROOT / "data/laws/unified37/v1"
CURRENT_POINTER = ROOT / "reports/question-pool-controller-v2/current-controller.json"
STRUCTURAL_DENOMINATOR = ROOT / "reports/question-pool-coverage-inventory-v2/summary.json"
SOURCE_BODY_DENOMINATOR = ROOT / "reports/question-pool-coverage-source-inventory-v2/summary.json"

# Provisional anti-concentration guardrails, not claims about legal proposition
# capacity. If these constraints leave a wave under-filled, keep it under-filled.
POLICY = {
    "policy_id": "document-coverage-guardrails-v2",
    "target_wave_size": 50,
    "max_per_physical_pdf_part_per_wave": 5,
    "max_per_canonical_instrument_per_wave": 8,
    "max_per_article_family_per_wave": 2,
    "provisional_cumulative_stop_per_physical_pdf_part": 40,
    "cumulative_stop_basis": "20% of the lower working target of 200 TRAIN questions; exception requires an independently verified distinct-proposition capacity record and explicit review receipt",
    "selection_order": [
        "eligible source parts with zero admitted TRAIN questions",
        "eligible source parts with the lowest current count",
        "eligible source groups and legal articles with the lowest counts",
    ],
    "underfill_rule": "Do not relax quotas, reuse propositions, or synthesize paraphrases to fill a wave; publish fewer or stop if fewer candidates pass all gates.",
    "eligibility_rule": "A zero-count part is a coverage gap, not proof of TRAIN eligibility. Require substantive road-law proposition, source and split witness, relation/protected checks, and runtime-pair gates.",
    "denominator_status": "unverified; current structural inventories cannot justify an optimal lifetime quota per document",
}

REQUIRED_CANDIDATE_GATES = (
    "source_review", "road_domain", "exact_train_split_witness",
    "protected_scope", "distinct_proposition", "semantic_labels",
    "runtime_pair384",
)


def _is_sha256(value: Any) -> bool:
    return (isinstance(value, str) and len(value) == 64
            and all(char in "0123456789abcdef" for char in value))


class CoverageError(ValueError):
    pass


def allocate_next_wave(
    candidates: list[dict[str, Any]],
    *,
    current_part_counts: dict[str, int],
    part_to_instrument: dict[str, str],
    current_article_counts: dict[str, int],
    existing_proposition_ids: set[str],
    target_size: int = 50,
) -> dict[str, Any]:
    """Select a capped wave from candidates whose individual gates already passed.

    Candidate contract: candidate_id, physical_pdf_part_id,
    canonical_instrument_id, canonical_family, proposition_id, question and
    passage hashes, exact gate booleans and a hash receipt for each gate.
    This function never decides source/label legality; it only enforces coverage
    caps after those reviews have passed.
    """
    if target_size < 1:
        raise CoverageError("target_size_must_be_positive")
    if not isinstance(existing_proposition_ids, set):
        raise CoverageError("existing_proposition_ids_must_be_verified_set")
    eligible = []
    rejected: list[dict[str, str]] = []
    seen_candidate_ids: set[str] = set()
    seen_propositions: set[str] = set()
    for row in candidates:
        cid = row.get("candidate_id") if isinstance(row, dict) else None
        if not isinstance(cid, str) or not cid:
            rejected.append({"candidate_id": str(cid), "reason": "candidate_id_missing"})
            continue
        if cid in seen_candidate_ids:
            rejected.append({"candidate_id": cid, "reason": "duplicate_candidate_id"})
            continue
        seen_candidate_ids.add(cid)
        required = ("physical_pdf_part_id", "canonical_instrument_id", "canonical_family", "proposition_id")
        if any(not isinstance(row.get(key), str) or not row[key] for key in required):
            rejected.append({"candidate_id": cid, "reason": "coverage_identity_missing"})
            continue
        if not _is_sha256(row.get("question_sha256")) or not _is_sha256(row.get("positive_passage_sha256")):
            rejected.append({"candidate_id": cid, "reason": "question_or_passage_hash_missing"})
            continue
        if part_to_instrument.get(row["physical_pdf_part_id"]) != row["canonical_instrument_id"]:
            rejected.append({"candidate_id": cid, "reason": "part_instrument_mapping_mismatch"})
            continue
        gates = row.get("gates") if isinstance(row.get("gates"), dict) else {}
        failed = [name for name in REQUIRED_CANDIDATE_GATES if gates.get(name) is not True]
        evidence = row.get("gate_evidence_sha256") if isinstance(row.get("gate_evidence_sha256"), dict) else {}
        failed.extend(name + "_receipt" for name in REQUIRED_CANDIDATE_GATES
                      if not _is_sha256(evidence.get(name)))
        if failed:
            rejected.append({"candidate_id": cid, "reason": "required_gates_not_passed:" + ",".join(failed)})
            continue
        prop = row["proposition_id"]
        if prop in existing_proposition_ids or prop in seen_propositions:
            rejected.append({"candidate_id": cid, "reason": "proposition_reused"})
            continue
        seen_propositions.add(prop)
        eligible.append(row)

    selected: list[dict[str, Any]] = []
    wave_part: Counter[str] = Counter()
    wave_instrument: Counter[str] = Counter()
    wave_article: Counter[str] = Counter()
    remaining = list(eligible)
    while remaining and len(selected) < target_size:
        admissible = []
        for row in remaining:
            part = row["physical_pdf_part_id"]
            instrument = row["canonical_instrument_id"]
            family = row["canonical_family"]
            if wave_part[part] >= POLICY["max_per_physical_pdf_part_per_wave"]:
                continue
            if wave_instrument[instrument] >= POLICY["max_per_canonical_instrument_per_wave"]:
                continue
            if wave_article[family] >= POLICY["max_per_article_family_per_wave"]:
                continue
            if current_part_counts.get(part, 0) + wave_part[part] >= POLICY["provisional_cumulative_stop_per_physical_pdf_part"]:
                continue
            priority = (
                current_part_counts.get(part, 0) + wave_part[part],
                sum(current_part_counts.get(p, 0) for p, inst in part_to_instrument.items() if inst == instrument) + wave_instrument[instrument],
                current_article_counts.get(family, 0) + wave_article[family],
                part, family, row["candidate_id"],
            )
            admissible.append((priority, row))
        if not admissible:
            break
        _, chosen = min(admissible, key=lambda item: item[0])
        selected.append(chosen)
        remaining.remove(chosen)
        wave_part[chosen["physical_pdf_part_id"]] += 1
        wave_instrument[chosen["canonical_instrument_id"]] += 1
        wave_article[chosen["canonical_family"]] += 1

    for row in remaining:
        part, instrument, family = (row["physical_pdf_part_id"], row["canonical_instrument_id"], row["canonical_family"])
        if current_part_counts.get(part, 0) + wave_part[part] >= POLICY["provisional_cumulative_stop_per_physical_pdf_part"]:
            reason = "provisional_cumulative_part_stop"
        elif wave_article[family] >= POLICY["max_per_article_family_per_wave"]:
            reason = "article_wave_cap"
        elif wave_instrument[instrument] >= POLICY["max_per_canonical_instrument_per_wave"]:
            reason = "instrument_wave_cap"
        else:
            reason = "part_wave_cap_or_diversity_priority"
        rejected.append({"candidate_id": row["candidate_id"], "reason": reason})
    selected_part_counts = Counter(r["physical_pdf_part_id"] for r in selected)
    selected_instrument_counts = Counter(r["canonical_instrument_id"] for r in selected)
    selected_article_counts = Counter(r["canonical_family"] for r in selected)
    return {
        "status": "PASS_TARGET" if len(selected) == target_size else "UNDERFILLED_NO_QUOTA_RELAXATION",
        "target_size": target_size,
        "selected_count": len(selected),
        "selected": selected,
        "selected_counts_by_part": dict(selected_part_counts),
        "selected_counts_by_instrument": dict(selected_instrument_counts),
        "selected_counts_by_article": dict(selected_article_counts),
        "rejected": rejected,
        "policy_id": POLICY["policy_id"],
    }


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def load_jsonl(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()
            if line.strip()]


def _article(family: str | None) -> str | None:
    if not isinstance(family, str):
        return None
    match = re.search(r"::(dieu_\d+|phu_luc_[^:]+)$", family)
    return match.group(1) if match else None


def _positive(row: dict[str, Any]) -> dict[str, Any]:
    candidates = [c for c in row.get("candidates", [])
                  if isinstance(c, dict) and c.get("label") == "positive"]
    if len(candidates) != 1:
        raise CoverageError(f"expected_one_positive:{row.get('id')}:{len(candidates)}")
    return candidates[0]


def verify_source_manifest() -> dict[str, Any]:
    manifest_path = SOURCE_ROOT / "source-manifest.json"
    manifest = load_json(manifest_path)
    sources_path = SOURCE_ROOT / "sources.jsonl"
    sources = load_jsonl(sources_path)
    source_by_markdown = {row.get("markdown_path"): row for row in sources}
    source_by_pdf = {binding.get("path"): (row, binding)
                     for row in sources for binding in row.get("pdf_bindings", [])}
    checked = []
    bundle_gaps = []
    for entry in manifest.get("files", []):
        rel = Path(entry["path"])
        path = (SOURCE_ROOT / rel).resolve()
        if SOURCE_ROOT.resolve() not in path.parents:
            raise CoverageError(f"source_manifest_path_escape:{entry['path']}")
        if path.is_file() and sha256(path) == entry.get("sha256"):
            status = "verified_in_bundle"
        elif not path.exists() and entry.get("kind") == "markdown_source":
            source = source_by_markdown.get(entry["path"])
            alternate = Path(source.get("original_markdown_path", "")) if source else None
            if alternate and alternate.is_file() and sha256(alternate) == entry.get("sha256"):
                status = "missing_bundle_copy_exact_hash_found_at_pinned_original"
                bundle_gaps.append({"path": entry["path"], "sha256": entry["sha256"],
                                    "alternate_exact_hash_verified": True})
            else:
                raise CoverageError(f"source_manifest_file_missing_without_exact_alternate:{entry['path']}")
        elif not path.exists() and entry.get("kind") == "pdf_source":
            binding_pair = source_by_pdf.get(entry["path"])
            binding = binding_pair[1] if binding_pair else None
            alternate = Path(binding.get("original_path", "")) if binding else None
            if alternate and alternate.is_file() and sha256(alternate) == entry.get("sha256"):
                status = "missing_bundle_copy_exact_hash_found_at_pinned_original"
                bundle_gaps.append({"path": entry["path"], "sha256": entry["sha256"],
                                    "alternate_exact_hash_verified": True})
            else:
                raise CoverageError(f"source_manifest_file_missing_without_exact_alternate:{entry['path']}")
        else:
            raise CoverageError(f"source_manifest_hash_mismatch:{entry['path']}")
        checked.append({"path": entry["path"], "sha256": entry["sha256"],
                        "kind": entry.get("kind"), "status": status})
    if len(sources) != manifest.get("pdf_count") or len(sources) != 37:
        raise CoverageError("expected_37_physical_pdf_source_records")
    return {
        "manifest_path": str(manifest_path.relative_to(ROOT)).replace("\\", "/"),
        "manifest_sha256": sha256(manifest_path),
        "sources_path": str(sources_path.relative_to(ROOT)).replace("\\", "/"),
        "sources_sha256": sha256(sources_path),
        "source_file_count_verified": len(checked),
        "source_files_missing_from_bundle": bundle_gaps,
        "bundle_integrity_status": "PARTIAL_WITH_EXACT_HASH_ALTERNATE" if bundle_gaps else "PASS",
        "pdf_part_count": len(sources),
        "instrument_count": manifest.get("instrument_count"),
        "markdown_count": manifest.get("markdown_count"),
        "files": checked,
        "source_approval": manifest.get("source_approval"),
        "current_legal_validity": manifest.get("current_legal_validity"),
    }, sources


def build_report() -> dict[str, Any]:
    from tools.data.verify_question_controller_current import verify_current_controller

    controller_verification = verify_current_controller(ROOT)
    if controller_verification.get("verified") is not True:
        raise CoverageError("current_controller_verification_failed")

    pointer = load_json(CURRENT_POINTER)
    controller_path = ROOT / pointer["controller_path"]
    train_path = ROOT / pointer["train_dataset_path"]
    if sha256(controller_path) != pointer["controller_sha256"]:
        raise CoverageError("current_controller_hash_mismatch")
    if sha256(train_path) != pointer["train_dataset_sha256"]:
        raise CoverageError("current_train_dataset_hash_mismatch")

    source_pin, sources = verify_source_manifest()
    source_by_doc = {row["doc_id"]: row for row in sources}
    markdown_status = {row["path"]: row["status"] for row in source_pin["files"]
                       if row["kind"] == "markdown_source"}
    pdf_status = {row["path"]: row["status"] for row in source_pin["files"]
                  if row["kind"] == "pdf_source"}
    rows = load_jsonl(train_path)
    if len(rows) != controller_verification["counts"]["train_admitted"]:
        raise CoverageError("train_row_count_mismatch")

    doc_counts: Counter[str] = Counter()
    instrument_counts: Counter[str] = Counter()
    family_counts: Counter[str] = Counter()
    document_family_counts: Counter[tuple[str, str]] = Counter()
    chunk_ids: dict[str, list[str]] = defaultdict(list)
    unit_ids: dict[str, list[str]] = defaultdict(list)
    doc_articles: dict[str, set[str]] = defaultdict(set)
    for row in rows:
        pos = _positive(row)
        doc_id = str(pos.get("doc_id", ""))
        source = source_by_doc.get(doc_id)
        if not source:
            raise CoverageError(f"positive_document_not_in_pinned_source_inventory:{doc_id}")
        instrument = str(source.get("canonical_instrument_id") or doc_id)
        family = str(pos.get("canonical_family") or "unresolved")
        doc_counts[doc_id] += 1
        instrument_counts[instrument] += 1
        family_counts[family] += 1
        document_family_counts[(doc_id, family)] += 1
        article = _article(family)
        if article:
            doc_articles[doc_id].add(article)
        if isinstance(pos.get("chunk_id"), str):
            chunk_ids[pos["chunk_id"]].append(str(row.get("id")))
        source_unit = pos.get("source_unit_id") or pos.get("source_content_hash")
        if isinstance(source_unit, str):
            unit_ids[source_unit].append(str(row.get("id")))

    part_rows = []
    instrument_parts: dict[str, list[str]] = defaultdict(list)
    for source in sources:
        doc_id = str(source["doc_id"])
        instrument = str(source.get("canonical_instrument_id") or doc_id)
        count = doc_counts[doc_id]
        instrument_parts[instrument].append(doc_id)
        part_rows.append({
            "physical_pdf_part_id": doc_id,
            "canonical_instrument_id": instrument,
            "part_id": source.get("part_id"),
            "train_question_count": count,
            "train_share": round(count / len(rows), 6) if rows else 0.0,
            "article_family_count": len(doc_articles[doc_id]),
            "cumulative_soft_stop": count >= POLICY["provisional_cumulative_stop_per_physical_pdf_part"],
            "next_wave_remaining_under_cumulative_stop": max(
                0, POLICY["provisional_cumulative_stop_per_physical_pdf_part"] - count),
            "current_coverage": "covered" if count else "zero_train_questions",
            "source_train_admission_metadata": source.get("train_admission"),
            "source_approval_metadata": source.get("source_approval"),
            "legal_validity_metadata": source.get("current_legal_validity"),
            "markdown_asset_status": markdown_status.get(source.get("markdown_path"), "missing_from_manifest"),
            "pdf_asset_status": pdf_status.get((source.get("pdf_bindings") or [{}])[0].get("path"), "missing_from_manifest"),
        })
    part_rows.sort(key=lambda r: (r["train_question_count"], r["physical_pdf_part_id"]))
    instruments = []
    for instrument, parts in sorted(instrument_parts.items()):
        count = instrument_counts[instrument]
        instruments.append({
            "canonical_instrument_id": instrument,
            "physical_pdf_parts": sorted(parts),
            "train_question_count": count,
            "train_share": round(count / len(rows), 6) if rows else 0.0,
            "current_coverage": "covered" if count else "zero_train_questions",
        })
    article_rows = [{"canonical_instrument_id": source_by_doc[doc].get("canonical_instrument_id", doc),
                     "physical_pdf_part_id": doc, "canonical_family": family,
                     "train_question_count": count}
                    for (doc, family), count in sorted(document_family_counts.items())]
    article_rows.sort(key=lambda r: (-r["train_question_count"], r["canonical_family"]))

    duplicate_chunks = {k: v for k, v in chunk_ids.items() if len(v) > 1}
    duplicate_units = {k: v for k, v in unit_ids.items() if len(v) > 1}
    structural = load_json(STRUCTURAL_DENOMINATOR)
    source_body = load_json(SOURCE_BODY_DENOMINATOR)
    return {
        "schema": "question-pool-document-coverage-v1",
        "revision": "document-coverage-r2",
        "current_controller_revision": pointer["revision"],
        "current_controller_verified": True,
        "train_question_count": len(rows),
        "physical_pdf_parts_total": len(sources),
        "physical_pdf_parts_with_train": sum(1 for r in part_rows if r["train_question_count"]),
        "physical_pdf_parts_zero_train": sum(1 for r in part_rows if not r["train_question_count"]),
        "physical_pdf_part_coverage_ratio": round(sum(1 for r in part_rows if r["train_question_count"]) / len(sources), 6),
        "canonical_instruments_total": len(instrument_parts),
        "canonical_instruments_with_train": sum(1 for r in instruments if r["train_question_count"]),
        "canonical_instruments_zero_train": sum(1 for r in instruments if not r["train_question_count"]),
        "source_manifest": source_pin,
        "input_pins": {
            "current_pointer": {"path": str(CURRENT_POINTER.relative_to(ROOT)).replace("\\", "/"), "sha256": sha256(CURRENT_POINTER)},
            "train_dataset": {"path": str(train_path.relative_to(ROOT)).replace("\\", "/"), "sha256": sha256(train_path)},
            "structural_inventory": {"path": str(STRUCTURAL_DENOMINATOR.relative_to(ROOT)).replace("\\", "/"), "sha256": sha256(STRUCTURAL_DENOMINATOR)},
            "source_body_inventory": {"path": str(SOURCE_BODY_DENOMINATOR.relative_to(ROOT)).replace("\\", "/"), "sha256": sha256(SOURCE_BODY_DENOMINATOR)},
        },
        "semantic_denominator": {
            "structural_coverage_inventory_gate": structural.get("gate"),
            "verified_denominator_units": structural.get("verified_denominator_units"),
            "coverage_percent": structural.get("coverage_percent"),
            "source_body_inventory_gate": source_body.get("gate"),
            "verified_semantic_denominator": source_body.get("verified_semantic_denominator"),
            "coverage_percent_source_body": source_body.get("coverage_percent"),
            "interpretation": "PDF coverage counts presence of at least one admitted question only. No per-document proposition capacity or optimal lifetime quota can be inferred from structural chunk/body counts.",
        },
        "quota_policy": POLICY,
        "concentration": {
            "top_document_parts": sorted(part_rows, key=lambda r: (-r["train_question_count"], r["physical_pdf_part_id"]))[:10],
            "duplicate_positive_chunk_ids": duplicate_chunks,
            "duplicate_positive_source_units": duplicate_units,
            "interpretation": "Repeated chunk identity is a review flag, not proof that two questions have the same proposition. Inspect fact/question content before deduplicating.",
        },
        "physical_pdf_parts": part_rows,
        "canonical_instruments": sorted(instruments, key=lambda r: (-r["train_question_count"], r["canonical_instrument_id"])),
        "article_families": article_rows,
        "next_wave_selection_contract": {
            "target": 50,
            "hard_part_cap": POLICY["max_per_physical_pdf_part_per_wave"],
            "hard_instrument_cap": POLICY["max_per_canonical_instrument_per_wave"],
            "hard_article_cap": POLICY["max_per_article_family_per_wave"],
            "sort_rule": "After all source/split/Gold/proposition gates, order candidates by lowest current part count, then lowest instrument count, then lowest article count; use stable ID as tie-breaker.",
            "fill_rule": POLICY["underfill_rule"],
            "zero_count_rule": POLICY["eligibility_rule"],
            "no_authority_to_relax": True,
            "candidate_contract_required_gate_booleans": list(REQUIRED_CANDIDATE_GATES),
            "candidate_contract_requires_sha256_for_each_gate_receipt": True,
            "candidate_contract_requires_question_and_positive_passage_sha256": True,
        },
    }


def render_markdown(report: dict[str, Any]) -> str:
    lines = [
        "# Train question coverage and document quotas",
        "",
        f"Revision: `{report['revision']}` · current controller: `{report['current_controller_revision']}`",
        "",
        f"**Current:** {report['train_question_count']} admitted TRAIN questions; coverage by physical PDF part "
        f"{report['physical_pdf_parts_with_train']}/{report['physical_pdf_parts_total']} "
        f"({report['physical_pdf_part_coverage_ratio']:.1%}); canonical instruments "
        f"{report['canonical_instruments_with_train']}/{report['canonical_instruments_total']}.",
        "",
        "This measures whether a PDF part has any admitted question. It is not proposition coverage. The source inventory says approval and current legal validity are not assessed; the semantic denominator is unverified, so it cannot support an optimal lifetime quota.",
        "",
        f"Source bundle status: `{report['source_manifest']['bundle_integrity_status']}`; {len(report['source_manifest']['source_files_missing_from_bundle'])} local source copies are absent, but exact-hash copies were verified at their manifest-pinned original paths.",
        "",
        "## Provisional batch guardrails",
        "",
        "- At most **5 per physical PDF part**, **8 per canonical instrument** across parts, and **2 per article family** in a 50-question wave.",
        "- Current source parts with zero TRAIN questions rank first only after source, road-domain, exact split, protected-scope, distinct-proposition, and runtime-pair gates pass.",
        "- Do not exceed **40 cumulative TRAIN questions per physical PDF part** without a verified distinct-proposition capacity record and a review receipt. This is a temporary concentration stop (20% of the lower 200-question working target), not a claim about legal content capacity.",
        "- If those caps leave fewer than 50 eligible questions, publish fewer. Never fill by paraphrase, reusing a passage, or moving Gold/heldout material.",
        "",
        "## Current counts by physical PDF part",
        "",
        "| PDF part | Instrument | TRAIN | Share | Articles | Status |",
        "|---|---|---:|---:|---:|---|",
    ]
    for row in report["physical_pdf_parts"]:
        lines.append(f"| {row['physical_pdf_part_id']} | {row['canonical_instrument_id']} | {row['train_question_count']} | {row['train_share']:.1%} | {row['article_family_count']} | {row['current_coverage']} |")
    lines += ["", "## Counts by canonical instrument", "", "| Instrument | PDF parts | TRAIN | Share | Status |", "|---|---|---:|---:|---|"]
    for row in report["canonical_instruments"]:
        lines.append(f"| {row['canonical_instrument_id']} | {', '.join(row['physical_pdf_parts'])} | {row['train_question_count']} | {row['train_share']:.1%} | {row['current_coverage']} |")
    lines += [
        "", "## Limitations", "",
        f"- Structural denominator gate: `{report['semantic_denominator']['structural_coverage_inventory_gate']}`; verified units: `{report['semantic_denominator']['verified_denominator_units']}`.",
        f"- Source-body denominator gate: `{report['semantic_denominator']['source_body_inventory_gate']}`; verified proposition denominator: `{report['semantic_denominator']['verified_semantic_denominator']}`.",
        "- A zero-count PDF is not automatically eligible; some sources may be forms, protected, split-pending, or outside the road-traffic scope.",
        "- Report is tied to exact current controller and source manifest hashes; it does not certify legal validity or model training.",
        "",
    ]
    return "\n".join(lines)


def render_html(report: dict[str, Any]) -> str:
    rows = "\n".join(
        "<tr><td>" + "</td><td>".join(html.escape(str(v)) for v in (
            r["physical_pdf_part_id"], r["canonical_instrument_id"], r["train_question_count"],
            f"{r['train_share']:.1%}", r["article_family_count"], r["current_coverage"])) + "</td></tr>"
        for r in report["physical_pdf_parts"])
    return f"""<!doctype html><meta charset='utf-8'><title>Train coverage r2</title>
<style>body{{font:15px system-ui;max-width:1280px;margin:32px auto;padding:0 18px;color:#182330;background:#f3f7f7}}table{{border-collapse:collapse;width:100%;background:white}}th,td{{border:1px solid #cbd6d8;padding:8px;text-align:left}}th{{position:sticky;top:0;background:#e0f1ed}}.warn{{padding:14px;background:#fff4da;border-left:4px solid #e6a800}}.stat{{font-size:20px;font-weight:650}}</style>
<h1>Độ phủ và giới hạn câu TRAIN theo văn bản</h1>
<p class='stat'>{report['train_question_count']} câu · {report['physical_pdf_parts_with_train']}/{report['physical_pdf_parts_total']} phần PDF có câu ({report['physical_pdf_part_coverage_ratio']:.1%}) · {report['canonical_instruments_with_train']}/{report['canonical_instruments_total']} văn bản</p>
<div class='warn'>Mẫu số mệnh đề đủ điều kiện chưa được xác minh. Quota dưới đây là trần chống lệch cho từng batch, không phải số câu tối ưu/lifetime của từng luật.</div>
<p>Bundle nguồn: {html.escape(report['source_manifest']['bundle_integrity_status'])}; {len(report['source_manifest']['source_files_missing_from_bundle'])} file không nằm trong bundle local nhưng có bản gốc khớp hash ở đường dẫn manifest đã pin.</p>
<h2>Trần batch 50</h2><ul><li>Tối đa 5 câu/PDF-part</li><li>Tối đa 8 câu/văn bản gộp các part</li><li>Tối đa 2 câu/Điều</li><li>Ưu tiên nguồn đủ điều kiện đang có 0 câu, rồi đến nguồn có ít câu nhất</li><li>Nếu quota chỉ cho phép ít hơn 50 thì giữ batch nhỏ hơn, không bù bằng paraphrase</li></ul>
<h2>Đếm theo phần PDF</h2><table><thead><tr><th>PDF-part</th><th>Văn bản</th><th>TRAIN</th><th>Tỷ lệ</th><th>Số Điều</th><th>Trạng thái</th></tr></thead><tbody>{rows}</tbody></table>
<p>Chi tiết theo instrument/Điều và input hashes nằm trong coverage.json. Số 0 là chưa có câu TRAIN, không đồng nghĩa nguồn đủ điều kiện hoặc nên đưa vào TRAIN.</p>"""


def write_report(output: Path) -> dict[str, Any]:
    if output.exists():
        raise CoverageError(f"output_already_exists:{output}")
    report = build_report()
    output.mkdir(parents=True)
    (output / "coverage.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (output / "coverage.md").write_text(render_markdown(report), encoding="utf-8")
    (output / "index.html").write_text(render_html(report), encoding="utf-8")
    outputs = {p.name: sha256(p) for p in sorted(output.iterdir()) if p.is_file()}
    manifest = {"schema": "question-pool-document-coverage-manifest-v1",
                "inputs": report["input_pins"], "source_manifest_sha256": report["source_manifest"]["manifest_sha256"],
                "outputs": outputs, "provider_calls": 0, "gold_test_text_opened": False}
    (output / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path("reports/question-pool-controller-v2/document-coverage-r2"))
    args = parser.parse_args()
    output = args.output if args.output.is_absolute() else ROOT / args.output
    report = write_report(output)
    print(json.dumps({"output": str(output), "revision": report["revision"],
                      "train_questions": report["train_question_count"],
                      "pdf_parts_with_train": report["physical_pdf_parts_with_train"],
                      "pdf_parts_total": report["physical_pdf_parts_total"],
                      "instruments_with_train": report["canonical_instruments_with_train"],
                      "instruments_total": report["canonical_instruments_total"],
                      "provider_calls": 0}, ensure_ascii=False))


if __name__ == "__main__":
    main()
