from traffic_eval.holdout_v2.registry import build_registry
from traffic_eval.holdout_v2.validation import (
    HOLDOUT_V2_QUOTAS,
    required_human_sample_ids,
    validate_candidate,
)


def _chunk(chunk_id: str, *, doc_id: str = "D", page_start: int | None = 1) -> dict:
    return {"chunk_id": chunk_id, "doc_id": doc_id, "page_start": page_start}


def _case(case_id: str, **overrides) -> dict:
    case = {
        "id": case_id,
        "question_type": "direct",
        "question": f"Question {case_id}",
        "expected_citations": ["c"],
        "required_facts": [{"text": "A supported fact", "supported_by": ["c"]}],
    }
    case.update(overrides)
    return case


def _report(*, cases, registry=None, audit_pass_1=None, audit_pass_2=None, reviewed_ids=(), enforce_quota=False, chunks=None, pdf_doc_ids=None):
    chunks = chunks or {"c": _chunk("c")}
    return validate_candidate(
        cases=cases,
        chunks_by_id=chunks,
        pdf_doc_ids={"D"} if pdf_doc_ids is None else pdf_doc_ids,
        registry=registry,
        audit_pass_1=audit_pass_1 or {case["id"]: "pass" for case in cases},
        audit_pass_2=audit_pass_2 or {case["id"]: "pass" for case in cases},
        reviewed_ids=set(reviewed_ids),
        enforce_quota=enforce_quota,
    )


def test_quota_is_exactly_sixty():
    assert HOLDOUT_V2_QUOTAS == {
        "direct": 16,
        "penalty_vehicle_specific": 14,
        "exhaustive_list": 10,
        "cross_reference": 8,
        "amendment_effective": 6,
        "insufficient_context": 6,
    }
    assert sum(HOLDOUT_V2_QUOTAS.values()) == 60


def test_audit_disagreement_requires_human_review():
    report = _report(
        cases=[_case("x")],
        audit_pass_1={"x": "pass"},
        audit_pass_2={"x": "risk"},
    )

    assert report.pass_ is False
    assert report.review_required_ids == ("x",)
    assert "x:audit_pass_2_risk" in report.errors
    assert "x:audit_disagreement_unreviewed" in report.errors


def test_insufficient_case_requires_clarification_and_two_scenarios():
    case = _case(
        "u",
        question_type="insufficient_context",
        answerable=False,
        clarification_fields=[],
        covered_scenarios=["one"],
    )

    report = _report(cases=[case], reviewed_ids={"u"})

    assert "u:insufficient_context_schema" in report.errors


def test_validation_fails_closed_without_a_registry_when_quota_is_enforced():
    report = _report(cases=[], registry=None, enforce_quota=True)

    assert report.pass_ is False
    assert "registry_required" in report.errors


def test_validation_rejects_duplicate_missing_and_unverifiable_citations():
    cases = [
        _case("duplicate"),
        _case("duplicate", expected_citations=[]),
        _case("missing", expected_citations=["not-in-corpus"]),
        _case("unverifiable", expected_citations=["no-page"]),
        _case("no-pdf", expected_citations=["other-doc"]),
    ]
    report = _report(
        cases=cases,
        chunks={
            "c": _chunk("c"),
            "no-page": _chunk("no-page", page_start=None),
            "other-doc": _chunk("other-doc", doc_id="OTHER"),
        },
    )

    assert "duplicate:duplicate_id" in report.errors
    assert "duplicate:missing_expected_citations" in report.errors
    assert "missing:citation_missing_from_corpus" in report.errors
    assert "unverifiable:citation_missing_page_start:no-page" in report.errors
    assert "no-pdf:citation_source_pdf_missing:OTHER" in report.errors


def test_validation_rejects_registry_overlap_and_requires_deterministic_pass_sample():
    chunks = {"c": _chunk("c"), "old": _chunk("old")}
    registry = build_registry(
        datasets=[{"cases": [_case("old-case", question="Observed question", expected_citations=["old"])]}],
        chunks_by_id=chunks,
        profile_targets=set(),
    )
    cases = [
        _case("candidate", question="Observed question"),
        _case("a"),
        _case("b"),
        _case("c-id"),
        _case("d"),
    ]
    required_sample = required_human_sample_ids([case["id"] for case in cases])
    report = _report(
        cases=cases,
        registry=registry,
        enforce_quota=False,
        reviewed_ids=set(required_sample) - {required_sample[0]},
        chunks=chunks,
    )

    assert "candidate:exact_question" in report.errors
    assert "human_sample_incomplete" in report.errors
    assert report.required_human_sample_ids == required_sample
    assert report.counts["question_type:direct"] == 5
