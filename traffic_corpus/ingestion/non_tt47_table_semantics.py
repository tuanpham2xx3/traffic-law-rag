"""Deterministic semantic sidecars for the reviewed non-TT47 tables.

The clean Markdown is the extraction source.  This module deliberately does
not re-run OCR or infer values for blank forms: catalog rows become facts and
blank form tables remain schema-only manifest entries.
"""

from __future__ import annotations

import hashlib
import json
import re
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Iterable


PAGE_MARKER = re.compile(r"<!--\s*tc_page:\s*(\d+)\s+method:\s*([^>]+)-->")


def _clean(value: str) -> str:
    return re.sub(r"\s+", " ", value).strip()


def parse_semicolon_rows(lines: Iterable[str]) -> tuple[list[str], list[list[str]]]:
    """Parse a semicolon table, assigning surplus separators to its last cell."""

    candidates = [_clean(line) for line in lines if ";" in line]
    if not candidates:
        return [], []
    headers = [_clean(cell) for cell in candidates[0].split(";")]
    rows: list[list[str]] = []
    for line in candidates[1:]:
        cells = [_clean(cell) for cell in line.split(";", maxsplit=len(headers) - 1)]
        if len(cells) == len(headers):
            rows.append(cells)
    return headers, rows


def _stable_hash(value: object) -> str:
    payload = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return "sha256:" + hashlib.sha256(payload.encode("utf-8")).hexdigest()


def make_fact_records(
    *,
    table_id: str,
    doc_id: str,
    pages: list[int],
    caption: str,
    headers: list[str],
    rows: list[list[str]],
    table_type: str,
    source_md: str | None = None,
    source_pdf: str | None = None,
) -> list[dict[str, object]]:
    """Create self-contained row facts without supplying missing cell values."""

    facts: list[dict[str, object]] = []
    occurrences: Counter[str] = Counter()
    for ordinal, values in enumerate(rows, start=1):
        cells = [_clean(value) for value in values]
        if len(cells) != len(headers):
            raise ValueError(f"{table_id}: row {ordinal} has {len(cells)} cells, expected {len(headers)}")
        source_cells = dict(zip(headers, cells, strict=True))
        key = cells[0] or f"row-{ordinal}"
        occurrences[key] += 1
        suffix = key if occurrences[key] == 1 else f"{key}::n{occurrences[key]}"
        assignments = "; ".join(f"{header}={value}" for header, value in source_cells.items())
        fact_text = f"{caption}: {assignments}."
        facts.append(
            {
                "fact_id": f"{table_id}::{suffix}",
                "table_id": table_id,
                "doc_id": doc_id,
                "pages": list(pages),
                "caption": caption,
                "table_type": table_type,
                "row_key": key,
                "fact_text": fact_text,
                "embedding_text": fact_text,
                "source_cells": source_cells,
                "raw_cells": dict(source_cells),
                "source_md": source_md,
                "source_pdf": source_pdf,
                "review_status": "verified_manual_source",
                "confidence": 1.0,
            }
        )
    return facts


@dataclass(frozen=True)
class BlockSpec:
    doc_id: str
    page: int
    block: str
    caption: str
    table_type: str
    expected_rows: int
    parser: str

    @property
    def table_id(self) -> str:
        return f"{self.doc_id}::p{self.page}::{self.block}"


BLOCKS: tuple[BlockSpec, ...] = (
    BlockSpec("ND-241-2026", 32, "t1", "Danh mục biểu mẫu Phụ lục I", "form_catalog", 4, "form_catalog"),
    BlockSpec("ND-241-2026", 41, "t1", "Bảng mã số hiệu đường tỉnh", "code_directory", 34, "province_codes"),
    BlockSpec("ND-241-2026", 42, "t1", "Danh mục biểu mẫu Phụ lục III", "form_catalog", 5, "form_catalog"),
    BlockSpec("ND-241-2026", 54, "t1", "Danh mục biểu mẫu Phụ lục IV", "form_catalog", 2, "form_catalog"),
    BlockSpec("ND-241-2026", 59, "t1", "Danh mục biểu mẫu Phụ lục V", "form_catalog", 2, "form_catalog"),
    BlockSpec("ND-241-2026", 65, "t1", "Danh mục biểu mẫu Phụ lục VI", "form_catalog", 4, "form_catalog"),
    BlockSpec("TT-13-2025-BCA-P1", 31, "t1", "Sổ theo dõi vụ tai nạn giao thông đường sắt", "form_schema", 0, "form"),
    BlockSpec("TT-13-2025-BCA-P1", 80, "t1", "Sổ tiếp nhận thông tin, hình ảnh phản ánh vi phạm đường thủy", "form_schema", 5, "form"),
    BlockSpec("TT-13-2025-BCA-P1", 82, "t1", "Kế hoạch bố trí lực lượng chỉ huy, điều khiển giao thông", "form_schema", 3, "form"),
    BlockSpec("TT-13-2025-BCA-P1", 90, "t1", "Bảng tiếp nhận dữ liệu phản ánh vi phạm đường bộ", "form_schema", 4, "form"),
    BlockSpec("TT-13-2025-BCA-P2", 2, "t1", "Ký hiệu trong mẫu đăng ký xe", "form_legend", 6, "legend"),
    BlockSpec("TT-51-2025-BCA", 4, "t1", "Bảng ký hiệu biển số xe trong nước", "code_directory", 35, "plate_codes"),
    BlockSpec("TT-65-2024-BCA", 9, "t1", "I. Kết quả kiểm tra lý thuyết kiến thức pháp luật", "form_schema", 0, "result_form_i"),
    BlockSpec("TT-65-2024-BCA", 9, "t2", "II. Kết quả kiểm tra kiến thức pháp luật theo mô phỏng", "form_schema", 0, "result_form_ii"),
    BlockSpec("TT-79-2024-BCA", 56, "t1", "Các cơ quan, đơn vị đăng ký xe tại Cục Cảnh sát giao thông", "organization_directory", 8, "semicolon"),
    BlockSpec("TT-79-2024-BCA", 57, "t1", "Ký hiệu biển số xe trong nước", "code_directory", 64, "semicolon"),
    BlockSpec("TT-79-2024-BCA", 58, "t1", "Ký hiệu biển số của tổ chức, cá nhân nước ngoài", "code_directory", 29, "semicolon"),
    BlockSpec("TT-79-2024-BCA", 59, "t1", "Ký hiệu biển số của tổ chức, cá nhân nước ngoài", "code_directory", 34, "semicolon"),
    BlockSpec("TT-79-2024-BCA", 60, "t1", "Ký hiệu biển số của tổ chức, cá nhân nước ngoài", "code_directory", 34, "semicolon"),
    BlockSpec("TT-79-2024-BCA", 61, "t1", "Ký hiệu biển số của tổ chức, cá nhân nước ngoài", "code_directory", 34, "semicolon"),
    BlockSpec("TT-79-2024-BCA", 62, "t1", "Ký hiệu biển số của tổ chức, cá nhân nước ngoài", "code_directory", 34, "semicolon"),
    BlockSpec("TT-79-2024-BCA", 63, "t1", "Ký hiệu biển số của tổ chức, cá nhân nước ngoài", "code_directory", 34, "semicolon"),
    BlockSpec("TT-79-2024-BCA", 64, "t1", "Ký hiệu biển số của tổ chức, cá nhân nước ngoài", "code_directory", 7, "semicolon"),
    BlockSpec("TT-105-2026-BCA", 8, "t1", "I. Kết quả kiểm tra", "form_schema", 0, "result_form_i"),
)


P31_HEADERS = [
    "Số thứ tự",
    "Ngày, giờ nhận tin báo",
    "Họ tên, địa chỉ, số điện thoại của người báo tin",
    "Nội dung tin báo, diễn biến vụ tai nạn giao thông",
    "Hậu quả thiệt hại / Số người / Chết",
    "Hậu quả thiệt hại / Số người / Bị thương",
    "Hậu quả thiệt hại / Phương tiện / Đầu máy",
    "Hậu quả thiệt hại / Phương tiện / Toa xe",
    "Hậu quả thiệt hại / Phương tiện / Ô tô",
    "Hậu quả thiệt hại / Phương tiện / Xe máy",
    "Hậu quả thiệt hại / Phương tiện / Mô tô",
    "Hậu quả thiệt hại / Phương tiện / Phương tiện khác",
    "Hậu quả thiệt hại / Ước tính thành tiền",
    "Thuộc tuyến, địa bàn",
    "Ý kiến của lãnh đạo xử lý tin báo",
    "Nguyên nhân, kết quả điều tra",
    "Hình thức giải quyết",
]

P31_COLUMN_GROUPS = {
    "Hậu quả thiệt hại": {
        "Số người": ["Chết", "Bị thương"],
        "Phương tiện": ["Đầu máy", "Toa xe", "Ô tô", "Xe máy", "Mô tô", "Phương tiện khác"],
        "Ước tính": ["Thành tiền"],
    }
}


def _split_pages(text: str) -> dict[int, str]:
    markers = list(PAGE_MARKER.finditer(text))
    return {
        int(marker.group(1)): text[marker.end() : markers[index + 1].start() if index + 1 < len(markers) else len(text)].strip()
        for index, marker in enumerate(markers)
    }


def _form_catalog(page: str) -> tuple[list[str], list[list[str]]]:
    rows = [list(match.groups()) for match in re.finditer(r"^Mẫu số\s+(\d+)\s+—\s+(.+)$", page, re.MULTILINE)]
    return ["Mẫu số", "Mô tả"], rows


def _province_codes(page: str) -> tuple[list[str], list[list[str]]]:
    rows = [list(match.groups()) for match in re.finditer(r"^TT\s+(\d+)\s+—\s+([^:]+):\s*(.+)$", page, re.MULTILINE)]
    return ["TT", "Địa phương", "Số hiệu"], rows


def _plate_codes(page: str) -> tuple[list[str], list[list[str]]]:
    rows = [list(match.groups()) for match in re.finditer(r"^(\d+)\s+—\s+([^:]+):\s*(.+)$", page, re.MULTILINE)]
    return ["STT", "Tên địa phương", "Ký hiệu"], rows


def _legend(page: str) -> tuple[list[str], list[list[str]]]:
    lines = [line.strip() for line in page.splitlines()]
    positions = [index for index, line in enumerate(lines) if re.fullmatch(r"\((?:1|2|3|4|6|7)\)", line)]
    rows: list[list[str]] = []
    for item, start in enumerate(positions):
        end = positions[item + 1] if item + 1 < len(positions) else next(
            (index for index in range(start + 1, len(lines)) if lines[index].startswith("Chứng nhận")), len(lines)
        )
        values = [line for line in lines[start + 1 : end] if line]
        if values:
            rows.append([lines[start], values[0], " ".join(values[1:])])
    return ["Ký hiệu", "Ở Trung ương", "Ở địa phương"], rows


def _form_schema(page: str, parser: str) -> tuple[list[str], list[list[str]], list[str]]:
    if parser.startswith("result_form"):
        match = re.search(r"Bảng kết quả:\s*(.+)$", page, re.MULTILINE)
        if match:
            headers = [_clean(value) for value in match.group(1).rstrip(".").split(";")]
        else:
            # Keep each bullet on its own line.  A colonless final signature
            # line must not absorb the following ``Kết quả:`` field.
            headers = []
            for line in page.splitlines():
                bullet = re.match(r"^\s*-\s*(.+?)\s*$", line)
                if not bullet:
                    continue
                label = _clean(bullet.group(1))
                if ":" in label:
                    label = _clean(label.split(":", 1)[0])
                if label:
                    headers.append(label)
            if re.search(r"^Kết quả\s*:", page, re.MULTILINE):
                headers.append("Kết quả")
    else:
        match = re.search(r"^(?:Cột thông tin|Bảng phân công):\s*(.+)$", page, re.MULTILINE)
        headers = [_clean(re.sub(r"^\(\d+\)\s*", "", value)) for value in match.group(1).rstrip(".").split(";")] if match else []
        if parser == "form" and "Cấu trúc cột chính:" in page:
            # The page describes its nested header in prose.  Retain only
            # labels explicitly numbered in that description; do not create
            # placeholder data cells for the empty printed form.
            headers = [_clean(value) for value in re.findall(r"\(\d+\)\s*([^;\.]+)", page)]
    row_labels: list[str] = []
    sample = re.search(r"Dòng mẫu(?: trống)?:\s*(.+)$", page, re.MULTILINE)
    if sample:
        row_labels = re.findall(r"STT\s+(\d+)", sample.group(1))
    return headers, [], row_labels


def _parse_block(spec: BlockSpec, page: str) -> tuple[list[str], list[list[str]], list[str]]:
    parsers: dict[str, Callable[[str], tuple[list[str], list[list[str]]]]] = {
        "form_catalog": _form_catalog,
        "province_codes": _province_codes,
        "plate_codes": _plate_codes,
        "legend": _legend,
        "semicolon": lambda value: parse_semicolon_rows(value.splitlines()),
    }
    if spec.parser == "form" or spec.parser.startswith("result_form"):
        return _form_schema(page, spec.parser)
    headers, rows = parsers[spec.parser](page)
    return headers, rows, []


def _apply_manual_source_corrections(spec: BlockSpec, rows: list[list[str]]) -> tuple[list[list[str]], list[dict[str, str]]]:
    """Apply only source-confirmed numbering corrections, retaining raw cells."""

    if spec.table_id != "TT-51-2025-BCA::p4::t1":
        return rows, []
    corrected = [list(row) for row in rows]
    corrections: list[dict[str, str]] = []
    for row in corrected:
        if len(row) >= 3 and row[1] == "Lai Châu":
            raw_stt = "16"
            row[0] = "17"
            row[2] = re.sub(r"\s*\(PDF gốc.*?\)$", "", row[2]).strip()
            corrections.append(
                {
                    "field": "STT",
                    "subject": "Lai Châu",
                    "raw": raw_stt,
                    "normalized": "17",
                    "reason": "PDF gốc lặp STT 16; chủ động chuẩn hóa thứ tự liên tục theo bản người dùng xác nhận",
                }
            )
    return corrected, corrections


def _source_pdf_name(doc_id: str) -> str:
    return {"TT-13-2025-BCA-P1": "TT-13-2025-BCA__phan1.pdf", "TT-13-2025-BCA-P2": "TT-13-2025-BCA__phan2.pdf"}.get(doc_id, f"{doc_id}.pdf")


def _source_paths(clean_root: Path, doc_id: str) -> tuple[Path, Path]:
    """Resolve both the clean workspace-v2 layout and the legacy flat layout."""

    workspace_candidates = (
        clean_root / "documents" / "forms_raw" / f"{doc_id}.md",
        clean_root / "documents" / "normative" / f"{doc_id}.md",
    )
    for markdown_path in workspace_candidates:
        if markdown_path.exists():
            return markdown_path, clean_root / "sources" / "pdfs" / _source_pdf_name(doc_id)

    return (
        clean_root / f"{doc_id}.clean.md",
        clean_root / "source_pdfs" / _source_pdf_name(doc_id),
    )


def _jsonl(rows: list[dict[str, object]]) -> str:
    return "".join(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n" for row in rows)


def _schema_fact(
    *, spec: BlockSpec, headers: list[str], source_md: str, source_pdf: str
) -> dict[str, object]:
    fields = "; ".join(headers)
    fact_text = f"{spec.caption} là mẫu trống; lược đồ trường gồm: {fields}."
    return {
        "fact_id": f"{spec.table_id}::schema",
        "table_id": spec.table_id,
        "doc_id": spec.doc_id,
        "pages": [spec.page],
        "caption": spec.caption,
        "table_type": "form_schema",
        "row_key": "schema",
        "fact_text": fact_text,
        "embedding_text": fact_text,
        "schema_fields": list(headers),
        "source_cells": {},
        "raw_cells": {},
        "source_md": source_md,
        "source_pdf": source_pdf,
        "review_status": "verified_manual_source",
        "confidence": 1.0,
        "synthetic_values": 0,
    }


def build_non_tt47_bundle(*, clean_root: Path, out_dir: Path) -> dict[str, object]:
    """Build the fixed, manually reviewed 24-block non-TT47 sidecar bundle."""

    page_cache: dict[str, dict[int, str]] = {}
    manifests: list[dict[str, object]] = []
    facts: list[dict[str, object]] = []
    for spec in BLOCKS:
        source_md_path, source_pdf_path = _source_paths(clean_root, spec.doc_id)
        if spec.doc_id not in page_cache:
            page_cache[spec.doc_id] = _split_pages(source_md_path.read_text(encoding="utf-8"))
        page_text = page_cache[spec.doc_id].get(spec.page)
        if page_text is None:
            raise ValueError(f"missing page marker: {spec.doc_id} page {spec.page}")
        headers, rows, sample_row_labels = _parse_block(spec, page_text)
        rows, source_corrections = _apply_manual_source_corrections(spec, rows)
        if spec.table_id == "TT-13-2025-BCA-P1::p31::t1":
            headers = list(P31_HEADERS)
        observed_rows = len(sample_row_labels) if spec.table_type == "form_schema" else len(rows)
        if observed_rows != spec.expected_rows:
            raise ValueError(f"{spec.table_id}: extracted {observed_rows} rows, expected {spec.expected_rows}")
        source_md = source_md_path.as_posix()
        source_pdf = source_pdf_path.as_posix()
        if spec.table_type == "form_schema":
            block_facts = [_schema_fact(spec=spec, headers=headers, source_md=source_md, source_pdf=source_pdf)]
        else:
            block_facts = make_fact_records(
                table_id=spec.table_id,
                doc_id=spec.doc_id,
                pages=[spec.page],
                caption=spec.caption,
                headers=headers,
                rows=rows,
                table_type=spec.table_type,
                source_md=source_md,
                source_pdf=source_pdf,
            )
            if source_corrections:
                for fact in block_facts:
                    if fact.get("row_key") == "17" and fact.get("source_cells", {}).get("Tên địa phương") == "Lai Châu":
                        fact["raw_cells"]["STT"] = "16"
                        fact["source_corrections"] = source_corrections
        manifest: dict[str, object] = {
            "table_id": spec.table_id,
            "doc_id": spec.doc_id,
            "pages": [spec.page],
            "caption": spec.caption,
            "table_type": spec.table_type,
            "semantic_header": headers,
            "normalized_rows": rows,
            "sample_row_labels": sample_row_labels,
            "expected_row_count": spec.expected_rows,
            "observed_row_count": observed_rows,
            "fact_count": len(block_facts),
            "source_md": source_md,
            "source_pdf": source_pdf,
            "source_hash": _stable_hash({"page": spec.page, "text": page_text}),
            "review_status": "verified_manual_source",
            "synthetic_rows": 0,
        }
        if source_corrections:
            manifest["source_corrections"] = source_corrections
        if spec.table_id == "TT-13-2025-BCA-P1::p31::t1":
            manifest["column_groups"] = P31_COLUMN_GROUPS
        manifests.append(manifest)
        facts.extend(block_facts)

    out_dir.mkdir(parents=True, exist_ok=True)
    manifest_payload = _jsonl(manifests)
    (out_dir / "table_manifest.jsonl").write_text(manifest_payload, encoding="utf-8", newline="\n")
    (out_dir / "manifest.jsonl").write_text(manifest_payload, encoding="utf-8", newline="\n")
    (out_dir / "table_facts.jsonl").write_text(_jsonl(facts), encoding="utf-8", newline="\n")
    review = [manifest for manifest in manifests if manifest["table_type"] == "form_schema"]
    queue = [
        "# Semantic review queue — non-TT47 tables",
        "",
        "Blank forms below are schema-only by design; no field values or rows were synthesized.",
        "",
        "| Table ID | Pages | Expected blank rows | Status |",
        "|---|---:|---:|---|",
    ]
    queue.extend(
        f"| `{row['table_id']}` | {','.join(map(str, row['pages']))} | {row['expected_row_count']} | `{row['review_status']}` |"
        for row in review
    )
    (out_dir / "semantic_review_queue.md").write_text("\n".join(queue) + "\n", encoding="utf-8", newline="\n")
    report: dict[str, object] = {
        "accepted_blocks": len(manifests),
        "logical_tables": len(manifests),
        "facts": len(facts),
        "facts_by_doc": dict(sorted(Counter(str(fact["doc_id"]) for fact in facts).items())),
        "facts_by_table": {manifest["table_id"]: manifest["fact_count"] for manifest in manifests},
        "expected_rows_by_table": {spec.table_id: spec.expected_rows for spec in BLOCKS},
        "expected_rows": sum(spec.expected_rows for spec in BLOCKS),
        "synthetic_rows": 0,
        "output_dir": out_dir.as_posix(),
    }
    report_payload = json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
    (out_dir / "conversion_report.json").write_text(report_payload, encoding="utf-8", newline="\n")
    (out_dir / "aggregate_report.json").write_text(report_payload, encoding="utf-8", newline="\n")
    return report
