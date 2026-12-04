from tools.data.all33_component_closure import build_components, quote_families


def unit(uid, doc, article, quote):
    return {"unit_id": uid, "source_id": doc, "instrument_id": doc, "source_sha256": "hash",
            "quote_sha256": "quote-hash", "article": str(article),
            "family": f"{doc}::dieu_{article}", "quote": quote,
            "disposition": "eligible"}


def test_literal_duplicate_facts_stay_in_one_component():
    rows = [unit("a", "A", 1, "Nội dung giống nhau đủ rõ."), unit("b", "B", 9, "Nội dung giống nhau đủ rõ.")]
    components, membership, _, _ = build_components(rows, [], [])
    assert len(components) == 1
    assert len({row["component_id"] for row in membership}) == 1


def test_literal_duplicate_body_with_different_article_heading_stays_in_one_component():
    first = unit("a", "A", 1, "## Điều 1. Phạm vi điều chỉnh Nội dung quy định giống nhau.")
    second = unit("b", "B", 2, "Điều 2. Phạm vi điều chỉnh Nội dung quy định giống nhau.")
    first["heading_context"] = "Điều 1. Phạm vi điều chỉnh"
    second["heading_context"] = "Điều 2. Phạm vi điều chỉnh"

    components, membership, _, _ = build_components([first, second], [], [])

    assert len(components) == 1
    assert len({row["component_id"] for row in membership}) == 1


def test_heading_only_quote_does_not_create_empty_duplicate_key():
    first = unit("a", "A", 1, "Điều 1. Tên điều khoản")
    second = unit("b", "B", 2, "Điều 2. Tên điều khoản")
    first["heading_context"] = first["quote"]
    second["heading_context"] = second["quote"]

    components, _, _, _ = build_components([first, second], [], [])

    assert len(components) == 2


def test_document_relation_without_effect_does_not_merge_unrelated_articles():
    rows = [unit("a", "A", 1, "Nội dung thứ nhất."), unit("b", "A", 2, "Nội dung thứ hai."), unit("c", "B", 3, "Nội dung thứ ba.")]
    components, _, unresolved, _ = build_components(rows, [], [{"source_doc": "A", "target_doc": "B", "record_id": "r"}])
    assert len(components) == 3
    assert all(row["disposition"] == "quarantined" for row in components)
    assert unresolved[0]["reason"] == "declared_document_effect_has_no_localized_effect_record"


def test_partial_localized_effect_does_not_suppress_document_declaration():
    source = unit("source", "A", 2, "1. Sá»­a Ä‘á»•i Ä‘iá»ƒm b khoáº£n 4 Äiá»u 5 nhÆ° sau.")
    target = unit("target", "B", 5, "b) Quy táº¯c cÅ©.")
    target.update({"clause": "4", "point": "b"})
    effect = {
        "edge_id": "one-localized-effect",
        "operation": "amends",
        "source_doc": "A",
        "target_doc": "B",
        "source_provision": "Äiá»u 2 khoáº£n 1",
        "target_provisions": ["Ä‘iá»ƒm b khoáº£n 4 Äiá»u 5"],
        "source_quote": {
            "status": "PASS_UNIQUE_CURRENT_MARKDOWN_QUOTE",
            "matches": [{"source_id": "A", "markdown_sha256": "hash",
                         "exact_source_excerpt": source["quote"]}],
        },
        "target_quote": {
            "status": "PASS_UNIQUE_CURRENT_MARKDOWN_QUOTE",
            "matches": [{"source_id": "B", "markdown_sha256": "hash",
                         "exact_source_excerpt": target["quote"]}],
        },
    }
    declaration = {"source_doc": "A", "target_doc": "B", "record_id": "declared-pair"}

    _, _, unresolved, _ = build_components([source, target], [effect], [declaration])

    assert [row["edge_id"] for row in unresolved] == ["declared-pair"]
    assert unresolved[0]["reason"] == "declared_document_effect_not_fully_localized"


def test_explicit_complete_localization_suppresses_document_declaration():
    source = unit("source", "A", 2, "1. Sá»­a Ä‘á»•i Ä‘iá»ƒm b khoáº£n 4 Äiá»u 5 nhÆ° sau.")
    target = unit("target", "B", 5, "b) Quy táº¯c cÅ©.")
    target.update({"clause": "4", "point": "b"})
    effect = {
        "edge_id": "complete-localized-effect",
        "operation": "amends",
        "source_doc": "A",
        "target_doc": "B",
        "source_provision": "Äiá»u 2 khoáº£n 1",
        "target_provisions": ["Ä‘iá»ƒm b khoáº£n 4 Äiá»u 5"],
        "declared_relation_scope_complete": True,
        "source_quote": {
            "status": "PASS_UNIQUE_CURRENT_MARKDOWN_QUOTE",
            "matches": [{"source_id": "A", "markdown_sha256": "hash",
                         "exact_source_excerpt": source["quote"]}],
        },
        "target_quote": {
            "status": "PASS_UNIQUE_CURRENT_MARKDOWN_QUOTE",
            "matches": [{"source_id": "B", "markdown_sha256": "hash",
                         "exact_source_excerpt": target["quote"]}],
        },
    }
    declaration = {"source_doc": "A", "target_doc": "B", "record_id": "declared-pair"}

    _, _, unresolved, _ = build_components([source, target], [effect], [declaration])

    assert unresolved == []


def test_unresolved_effect_only_quarantines_named_articles():
    rows = [unit("a", "A", 1, "Nội dung thứ nhất."), unit("b", "A", 2, "Nội dung thứ hai."), unit("c", "B", 3, "Nội dung thứ ba.")]
    effect = {"source_doc": "A", "target_doc": "B", "source_provision": "Điều 1/khoản 1", "target_provisions": ["Điều 3"]}
    components, _, _, _ = build_components(rows, [effect], [])
    untouched = next(row for row in components if row["families"] == ["A::dieu_2"])
    assert untouched["disposition"] == "candidate"
    assert len(components) == 2


def test_added_clause_does_not_require_target_quote_from_pre_amendment_text():
    source = unit("source", "A", 2, "3. Bổ sung khoản 6 vào Điều 5 như sau: 6. Quy tắc mới.")
    target = unit("target", "B", 5, "1. Quy tắc cũ.")
    effect = {
        "edge_id": "add-clause-6",
        "operation": "adds",
        "source_doc": "A",
        "target_doc": "B",
        "source_provision": "Điều 2 khoản 3",
        "target_provisions": ["khoản 6 Điều 5"],
        "source_quote": {
            "status": "PASS_UNIQUE_CURRENT_MARKDOWN_QUOTE",
            "matches": [{"source_id": "A", "markdown_sha256": "hash",
                         "exact_source_excerpt": source["quote"]}],
        },
        "target_quote": {"status": "NO_HISTORICAL_QUOTE_AVAILABLE", "matches": []},
    }

    components, _, unresolved, _ = build_components([source, target], [effect], [])

    assert unresolved == []
    assert len(components) == 1
    assert set(components[0]["families"]) == {"A::dieu_2", "B::dieu_5"}


def test_added_clause_stays_unresolved_without_exact_source_witness():
    source = unit("source", "A", 2, "3. Bổ sung khoản 6 vào Điều 5 như sau: 6. Quy tắc mới.")
    target = unit("target", "B", 5, "1. Quy tắc cũ.")
    effect = {
        "edge_id": "add-clause-6-unbound",
        "operation": "adds",
        "source_doc": "A",
        "target_doc": "B",
        "source_provision": "Điều 2 khoản 3",
        "target_provisions": ["khoản 6 Điều 5"],
        "source_quote": {"status": "QUOTE_NOT_FOUND_CURRENT_MARKDOWN", "matches": []},
        "target_quote": {"status": "NO_HISTORICAL_QUOTE_AVAILABLE", "matches": []},
    }

    components, _, unresolved, _ = build_components([source, target], [effect], [])

    assert len(unresolved) == 1
    assert unresolved[0]["edge_id"] == "add-clause-6-unbound"
    assert all(row["disposition"] == "quarantined" for row in components)


def test_amendment_can_bind_target_by_exact_structural_locator_when_quote_is_missing():
    source = unit("source", "A", 2, "1. Sửa đổi điểm b khoản 4 Điều 5 như sau.")
    target = unit("target", "B", 5, "b) Quy tắc cũ.")
    target.update({"clause": "4", "point": "b"})
    effect = {
        "edge_id": "amends-point-b4-a5",
        "operation": "amends",
        "source_doc": "A",
        "target_doc": "B",
        "source_provision": "Điều 2 khoản 1",
        "target_provisions": ["điểm b khoản 4 Điều 5"],
        "source_quote": {
            "status": "PASS_UNIQUE_CURRENT_MARKDOWN_QUOTE",
            "matches": [{"source_id": "A", "markdown_sha256": "hash",
                         "exact_source_excerpt": source["quote"]}],
        },
        "target_quote": {"status": "QUOTE_NOT_FOUND_CURRENT_MARKDOWN", "matches": []},
    }

    components, _, unresolved, extra = build_components([source, target], [effect], [])

    assert unresolved == []
    assert len(components) == 1
    locator_edge = next(edge for edge in extra["edges"] if edge.get("edge_id") == "amends-point-b4-a5")
    assert locator_edge["target_locator_bound"] is True
    assert locator_edge["target_quote_bound"] is False


def test_amendment_with_missing_target_quote_and_unmatched_locator_stays_quarantined():
    source = unit("source", "A", 2, "1. Sửa đổi điểm b khoản 9 Điều 5 như sau.")
    target = unit("target", "B", 5, "b) Quy tắc cũ.")
    target.update({"clause": "4", "point": "b"})
    effect = {
        "edge_id": "amends-unmatched-point",
        "operation": "amends",
        "source_doc": "A",
        "target_doc": "B",
        "source_provision": "Điều 2 khoản 1",
        "target_provisions": ["điểm b khoản 9 Điều 5"],
        "source_quote": {
            "status": "PASS_UNIQUE_CURRENT_MARKDOWN_QUOTE",
            "matches": [{"source_id": "A", "markdown_sha256": "hash",
                         "exact_source_excerpt": source["quote"]}],
        },
        "target_quote": {"status": "QUOTE_NOT_FOUND_CURRENT_MARKDOWN", "matches": []},
    }

    components, _, unresolved, _ = build_components([source, target], [effect], [])

    assert len(unresolved) == 1
    assert unresolved[0]["edge_id"] == "amends-unmatched-point"
    assert all(row["disposition"] == "quarantined" for row in components)


def test_amendment_can_bind_existing_appendix_by_exact_locator():
    source = unit("source", "A", 2, "1. Thay thế Phụ lục III như sau.")
    target = unit("target-appendix", "B", 1, "Nội dung biểu mẫu.")
    target["family"] = "B::phu_luc_III"
    effect = {
        "edge_id": "replaces-appendix-iii",
        "operation": "replaces",
        "source_doc": "A",
        "target_doc": "B",
        "source_provision": "Điều 2 khoản 1",
        "target_provisions": ["Phụ lục III"],
        "source_quote": {
            "status": "PASS_UNIQUE_CURRENT_MARKDOWN_QUOTE",
            "matches": [{"source_id": "A", "markdown_sha256": "hash",
                         "exact_source_excerpt": source["quote"]}],
        },
        "target_quote": {"status": "NO_HISTORICAL_QUOTE_AVAILABLE", "matches": []},
    }

    components, _, unresolved, extra = build_components([source, target], [effect], [])

    assert unresolved == []
    assert len(components) == 1
    edge = next(row for row in extra["edges"] if row.get("edge_id") == "replaces-appendix-iii")
    assert edge["target_locator_bound"] is True
    assert edge["target_locator_witnesses"][0]["family"] == "B::phu_luc_III"


def test_added_appendix_without_target_family_stays_unresolved():
    source = unit("source", "A", 2, "1. Bổ sung Phụ lục XXVIII.")
    effect = {
        "edge_id": "adds-new-appendix",
        "operation": "adds",
        "source_doc": "A",
        "target_doc": "B",
        "source_provision": "Điều 2 khoản 1",
        "target_provisions": ["Phụ lục XXVIII"],
        "source_quote": {
            "status": "PASS_UNIQUE_CURRENT_MARKDOWN_QUOTE",
            "matches": [{"source_id": "A", "markdown_sha256": "hash",
                         "exact_source_excerpt": source["quote"]}],
        },
        "target_quote": {"status": "NO_HISTORICAL_QUOTE_AVAILABLE", "matches": []},
    }

    components, _, unresolved, _ = build_components([source], [effect], [])

    assert len(unresolved) == 1
    assert unresolved[0]["edge_id"] == "adds-new-appendix"


def test_unresolved_external_source_without_localized_target_quarantines_target_document():
    rows = [unit("a", "B", 1, "A sufficiently long target rule for this fixture."),
            unit("b", "B", 2, "A second target rule for this fixture.")]
    effect = {"source_doc": "EXTERNAL", "target_doc": "B",
              "source_provision": "Điều 8/khoản 1",
              "target_provisions": ["Phụ lục III"]}

    components, _, unresolved, _ = build_components(rows, [effect], [])

    assert len(unresolved) == 1
    assert set(unresolved[0]["affected_families"]) == {"B::dieu_1", "B::dieu_2"}
    assert all(row["disposition"] == "quarantined" for row in components)


def test_quote_binding_rechecks_hash_and_exact_letters():
    row = unit("a", "A", 1, "Điểm d được áp dụng.")
    binding = {"status": "PASS_UNIQUE_CURRENT_MARKDOWN_QUOTE", "matches": [{"source_id": "A", "markdown_sha256": "hash", "exact_source_excerpt": "Điểm đ được áp dụng."}]}
    assert quote_families(binding, {"A": [row]}) == set()
    binding["matches"][0]["exact_source_excerpt"] = "Điểm d được áp dụng."
    assert quote_families(binding, {"A": [row]}) == {"A::dieu_1"}
