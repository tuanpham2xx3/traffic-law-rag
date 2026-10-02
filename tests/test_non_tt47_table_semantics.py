import json
from pathlib import Path

from traffic_corpus.ingestion.non_tt47_table_semantics import (
    _form_schema,
    _split_pages,
    build_non_tt47_bundle,
    make_fact_records,
    parse_semicolon_rows,
)


def test_parse_semicolon_rows_keeps_semicolons_inside_last_cell():
    lines = [
        "STT ; Tên địa phương ; Ký hiệu",
        "27 ; TP. Hồ Chí Minh ; 41; từ 50 đến 59; 61, 72",
    ]

    headers, rows = parse_semicolon_rows(lines)

    assert headers == ["STT", "Tên địa phương", "Ký hiệu"]
    assert rows == [["27", "TP. Hồ Chí Minh", "41; từ 50 đến 59; 61, 72"]]


def test_make_fact_records_repeat_header_and_keep_provenance():
    facts = make_fact_records(
        table_id="DOC::p4::t1",
        doc_id="DOC",
        pages=[4],
        caption="Bảng mã",
        headers=["STT", "Tên", "Mã"],
        rows=[["1", "A", "10"]],
        table_type="code_directory",
    )

    assert len(facts) == 1
    assert facts[0]["fact_text"] == "Bảng mã: STT=1; Tên=A; Mã=10."
    assert facts[0]["embedding_text"] == facts[0]["fact_text"]
    assert facts[0]["source_cells"] == {"STT": "1", "Tên": "A", "Mã": "10"}
    assert facts[0]["pages"] == [4]
    assert facts[0]["review_status"] == "verified_manual_source"


def test_build_non_tt47_bundle_covers_all_reviewed_blocks(tmp_path: Path):
    result = build_non_tt47_bundle(
        clean_root=Path("data/laws/preprocessed/clean-gemini-9router-20260908"),
        out_dir=tmp_path / "sidecars",
    )

    assert result["logical_tables"] == 24
    assert result["accepted_blocks"] == 24
    assert result["facts"] > 200
    assert result["facts_by_doc"]["TT-79-2024-BCA"] >= 214
    assert (tmp_path / "sidecars" / "table_manifest.jsonl").exists()
    assert (tmp_path / "sidecars" / "table_facts.jsonl").exists()
    assert (tmp_path / "sidecars" / "semantic_review_queue.md").exists()


def test_form_tables_emit_schema_fact_and_nested_columns(tmp_path: Path):
    build_non_tt47_bundle(
        clean_root=Path("data/laws/preprocessed/clean-gemini-9router-20260908"),
        out_dir=tmp_path / "sidecars",
    )

    manifests = [
        json.loads(line)
        for line in (tmp_path / "sidecars" / "table_manifest.jsonl").read_text(encoding="utf-8").splitlines()
    ]
    facts = [
        json.loads(line)
        for line in (tmp_path / "sidecars" / "table_facts.jsonl").read_text(encoding="utf-8").splitlines()
    ]
    p31 = next(row for row in manifests if row["table_id"] == "TT-13-2025-BCA-P1::p31::t1")

    assert p31["table_type"] == "form_schema"
    assert len(p31["semantic_header"]) == 17
    assert p31["column_groups"]["Hậu quả thiệt hại"]["Số người"] == ["Chết", "Bị thương"]
    schema_facts = [row for row in facts if row["table_type"] == "form_schema"]
    assert len(schema_facts) == 7
    assert any("mẫu trống" in row["fact_text"].lower() for row in schema_facts)


def test_tt105_schema_headers_are_line_bounded_and_keep_result_field():
    page = _split_pages(Path("data/laws/preprocessed/clean-gemini-9router-20260908/TT-105-2026-BCA.clean.md").read_text(encoding="utf-8"))[8]

    headers, rows, labels = _form_schema(page, "result_form_i")

    assert rows == []
    assert labels == []
    assert headers[-2] == "Người dự kiểm tra, người phiên dịch (nếu có) ký tên (điểm chỉ)"
    assert headers[-1] == "Kết quả"
    assert all("Kết quả" not in header[:-1] for header in headers[:-1])


def test_tt51_duplicate_pdf_stt_is_normalized_to_16_17(tmp_path: Path):
    build_non_tt47_bundle(
        clean_root=Path("data/laws/preprocessed/clean-gemini-9router-20260908"),
        out_dir=tmp_path / "sidecars",
    )
    manifests = [
        json.loads(line)
        for line in (tmp_path / "sidecars" / "table_manifest.jsonl").read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    facts = [
        json.loads(line)
        for line in (tmp_path / "sidecars" / "table_facts.jsonl").read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    manifest = next(row for row in manifests if row["table_id"] == "TT-51-2025-BCA::p4::t1")
    rows = manifest["normalized_rows"]
    lai_chau = next(row for row in rows if row[1] == "Lai Châu")
    fact = next(row for row in facts if row["table_id"] == manifest["table_id"] and row["row_key"] == "17")

    assert [row[0] for row in rows][14:18] == ["15", "16", "17", "18"]
    assert lai_chau == ["17", "Lai Châu", "25"]
    assert fact["source_cells"]["STT"] == "17"
    assert fact["raw_cells"]["STT"] == "16"
    assert manifest["source_corrections"][0]["normalized"] == "17"
