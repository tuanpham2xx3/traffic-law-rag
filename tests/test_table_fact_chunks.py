import json
from pathlib import Path

from traffic_corpus.chunking.table_fact_chunks import build_review_index, fact_to_chunk


def _fact() -> dict:
    return {
        "fact_id": "DOC::p4::t1::r1",
        "table_id": "DOC::p4::t1",
        "doc_id": "DOC",
        "pages": [4],
        "caption": "Bảng mã",
        "table_type": "code_directory",
        "row_key": "1",
        "subject": "A",
        "fact_text": "Bảng mã: STT=1; Tên=A; Mã=10.",
        "embedding_text": "Bảng mã: STT=1; Tên=A; Mã=10.",
        "source_cells": {"STT": "1", "Tên": "A", "Mã": "10"},
        "source_md": "clean/DOC.clean.md",
        "review_status": "verified_manual_source",
    }


def test_fact_to_chunk_keeps_table_provenance_and_embedding_text():
    chunk = fact_to_chunk(_fact())

    assert chunk["level"] == "table_fact"
    assert chunk["text"] == _fact()["fact_text"]
    assert chunk["enriched_text"].endswith(_fact()["embedding_text"])
    assert chunk["table_id"] == "DOC::p4::t1"
    assert chunk["fact_id"] == "DOC::p4::t1::r1"
    assert chunk["page_start"] == 4
    assert chunk["page_end"] == 4
    assert chunk["fact_kind"] == "row_fact"


def test_form_schema_chunk_is_marked_without_inventing_values():
    fact = _fact()
    fact.update(
        {
            "fact_id": "DOC::p9::t1::schema",
            "table_id": "DOC::p9::t1",
            "table_type": "form_schema",
            "row_key": "schema",
            "fact_text": "Mẫu trống; trường: Họ tên; Số giấy phép.",
            "embedding_text": "Mẫu trống; trường: Họ tên; Số giấy phép.",
            "source_cells": {},
            "schema_fields": ["Họ tên", "Số giấy phép"],
        }
    )

    chunk = fact_to_chunk(fact)

    assert chunk["fact_kind"] == "form_schema"
    assert chunk["source_cells"] == {}
    assert chunk["schema_fields"] == ["Họ tên", "Số giấy phép"]


def test_build_review_index_rejects_pending_facts(tmp_path: Path):
    base = tmp_path / "base.jsonl"
    base.write_text(json.dumps({"chunk_id": "base-1", "doc_id": "DOC", "text": "base", "enriched_text": "DOC base"}) + "\n", encoding="utf-8")
    facts = tmp_path / "facts.jsonl"
    pending = _fact()
    pending["review_status"] = "needs_semantic_review"
    facts.write_text(json.dumps(pending, ensure_ascii=False) + "\n", encoding="utf-8")

    try:
        build_review_index(base_chunks=base, facts_path=facts, out_dir=tmp_path / "review")
    except ValueError as exc:
        assert "review_status" in str(exc)
    else:
        raise AssertionError("pending fact must be rejected")


def test_fact_to_chunk_rejects_unknown_table_type():
    fact = _fact()
    fact["table_type"] = "invented_type"

    try:
        fact_to_chunk(fact)
    except ValueError as exc:
        assert "table_type" in str(exc)
    else:
        raise AssertionError("unknown table type must be rejected")


def test_fact_to_chunk_normalizes_wingdings_checkboxes_but_keeps_raw_cells():
    fact = _fact()
    fact["fact_text"] = "Biểu mẫu: Lựa chọn=Có / Không."
    fact["embedding_text"] = fact["fact_text"]
    fact["source_cells"] = {"Lựa chọn": "Có / Không"}
    fact["raw_cells"] = dict(fact["source_cells"])

    chunk = fact_to_chunk(fact)

    assert "" not in chunk["text"]
    assert "[ ] Có / [ ] Không" in chunk["text"]
    assert chunk["source_cells"] == {"Lựa chọn": "[ ] Có / [ ] Không"}
    assert chunk["raw_cells"] == {"Lựa chọn": "Có / Không"}


def test_build_review_index_rejects_production_output_path(tmp_path: Path):
    base = tmp_path / "base.jsonl"
    base.write_text(json.dumps({"chunk_id": "base-1", "doc_id": "DOC", "text": "base", "enriched_text": "DOC base"}) + "\n", encoding="utf-8")
    facts = tmp_path / "facts.jsonl"
    facts.write_text(json.dumps(_fact(), ensure_ascii=False) + "\n", encoding="utf-8")

    try:
        build_review_index(base_chunks=base, facts_path=facts, out_dir=Path("data/laws/chunks"))
    except ValueError as exc:
        assert "production" in str(exc)
    else:
        raise AssertionError("production output path must be rejected")


def test_build_review_index_appends_facts_without_overwriting_base(tmp_path: Path):
    base = tmp_path / "base.jsonl"
    base.write_text(json.dumps({"chunk_id": "base-1", "doc_id": "DOC", "text": "base", "enriched_text": "DOC base"}) + "\n", encoding="utf-8")
    facts = tmp_path / "facts.jsonl"
    facts.write_text(json.dumps(_fact(), ensure_ascii=False) + "\n", encoding="utf-8")
    out = tmp_path / "review"

    report = build_review_index(base_chunks=base, facts_path=facts, out_dir=out)

    rows = [json.loads(line) for line in (out / "corpus_v1_chunks.jsonl").read_text(encoding="utf-8").splitlines()]
    assert [row["chunk_id"] for row in rows] == ["base-1", "table::DOC::p4::t1::r1"]
    assert report["base_chunks"] == 1
    assert report["table_fact_chunks"] == 1
    assert (out / "corpus_v1_bm25.json").exists()


def test_fee_table_fact_inherits_inspection_topic_and_role():
    fact = _fact()
    fact["doc_id"] = "08-VBHN-BTC-2023"

    chunk = fact_to_chunk(fact)

    assert chunk["topics"] == ["inspection_procedures"]
    assert chunk["doc_role"] == "consolidated_fee_schedule"
