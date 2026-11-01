from tools.data.unified37_table_bindings import bind_record, contextual_unit


def fact(**kw):
    return dict(doc_id="D", table_id="D::p2::t1", page_start=2, page_end=2, caption="Codes", subject="Province", source_cells={"Province": "A", "Code": "16"}, review_status="verified", **kw)


def test_pdf_identity_mismatch_blocks():
    row = bind_record(fact(), {"sha256": "a", "page_count": 3}, "b", [])
    assert not row["source_pdf_identity_bound"]
    assert "pdf_hash_mismatch" in row["blocked_reasons"]


def test_exact_pdf_with_historical_review_usable_not_train():
    row = bind_record(fact(), {"sha256": "a", "page_count": 3}, "a", [])
    unit = contextual_unit(row)
    assert unit["source_relative_usable"]
    assert not unit["train_admitted"] and not unit["current_law_certified"]
    assert not unit["new_visual_fidelity_verified"]
    assert "identifier" in unit["statement"]


def test_quantity_requires_explicit_unit_but_code_does_not():
    f = fact(); f["source_cells"] = {"Vehicle": "Car", "Price": "100"}
    assert "quantity_unit_missing" in contextual_unit(bind_record(f, {"sha256": "a", "page_count": 3}, "a", []))["blocked_reasons"]
    f["notes"] = "Unit: dong/vehicle"
    assert contextual_unit(bind_record(f, {"sha256": "a", "page_count": 3}, "a", []))["source_relative_usable"]


def test_page_range_and_ambiguous_caption_block():
    f = fact(); f["page_end"] = 4; f["caption"] = "Biểu 3 và Biểu 4"
    r = contextual_unit(bind_record(f, {"sha256": "a", "page_count": 3}, "a", []))
    assert "page_out_of_range" in r["blocked_reasons"]
    assert "inherited_caption_multiple_table_contexts" in r["blocked_reasons"]


def test_user_correction_preserves_raw():
    f = fact(); f.update(doc_id="TT-51-2025-BCA", subject="Lai Châu", source_cells={"STT": "16", "Tên địa phương": "Lai Châu", "Ký hiệu": "25"})
    r = contextual_unit(bind_record(f, {"sha256": "a", "page_count": 3}, "a", [{"subject": "Lai Châu", "field": "STT", "raw": "16", "normalized": "17", "reason": "user confirmed"}]))
    assert r["raw_record"]["source_cells"]["STT"] == "16"
    assert "STT: 17" in r["statement"]
