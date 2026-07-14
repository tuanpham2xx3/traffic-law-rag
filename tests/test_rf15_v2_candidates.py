import json
from pathlib import Path


FIXTURE = Path(__file__).resolve().parents[1] / "data/laws/eval/rf15/fixtures/rf15_v2_corpus_300.candidates.jsonl"


def _rows() -> list[dict]:
    return [json.loads(line) for line in FIXTURE.read_text(encoding="utf-8").splitlines() if line.strip()]


def test_candidate_fixture_has_executable_slot_and_evidence_oracles() -> None:
    rows = _rows()
    assert len(rows) == len({row["id"] for row in rows}) == len({row["query"] for row in rows}) == 300
    assert all("scenario_count" not in row["expected_plan"] for row in rows)
    by_reason = {row["expected_policy_reason"]: row for row in rows}
    assert by_reason["missing_speed_excess_kmh"]["expected_plan"]["required_slots"] == ["speed_excess_kmh"]
    assert by_reason["missing_alcohol_value_or_unit"]["expected_plan"]["required_slots"] == ["vehicle_type", "alcohol_value", "alcohol_unit"]
    assert by_reason["citation_document_missing"]["expected_plan"]["required_slots"] == ["document_identifier"]
    validity = [row for row in rows if row["expected_policy_reason"] == "validity_metadata_required"]
    assert len(validity) == 15
    assert all(row["expected_outcome"] == "refuse" and row["expected_required_evidence"] == ["validity_metadata"] for row in validity)
    assert all(row["expected_leaf_rules"] == [] for row in validity)


def test_candidate_fixture_marks_partial_applicability_and_oracle_boundaries() -> None:
    rows = _rows()
    partial = [row for row in rows if row["expected_outcome"] == "partial_clarify"]
    assert len(partial) == 7
    assert all(row["expected_completion"] == "partial" and row["expected_source_verdict"] == "passed" for row in partial)
    not_applicable = [row for row in rows if row["expected_applicability"] == "not_applicable"]
    assert len(not_applicable) == 9
    assert all(row["expected_terminal_disposition"] == "not_applicable" for row in not_applicable)
    assert all(row["oracle_visibility"] == "reviewer_only" for row in rows)
    assert all(isinstance(row["template_family"], dict) and row["split_group"].startswith("sg_") and len(row["split_group"]) == 15 for row in rows)
    assert all(row["split_strategy"] == "family_holdout" for row in rows)
    negatives = [row for row in rows if row["expected_policy_reason"] in {"unreviewed_transport_subtype", "unreviewed_vehicle_condition", "foreign_jurisdiction", "unreviewed_transport_subtype_pre_retrieval"}]
    assert len(negatives) == 60
    assert all(row["source_basis"] == {"document_ids": [], "chunk_ids": []} and row["negative_retrieval_basis"]["chunk_ids"] for row in negatives)
    assert all(row["source_verdict_scope"] == "verified_answerable_leaves_only" for row in partial)
    assert all(row["supported_branch_axis"] == ["car", "motorcycle"] for row in rows if row["expected_policy_reason"] == "branch_car_motorcycle")
    passenger_prefix = "T\u00f4i \u0111i xe m\u00e1y ch\u1edf"
    assert all(passenger_prefix in row["query"] for row in rows if row["category"] == "passenger_cargo")
