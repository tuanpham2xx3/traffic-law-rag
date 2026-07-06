import json
from pathlib import Path

import pytest

from traffic_corpus.chunking.bm25 import build_bm25_index, normalize_query, search, tokenize
from traffic_corpus.chunking.eval import EvalThresholds, evaluate, load_gold
from traffic_corpus.chunking.lookup import build_lookup, lookup_query


def _chunk_ids() -> set[str]:
    ids = set()
    with Path("data/laws/chunks/corpus_v1_chunks.jsonl").open(encoding="utf-8") as f:
        for line in f:
            if line.strip():
                ids.add(json.loads(line)["chunk_id"])
    return ids


def test_retrieval_gold_schema_is_valid_and_chunk_exact():
    cases = load_gold(Path("tests/fixtures/retrieval-gold-set.yaml"))
    assert len(cases) >= 12
    assert len({case["id"] for case in cases}) == len(cases)
    known_ids = _chunk_ids()
    for case in cases:
        assert case["question"]
        assert case["answerable"] is True
        assert case["relevant_chunk_ids"]
        assert set(case["relevant_chunk_ids"]) <= known_ids
        assert case["supporting_text"]
        assert case["category"]
        assert case["difficulty"] in {"easy", "medium", "hard"}


def test_location_parser_dataset_is_not_rag_gold():
    raw = json.loads(json.dumps(__import__("yaml").safe_load(Path("tests/fixtures/location-parser-tests.yaml").read_text(encoding="utf-8"))))
    cases = raw["cases"]
    assert cases
    assert all("question" not in case for case in cases)
    assert any(case["expected_status"] == "ambiguous" for case in cases)
    assert any(case["expected_status"] == "parse_failed" for case in cases)


def test_rag_answer_gold_schema_and_chunk_ids():
    import yaml

    raw = yaml.safe_load(Path("tests/fixtures/rag-answer-gold-set.yaml").read_text(encoding="utf-8"))
    cases = raw["cases"]
    known_ids = _chunk_ids()
    assert any(case["answerable"] is False for case in cases)
    assert any(case["answerable"] is True for case in cases)
    for case in cases:
        for field in ["id", "question", "expected_answer", "required_facts", "forbidden_claims", "relevant_chunk_ids", "category", "difficulty", "answerable"]:
            assert field in case
        if case["answerable"]:
            assert case["relevant_chunk_ids"]
            assert set(case["relevant_chunk_ids"]) <= known_ids
        else:
            assert case["relevant_chunk_ids"] == []


def test_gold_schema_rejects_duplicate_id(tmp_path):
    gold = tmp_path / "gold.yaml"
    gold.write_text(
        """
cases:
  - id: duplicate
    question: "abc"
    expected_doc_ids: ["ND-168-2024"]
    relevant_chunk_ids: ["x"]
    supporting_text: "x"
    category: "test"
    difficulty: "easy"
    answerable: true
  - id: duplicate
    question: "def"
    expected_doc_ids: ["ND-168-2024"]
    relevant_chunk_ids: ["y"]
    supporting_text: "y"
    category: "test"
    difficulty: "easy"
    answerable: true
""",
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="duplicate"):
        load_gold(gold)


def test_gold_schema_rejects_invalid_mode(tmp_path):
    gold = tmp_path / "gold.yaml"
    gold.write_text(
        """
cases:
  - id: bad_mode
    query: "abc"
    mode: vector
    expected_status: ok
    expected_doc_ids: ["ND-168-2024"]
""",
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="invalid mode"):
        load_gold(gold)


def test_lookup_alias_variants_and_ambiguous():
    chunks = [
        {
            "chunk_id": "nd168-6",
            "doc_id": "ND-168-2024",
            "official_symbol": "168/2024/NĐ-CP",
            "article_path": {"article": "Điều 6", "clause": "2", "point": "a"},
            "level": "point",
            "page_start": 10,
            "page_end": 11,
            "text": "test",
        },
        {
            "chunk_id": "tt79-6",
            "doc_id": "TT-79-2024-BCA",
            "official_symbol": "79/2024/TT-BCA",
            "article_path": {"article": "Điều 6"},
            "level": "article",
            "text": "test",
        },
    ]
    index = build_lookup(chunks)
    assert index["chunks_by_id"]["nd168-6"]["page_start"] == 10
    assert index["chunks_by_id"]["nd168-6"]["page_end"] == 11
    assert lookup_query(index, "điểm a khoản 2 Điều 6 NĐ 168")["status"] == "ok"
    assert lookup_query(index, "diem a khoan 2 Dieu 6 ND 168")["status"] == "ok"
    assert lookup_query(index, "Điều 6")["status"] == "ambiguous"


def test_bm25_tokenizer_handles_diacritics_and_filters():
    assert "dang" in tokenize("đăng ký xe")
    chunks = [
        {
            "chunk_id": "tt79",
            "doc_id": "TT-79-2024-BCA",
            "official_symbol": "79/2024/TT-BCA",
            "title": "vehicle registration",
            "topics": ["vehicle_registration_plates"],
            "doc_role": "vehicle_registration_plates",
            "article_path": {"article": "Điều 7"},
            "heading_chain": ["Điều 7"],
            "enriched_text": "cấp chứng nhận đăng ký xe",
        },
        {
            "chunk_id": "nd168",
            "doc_id": "ND-168-2024",
            "official_symbol": "168/2024/NĐ-CP",
            "title": "sanctions",
            "topics": ["penalty_points"],
            "doc_role": "sanctions_administrative",
            "article_path": {"article": "Điều 6"},
            "heading_chain": ["Điều 6"],
            "enriched_text": "xử phạt vi phạm giao thông",
        },
    ]
    index = build_bm25_index(chunks)
    results = search(index, "cap chung nhan dang ky xe", doc_id="TT-79-2024-BCA")
    assert results
    assert all(row["doc_id"] == "TT-79-2024-BCA" for row in results)


def test_bm25_text_modes_are_recorded_and_distinct():
    chunks = [
        {
            "chunk_id": "c1",
            "doc_id": "ND-238-2026",
            "official_symbol": "238/2026/ND-CP",
            "title": "Amending decree",
            "article_path": {"article": "Dieu 20", "clause": "1"},
            "text": "Nghi dinh nay co hieu luc thi hanh.",
            "enriched_text": "Nghi dinh nay co hieu luc thi hanh tu ngay 15 thang 8 nam 2026.",
            "effective_date": "2026-08-15",
            "effective_date_verified": True,
            "status_hint": "future_effective",
            "validity": {"status_hint": "future_effective", "effective_date": "2026-08-15"},
        }
    ]
    text_only = build_bm25_index(chunks, text_mode="text_only")
    full = build_bm25_index(chunks, text_mode="enriched_text_full")
    assert text_only["text_mode"] == "text_only"
    assert full["text_mode"] == "enriched_text_full"
    assert search(full, "2026 08 15 future_effective")
    assert not search(text_only, "2026 08 15 future_effective")


def test_query_normalization_and_rerank_are_deterministic():
    normalized = normalize_query("Thong tu 79 co hieu luc khi nao")
    assert "TT-79-2024-BCA" in normalized["query"]
    assert "effective_date validity" in normalized["query"]
    chunks = [
        {
            "chunk_id": "wrong",
            "doc_id": "TT-13-2025-BCA",
            "official_symbol": "13/2025/TT-BCA",
            "article_path": {"article": "Dieu 12"},
            "text": "co hieu luc thi hanh",
            "effective_date": "2025-03-01",
            "effective_date_verified": True,
            "status_hint": "in_force",
        },
        {
            "chunk_id": "right",
            "doc_id": "TT-79-2024-BCA",
            "official_symbol": "79/2024/TT-BCA",
            "article_path": {"article": "Dieu 38"},
            "text": "co hieu luc thi hanh",
            "effective_date": "2025-01-01",
            "effective_date_verified": True,
            "status_hint": "in_force",
        },
    ]
    index = build_bm25_index(chunks, text_mode="text_only")
    base = search(index, "Thong tu 79 co hieu luc khi nao", query_strategy="base")
    reranked = search(index, "Thong tu 79 co hieu luc khi nao", query_strategy="normalized_rerank")
    assert base
    assert reranked[0]["chunk_id"] == "right"
    assert reranked[0]["rerank_boost"] > 0


def test_validity_rerank_demotes_future_effective_distractors():
    chunks = [
        {
            "chunk_id": "future",
            "doc_id": "TT-105-2026-BCA",
            "official_symbol": "105/2026/TT-BCA",
            "article_path": {"article": "Dieu 6"},
            "heading_chain": ["Dieu 6. Hieu luc thi hanh"],
            "text": "co hieu luc thi hanh dang ky xe",
            "effective_date": "2026-07-01",
            "effective_date_verified": True,
            "status_hint": "future_effective",
        },
        {
            "chunk_id": "current",
            "doc_id": "TT-79-2024-BCA",
            "official_symbol": "79/2024/TT-BCA",
            "article_path": {"article": "Dieu 38"},
            "heading_chain": ["Dieu 38. Hieu luc thi hanh"],
            "text": "co hieu luc thi hanh dang ky xe",
            "effective_date": "2025-01-01",
            "effective_date_verified": True,
            "status_hint": "in_force",
        },
    ]
    index = build_bm25_index(chunks, text_mode="text_only")
    results = search(index, "dang ky xe co hieu luc khi nao", query_strategy="normalized_rerank", query_date="2026-06-24")
    assert results[0]["chunk_id"] == "current"
    assert next(row for row in results if row["chunk_id"] == "future")["rerank_boost"] < 0


def test_evaluator_writes_reports_and_applies_thresholds(tmp_path):
    chunks = [
        {
            "chunk_id": "nd168-6",
            "doc_id": "ND-168-2024",
            "official_symbol": "168/2024/NĐ-CP",
            "title": "Nghị định 168",
            "topics": ["penalty_points"],
            "doc_role": "sanctions_administrative",
            "article_path": {"article": "Điều 6", "clause": "1", "point": "a"},
            "heading_chain": ["Điều 6"],
            "enriched_text": "Nghị định 168 xử phạt trừ điểm giấy phép lái xe",
            "text": "xử phạt trừ điểm",
        }
    ]
    chunks_path = tmp_path / "chunks.jsonl"
    chunks_path.write_text("\n".join(json.dumps(row, ensure_ascii=False) for row in chunks) + "\n", encoding="utf-8")
    lookup_path = tmp_path / "lookup.json"
    lookup_path.write_text(json.dumps(build_lookup(chunks), ensure_ascii=False), encoding="utf-8")
    bm25_path = tmp_path / "bm25.json"
    bm25_path.write_text(json.dumps(build_bm25_index(chunks), ensure_ascii=False), encoding="utf-8")
    gold_path = tmp_path / "gold.yaml"
    gold_path.write_text(
        """
cases:
  - id: loc
    query: "Điều 6 Nghị định 168"
    mode: location
    expected_status: ok
    expected_doc_ids: ["ND-168-2024"]
    expected_article_paths:
      - {article: "Điều 6"}
    tags: ["location"]
  - id: bm25
    question: "tru diem giay phep lai xe"
    expected_status: ok
    expected_doc_ids: ["ND-168-2024"]
    relevant_chunk_ids: ["nd168-6"]
    supporting_text: "trừ điểm"
    category: "test"
    difficulty: "easy"
    answerable: true
    tags: ["bm25"]
""",
        encoding="utf-8",
    )
    report = evaluate(
        gold_path=gold_path,
        lookup_path=lookup_path,
        bm25_path=bm25_path,
        chunks_path=chunks_path,
        out_dir=tmp_path / "eval",
        thresholds=EvalThresholds(location_accuracy=1.0, recall_at_10=1.0),
    )
    assert report["metrics"]["location_accuracy"] == 1.0
    assert report["metrics"]["recall_at_10"] == 1.0
    assert (tmp_path / "eval" / "corpus_v1_retrieval_report.json").exists()
    assert (tmp_path / "eval" / "corpus_v1_retrieval_summary.md").exists()
    assert (tmp_path / "eval" / "corpus_v1_retrieval_failures.md").exists()


def test_typed_retrieval_hardening_eval_writes_alias_reports(tmp_path):
    chunks = [
        {
            "chunk_id": "ND-168-2024::dieu_32::khoan_1::diem_b::0583",
            "doc_id": "ND-168-2024",
            "official_symbol": "168/2024/ND-CP",
            "title": "Decree 168",
            "topics": ["penalty_points"],
            "doc_role": "sanctions_administrative",
            "article_path": {"article": "Dieu 32", "clause": "1", "point": "b"},
            "heading_chain": ["Dieu 32"],
            "text": "kiem dinh khi thai xe may",
            "enriched_text": "diem b khoan 1 Dieu 32 kiem dinh khi thai xe may",
            "effective_date": None,
            "effective_date_verified": True,
            "status_hint": "conditional_effective_date",
            "conditional_validity": {"special_case": True},
            "validity": {"status_hint": "conditional_effective_date", "conditional_validity": {"special_case": True}},
        }
    ]
    chunks_path = tmp_path / "chunks.jsonl"
    chunks_path.write_text("\n".join(json.dumps(row, ensure_ascii=False) for row in chunks) + "\n", encoding="utf-8")
    lookup_path = tmp_path / "lookup.json"
    lookup_path.write_text(json.dumps(build_lookup(chunks), ensure_ascii=False), encoding="utf-8")
    bm25_path = tmp_path / "bm25.json"
    bm25_path.write_text(json.dumps(build_bm25_index(chunks), ensure_ascii=False), encoding="utf-8")
    gold_path = tmp_path / "hardening.yaml"
    gold_path.write_text(
        """
cases:
  - id: exact
    type: exact_citation_lookup
    query: "diem b khoan 1 Dieu 32 ND 168"
    expected_chunk_id: "ND-168-2024::dieu_32::khoan_1::diem_b::0583"
    expected_location: {doc_id: "ND-168-2024", article: "32", clause: "1", point: "b"}
  - id: validity
    type: validity_lookup
    query: "kiem dinh khi thai xe may co hieu luc khi nao"
    expected_chunk_id: "ND-168-2024::dieu_32::khoan_1::diem_b::0583"
    expected_validity: {status_hint: "conditional_effective_date", conditional_special_case: true, effective_date_verified: true}
""",
        encoding="utf-8",
    )
    report = evaluate(
        gold_path=gold_path,
        lookup_path=lookup_path,
        bm25_path=bm25_path,
        chunks_path=chunks_path,
        out_dir=tmp_path / "eval",
        thresholds=EvalThresholds(exact_recall_at_1=1.0),
        bm25_text_modes=["text_only", "enriched_text_lite"],
        bm25_query_strategies=["base", "normalized"],
    )
    assert report["typed_case_count"] == 2
    assert report["bm25_query_strategies"] == ["base", "normalized"]
    assert report["metrics"]["by_type"]["exact_citation_lookup"]["recall_at_1"] == 1.0
    assert (tmp_path / "eval" / "report.json").exists()
    assert (tmp_path / "eval" / "report.md").exists()
    assert (tmp_path / "eval" / "failures.md").exists()
    with pytest.raises(ValueError, match="requires exactly one BM25 text mode"):
        evaluate(
            gold_path=gold_path,
            lookup_path=lookup_path,
            bm25_path=bm25_path,
            chunks_path=chunks_path,
            out_dir=tmp_path / "eval-threshold-matrix",
            thresholds=EvalThresholds(recall_at_10=1.0),
            bm25_text_modes=["text_only", "enriched_text_lite"],
            bm25_query_strategies=["base", "normalized"],
        )


def test_typed_bm25_does_not_apply_location_validity_to_other_accepted_chunk(tmp_path):
    chunks = [
        {
            "chunk_id": "doc::dieu_1::khoan_2::0002",
            "doc_id": "DOC",
            "article_path": {"article": "Dieu 1", "clause": "2"},
            "text": "alpha alpha alpha",
            "status_hint": "wrong_status",
            "effective_date": "2025-01-01",
            "effective_date_verified": True,
        },
        {
            "chunk_id": "doc::dieu_1::khoan_1::0001",
            "doc_id": "DOC",
            "article_path": {"article": "Dieu 1", "clause": "1"},
            "text": "alpha",
            "status_hint": "right_status",
            "effective_date": "2025-01-01",
            "effective_date_verified": True,
        },
    ]
    chunks_path = tmp_path / "chunks.jsonl"
    chunks_path.write_text("\n".join(json.dumps(row, ensure_ascii=False) for row in chunks) + "\n", encoding="utf-8")
    lookup_path = tmp_path / "lookup.json"
    lookup_path.write_text(json.dumps(build_lookup(chunks), ensure_ascii=False), encoding="utf-8")
    bm25_path = tmp_path / "bm25.json"
    bm25_path.write_text(json.dumps(build_bm25_index(chunks, text_mode="text_only"), ensure_ascii=False), encoding="utf-8")
    gold_path = tmp_path / "gold.yaml"
    gold_path.write_text(
        """
cases:
  - id: multi
    type: validity_lookup
    query: "alpha"
    accepted_chunk_ids: ["doc::dieu_1::khoan_1::0001", "doc::dieu_1::khoan_2::0002"]
    expected_location: {doc_id: "DOC", article: "1", clause: "1"}
    expected_validity: {status_hint: "right_status", effective_date: "2025-01-01", effective_date_verified: true}
""",
        encoding="utf-8",
    )
    report = evaluate(
        gold_path=gold_path,
        lookup_path=lookup_path,
        bm25_path=bm25_path,
        chunks_path=chunks_path,
        out_dir=tmp_path / "eval",
        thresholds=EvalThresholds(),
    )
    result = report["results"][0]
    assert result["passed"] is True
    assert result["rank"] == 1
    assert result["failure_types"] == []
