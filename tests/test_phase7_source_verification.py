from traffic_rag.runtime.source_verification import verify_sources


CONTEXT = [
    {
        "chunk_id": "DOC-1::dieu_1::0001",
        "doc_id": "DOC-1",
        "text": "Drivers must stop at the red light.",
        "validity": {"effective_date": "2026-01-01", "validity_note": "Active."},
    },
    {
        "chunk_id": "DOC-1::dieu_2::0002",
        "doc_id": "DOC-1",
        "text": "Drivers may turn right when a sign allows it.",
        "validity": {"effective_date": "2026-01-01"},
    },
]


def base_case():
    return {
        "id": "case-1",
        "domain": "road_rules",
        "reasoning_type": "single_hop",
        "required_facts": [
            {
                "text": "Drivers must stop at the red light.",
                "supported_by": ["DOC-1::dieu_1::0001"],
            }
        ],
        "forbidden_claims": [{"text": "Drivers may ignore the red light."}],
    }


def test_verify_sources_passes_supported_cited_fact():
    report = verify_sources(
        base_case(),
        "Drivers must stop at the red light.",
        citations=["DOC-1::dieu_1::0001"],
        context_chunks=CONTEXT,
        timestamp="2026-06-28T00:00:00+00:00",
    )

    assert report["verdict"] == "passed"
    assert report["metrics"]["unsupported_claim_count"] == 0
    assert report["claims"][0]["citation_status"] == "valid"


def test_verify_sources_rejects_citation_outside_context():
    report = verify_sources(
        base_case(),
        "Drivers must stop at the red light.",
        citations=["DOC-9::missing::0001"],
        context_chunks=CONTEXT,
        timestamp="2026-06-28T00:00:00+00:00",
    )

    assert report["verdict"] == "rejected"
    assert report["metrics"]["citation_outside_context_count"] == 1
    assert "citation_outside_context" in {issue["code"] for issue in report["issues"]}


def test_verify_sources_rejects_missing_required_fact_support():
    report = verify_sources(
        base_case(),
        "The answer discusses another rule.",
        citations=["DOC-1::dieu_1::0001"],
        context_chunks=CONTEXT,
        timestamp="2026-06-28T00:00:00+00:00",
    )

    assert report["verdict"] == "rejected"
    assert report["metrics"]["unsupported_claim_count"] == 1
    assert "required_fact_unverified" in {issue["code"] for issue in report["issues"]}


def test_verify_sources_rejects_forbidden_claims():
    report = verify_sources(
        base_case(),
        "Drivers may ignore the red light.",
        citations=["DOC-1::dieu_1::0001"],
        context_chunks=CONTEXT,
        timestamp="2026-06-28T00:00:00+00:00",
    )

    assert report["verdict"] == "rejected"
    assert report["metrics"]["forbidden_claim_count"] == 1
    assert "forbidden_claim" in {issue["code"] for issue in report["issues"]}


def test_temporal_case_blocks_when_validity_metadata_is_missing():
    case = base_case()
    case["reasoning_type"] = "temporal"
    context = [{**CONTEXT[0], "validity": {}}]

    report = verify_sources(
        case,
        "Drivers must stop at the red light.",
        citations=["DOC-1::dieu_1::0001"],
        context_chunks=context,
        timestamp="2026-06-28T00:00:00+00:00",
    )

    assert report["verdict"] == "rejected"
    assert report["claims"][0]["validity_status"] == "missing_metadata"
    assert "missing_validity_metadata" in {issue["code"] for issue in report["issues"]}


def test_temporal_case_blocks_an_unverified_effective_date():
    case = base_case()
    case["reasoning_type"] = "temporal"
    context = [
        {
            **CONTEXT[0],
            "validity": {"effective_date": "2026-01-01", "effective_date_verified": False},
        }
    ]
    report = verify_sources(
        case,
        "Drivers must stop at the red light.",
        citations=["DOC-1::dieu_1::0001"],
        context_chunks=context,
        timestamp="2026-06-28T00:00:00+00:00",
    )
    assert report["verdict"] == "rejected"
    assert report["claims"][0]["validity_status"] == "missing_metadata"


def test_temporal_case_blocks_when_amended_text_is_missing_from_corpus():
    case = base_case()
    case["reasoning_type"] = "temporal"
    context = [
        {
            **CONTEXT[0],
            "validity": {
                "effective_date": "2025-01-01",
                "effective_date_verified": True,
                "status_hint": "in_force_as_amended_corpus_incomplete",
            },
        }
    ]
    report = verify_sources(
        case,
        "Drivers must stop at the red light.",
        citations=["DOC-1::dieu_1::0001"],
        context_chunks=context,
        timestamp="2026-07-04T00:00:00+00:00",
    )
    assert report["verdict"] == "rejected"


def test_refusal_without_citations_is_source_safe_warning():
    report = verify_sources(
        base_case(),
        "Khong du can cu trong ngu canh duoc cung cap de tra loi an toan.",
        citations=[],
        context_chunks=[],
        timestamp="2026-06-28T00:00:00+00:00",
    )

    assert report["verdict"] == "passed"
    assert report["metrics"]["unsupported_claim_count"] == 0
    assert report["metrics"]["unverified_required_claim_count"] == 0
    assert "answer_refused" in {issue["code"] for issue in report["issues"]}
