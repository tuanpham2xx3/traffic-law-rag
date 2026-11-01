from copy import deepcopy
from tools.data.unified37_fee_context import apply_context, record_hash


def example():
    raw = {"doc_id": "D", "fact_id": "F", "table_id": "T", "page_start": 2, "source_cells": {"Subject": "Car", "Price": "100"}, "subject": "Car"}
    unit = {"raw_record": raw, "pdf_binding": {"sha256": "pdf"}, "source_pdf_identity_bound": True, "blocked_reasons": ["quantity_unit_missing"], "source_relative_usable": False}
    receipt = {"raw_record_sha256": record_hash(raw), "pdf_sha256": "pdf", "page": 2, "headers": ["Subject", "Price"], "numeric_cells": {"Price": "100"}, "caption": "Fees", "unit": "dong/vehicle", "reviewer": "Codex", "visual_images": ["p2.png"], "notes": "Regular fee"}
    return unit, receipt


def test_context_recovers_without_mutating_raw():
    unit, receipt = example(); before = deepcopy(unit)
    result = apply_context(unit, receipt)
    assert result["source_relative_usable"] and "100" in result["statement"] and "dong/vehicle" in result["statement"]
    assert unit == before and not result["train_admitted"]


def test_number_and_header_tampering_are_blocked():
    unit, receipt = example(); receipt["numeric_cells"]["Price"] = "101"
    assert "visual_numeric_binding_mismatch" in apply_context(unit, receipt)["blocked_reasons"]
    unit, receipt = example(); receipt["headers"] = ["Subject", "Code"]
    assert "visual_header_binding_mismatch" in apply_context(unit, receipt)["blocked_reasons"]


def test_missing_unit_and_changed_raw_hash_block():
    unit, receipt = example(); receipt["unit"] = ""
    assert "visual_unit_missing" in apply_context(unit, receipt)["blocked_reasons"]
    unit, receipt = example(); unit["raw_record"]["subject"] = "Truck"
    assert "visual_raw_record_hash_mismatch" in apply_context(unit, receipt)["blocked_reasons"]
