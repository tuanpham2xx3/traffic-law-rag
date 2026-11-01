"""Read-only unified source/relationship/table checks and explicit release gate."""
from __future__ import annotations

import argparse
import hashlib
import json
from collections import Counter
from pathlib import Path, PurePosixPath, PureWindowsPath

from tools.data.unified37_tables import extract_tables, render_table_units
from tools.data.unified37_table_bindings import contextual_unit
from tools.data.unified37_verified_tables import render_verified_units
from tools.data.unified37_fee_context import apply_context, record_hash


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def verify_receipt_pin(path: Path, reviewed_sha256: str) -> None:
    """A self-consistent re-render cannot approve a changed reviewer receipt."""
    if sha(path) != reviewed_sha256:
        raise ValueError("reviewed_receipt_pin_mismatch:" + str(path))


def readjl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def safe_path(base: Path, relative: str) -> Path:
    p = PurePosixPath(relative.replace("\\", "/"))
    candidate = base / Path(p)
    if p.is_absolute() or PureWindowsPath(relative).drive or ".." in p.parts or not candidate.resolve().is_relative_to(base.resolve()):
        raise ValueError("unsafe_manifest_path")
    return candidate


def verify_manifest(base: Path, manifest: dict) -> int:
    seen = set()
    for row in manifest["files"]:
        if row["path"] in seen:
            raise ValueError("duplicate_manifest_path")
        seen.add(row["path"])
        path = safe_path(base, row["path"])
        if sha(path) != row["sha256"]:
            raise ValueError("hash_mismatch:" + row["path"])
        if "size_bytes" in row and path.stat().st_size != row["size_bytes"]:
            raise ValueError("size_mismatch:" + row["path"])
    return len(seen)


def verify_quote_witness(bundle: Path, witness: dict) -> None:
    path = safe_path(bundle, witness["markdown_path"])
    if sha(path) != witness["markdown_sha256"]:
        raise ValueError("quote_source_hash_mismatch")
    text = path.read_bytes().decode("utf-8")
    quote = text[witness["character_start"]:witness["character_end"]]
    if quote != witness["exact_source_excerpt"]:
        raise ValueError("quote_offset_mismatch")
    if hashlib.sha256(quote.encode()).hexdigest() != witness["exact_source_excerpt_sha256"]:
        raise ValueError("quote_excerpt_hash_mismatch")


def readiness(*, usable_units: int, blocked_units: int, unbound_relations: int) -> dict:
    return {"gate": "STOP_NOT_MET_TABLE_OR_RELATION_BINDING" if blocked_units or unbound_relations else "PASS_UNIFIED37_SOURCE_CONTEXT",
        "source_relative_usable_units": usable_units, "blocked_inherited_units": blocked_units,
        "unbound_source_relations": unbound_relations, "train_ready": False,
        "current_law_certified": False, "provider_calls": 0}


def verify_bundle(bundle: Path) -> dict:
    approval_path = Path("reports/corpus-unification37-v1/reviewed-artifact-pins.json")
    approval = json.loads(approval_path.read_text(encoding="utf-8"))
    for relative, expected in approval["reviewed_bundle_artifacts"].items():
        verify_receipt_pin(safe_path(bundle, relative), expected)
    for external, expected in approval["reviewed_external_artifacts"].items():
        verify_receipt_pin(Path(external), expected)
    manifest = json.loads((bundle / "source-manifest.json").read_text(encoding="utf-8"))
    source_file_count = verify_manifest(bundle, manifest)
    sources = readjl(bundle / "sources.jsonl")
    docs = readjl(bundle / "documents.jsonl")
    if len(sources) != 37 or len(docs) != 33 or len({s["source_id"] for s in sources}) != 37:
        raise ValueError("source_inventory_not_37_33")
    if {d["instrument_id"] for d in docs} != {s["instrument_id"] for s in sources}:
        raise ValueError("document_registry_mismatch")
    for source in sources:
        if sha(safe_path(bundle, source["markdown_path"])) != source["markdown_sha256"]:
            raise ValueError("source_registry_hash_mismatch")
        for pdf in source["pdf_bindings"]:
            if sha(safe_path(bundle, pdf["path"])) != pdf["sha256"]:
                raise ValueError("pdf_registry_hash_mismatch")
    manifests_checked = []
    for relative in ("relationships/manifest.json", "relationships/current-bindings-v1/manifest.json"):
        p = bundle / relative
        m = json.loads(p.read_text(encoding="utf-8"))
        verify_manifest(p.parent, m)
        manifests_checked.append({"path": relative, "sha256": sha(p)})
    relations = readjl(bundle / "relationships/legal-effects.jsonl")
    bindings = readjl(bundle / "relationships/current-bindings-v1/bindings.jsonl")
    if len(relations) != 533 or {r["edge_id"] for r in relations} != {b["edge_id"] for b in bindings}:
        raise ValueError("relationship_binding_identity_mismatch")
    witness_count = 0
    for row in bindings:
        if row.get("train_admitted") is not False or row.get("current_legal_validity_certified") is not False:
            raise ValueError("unverified_relation_promoted")
        for key in ("source_quote", "target_quote"):
            for witness in row[key].get("matches", []):
                verify_quote_witness(bundle, witness)
                witness_count += 1
    tables = readjl(bundle / "tables/markdown-tables.jsonl")
    table_map = {t["table_id"]: t for t in tables}
    regenerated, regenerated_units = [], []
    for source in sources:
        raw = safe_path(bundle, source["markdown_path"]).read_bytes()
        found = extract_tables(raw.decode("utf-8-sig"), dict(source, source_bytes_sha256=source["markdown_sha256"]))
        regenerated.extend(found)
        regenerated_units.extend(u for t in found for u in render_table_units(t))
    if len(table_map) != len(tables) or {t["table_id"] for t in regenerated} != set(table_map):
        raise ValueError("table_rescan_identity_mismatch")
    for table in regenerated:
        old = table_map[table["table_id"]]
        for field in ("raw_table", "raw_source_slice_utf8_hex", "page", "header", "data_rows", "unit_evidence", "notes"):
            if old.get(field) != table.get(field):
                raise ValueError("table_source_rescan_mismatch:" + field)
    original_units = readjl(bundle / "semantic/table-units.jsonl")
    if {u["unit_id"]: u for u in original_units} != {u["unit_id"]: u for u in regenerated_units}:
        raise ValueError("draft_table_semantic_replay_mismatch")
    inherited = readjl(bundle / "semantic/inherited-context-units-v1.jsonl")
    artifact_cache = {}
    for unit in inherited:
        artifact_path = Path(unit["evidence_artifact"])
        key = str(artifact_path)
        if key not in artifact_cache:
            if sha(artifact_path) != unit["evidence_artifact_sha256"]:
                raise ValueError("inherited_evidence_artifact_hash_mismatch")
            artifact_cache[key] = readjl(artifact_path)
        raw_record = artifact_cache[key][unit["evidence_line"] - 1]
        if raw_record != unit["original_raw_record"]:
            raise ValueError("inherited_original_record_mismatch")
        replay = contextual_unit(unit)
        if replay["statement"] != unit["statement"] or replay["source_relative_usable"] != unit["source_relative_usable"]:
            raise ValueError("inherited_semantic_replay_mismatch")
        if unit["source_relative_usable"]:
            pdf = unit["pdf_binding"]
            if unit["blocked_reasons"] or not unit["source_pdf_identity_bound"] or sha(bundle / pdf["path"]) != unit["historical_pdf_sha256"]:
                raise ValueError("usable_inherited_unit_without_source_binding")
        if unit["train_admitted"] is not False or unit["current_law_certified"] is not False:
            raise ValueError("table_source_admission_conflated_with_train")
    review_path = Path("reports/corpus-unification37-v1/visual/TT155-p6-review.json")
    visual_review = json.loads(review_path.read_text(encoding="utf-8"))
    tt155 = table_map[visual_review["table_id"]]
    replay_visual = render_verified_units(tt155, visual_review, (bundle / tt155["source"]["markdown_path"]).read_text(encoding="utf-8"))
    visual = readjl(bundle / "semantic/verified-table-units-v1.jsonl")
    if visual != replay_visual or sha(Path(visual_review["image_path"])) != visual_review["image_sha256"]:
        raise ValueError("visual_table_meaning_replay_mismatch")
    fees_path = bundle / "semantic/fee-context-units-v1.jsonl"
    fees = readjl(fees_path) if fees_path.exists() else []
    # Recovered fee units replace only their exact historical IDs. Full table
    # interpretation is never inferred from this count alone.
    inherited_by_id = {u["unit_id"]: u for u in inherited}
    for recovered in fees:
        if recovered.get("unit_id") not in inherited_by_id:
            raise ValueError("recovered_fee_unit_identity_missing")
        if record_hash(recovered["raw_record"]) != record_hash(inherited_by_id[recovered["unit_id"]]["raw_record"]):
            raise ValueError("fee_overlay_raw_source_changed")
        if recovered.get("source_relative_usable") is True:
            if recovered.get("blocked_reasons"):
                raise ValueError("recovered_fee_unit_still_blocked")
            receipt = recovered["visual_context_receipt"]
            for image in receipt["visual_images"]:
                if sha(Path(image["path"])) != image["sha256"]:
                    raise ValueError("fee_visual_image_hash_mismatch")
            if sha(bundle / recovered["pdf_binding"]["path"]) != receipt["pdf_sha256"]:
                raise ValueError("fee_visual_pdf_hash_mismatch")
            replay = apply_context(inherited_by_id[recovered["unit_id"]], receipt)
            if replay["statement"] != recovered["statement"] or replay["source_relative_usable"] is not True:
                raise ValueError("fee_visual_context_replay_mismatch")
        inherited_by_id[recovered["unit_id"]] = recovered
    usable_inherited = sum(u.get("source_relative_usable") is True for u in inherited_by_id.values())
    blocked_inherited = len(inherited_by_id) - usable_inherited
    relation_summary = json.loads((bundle / "relationships/current-bindings-v1/summary.json").read_text(encoding="utf-8"))
    actual_statuses = Counter(row["source_quote"]["status"] for row in bindings)
    if dict(actual_statuses) != relation_summary["source_quote_status_counts"]:
        raise ValueError("relation_source_status_summary_mismatch")
    for row in bindings:
        if row["source_quote"]["status"] == "PASS_UNIQUE_CURRENT_MARKDOWN_QUOTE" and len(row["source_quote"].get("matches", [])) != 1:
            raise ValueError("unique_quote_status_cardinality_mismatch")
    bound = actual_statuses.get("PASS_UNIQUE_CURRENT_MARKDOWN_QUOTE", 0)
    result = readiness(usable_units=usable_inherited + len(visual), blocked_units=blocked_inherited, unbound_relations=len(relations) - bound)
    result.update({"source_bundle_gate": "PASS_IMMUTABLE_37_FILE_BUNDLE", "source_files": len(sources),
        "logical_instruments": len(docs), "pdfs": manifest["pdf_count"], "source_manifest_files_verified": source_file_count,
        "source_manifest_sha256": sha(bundle / "source-manifest.json"),
        "reviewed_artifact_approval_sha256": sha(approval_path),
        "relationship_effects": len(relations), "relationship_current_source_quotes_bound": bound,
        "relationship_exact_offset_witnesses_rechecked": witness_count,
        "markdown_table_candidates": len(tables), "draft_table_units_replayed": len(original_units),
        "inherited_table_fact_units": len(inherited), "reusable_inherited_after_overlays": usable_inherited,
        "new_visual_cell_units": len(visual), "fee_overlay_rows": len(fees),
        "recovered_fee_units": sum(f.get("source_relative_usable") is True for f in fees),
        "source_table_rescan_gate": "PASS_RAW_SOURCE_AND_RENDER_REPLAY", "submanifests_checked": manifests_checked,
        "limits": ["Pipe blocks are table candidates, not a verified logical PDF-table denominator", "Source-relative usable units are not TRAIN-admitted pairs", "Current-law legal effects and full37-file table fidelity remain unresolved where explicitly blocked"],
        "reviewer": "Codex /root", "gold_test_contents_opened": False})
    return result


def main() -> None:
    parser = argparse.ArgumentParser(__doc__)
    parser.add_argument("--bundle", type=Path, default=Path("data/laws/unified37/v1"))
    parser.add_argument("--report", type=Path)
    args = parser.parse_args()
    summary = verify_bundle(args.bundle)
    if args.report:
        if args.report.exists():
            raise FileExistsError("final report is immutable; use a new revision")
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=True, indent=2))


if __name__ == "__main__":
    main()
