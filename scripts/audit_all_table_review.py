"""Build a complete manual-review inventory for final and rejected tables."""

from __future__ import annotations

import argparse
import json
import re
from collections import Counter, defaultdict
from pathlib import Path

from audit_table_manual_review import audit_document
from ocr_candidate_qa import audit_candidate
from traffic_corpus.ingestion.vietnamese_ocr_checker import find_ocr_issues


PAGE_MARKER = re.compile(r"<!--\s*tc_page:\s*(\d+)\s+method:\s*[^>]+-->")


REJECTED_WARNING = re.compile(r"^\s*- page_(\d+):rejected_table:([^\r\n]+)")


def _frontmatter_doc_id(path: Path) -> str:
    text = path.read_text(encoding="utf-8")
    match = re.search(r"\A---\r?\n(.*?)\r?\n---\r?\n", text, re.S)
    if not match:
        return path.parent.name
    doc = re.search(r"(?m)^doc_id:\s*(\S+)\s*$", match.group(1))
    return doc.group(1) if doc else path.parent.name


def collect_rejected_warnings(root: Path) -> list[dict[str, object]]:
    records: list[dict[str, object]] = []
    for path in sorted(root.rglob("*.md")):
        lines = path.read_text(encoding="utf-8").splitlines()
        doc_id = _frontmatter_doc_id(path)
        for line_number, line in enumerate(lines, start=1):
            match = REJECTED_WARNING.match(line)
            if not match:
                continue
            reason = match.group(2)
            severity = (
                "high"
                if reason in {"fragmented_cells", "boundary_fragments", "wide_sparse_table", "too_many_tiny_cells"}
                else "medium"
            )
            records.append(
                {
                    "record_type": "rejected_table_warning",
                    "doc_id": doc_id,
                    "path": str(path),
                    "page": int(match.group(1)),
                    "start_line": line_number,
                    "end_line": line_number,
                    "severity": severity,
                    "risks": [reason],
                    "preview": line.strip(),
                }
            )
    return records


def _expected_pages(path: Path) -> int | None:
    text = path.read_text(encoding="utf-8")
    match = re.search(r"(?m)^page_count:\s*(\d+)\s*$", text)
    return int(match.group(1)) if match else None


def _frontmatter_count(text: str) -> int:
    count = 0
    remaining = text
    while True:
        remaining = re.sub(r"\A\s*\n(?=---\r?\n)", "", remaining, count=1)
        match = re.match(r"\A---\r?\n.*?\r?\n---\r?\n", remaining, re.S)
        if not match:
            return count
        count += 1
        remaining = remaining[match.end() :]


def _quality_warnings(index: dict[str, object]) -> list[dict[str, object]]:
    records: list[dict[str, object]] = []
    for row in index["documents"]:
        path = Path(row["candidate"])
        if not path.exists():
            continue
        doc_id = str(row["doc_id"])
        qa = audit_candidate(path, expected_pages=_expected_pages(path))
        text = path.read_text(encoding="utf-8")
        expected_pages = _expected_pages(path)
        parts = PAGE_MARKER.split(text)
        page_bodies = {
            int(parts[index]): parts[index + 1]
            for index in range(1, len(parts), 2)
        }
        issue_pages: dict[str, list[int]] = defaultdict(list)
        for page, body in page_bodies.items():
            for issue in find_ocr_issues(
                body,
                source_file=str(path),
                doc_id=doc_id,
                page=page,
                extract_method="reviewed",
            ):
                issue_pages[str(issue["type"])].append(page)

        for issue_type, count in qa["deterministic_issue_types"].items():
            severity = "high" if issue_type == "bad_character" else "medium"
            records.append(
                {
                    "record_type": "format_warning",
                    "doc_id": doc_id,
                    "path": str(path),
                    "page": ", ".join(str(page) for page in sorted(set(issue_pages.get(str(issue_type), [])))) or "—",
                    "severity": severity,
                    "risks": [f"{issue_type}×{count}"],
                    "preview": "OCR checker warning; đối chiếu PDF gốc.",
                }
            )

        if expected_pages is not None and qa["markers"] != expected_pages:
            records.append(
                {
                    "record_type": "format_warning",
                    "doc_id": doc_id,
                    "path": str(path),
                    "page": "—",
                    "severity": "high",
                    "risks": [f"page_marker_count={qa['markers']}/{expected_pages}"],
                    "preview": "Số marker trang không khớp page_count trong frontmatter.",
                }
            )
        if _frontmatter_count(text) > 1:
            records.append(
                {
                    "record_type": "format_warning",
                    "doc_id": doc_id,
                    "path": str(path),
                    "page": "—",
                    "severity": "medium",
                    "risks": [f"duplicate_frontmatter_blocks={_frontmatter_count(text)}"],
                    "preview": "Có nhiều block frontmatter; cần giữ một header chuẩn trước khi index.",
                }
            )
        header_match = re.match(r"\A---\r?\n(.*?)\r?\n---\r?\n", text, re.S)
        header = header_match.group(1) if header_match else ""
        if re.search(r"\?|Ã|Â|Ä|â€", header):
            records.append(
                {
                    "record_type": "format_warning",
                    "doc_id": doc_id,
                    "path": str(path),
                    "page": "—",
                    "severity": "high",
                    "risks": ["metadata_encoding_corruption"],
                    "preview": "Frontmatter có dấu hỏi/ký tự mojibake; sửa trước khi index.",
                }
            )
        cong_bao_count = text.count("CÔNG BÁO/Số")
        if cong_bao_count:
            records.append(
                {
                    "record_type": "format_warning",
                    "doc_id": doc_id,
                    "path": str(path),
                    "page": "—",
                    "severity": "high",
                    "risks": [f"cong_bao_furniture_leftover×{cong_bao_count}"],
                    "preview": "Header/footer Công báo còn lẫn trong candidate.",
                }
            )

        for name, count in qa["suspicious_pattern_hits"].items():
            if int(count) <= 0:
                continue
            examples = qa["suspicious_pattern_examples"].get(name, [])
            pages = sorted({int(example["page"]) for example in examples if example.get("page") is not None})
            records.append(
                {
                    "record_type": "format_warning",
                    "doc_id": doc_id,
                    "path": str(path),
                    "page": ", ".join(str(page) for page in pages) or "—",
                    "severity": "high" if name in {"replacement_char", "inverted_bang", "legacy_stamp"} else "medium",
                    "risks": [f"{name}×{count}"],
                    "preview": (str(examples[0].get("context", ""))[:400] if examples else "Pattern warning; đối chiếu PDF gốc."),
                }
            )

        if qa["unicode_control_count"]:
            records.append(
                {
                    "record_type": "format_warning",
                    "doc_id": doc_id,
                    "path": str(path),
                    "page": "—",
                    "severity": "high",
                    "risks": [f"unicode_control×{qa['unicode_control_count']}"],
                    "preview": str(qa["unicode_controls"][:3]),
                }
            )
        if qa["duplicate_markers"] or qa["missing_markers"] or not qa["markers_in_order"]:
            records.append(
                {
                    "record_type": "format_warning",
                    "doc_id": doc_id,
                    "path": str(path),
                    "page": "—",
                    "severity": "high",
                    "risks": [
                        f"duplicate_pages={qa['duplicate_markers']}",
                        f"missing_pages={qa['missing_markers']}",
                        f"in_order={qa['markers_in_order']}",
                    ],
                    "preview": "Page marker sequence bất thường.",
                }
            )
        if qa["duplicate_article_headings"] or qa["missing_article_headings"]:
            records.append(
                {
                    "record_type": "format_warning",
                    "doc_id": doc_id,
                    "path": str(path),
                    "page": "—",
                    "severity": "low",
                    "risks": [
                        f"duplicate_articles={qa['duplicate_article_headings']}",
                        f"missing_articles={qa['missing_article_headings']}",
                    ],
                    "preview": "Có thể là văn bản chia phần/phụ lục; xác nhận khi review.",
                }
            )
        for warning in qa["chunk_warnings"]:
            records.append(
                {
                    "record_type": "format_warning",
                    "doc_id": doc_id,
                    "path": str(path),
                    "page": "—",
                    "severity": "low",
                    "risks": ["chunk_warning"],
                    "preview": str(warning),
                }
            )
    return records


def _write_markdown(
    output: Path,
    final_records: list[dict[str, object]],
    rejected_records: list[dict[str, object]],
    quality_records: list[dict[str, object]],
) -> None:
    flagged_final = [r for r in final_records if r["severity"] != "low"]
    grouped: dict[tuple[str, str, int], list[dict[str, object]]] = defaultdict(list)
    for record in rejected_records:
        grouped[(str(record["doc_id"]), str(record["path"]), int(record["page"]))].append(record)
    all_pages = len(grouped)
    lines = [
        "# All-table manual-review ledger",
        "",
        "Phạm vi: 14 văn bản nguồn duy nhất trong `final_candidates_20260907.json`. Candidate cũ không cộng lại để tránh đếm trùng cùng một PDF.",
        "",
        f"- Bảng đã parse thành Markdown ở candidate cuối: **{len(final_records)}** (high {sum(r['severity'] == 'high' for r in final_records)}, medium {sum(r['severity'] == 'medium' for r in final_records)}, low {sum(r['severity'] == 'low' for r in final_records)}).",
        f"- Cảnh báo `rejected_table` từ pilot: **{len(rejected_records)}** lần, trên **{all_pages}** trang của **{len({str(r['path']) for r in rejected_records})}** file.",
        f"- Cảnh báo format/OCR khác trong candidate cuối: **{len(quality_records)}** record.",
        "- Mỗi cảnh báo pilot có thể lặp cùng trang nếu parser phát hiện nhiều fragment; khi kiểm PDF chỉ cần mở một lần theo từng trang.",
        "",
        "## 1. Bảng trong candidate cuối cần kiểm",
        "",
        "| Severity | Doc | Trang | Dòng | Shape | Risk | Preview |",
        "|---|---|---:|---:|---|---|---|",
    ]
    for record in flagged_final:
        shape = ",".join(str(value) for value in record.get("column_counts", []))
        preview = str(record.get("preview", "")).replace("|", "\\|")
        lines.append(
            f"| {record['severity']} | `{record['doc_id']}` | {record.get('page') or '—'} | "
            f"{record['start_line']}-{record['end_line']} | `{shape}` | "
            f"{', '.join(record['risks'])} | {preview} |"
        )

    lines.extend(["", "## 2. Pilot bị từ chối: kiểm theo trang PDF", "", "| Doc | File | Trang | Số cảnh báo | Loại cảnh báo | Mức cao nhất |", "|---|---|---:|---:|---|---|"])
    for (doc_id, path, page), records in sorted(grouped.items(), key=lambda item: (item[0][0], item[0][2], item[0][1])):
        reasons = Counter(str(r["risks"][0]) for r in records)
        reason_text = ", ".join(f"{name}×{count}" for name, count in sorted(reasons.items()))
        severity = "high" if any(r["severity"] == "high" for r in records) else "medium"
        lines.append(f"| `{doc_id}` | `{path}` | {page} | {len(records)} | {reason_text} | {severity} |")

    lines.extend(["", "## 3. Format/OCR warnings khác", "", "| Severity | Doc | Trang | Risk | Chi tiết |", "|---|---|---|---|---|"])
    for record in quality_records:
        detail = str(record.get("preview", "")).replace("|", "\\|").replace("\n", " ")[:500]
        lines.append(
            f"| {record['severity']} | `{record['doc_id']}` | {record.get('page', '—')} | "
            f"{', '.join(record['risks'])} | {detail} |"
        )
    lines.extend(["", "## 4. Cách kiểm thủ công", "", "1. Mở PDF gốc đúng trang trong cột `Trang`.", "2. Với bảng candidate: đối chiếu từng hàng/cột với dòng Markdown.", "3. Với `rejected_table`: xem lại toàn bộ vùng bảng trên trang; không dùng bản parse đó để index nếu chưa xác nhận.", "4. Với format/OCR warning: đối chiếu đoạn/cấu trúc bị nêu; không tự sửa nếu chưa xác nhận bản PDF.", "5. Không xoá dữ liệu chỉ dựa trên cảnh báo; ghi bản sửa và lý do vào log.", ""])
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text("\n".join(lines), encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--index", type=Path, default=Path("data/laws/preprocessed/_runs/ocr_v2/final_candidates_20260907.json"))
    parser.add_argument("--pilot-root", type=Path, default=Path("data/laws/preprocessed/_pilot"))
    parser.add_argument("--output-md", type=Path, default=Path("docs/03-corpus-data/table-manual-review-all-2026-09-07.md"))
    parser.add_argument("--output-jsonl", type=Path, default=Path("data/laws/eval/research/table_manual_review_all_20260907.jsonl"))
    args = parser.parse_args()

    index = json.loads(args.index.read_text(encoding="utf-8"))
    final_records: list[dict[str, object]] = []
    for row in index["documents"]:
        path = Path(row["candidate"])
        if path.exists():
            for record in audit_document(str(row["doc_id"]), path):
                record["record_type"] = "final_markdown_table"
                final_records.append(record)
    rejected_records = collect_rejected_warnings(args.pilot_root)
    quality_records = _quality_warnings(index)
    _write_markdown(args.output_md, final_records, rejected_records, quality_records)
    args.output_jsonl.parent.mkdir(parents=True, exist_ok=True)
    args.output_jsonl.write_text(
        "".join(json.dumps(record, ensure_ascii=False) + "\n" for record in [*final_records, *rejected_records, *quality_records]),
        encoding="utf-8",
    )
    print(json.dumps({
        "final_markdown_tables": len(final_records),
        "final_flagged": sum(r["severity"] != "low" for r in final_records),
        "pilot_rejected_warnings": len(rejected_records),
        "pilot_rejected_pages": len({(str(r["path"]), int(r["page"])) for r in rejected_records}),
        "format_warnings": len(quality_records),
        "output_md": str(args.output_md),
        "output_jsonl": str(args.output_jsonl),
    }, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
