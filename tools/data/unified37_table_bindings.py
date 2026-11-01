"""Reconcile inherited table evidence to immutable copied PDF identities."""
import argparse
from collections import Counter
import json
from pathlib import Path
import re

from tools.data.unified37_tables import digest, inherited_disposition, load_jsonl


def bind_record(record, pdf, historical_pdf_hash, corrections):
    reasons = []
    bound = bool(pdf and historical_pdf_hash and historical_pdf_hash == pdf["sha256"])
    if not bound:
        reasons.append("pdf_hash_mismatch" if historical_pdf_hash and pdf else "historical_pdf_identity_missing")
    pages = record.get("pages") or list(range(record.get("page_start", 0), record.get("page_end", record.get("page_start", 0)) + 1))
    if not pages or min(pages) < 1:
        reasons.append("page_mapping_missing")
    elif pdf and max(pages) > pdf["page_count"]:
        reasons.append("page_out_of_range")
    reasons += [x for x in inherited_disposition(record, {record.get("doc_id")}) if x != "historical_edition_pdf_binding_not_reconciled"]
    return dict(raw_record=record, source_pdf_identity_bound=bound, pdf_binding=pdf, historical_pdf_sha256=historical_pdf_hash, pages=pages,
                inherited_review=record.get("review_status"), new_visual_fidelity_verified=False, source_corrections=corrections, blocked_reasons=reasons)


def contextual_unit(binding):
    r = binding["raw_record"]
    reasons = list(binding["blocked_reasons"])
    cells = dict(r.get("source_cells") or r.get("raw_cells") or {})
    if not isinstance(cells, dict):
        cells = {}
    form = any(w in r.get("table_type", "") for w in ("form", "checklist"))
    subject = r.get("subject")
    for correction in binding["source_corrections"]:
        if correction.get("subject") == subject and correction.get("field") in cells:
            cells[correction["field"]] = correction["normalized"]
    caption = r.get("caption") or r.get("section")
    notes = r.get("notes", "")
    if not caption:
        reasons.append("caption_missing")
    if not cells and not form:
        reasons.append("labeled_cells_missing")
    quantity_keys = [k for k, v in cells.items() if re.search(r"\d", str(v)) and re.search(r"Price|Amount|Mức|Giá|Khối lượng|Chiều|Dung tích|Tỷ lệ|Số lượng", k, re.I)]
    unit_text = " ".join([str(notes), str(caption), *cells.keys()])
    units = re.findall(r"(?:Unit|Đơn vị tính|Đơn vị)\s*:\s*([^.;\n]+)", unit_text, re.I)
    physical_unit = bool(units or re.search(r"đồng|\bkg\b|\bmm\b|\bcm\b|\bkm\b|\btấn\b|%", unit_text, re.I))
    if quantity_keys and not physical_unit and not form:
        reasons.append("quantity_unit_missing")
    if binding["inherited_review"] not in {"verified", "verified_visual", "verified_manual_source"}:
        reasons.append("inherited_review_not_accepted")
    prefix = f"{r.get('doc_id')}; {r.get('table_id')}; PDF page(s) {binding['pages']}; {caption or '[unresolved title]'}"
    if subject:
        prefix += "; subject: " + subject
    if r.get("category"):
        prefix += "; inherited category: " + str(r["category"])
    if form:
        statement = prefix + "; form schema fields only: " + "; ".join(cells)
    else:
        statement = prefix + "; " + "; ".join(f"{k}: {v if v != '' else '[blank, not zero]'}" for k, v in cells.items())
        if any(v == "" for v in cells.values()):
            reasons.append("empty_cell_unresolved")
        if not quantity_keys and any(re.search(r"\d", str(v)) for v in cells.values()):
            statement += "; numeric code/ordinal values are identifiers, not amounts"
    if notes:
        statement += "; source notes: " + notes
    return dict(binding, unit_id=r.get("fact_id") or r.get("table_id"), statement=statement, kind="form_schema" if form else "contextual_inherited_row",
                blocked_reasons=sorted(set(reasons)), source_relative_usable=not reasons, train_admitted=False, current_law_certified=False)


def resolve_path(pointer, roots):
    p = Path(pointer)
    for candidate in [p, *(root / p for root in roots)]:
        if candidate.is_file():
            return candidate
    return None


def build(bundle=Path("data/laws/unified37/v1")):
    target = bundle / "tables/current-bindings-v1"
    if target.exists():
        raise FileExistsError(target)
    repo = Path.cwd()
    external = Path("C:/PROJECT/GP-corpus-clean-v2")
    roots = [repo, external]
    sources = {r["doc_id"]: r for r in load_jsonl(bundle / "sources.jsonl")}
    metadata = {}
    # This manifest contains explicit source PDF pointers and user corrections.
    manifest_path = repo / "data/laws/curation/tables_v1/all_20260909/manifest.jsonl"
    for row in load_jsonl(manifest_path):
        metadata[row["table_id"]] = row
    # Fee manifest explicitly maps document IDs to raw PDF relative paths.
    import yaml
    fee_path = external / "data/laws/workspace_v2/review/fee_six_manifest.yaml"
    fee = {r["doc_id"]: external / "data/laws/raw" / r["relative_path"] for r in yaml.safe_load(fee_path.read_text(encoding="utf-8"))["entries"]}
    fee_table_metadata = {}
    for relative in ("semantic", "semantic_second"):
        path = external / f"data/laws/workspace_v2/review/fee_six_pipeline/tables/{relative}/table_manifest.jsonl"
        for row in load_jsonl(path):
            row = dict(row, _artifact_path=str(path), _artifact_sha256=digest(path.read_bytes()))
            fee_table_metadata[row["table_id"]] = row
    evidence = load_jsonl(bundle / "tables/inherited-evidence.jsonl")
    bindings, units = [], []
    for e in evidence:
        r = e["raw_record"]
        meta = metadata.get(r["table_id"], {})
        pointer = meta.get("source_pdf") or r.get("source_pdf")
        old_pdf = resolve_path(pointer, roots) if pointer else fee.get(r["doc_id"])
        historical_hash = digest(old_pdf.read_bytes()) if old_pdf and old_pdf.is_file() else None
        candidates = sources.get(r["doc_id"], {}).get("pdf_bindings", [])
        pdf = next((p for p in candidates if p["sha256"] == historical_hash), candidates[0] if len(candidates) == 1 else None)
        if pdf and digest((bundle / pdf["path"]).read_bytes()) != pdf["sha256"]:
            raise ValueError("copied PDF bytes mismatch")
        merged = dict(r)
        for key in ("caption", "table_type", "notes", "row_page_map"):
            if key not in merged and key in meta:
                merged[key] = meta[key]
        fee_meta = fee_table_metadata.get(r["table_id"], {})
        if not merged.get("caption") and fee_meta.get("title"):
            merged["caption"] = fee_meta["title"]
        binding = bind_record(merged, pdf, historical_hash, meta.get("source_corrections", []))
        binding.update(evidence_artifact=e["artifact_path"], evidence_artifact_sha256=e["artifact_sha256"], evidence_line=e["artifact_line"],
                       original_raw_record=r,
                       historical_source_pdf=str(old_pdf) if old_pdf else None, metadata_artifact=str(manifest_path), metadata_artifact_sha256=digest(manifest_path.read_bytes()),
                       fee_manifest_artifact=str(fee_path) if not pointer and r["doc_id"] in fee else None,
                       fee_manifest_sha256=digest(fee_path.read_bytes()) if not pointer and r["doc_id"] in fee else None,
                       fee_table_metadata_artifact=fee_meta.get("_artifact_path"), fee_table_metadata_sha256=fee_meta.get("_artifact_sha256"),
                       historical_source_hash=meta.get("source_hash"), historical_source_hash_type="retained opaque sidecar hash; not assumed PDF hash")
        bindings.append(binding)
        if e["origin"] == "inherited_fact":
            units.append(contextual_unit(binding))
    target.mkdir()
    def write(path, rows):
        path.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")
    write(target / "bindings.jsonl", bindings)
    write(bundle / "semantic/inherited-context-units-v1.jsonl", units)
    summary = dict(evidence_rows=len(bindings), identity_bound=sum(r["source_pdf_identity_bound"] for r in bindings), inherited_fact_units=len(units),
                   source_relative_usable=sum(u["source_relative_usable"] for u in units), blocked_units=sum(not u["source_relative_usable"] for u in units),
                   blocked_reasons=dict(Counter(reason for u in units for reason in u["blocked_reasons"])),
                   inherited_review_counts=dict(Counter(u["inherited_review"] for u in units)), provider_calls=0, train_admitted=0, current_law_certified=False)
    (target / "summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    return summary


if __name__ == "__main__":
    parser = argparse.ArgumentParser(__doc__)
    parser.add_argument("--bundle", type=Path, default=Path("data/laws/unified37/v1"))
    print(json.dumps(build(**vars(parser.parse_args())), indent=2))
