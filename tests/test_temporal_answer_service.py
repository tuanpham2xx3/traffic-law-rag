import copy


def fixture():
    source = {"chunk_id": "date", "doc_id": "TT-X", "official_symbol": "47/2024/TT-BGTVT",
              "text": "Thông tư này có hiệu lực từ ngày 01 tháng 01 năm 2025, trừ khoản 2 Điều này.\nKhoản 2 cần đối chiếu riêng.",
              "heading_chain": ["Điều 9. Hiệu lực thi hành"], "page_start": 3,
              "page_end": 4, "title": "Thông tư mẫu", "source_pdf": "C:/PRIVATE/source.pdf"}
    seed = {"chunk_id": "rule", "doc_id": "TT-X", "official_symbol": source["official_symbol"],
            "text": "Quy định mẫu", "validity": {
                "effective_date": "2025-01-01", "effective_date_verified": True,
                "source_chunk_ids": ["date"],
                "official_source_refs": ["https://vanban.chinhphu.vn/example"]}}
    return seed, {"rule": seed, "date": source}


def answer(query="Thông tư 47/2024/TT-BGTVT có hiệu lực từ ngày nào?", mutation=None, **kwargs):
    from traffic_rag.runtime.temporal_answer_service import answer_temporal_query
    seed, corpus = fixture()
    if mutation:
        mutation(seed, corpus)
    return answer_temporal_query(query, "2026-01-01", [seed], corpus, **kwargs)


def test_date_answer_quotes_full_condition_and_uses_source_only_citation():
    result = answer()
    assert result["status"] == "date_only"
    assert "2025-01-01" in result["answer"]
    assert "trừ khoản 2 Điều này" in result["answer"]
    assert "Khoản 2 cần đối chiếu riêng" in result["answer"]
    assert result["citations"][0]["chunk_id"] == "date"
    assert result["citations"][0]["page_start"] == 3
    assert result["temporal_trace"]["current_applicability"] == "unknown"
    assert "source_verdict" not in result


def test_ordinary_chat_is_not_intercepted():
    result = answer("Say rượu lái xe phạt bao nhiêu?")
    assert result["status"] == "not_handled"
    assert result["answer"] is None and result["citations"] == []


def test_missing_source_produces_explained_unknown():
    result = answer(mutation=lambda seed, corpus: corpus.pop("date"))
    assert result["status"] == "unknown" and result["citations"] == []
    assert result["temporal_trace"]["issues"][0]["reason"] == "dangling_source_reference"


def test_mixed_two_source_dates_stay_unknown():
    result = answer(mutation=lambda seed, corpus: corpus["date"].update(
        text=corpus["date"]["text"] + "\nThông tư này có hiệu lực từ ngày 01 tháng 01 năm 2026."))
    assert result["status"] == "unknown"
    assert result["citations"] == []


def test_explicit_foreign_document_not_answered_from_retrieved_source():
    result = answer("Thông tư 79/2024/TT-BCA có hiệu lực từ ngày nào?")
    assert result["status"] == "unknown"
    assert result["citations"] == []


def test_before_general_start_preserves_exception_scope():
    result = answer("Thông tư 47/2024/TT-BGTVT áp dụng ngày 2024-12-31 thế nào?")
    assert "2024-12-31" in result["answer"]
    assert result["temporal_trace"]["entries"][0]["date_relation"] == "not_yet_started"
    assert result["temporal_trace"]["entries"][0]["current_applicability"] == "unknown"


def test_no_inferred_target_for_event_chain():
    result = answer(events=[{"id": "invented", "kind": "repeal"}], coverage_complete=True)
    assert result["status"] == "date_only"
    assert result["temporal_trace"]["event_resolution"]["reason"] == "exact_provision_target_required"


def test_duplicate_seeds_emit_single_citation_and_no_private_source_path():
    from traffic_rag.runtime.temporal_answer_service import answer_temporal_query
    seed, corpus = fixture()
    result = answer_temporal_query("Có hiệu lực từ ngày nào?", "2026-01-01", [seed, seed], corpus)
    assert len(result["citations"]) == 1
    assert "C:/PRIVATE" not in str(result["citations"])
    assert "C:/PRIVATE" not in result["answer"]


def test_no_mutation():
    from traffic_rag.runtime.temporal_answer_service import answer_temporal_query
    seed, corpus = fixture()
    before = copy.deepcopy(corpus)
    answer_temporal_query("Có hiệu lực từ ngày nào?", "2026-01-01", [seed], corpus)
    assert corpus == before


def test_multiple_requested_documents_cannot_silently_drop_missing_one():
    result = answer("47/2024/TT-BGTVT và 79/2024/TT-BCA có hiệu lực từ ngày nào?")
    assert result["status"] == "unknown"
    assert result["citations"] == []


def test_temporal_source_bound_event_chain_only_in_trace():
    import hashlib
    seed, corpus = fixture()
    body = corpus["date"]["text"]
    row = {"id": "start", "kind": "start", "target_provision_id": "TT-X::dieu_1",
           "effective_date": "2025-01-01", "source_chunk_id": "date",
           "source_quote": body, "source_start": 0, "source_end": len(body),
           "source_sha256": hashlib.sha256(body.encode()).hexdigest(), "verified": True}
    result = answer(events=[row], coverage_complete=True, provision_id="TT-X::dieu_1")
    assert result["status"] == "date_only"
    assert result["temporal_trace"]["event_resolution"]["source_relative_status"] == "active"
    assert result["temporal_trace"]["event_resolution"]["legal_current_assurance"] is False


def registry_fixture(tmp_path, body=None, dates=None):
    import hashlib
    import json
    seed, corpus = fixture()
    if body:
        corpus["date"]["text"] = body
    if dates is None:
        dates = [{"date": "2025-01-01", "role": "general_start", "target": "TT-X"}]
    text = corpus["date"]["text"]
    digest = hashlib.sha256(text.encode()).hexdigest()
    selection = [{"id": "source01", "document_id": "TT-X", "official_symbol": "47/2024/TT-BGTVT",
                  "source": {"chunk_id": "date", "text": text, "text_sha256": digest},
                  "expected_dates": dates}]
    report = {"gate": "PASS_SOURCE_DATES", "source_count": 1, "approved_source_ids": ["date"],
              "missing_jobs": [], "job_errors": [], "rows": [{"id": "source01",
              "source_chunk_id": "date", "source_text_sha256": digest, "approved": True,
              "issues": [], "review": {"id": "source01", "verdict": "pass",
              "reasons": ["Compared original PDF date and scope"], "missing_conditions": [],
              "source_text_sha256": digest, "dates": dates}}]}
    sp = tmp_path / "selection.json"
    rp = tmp_path / "review.json"
    sp.write_text(json.dumps(selection), encoding="utf-8")
    rp.write_text(json.dumps(report), encoding="utf-8")
    return seed, corpus, rp, sp


def test_effectiveness_noun_phrases_are_handled_without_required_have_verb():
    assert answer("Hiệu lực thi hành của 47/2024/TT-BGTVT bắt đầu được áp dụng như thế nào?")["status"] == "date_only"
    assert answer("47/2024/TT-BGTVT có tình trạng hiệu lực như thế nào theo thời điểm bắt đầu?")["status"] == "date_only"


def test_governing_effectiveness_clause_is_not_delayed_target(tmp_path):
    from traffic_rag.runtime.temporal_answer_service import answer_temporal_query, load_reviewed_date_registry
    seed, corpus, rp, sp = registry_fixture(tmp_path)
    corpus["date"]["article_path"] = {"article": "Điều 3", "clause": "1", "point": None}
    registry = load_reviewed_date_registry(corpus, rp, sp)
    result = answer_temporal_query("Căn cứ Khoản 1 Điều 3 Thông tư 47/2024/TT-BGTVT, tính đến ngày 01/01/2025, Thông tư này đã bắt đầu có hiệu lực thi hành chưa?",
                                  "2025-01-01", [corpus["date"]], corpus, reviewed_dates=registry)
    assert result["status"] == "date_only"
    assert result["temporal_trace"]["entries"][0]["date_role"] == "general_start"


def test_governing_article_reference_can_locate_own_general_date(tmp_path):
    from traffic_rag.runtime.temporal_answer_service import answer_temporal_query, load_reviewed_date_registry
    seed, corpus, rp, sp = registry_fixture(tmp_path)
    corpus["date"]["article_path"] = {"article": "Điều 5", "clause": None, "point": None}
    registry = load_reviewed_date_registry(corpus, rp, sp)
    result = answer_temporal_query("Căn cứ Điều 5 Thông tư 47/2024/TT-BGTVT, có tình trạng hiệu lực như thế nào?",
                                  "2025-01-01", [corpus["date"]], corpus, reviewed_dates=registry)
    assert result["status"] == "date_only"


def test_governing_source_reference_without_anchor_words_keeps_general_date_scope(tmp_path):
    from traffic_rag.runtime.temporal_answer_service import answer_temporal_query, load_reviewed_date_registry
    _, corpus, rp, sp = registry_fixture(tmp_path)
    corpus["date"]["article_path"] = {"article": "Điều 9", "clause": "1", "point": None}
    registry = load_reviewed_date_registry(corpus, rp, sp)
    result = answer_temporal_query(
        "Khoản 1 Điều 9 Thông tư 47/2024/TT-BGTVT có đủ chứng minh văn bản còn áp dụng không, và nguồn nêu ngày bắt đầu có hiệu lực là gì?",
        "2026-10-12", [corpus["date"]], corpus, reviewed_dates=registry)
    assert result["status"] == "date_only"
    assert result["temporal_trace"]["entries"][0]["date_role"] == "general_start"
    assert result["temporal_trace"]["current_applicability"] == "unknown"



def test_ascii_decree_symbol_alias_matches_exact_official_symbol():
    from traffic_rag.runtime.temporal_answer_service import answer_temporal_query
    seed, corpus = fixture()
    seed["official_symbol"] = "166/2024/NĐ-CP"
    corpus["date"]["official_symbol"] = seed["official_symbol"]
    corpus["date"]["text"] = corpus["date"]["text"].replace("Thông tư này", "Nghị định này")
    result = answer_temporal_query("166/2024/ND-CP có hiệu lực từ ngày nào?", "2025-01-01", [seed], corpus)
    assert result["status"] == "date_only"
    assert result["citations"][0]["official_symbol"] == "166/2024/NĐ-CP"


def test_foreign_ascii_decree_symbol_cannot_match_other_decree():
    from traffic_rag.runtime.temporal_answer_service import answer_temporal_query
    seed, corpus = fixture()
    seed["official_symbol"] = "166/2024/NĐ-CP"
    corpus["date"]["official_symbol"] = seed["official_symbol"]
    corpus["date"]["text"] = corpus["date"]["text"].replace("Thông tư này", "Nghị định này")
    result = answer_temporal_query("165/2024/ND-CP có hiệu lực từ ngày nào?", "2025-01-01", [seed], corpus)
    assert result["status"] == "unknown"


def test_reviewed_registry_handles_two_dates_with_full_exception(tmp_path):
    from traffic_rag.runtime.temporal_answer_service import answer_temporal_query, load_reviewed_date_registry
    body = "Thông tư này có hiệu lực từ ngày 01 tháng 01 năm 2025, trừ điểm đ khoản 1 Điều 16 có hiệu lực từ ngày 01 tháng 01 năm 2026."
    dates = [{"date": "2025-01-01", "role": "general_start", "target": "TT-X"},
             {"date": "2026-01-01", "role": "provision_start", "target": "TT-X::dieu_16::khoan_1::diem_dd"}]
    seed, corpus, rp, sp = registry_fixture(tmp_path, body, dates)
    registry = load_reviewed_date_registry(corpus, rp, sp)
    result = answer_temporal_query("47/2024/TT-BGTVT có hiệu lực từ ngày nào?", "2025-01-01",
                                   [seed], corpus, reviewed_dates=registry)
    assert result["status"] == "date_only"
    assert result["temporal_trace"]["entries"][0]["begins_on"] == "2025-01-01"
    assert "2026" in result["answer"] and "điểm đ khoản 1 Điều 16" in result["answer"]
    assert result["temporal_trace"]["current_applicability"] == "unknown"


def test_explicit_provision_uses_reviewed_delayed_date(tmp_path):
    from traffic_rag.runtime.temporal_answer_service import answer_temporal_query, load_reviewed_date_registry
    body = "Khoản 3 Điều 10 của Thông tư này có hiệu lực từ ngày 01 tháng 01 năm 2026."
    dates = [{"date": "2026-01-01", "role": "provision_start", "target": "TT-X::dieu_10::khoan_3"}]
    seed, corpus, rp, sp = registry_fixture(tmp_path, body, dates)
    registry = load_reviewed_date_registry(corpus, rp, sp)
    result = answer_temporal_query("Khoản 3 Điều 10 của 47/2024/TT-BGTVT có hiệu lực từ ngày nào?",
                                  "2025-12-31", [corpus["date"]], corpus, reviewed_dates=registry)
    assert result["temporal_trace"]["entries"][0]["begins_on"] == "2026-01-01"
    assert result["temporal_trace"]["entries"][0]["date_role"] == "provision_start"


def test_specific_date_cannot_be_used_for_another_provision(tmp_path):
    from traffic_rag.runtime.temporal_answer_service import answer_temporal_query, load_reviewed_date_registry
    body = "Khoản 3 Điều 10 của Thông tư này có hiệu lực từ ngày 01 tháng 01 năm 2026."
    dates = [{"date": "2026-01-01", "role": "provision_start", "target": "TT-X::dieu_10::khoan_3"}]
    seed, corpus, rp, sp = registry_fixture(tmp_path, body, dates)
    registry = load_reviewed_date_registry(corpus, rp, sp)
    result = answer_temporal_query("Khoản 2 Điều 10 của 47/2024/TT-BGTVT có hiệu lực từ ngày nào?",
                                  "2025-12-31", [corpus["date"]], corpus, reviewed_dates=registry)
    assert result["status"] == "unknown"


def test_governing_witness_and_explicit_target_disambiguate_reviewed_provision_date(tmp_path):
    from traffic_rag.runtime.temporal_answer_service import answer_temporal_query, load_reviewed_date_registry
    body = "Khoản 3 Điều 10 của Thông tư này có hiệu lực từ ngày 01 tháng 01 năm 2026."
    dates = [{"date": "2026-01-01", "role": "provision_start", "target": "TT-X::dieu_10::khoan_3"}]
    _, corpus, rp, sp = registry_fixture(tmp_path, body, dates)
    corpus["date"]["article_path"] = {"article": "Điều 88", "clause": "2", "point": None}
    registry = load_reviewed_date_registry(corpus, rp, sp)
    query = "Căn cứ khoản 2 Điều 88 của 47/2024/TT-BGTVT, khoản 3 Điều 10 có hiệu lực từ ngày nào?"
    result = answer_temporal_query(query, "2026-10-12", [corpus["date"]], corpus, reviewed_dates=registry)
    assert result["status"] == "date_only"
    assert result["temporal_trace"]["entries"][0]["date_role"] == "provision_start"
    assert result["temporal_trace"]["entries"][0]["date_target"] == "TT-X::dieu_10::khoan_3"
    assert result["temporal_trace"]["entries"][0]["begins_on"] == "2026-01-01"
    assert result["temporal_trace"]["current_applicability"] == "unknown"
    for altered in (query.replace("khoản 3 Điều 10", "khoản 2 Điều 10"),
                    query + " và khoản 1 Điều 11?",
                    query.replace("khoản 2 Điều 88", "khoản 2 Điều 87")):
        assert answer_temporal_query(altered, "2026-10-12", [corpus["date"]], corpus,
                                     reviewed_dates=registry)["status"] == "unknown"


def test_model_dict_cannot_forge_reviewed_registry():
    import pytest
    with pytest.raises(ValueError, match="trusted_registry_required"):
        answer(reviewed_dates={"verified": True, "dates": [{"date": "2020-01-01"}]})


def test_registry_pin_rejects_changed_file(tmp_path):
    import pytest
    from traffic_rag.runtime.temporal_answer_service import load_reviewed_date_registry
    seed, corpus, rp, sp = registry_fixture(tmp_path)
    with pytest.raises(ValueError, match="report_file_hash_mismatch"):
        load_reviewed_date_registry(corpus, rp, sp, expected_report_sha256="0" * 64)


def test_registry_rejects_missing_review_file(tmp_path):
    import pytest
    from traffic_rag.runtime.temporal_answer_service import load_reviewed_date_registry
    with pytest.raises(FileNotFoundError):
        load_reviewed_date_registry({}, tmp_path / "missing", tmp_path / "selection")


def test_registry_rejects_forged_body_hash(tmp_path):
    import pytest
    from traffic_rag.runtime.temporal_answer_service import load_reviewed_date_registry
    seed, corpus, rp, sp = registry_fixture(tmp_path)
    corpus["date"]["text"] += " changed"
    with pytest.raises(ValueError, match="source_binding_mismatch"):
        load_reviewed_date_registry(corpus, rp, sp)


def test_registry_rejects_quoted_amendment_even_if_review_says_pass(tmp_path):
    import pytest
    from traffic_rag.runtime.temporal_answer_service import load_reviewed_date_registry
    seed, corpus, rp, sp = registry_fixture(tmp_path,
        '“Thông tư này có hiệu lực từ ngày 01 tháng 01 năm 2025.”')
    with pytest.raises(ValueError, match="quoted_source_scope"):
        load_reviewed_date_registry(corpus, rp, sp)


def test_runtime_revalidates_registry_against_corpus_body(tmp_path):
    from traffic_rag.runtime.temporal_answer_service import answer_temporal_query, load_reviewed_date_registry
    seed, corpus, rp, sp = registry_fixture(tmp_path)
    registry = load_reviewed_date_registry(corpus, rp, sp)
    corpus["date"]["text"] += " changed after load"
    result = answer_temporal_query("47/2024/TT-BGTVT có hiệu lực từ ngày nào?", "2025-01-01",
                                  [seed], corpus, reviewed_dates=registry)
    assert result["status"] == "unknown"


def test_runtime_revalidates_reviewed_witness_document_identity(tmp_path):
    from traffic_rag.runtime.temporal_answer_service import answer_temporal_query, load_reviewed_date_registry
    seed, corpus, rp, sp = registry_fixture(tmp_path)
    registry = load_reviewed_date_registry(corpus, rp, sp)
    corpus["date"]["official_symbol"] = "79/2024/TT-BCA"
    result = answer_temporal_query("47/2024/TT-BGTVT có hiệu lực từ ngày nào?", "2025-01-01",
                                  [seed], corpus, reviewed_dates=registry)
    assert result["status"] == "unknown"


def test_article_only_scope_does_not_default_to_general_date(tmp_path):
    from traffic_rag.runtime.temporal_answer_service import answer_temporal_query, load_reviewed_date_registry
    seed, corpus, rp, sp = registry_fixture(tmp_path)
    registry = load_reviewed_date_registry(corpus, rp, sp)
    result = answer_temporal_query("Điều 10 của 47/2024/TT-BGTVT có hiệu lực từ ngày nào?", "2025-01-01",
                                  [seed], corpus, reviewed_dates=registry)
    assert result["status"] == "unknown"


def relation_fixture(tmp_path):
    import hashlib
    import json
    source = {"chunk_id": "repeal", "doc_id": "TT-79-2024-BCA", "official_symbol": "79/2024/TT-BCA",
              "text": "Bãi bỏ Thông tư 24/2023/TT-BCA, trừ trường hợp quy định tại khoản 7 Điều 39 Thông tư này.",
              "heading_chain": ["Điều 38. Hiệu lực thi hành"], "page_start": 34, "page_end": 34,
              "title": "Thông tư 79/2024/TT-BCA"}
    digest = hashlib.sha256(source["text"].encode()).hexdigest()
    relation = {"kind": "repeal", "source_doc": source["doc_id"], "target_doc": "TT-24-2023-BCA",
                "target_provision": None, "conditions": ["trừ trường hợp quy định tại khoản 7 Điều 39 Thông tư này"],
                "transition_until": None, "effective_date_from_source": None, "quote": source["text"]}
    selection = [{"id": "relation01", "source": {**source, "text_sha256": digest},
                  "expected_relation": relation, "supporting_sources": []}]
    report = {"gate": "PASS_SOURCE_RELATIONS", "missing_jobs": [], "failed_jobs": [],
              "approved_source_ids": ["repeal"], "rows": [{"id": "relation01", "source_chunk_id": "repeal",
              "source_text_sha256": digest, "approved": True, "issues": [], "relations": [relation],
              "supporting_sources": [], "review": {"verdict": "pass", "reasons": ["PDF confirms repeal and exception"],
              "missing_conditions": [], "source_text_sha256": digest, "relations": [relation]}}]}
    rp, sp = tmp_path / "relation-review.json", tmp_path / "relation-selection.json"
    rp.write_text(json.dumps(report), encoding="utf-8")
    sp.write_text(json.dumps(selection), encoding="utf-8")
    return {"repeal": source}, rp, sp


def test_reviewed_relation_returns_full_source_with_unknown_applicability(tmp_path):
    from traffic_rag.runtime.temporal_answer_service import answer_temporal_query, load_reviewed_relation_registry
    corpus, rp, sp = relation_fixture(tmp_path)
    registry = load_reviewed_relation_registry(corpus, rp, sp)
    result = answer_temporal_query("79/2024/TT-BCA bãi bỏ văn bản nào và có ngoại lệ nào?", "2026-01-01",
                                  [corpus["repeal"]], corpus, reviewed_relations=registry)
    assert result["status"] == "source_relation_only"
    assert corpus["repeal"]["text"] in result["answer"]
    assert result["citations"][0]["chunk_id"] == "repeal"
    assert result["temporal_trace"]["current_applicability"] == "unknown"
    assert result["temporal_trace"]["relation_entries"][0]["kind"] == "repeal"


def test_foreign_relation_reference_remains_unknown(tmp_path):
    from traffic_rag.runtime.temporal_answer_service import answer_temporal_query, load_reviewed_relation_registry
    corpus, rp, sp = relation_fixture(tmp_path)
    registry = load_reviewed_relation_registry(corpus, rp, sp)
    result = answer_temporal_query("51/2025/TT-BCA bãi bỏ văn bản nào?", "2026-01-01",
                                  [corpus["repeal"]], corpus, reviewed_relations=registry)
    assert result["status"] == "unknown"
    assert result["citations"] == []


def test_relation_registry_cannot_be_supplied_as_model_dict():
    import pytest
    with pytest.raises(ValueError, match="trusted_relation_registry_required"):
        answer("Thông tư bãi bỏ văn bản nào?", reviewed_relations={"approved": True})


def test_relation_registry_requires_exact_reviewed_conditions(tmp_path):
    import json
    import pytest
    from traffic_rag.runtime.temporal_answer_service import load_reviewed_relation_registry
    corpus, rp, sp = relation_fixture(tmp_path)
    report = json.loads(rp.read_text())
    report["rows"][0]["review"]["relations"][0]["conditions"] = []
    rp.write_text(json.dumps(report))
    with pytest.raises(ValueError, match="relation_review_binding_mismatch"):
        load_reviewed_relation_registry(corpus, rp, sp)


def test_relation_registry_wrong_pin_rejected(tmp_path):
    import pytest
    from traffic_rag.runtime.temporal_answer_service import load_reviewed_relation_registry
    corpus, rp, sp = relation_fixture(tmp_path)
    with pytest.raises(ValueError, match="report_file_hash_mismatch"):
        load_reviewed_relation_registry(corpus, rp, sp, expected_report_sha256="0" * 64)


def test_date_query_does_not_take_random_relation_excerpt(tmp_path):
    from traffic_rag.runtime.temporal_answer_service import answer_temporal_query, load_reviewed_relation_registry
    corpus, rp, sp = relation_fixture(tmp_path)
    registry = load_reviewed_relation_registry(corpus, rp, sp)
    result = answer_temporal_query("79/2024/TT-BCA có hiệu lực từ ngày nào?", "2026-01-01",
                                  [corpus["repeal"]], corpus, reviewed_relations=registry)
    assert result["status"] == "unknown"
    assert result["citations"] == []


def test_relation_body_mutation_after_load_fails_closed(tmp_path):
    from traffic_rag.runtime.temporal_answer_service import answer_temporal_query, load_reviewed_relation_registry
    corpus, rp, sp = relation_fixture(tmp_path)
    registry = load_reviewed_relation_registry(corpus, rp, sp)
    corpus["repeal"]["text"] += " Nội dung thay đổi."
    result = answer_temporal_query("79/2024/TT-BCA bãi bỏ văn bản nào?", "2026-01-01",
                                  list(corpus.values()), corpus, reviewed_relations=registry)
    assert result["status"] == "unknown" and not result["citations"]


def test_relation_registry_stop_report_fails_closed(tmp_path):
    import json
    import pytest
    from traffic_rag.runtime.temporal_answer_service import load_reviewed_relation_registry
    corpus, rp, sp = relation_fixture(tmp_path)
    report = json.loads(rp.read_text())
    report["gate"] = "STOP_NOT_MET"
    rp.write_text(json.dumps(report))
    with pytest.raises(ValueError, match="relation_review_gate_not_passed"):
        load_reviewed_relation_registry(corpus, rp, sp)


def test_relation_target_cannot_be_forged_in_both_review_and_selection(tmp_path):
    import json
    import pytest
    from traffic_rag.runtime.temporal_answer_service import load_reviewed_relation_registry
    corpus, rp, sp = relation_fixture(tmp_path)
    report, selection = json.loads(rp.read_text()), json.loads(sp.read_text())
    selection[0]["expected_relation"]["target_doc"] = "TT-99-2023-BCA"
    report["rows"][0]["relations"][0]["target_doc"] = "TT-99-2023-BCA"
    report["rows"][0]["review"]["relations"][0]["target_doc"] = "TT-99-2023-BCA"
    rp.write_text(json.dumps(report))
    sp.write_text(json.dumps(selection))
    with pytest.raises(ValueError, match="relation_target_symbol_absent"):
        load_reviewed_relation_registry(corpus, rp, sp)


def test_relation_fake_retrieved_source_not_admitted(tmp_path):
    from traffic_rag.runtime.temporal_answer_service import answer_temporal_query, load_reviewed_relation_registry
    corpus, rp, sp = relation_fixture(tmp_path)
    registry = load_reviewed_relation_registry(corpus, rp, sp)
    forged = dict(corpus["repeal"], text="fake")
    result = answer_temporal_query("79/2024/TT-BCA bãi bỏ văn bản nào?", "2026-01-01",
                                  [forged], corpus, reviewed_relations=registry)
    assert result["status"] == "unknown" and not result["citations"]


def test_relation_does_not_invent_date_from_transition_or_repeal(tmp_path):
    from traffic_rag.runtime.temporal_answer_service import answer_temporal_query, load_reviewed_relation_registry
    corpus, rp, sp = relation_fixture(tmp_path)
    registry = load_reviewed_relation_registry(corpus, rp, sp)
    result = answer_temporal_query("79/2024/TT-BCA bãi bỏ văn bản nào?", "2026-01-01",
                                  list(corpus.values()), corpus, reviewed_relations=registry)
    assert result["temporal_trace"]["relation_entries"][0]["effective_date_from_source"] is None
    assert result["temporal_trace"]["legal_current_assurance"] is False
    assert all(c["applicability_verified"] is False for c in result["citations"])


def test_ordinary_document_supplement_chat_not_intercepted_by_relation_registry(tmp_path):
    from traffic_rag.runtime.temporal_answer_service import answer_temporal_query, load_reviewed_relation_registry
    corpus, rp, sp = relation_fixture(tmp_path)
    registry = load_reviewed_relation_registry(corpus, rp, sp)
    for query in ("Cần bổ sung giấy tờ gì?", "Sửa đổi thông tin đăng ký xe như thế nào?"):
        result = answer_temporal_query(query, "2026-01-01", list(corpus.values()), corpus,
                                       reviewed_relations=registry)
        assert result["status"] == "not_handled"


def test_relation_wrong_explicit_article_fails_closed(tmp_path):
    from traffic_rag.runtime.temporal_answer_service import answer_temporal_query, load_reviewed_relation_registry
    corpus, rp, sp = relation_fixture(tmp_path)
    registry = load_reviewed_relation_registry(corpus, rp, sp)
    result = answer_temporal_query("Điều 99 của 79/2024/TT-BCA bãi bỏ văn bản nào?", "2026-01-01",
                                  list(corpus.values()), corpus, reviewed_relations=registry)
    assert result["status"] == "unknown" and not result["citations"]


def test_relation_known_and_unknown_document_symbols_fail_closed(tmp_path):
    from traffic_rag.runtime.temporal_answer_service import answer_temporal_query, load_reviewed_relation_registry
    corpus, rp, sp = relation_fixture(tmp_path)
    registry = load_reviewed_relation_registry(corpus, rp, sp)
    result = answer_temporal_query("79/2024/TT-BCA và 99/2026/TT-BCA bãi bỏ văn bản nào?", "2026-01-01",
                                  list(corpus.values()), corpus, reviewed_relations=registry)
    assert result["status"] == "unknown" and not result["citations"]


def test_relation_exception_reference_is_supported_but_not_other_clause(tmp_path):
    from traffic_rag.runtime.temporal_answer_service import answer_temporal_query, load_reviewed_relation_registry
    corpus, rp, sp = relation_fixture(tmp_path)
    registry = load_reviewed_relation_registry(corpus, rp, sp)
    good = answer_temporal_query("79/2024/TT-BCA bãi bỏ văn bản nào, trừ khoản 7 Điều 39?", "2026-01-01",
                                list(corpus.values()), corpus, reviewed_relations=registry)
    bad = answer_temporal_query("79/2024/TT-BCA bãi bỏ văn bản nào, trừ khoản 8 Điều 39?", "2026-01-01",
                               list(corpus.values()), corpus, reviewed_relations=registry)
    assert good["status"] == "source_relation_only"
    assert bad["status"] == "unknown" and not bad["citations"]


def test_literal_structure_parser_handles_multiple_references_and_point():
    from traffic_rag.runtime.temporal_answer_service import _structural_references, _path_reference
    assert _structural_references("điểm b khoản 2 Điều 1 sửa đổi khoản 4 Điều 4") == {(1, 2, "b"), (4, 4, None)}
    assert _path_reference("TT-51::dieu_1::khoan_2::diem_b::0006") == {(1, 2, "b")}
