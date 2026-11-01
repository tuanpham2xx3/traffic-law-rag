"""Conservative source-relative table inventory. No automatic PDF certification."""
from __future__ import annotations

import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def extract_tables(text: str, source: dict) -> list[dict]:
    """Retain exact UTF-8 table slices and unstripped cell evidence.

    Source hash is a hash of original file bytes when supplied as
    source_bytes_sha256, otherwise of the provided text encoded as UTF-8.
    """
    expected = source.get("markdown_sha256") or source.get("source_sha256")
    if expected and expected != source.get("source_bytes_sha256", digest(text.encode())):
        raise ValueError("source hash mismatch")
    lines = text.splitlines(keepends=True)
    result, page, caption, i = [], None, None, 0
    while i < len(lines):
        line = lines[i]
        marker = re.search(r"tc_page:\s*(\d+)", line)
        if marker:
            page = int(marker[1])
        if line.startswith("#"):
            caption = line.strip().lstrip("# ")
        if not line.lstrip().startswith("|"):
            i += 1
            continue
        start = i
        while i < len(lines) and lines[i].lstrip().startswith("|"):
            i += 1
        raw = "".join(lines[start:i]).rstrip("\r\n")
        raw_cells = [s.strip().strip("|").split("|") for s in raw.splitlines()]
        cells = [[c.strip() for c in row] for row in raw_cells]
        separators = [j for j, row in enumerate(cells) if all(re.fullmatch(r":?-{2,}:?", c.replace(" ", "")) for c in row)]
        header = cells[0] if separators and separators[0] == 1 else None
        repeated = [j for j, row in enumerate(cells) if header and row == header and j > 1]
        context = "".join(lines[max(0, start - 12):start])
        following = []
        for trailing in lines[i:]:
            if trailing.lstrip().startswith(("#", "|", "<!-- tc_page:")):
                break
            following.append(trailing)
        notes = "".join(following).strip()
        # Only explicitly labeled unit lines qualify; numeric category text is not a unit.
        units = list(dict.fromkeys(m.strip() for m in re.findall(r"(?:Unit|Đơn vị tính|Đơn vị)\s*:\s*([^\r\n]+)", context, re.I)))
        form = bool(re.search(r"\.{4,}|Form\s*:|Mẫu số|Họ và tên|chữ ký", raw + "\n" + context, re.I))
        reasons = []
        if not header:
            reasons.append("multirow_header_unresolved" if separators and separators[0] > 1 else "header_missing")
        data = [(j, row) for j, row in enumerate(cells) if j not in separators and j not in repeated and not(header and j == 0)]
        numeric = any(re.search(r"\d", c) for _, row in data for c in row)
        if len(set(map(len, cells))) > 1:
            reasons.append("column_count_mismatch")
        if any(not c for _, row in data for c in row):
            reasons.append("empty_cells_unresolved")
        if header and any(not c for c in header):
            reasons.append("merged_header_unresolved")
        if numeric and not form:
            if not units:
                reasons.append("unit_missing")
            elif len(units) > 1:
                reasons.append("unit_ambiguous")
        if not caption:
            reasons.append("caption_missing")
        if page is None:
            reasons.append("page_missing")
        if re.search(r"(?:Article|Điều)\s*\d+", notes, re.I):
            reasons.append("external_context_dependency_unresolved")
        if not source.get("current_source_binding_verified", False):
            reasons.append("current_pdf_binding_unverified")
        table_id = f"{source.get('doc_id', 'unknown')}::L{start + 1}"
        result.append(dict(table_id=table_id, origin="markdown_pipe_triage", source=dict(source), page=page, caption=caption,
                           line_start=start + 1, line_end=i, raw_table=raw, raw_table_utf8_hex=raw.encode().hex(), raw_table_sha256=digest(raw.encode()),
                           raw_source_slice_utf8_hex="".join(lines[start:i]).encode().hex(), notes=notes,
                           raw_cells=raw_cells, cells=cells, header=header, data_rows=[dict(row_index=j, cells=row) for j, row in data],
                           repeated_header_rows=repeated, unit_evidence=units, context_before=context, kind="form" if form else "table",
                           blocked_reasons=reasons, inherited_review=None, current_source_binding_verified=source.get("current_source_binding_verified", False),
                           semantic_admitted=False))
    return result


def render_table_units(table: dict) -> list[dict]:
    source = table["source"]
    prefix = f"{source.get('doc_id', 'unknown')}; part {source.get('part_id')}; page {table.get('page')}; {table.get('caption') or 'caption unresolved'}"
    common = dict(table_id=table["table_id"], source=source, page=table.get("page"), blocked_reasons=table["blocked_reasons"],
                  current_source_binding_verified=table.get("current_source_binding_verified", False), inherited_review=table.get("inherited_review"))
    if table["kind"] == "form":
        return [dict(common, unit_id=table["table_id"] + "::schema", kind="form_schema", statement=prefix + "; fields: " + "; ".join(table.get("header") or ["unresolved"]), semantic_admitted=not table["blocked_reasons"])]
    result = []
    for row in table["data_rows"]:
        header = table.get("header") or []
        labeled = [f"{header[j] if j < len(header) and header[j] else 'UNRESOLVED_COLUMN_' + str(j + 1)}: {v if v else '[empty; unresolved]'}" for j, v in enumerate(row["cells"])]
        statement = prefix + "; " + "; ".join(labeled)
        if table["unit_evidence"]:
            statement += "; explicit unit context: " + " / ".join(table["unit_evidence"])
        if table.get("notes"):
            statement += "; notes: " + str(table["notes"])
        result.append(dict(common, unit_id=table["table_id"] + f"::r{row['row_index']}", row_id=str(row["row_index"]), kind="table_row", statement=statement,
                           semantic_admitted=not table["blocked_reasons"]))
    return result


def load_jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8-sig").splitlines() if line.strip()]


def inherited_disposition(record: dict, allowed_docs: set[str]) -> list[str]:
    reasons = ["historical_edition_pdf_binding_not_reconciled"]
    if record.get("doc_id") not in allowed_docs:
        reasons.append("historical_document_outside_current37_scope")
    caption = str(record.get("caption", ""))
    notes = str(record.get("notes", ""))
    if len(re.findall(r"Biểu\s*\d+", caption, re.I)) > 1:
        reasons.append("inherited_caption_multiple_table_contexts")
    if len(re.findall(r"Đơn vị tính\s*:", notes, re.I)) > 1:
        reasons.append("inherited_notes_multiple_unit_contexts")
    return reasons


def build(discovery: Path, bundle: Path, historical_manifest: Path, approved_facts: Path) -> dict:
    """Write new inventory only after the immutable source bundle exists."""
    if not (bundle / "sources" / "markdown").is_dir():
        raise ValueError("sources/markdown bundle is not ready")
    if (bundle / "tables").exists() or (bundle / "semantic" / "table-units.jsonl").exists():
        raise FileExistsError("table derivative already exists")
    discovered = json.loads(discovery.read_text(encoding="utf-8"))["rows"]
    rows = load_jsonl(bundle / "sources.jsonl")
    if {(r["doc_id"], r["markdown_sha256"]) for r in discovered} != {(r["doc_id"], r["markdown_sha256"]) for r in rows}:
        raise ValueError("bundle/discovery source identities disagree")
    tables, units = [], []
    for row in rows:
        path = bundle / row["markdown_path"]
        raw = path.read_bytes()
        if digest(raw) != row["markdown_sha256"]:
            raise ValueError("source hash mismatch: " + str(path))
        source = dict(row, source_bytes_sha256=digest(raw))
        found = extract_tables(raw.decode("utf-8-sig"), source)
        tables.extend(found)
        units.extend(unit for table in found for unit in render_table_units(table))
    # Historical facts are evidence, not currently admitted facts. Keep original bytes/pointers.
    historical = []
    allowed_docs = {r["doc_id"] for r in rows}
    for path, kind in [(historical_manifest, "historical_table_manifest"), (approved_facts, "inherited_fact")]:
        artifact_hash = digest(path.read_bytes())
        for ordinal, record in enumerate(load_jsonl(path), 1):
            historical.append(dict(origin=kind, artifact_path=str(path), artifact_sha256=artifact_hash, artifact_line=ordinal,
                                   inherited_review=record.get("review_status"), current_source_binding_verified=False, semantic_admitted=False,
                                   blocked_reasons=inherited_disposition(record, allowed_docs), raw_record=record))
    dedup = {}
    for unit in units:
        key = (unit["table_id"], unit.get("row_id", "schema"), unit["source"]["markdown_sha256"])
        if key in dedup and dedup[key] != unit:
            raise ValueError("conflicting duplicate semantic identity")
        dedup[key] = unit
    target = bundle / "tables"
    target.mkdir(parents=True)
    (bundle / "semantic").mkdir(exist_ok=True)
    def write(path, records):
        path.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in records), encoding="utf-8")
    write(target / "markdown-tables.jsonl", tables)
    write(target / "inherited-evidence.jsonl", historical)
    write(bundle / "semantic" / "table-units.jsonl", list(dedup.values()))
    summary = dict(source_files_scanned=len(rows), markdown_pipe_triage_records=len(tables), rendered_units=len(dedup), inherited_evidence_rows=len(historical),
                   semantic_admitted=sum(u["semantic_admitted"] for u in dedup.values()), provider_calls=0,
                   inherited_manifest_rows=sum(r["origin"] == "historical_table_manifest" for r in historical),
                   inherited_fact_status_counts=dict(Counter(r["inherited_review"] for r in historical if r["origin"] == "inherited_fact")),
                   inherited_context_ambiguity_rows=sum(any("multiple_" in reason for reason in r["blocked_reasons"]) for r in historical),
                   caution="Pipe count is not whole-PDF logical table count; zero pipes does not mean no tables.")
    (target / "summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    return summary


def main():
    parser = argparse.ArgumentParser(__doc__)
    parser.add_argument("--discovery", type=Path, default=Path("reports/corpus-unification37-v1/source-discovery.json"))
    parser.add_argument("--bundle", type=Path, default=Path("data/laws/unified37/v1"))
    parser.add_argument("--historical-manifest", type=Path, default=Path("data/laws/curation/tables_v1/all_20260909/table_manifest.jsonl"))
    parser.add_argument("--approved-facts", type=Path, default=Path("C:/PROJECT/GP-corpus-clean-v2/data/laws/workspace_v2/documents/tables_semantic/approved_table_facts.jsonl"))
    print(json.dumps(build(**vars(parser.parse_args())), indent=2))


if __name__ == "__main__":
    main()
