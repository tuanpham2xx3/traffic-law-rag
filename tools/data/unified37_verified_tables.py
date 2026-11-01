"""Derive cell meanings from exact, actually reviewed table source editions."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import re


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _articles(text: str) -> dict[int, dict]:
    headers = list(re.finditer(r"(?m)^## Điều (\d+)\.[^\n]*", text))
    result = {}
    for i, header in enumerate(headers):
        end = headers[i + 1].start() if i + 1 < len(headers) else len(text)
        quote = text[header.start():end].strip()
        before = re.findall(r"tc_page:\s*(\d+)", text[:header.start()])
        pages = ([int(before[-1])] if before else []) + [int(v) for v in re.findall(r"tc_page:\s*(\d+)", quote)]
        number = int(header[1])
        result[number] = {"article_number": number, "quote": quote,
            "quote_sha256": hashlib.sha256(quote.encode()).hexdigest(), "pages": sorted(set(pages)),
            "binding": "exact_source_markdown", "pdf_visual_recertified": False}
    return result


def render_verified_units(table: dict, review: dict, source_text: str) -> list[dict]:
    source = table["source"]
    if review.get("reviewer") != "Codex /root" or type(review.get("provider_calls")) is not int or review["provider_calls"] != 0:
        raise ValueError("actual_visual_reviewer_provenance_required")
    if review.get("visual_fidelity_verdict") != "PASS_TABLE_PAGE_6":
        raise ValueError("visual_review_not_passed")
    if review["table_id"] != table["table_id"] or review["source_id"] != source["source_id"]:
        raise ValueError("visual_table_identity_mismatch")
    if review["markdown_sha256"] != source["markdown_sha256"]:
        raise ValueError("visual_source_edition_mismatch")
    pdfs = [p for p in source["pdf_bindings"] if p["sha256"] == review["pdf_sha256"]]
    if len(pdfs) != 1 or review["physical_pdf_page"] != table["page"] or not 1 <= table["page"] <= pdfs[0]["page_count"]:
        raise ValueError("visual_pdf_page_binding_mismatch")
    if table["header"] != review["headers"] or table["unit_evidence"] != ["đồng/lần/xe."]:
        raise ValueError("visual_header_or_unit_mismatch")
    rows = {row["cells"][0]: row for row in table["data_rows"]}
    if len(rows) != len(table["data_rows"]) or set(rows) != set(review["row_value_witnesses"]):
        raise ValueError("visual_row_set_mismatch")
    for row_id, row in rows.items():
        if len(row["cells"]) != 4 or row["cells"][2:] != review["row_value_witnesses"][row_id]:
            raise ValueError("visual_numeric_cell_mismatch")
    articles = _articles(source_text)
    if not {4, 5} <= articles.keys():
        raise ValueError("required_table_context_dependency_missing")
    dependencies = [articles[n] for n in (4, 5, 6) if n in articles]
    units = []
    for row_id, row in rows.items():
        subject = row["cells"][1]
        if row_id == "I.1":
            if not {"I.2", "I.3"} <= rows.keys():
                raise ValueError("exception_rows_missing")
            subject += f". Phạm vi loại trừ I.2: {rows['I.2']['cells'][1]}; I.3: {rows['I.3']['cells'][1]}"
        for column_index in (2, 3):
            region = table["header"][column_index]
            value = row["cells"][column_index]
            statement = (f"Theo Phụ lục Thông tư155/2025/TT-BTC, mục{row_id}, {subject}. "
                         f"Tại {region}, mức trong biểu là {value} đồng/lần/xe.")
            units.append({
                "unit_id": f"{table['table_id']}::{row_id}::c{column_index + 1}",
                "table_id": table["table_id"], "row_id": row_id, "row_index": row["row_index"],
                "column_index": column_index + 1, "column_header": region,
                "subject": row["cells"][1], "value_text": value, "measurement_unit": "đồng/lần/xe",
                "statement": statement, "caption": table["caption"], "page": table["page"],
                "source": source, "source_cells": row["cells"],
                "context_dependencies": dependencies,
                "notes": table["notes"], "merged_value_evidence": "II/III merged region cells visually reviewed" if row_id.startswith(("II.", "III.")) else None,
                "current_source_binding_verified": True, "table_pdf_visual_verified": True,
                "semantic_admitted": True, "source_relative_usable": True,
                "fact_scope": "conditional_table_amount; apply source definitions, exceptions and exemptions when answering a real case",
                "train_admitted": False, "current_law_certified": False,
                "reviewer": review["reviewer"], "provider_calls": 0,
                "blocked_reasons": [],
            })
    return units


def build(bundle: Path, review_path: Path) -> dict:
    review = json.loads(review_path.read_text(encoding="utf-8"))
    rows = [json.loads(line) for line in (bundle / "tables/markdown-tables.jsonl").read_text(encoding="utf-8").splitlines()]
    matches = [t for t in rows if t["table_id"] == review["table_id"]]
    if len(matches) != 1:
        raise ValueError("reviewed_table_not_unique")
    table = matches[0]
    source_path = bundle / table["source"]["markdown_path"]
    if _sha(source_path) != review["markdown_sha256"]:
        raise ValueError("source_file_hash_mismatch")
    pdf = next(p for p in table["source"]["pdf_bindings"] if p["sha256"] == review["pdf_sha256"])
    if _sha(bundle / pdf["path"]) != review["pdf_sha256"] or _sha(Path(review["image_path"])) != review["image_sha256"]:
        raise ValueError("visual_pdf_or_render_hash_mismatch")
    units = render_verified_units(table, review, source_path.read_text(encoding="utf-8"))
    out = bundle / "tables/verified-visual-v1"
    semantic = bundle / "semantic/verified-table-units-v1.jsonl"
    if out.exists() or semantic.exists():
        raise FileExistsError("immutable_visual_derivative_exists")
    out.mkdir(parents=True)
    semantic.write_text("".join(json.dumps(u, ensure_ascii=False) + "\n" for u in units), encoding="utf-8")
    summary = {"gate": "PASS_SOURCE_RELATIVE_TABLE_MEANING", "table_id": table["table_id"],
        "visual_table_pages": 1, "data_rows": len(table["data_rows"]), "cell_units": len(units),
        "source_relative_usable": len(units), "train_admitted": 0, "current_law_certified": False, "provider_calls": 0}
    (out / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    manifest = {"inputs": {str(review_path): _sha(review_path), str(source_path): _sha(source_path),
            str(bundle / "tables/markdown-tables.jsonl"): _sha(bundle / "tables/markdown-tables.jsonl"),
            str(Path(__file__)): _sha(Path(__file__))},
        "outputs": {"semantic/verified-table-units-v1.jsonl": _sha(semantic), "tables/verified-visual-v1/summary.json": _sha(out / "summary.json")},
        "provider_calls": 0}
    (out / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return summary


if __name__ == "__main__":
    print(json.dumps(build(Path("data/laws/unified37/v1"), Path("reports/corpus-unification37-v1/visual/TT155-p6-review.json")), indent=2))
