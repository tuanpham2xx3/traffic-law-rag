import pytest

from traffic_rag.outcomes import public_outcome, validate_public_outcome


@pytest.mark.parametrize(
    ("error_class", "subclass", "outcome_type", "retryable"),
    [
        ("source_verification_failed", "provider_empty_citations", "source_abstention", True),
        ("out_of_scope", "corpus_document_missing", "corpus_gap", True),
        ("out_of_scope", "unsupported_jurisdiction", "jurisdiction_gap", False),
        ("out_of_scope", "live_data_required", "live_data_gap", True),
        ("bad_request", None, "invalid_request", True),
        ("security_refusal", "prompt_injection", "security_refusal", False),
        ("provider_error", None, "provider_error", True),
    ],
)
def test_public_outcome_taxonomy(error_class, subclass, outcome_type, retryable):
    outcome = public_outcome(error_class, subclass)
    assert outcome["type"] == outcome_type
    assert outcome["retryable"] is retryable
    assert outcome["reason_code"]
    assert outcome["user_message"]
    assert validate_public_outcome(dict(outcome)) == outcome


def test_public_outcome_rejects_unknown_fields():
    outcome = dict(public_outcome("bad_request"))
    outcome["internal_trace"] = "must-not-leak"
    with pytest.raises(ValueError, match="fields"):
        validate_public_outcome(outcome)


def test_unsupported_domain_is_a_scope_redirect_not_a_corpus_gap():
    outcome = public_outcome("out_of_scope", "unsupported_domain")

    assert outcome["category"] == "refusal"
    assert outcome["type"] == "scope_redirect"
    assert outcome["reason_code"] == "unsupported_domain"
