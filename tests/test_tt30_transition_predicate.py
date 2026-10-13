import pytest

from tools.eval.tt30_transition_predicate import evaluate_transition


def check(**changes):
    facts = dict(document_kind="inspection_certificate", issued_at="2026-06-30", expires_at="2027-06-30", query_date="2026-10-13")
    facts.update(changes)
    return evaluate_transition(**facts)


def test_prior_issue_with_future_expiry():
    assert check()["status"] == "eligible"
    assert check()["current_law_admitted"] is False
    assert check()["individual_validity_verified"] is False


def test_issue_on_commencement_excluded():
    assert check(issued_at="2026-07-01")["reason"] == "not_prior_issued"


def test_expired():
    assert check(expires_at="2026-10-12")["reason"] == "printed_validity_expired"


@pytest.mark.parametrize("field", ["issued_at", "expires_at", "query_date", "document_kind"])
def test_missing_fact_unknown(field):
    assert check(**{field: None})["status"] == "unknown"


def test_other_certificate_excluded():
    assert check(document_kind="driving_licence")["reason"] == "outside_document_kind"


@pytest.mark.parametrize("field", ["revoked", "suspended"])
def test_adverse_individual_status_never_validates(field):
    assert check(**{field: True})["status"] == "not_eligible"


def test_follow_up_supplies_dates_without_mutating_previous_facts():
    previous = dict(document_kind="inspection_stamp", query_date="2026-10-13")
    assert evaluate_transition(**previous)["status"] == "unknown"
    completed = {**previous, "issued_at": "2026-06-30", "expires_at": "2026-10-13"}
    assert evaluate_transition(**completed)["status"] == "eligible"
    assert "issued_at" not in previous


def test_inclusive_expiry_and_query_start_boundaries():
    assert check(query_date="2026-07-01", expires_at="2026-07-01")["status"] == "eligible"
    assert check(query_date="2026-06-30")["reason"] == "before_commencement"


@pytest.mark.parametrize("value", ["2026-02-30", "2026-7-1", "2026-07-01T00:00:00", 20260701, True])
def test_invalid_dates_unknown(value):
    assert check(issued_at=value)["status"] == "unknown"


def test_contradictory_dates_unknown():
    assert check(expires_at="2026-06-29")["reason"] == "contradictory_dates"


@pytest.mark.parametrize("value", ["false", 0, None])
def test_malformed_adverse_status_unknown(value):
    assert check(revoked=value)["status"] == "unknown"


@pytest.mark.parametrize("field", ["unsafe_or_environmentally_noncompliant", "lost_or_revoked_software_flag", "replaced_by_another_certificate", "failed_inspection", "illegal_modification", "improper_issuance"])
def test_known_nd89_adverse_exclusions(field):
    assert check(**{field: True})["status"] == "not_eligible"
    assert check(**{field: None})["status"] == "unknown"


def test_outside_kind_not_individual_validity_assertion():
    result = check(document_kind="driving_licence", revoked=True)
    assert result["reason"] == "outside_document_kind"
    assert result["source_predicate_only"] is True
    assert result["individual_validity_verified"] is False


def test_before_commencement_not_document_invalidity():
    result = check(query_date="2026-06-30")
    assert "does not establish" in result["status_meaning"]
    assert result["individual_validity_verified"] is False
