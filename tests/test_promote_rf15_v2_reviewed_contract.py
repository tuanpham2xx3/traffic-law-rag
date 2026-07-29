from tools.promote_rf15_v2_reviewed_contract import _write_jsonl, promote_rows


def _fixture() -> dict:
    return {
        "id": "case-1", "category": "signal", "query": "xe may vuot den do",
        "expected_outcome": "answer", "expected_plan": {}, "expected_leaf_rules": [],
        "expected_source_verdict": "passed", "expected_policy_reason": "reviewed",
        "source_basis": {"document_ids": ["ND-168-2024"], "chunk_ids": ["ND-168-2024::dieu_7::khoan_7::diem_c::0164"]}, "notes": "reviewed",
    }


def _draft(*, decision: str | None = "approved", reviewer: str | None = "legal-owner", citations: list[str] | None = None) -> dict:
    return {
        "id": "case-1", "candidate_source_basis": _fixture()["source_basis"],
        "legal_review": {"decision": decision, "reviewer": reviewer, "review_ref": "review-1"},
        "proposed_contract": {
            "contract_version": "rf15-v2-contract-v1", "mode": "rf15_single_leaf",
            "route_contract": {"expected_route": "single_leaf_focused", "policy_reason": "reviewed", "required_action_occurrences": [{"action_key": "traffic_light_violation", "vehicle_type": "motorcycle", "occurrence": 1, "disposition": "applicable"}]},
            "evidence_contract": {"profile_ids": ["traffic_light_motorcycle"], "citation_ids": citations if citations is not None else _fixture()["source_basis"]["chunk_ids"], "validity_required": True},
            "outcome_contract": {"expected_outcome": "answer", "source_verdict": "passed"},
        },
    }


def test_promotes_only_valid_approved_review() -> None:
    approved, audit, errors = promote_rows((_fixture(),), (_draft(),))
    assert not errors
    assert approved[0]["source_basis"] == {"reviewer": "legal-owner", "review_ref": "review-1"}
    assert audit == [{"id": "case-1", "decision": "approved", "reason": None}]


def test_pending_or_missing_reviewer_cannot_be_promoted() -> None:
    approved, audit, errors = promote_rows((_fixture(),), (_draft(decision=None),))
    assert not approved and not errors and audit[0]["reason"] == "review_pending_or_needs_changes"
    approved, audit, errors = promote_rows((_fixture(),), (_draft(reviewer=None),))
    assert not approved and errors == ["case-1:approved_contract_invalid"]
    assert "missing_review_source" in audit[0]["reason"]


def test_changed_candidate_basis_and_bad_citation_are_rejected() -> None:
    changed = _draft(); changed["candidate_source_basis"] = {"document_ids": ["other"], "chunk_ids": ["other"]}
    approved, audit, errors = promote_rows((_fixture(),), (changed,))
    assert not approved and errors == ["case-1:candidate_source_basis_changed"]
    approved, audit, errors = promote_rows((_fixture(),), (_draft(citations=["other"]),))
    assert not approved and errors == ["case-1:approved_contract_invalid"]
    assert "contract_citation_outside_fixture_source_basis" in audit[0]["reason"]


def test_writer_is_lf_stable_on_windows(tmp_path) -> None:
    output = tmp_path / "rows.jsonl"
    _write_jsonl(output, [{"id": "case-1"}, {"id": "case-2"}])
    assert output.read_bytes() == b'{"id": "case-1"}\n{"id": "case-2"}\n'
