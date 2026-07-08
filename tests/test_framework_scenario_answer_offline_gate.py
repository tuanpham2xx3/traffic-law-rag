import json

from traffic_eval.gates.framework_scenario_answer_offline_gate import (
    RAW_QUERY_SENTINEL,
    _candidate_contract,
    main,
)
from traffic_rag.runtime.retriever import RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE


def test_framework_scenario_answer_offline_gate_writes_redacted_artifacts(tmp_path):
    out_dir = tmp_path / "rf1-answer-offline"

    assert main(["--out-dir", str(out_dir), "--ci"]) == 0

    report = json.loads((out_dir / "report.json").read_text(encoding="utf-8"))
    candidate_report = json.loads((out_dir / "candidate" / "answer_eval_report.json").read_text(encoding="utf-8"))
    candidate_rows = [
        json.loads(line)
        for line in (out_dir / "candidate" / "responses.jsonl").read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    assert report["decision"] == "framework_scenario_answer_offline_pass"
    assert report["scope"]["production_default_changed"] is False
    assert report["scope"]["a2_protocol_changed"] is False
    assert report["checks"]["missing_responses_zero"] is True
    assert report["checks"]["fact_recall_not_lower"] is True
    assert report["checks"]["citation_recall_not_lower"] is True
    assert report["checks"]["candidate_retriever_used"] is True
    assert report["checks"]["scenario_decomposed_present"] is True
    assert report["checks"]["fallback_safe_router_present"] is True
    assert report["checks"]["bypass_legal_location_present"] is True
    assert report["checks"]["scenario_supported_issue_ids_present"] is True
    assert report["checks"]["fallback_rows_have_no_issue_support"] is True
    assert report["checks"]["bypass_rows_have_no_issue_support"] is True
    assert report["checks"]["candidate_payload_redacted"] is True
    assert report["checks"]["artifact_redaction_passed"] is True
    assert report["metrics"]["gold_cases"] == 9
    assert report["metrics"]["evaluated_cases"] == 9
    assert candidate_report["overall"]["required_fact_recall"] == 1.0
    assert "question" not in candidate_report["results"][0]
    assert candidate_rows[0]["meta"]["retriever"] == RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE
    assert candidate_rows[0]["meta"]["scenario_route"]["decision"] == "scenario_decomposed"
    assert any(
        row.get("scenario_supported_issue_ids")
        for row in candidate_rows[0]["meta"]["ranked_chunk_issue_support"]
    )
    multi_issue = next(row for row in candidate_rows if row["id"] == "rf1_multi_issue_different_type_fixture")
    assert multi_issue["meta"]["scenario_route"]["decision"] == "scenario_decomposed"
    assert multi_issue["meta"]["scenario_route"]["issue_count"] == 2
    assert set(multi_issue["citations"]) == {
        "ND-168-2024::dieu_7::khoan_2::diem_l::0155",
        "ND-168-2024::dieu_7::khoan_4::diem_c::0158",
    }
    exception = next(row for row in candidate_rows if row["id"] == "rf1_exception_scope_fixture")
    assert exception["meta"]["scenario_route"]["decision"] == "scenario_decomposed"
    issue_rows = exception["meta"]["filters"]["scenario_route"]["issues"]
    assert issue_rows[0]["exception_count"] == 1
    assert exception["citations"] == ["ND-168-2024::dieu_7::khoan_7::diem_c::0164"]
    validity = next(row for row in candidate_rows if row["id"] == "rf1_validity_doc_only_bypass_fixture")
    assert validity["meta"]["scenario_route"]["decision"] == "bypass_legal_location"
    assert validity["citations"] == ["ND-168-2024::validity::0001"]
    assert validity["meta"]["ranked_chunk_issue_support"] == []
    mixed = next(row for row in candidate_rows if row["id"] == "rf1_mixed_exact_citation_plus_scenario_fixture")
    assert mixed["meta"]["scenario_route"]["decision"] == "bypass_legal_location"
    assert mixed["citations"] == ["ND-168-2024::dieu_32::khoan_1::diem_b::0583"]
    assert mixed["meta"]["ranked_chunk_issue_support"] == []

    combined = "\n".join(path.read_text(encoding="utf-8") for path in out_dir.rglob("*") if path.is_file())
    assert RAW_QUERY_SENTINEL not in combined
    assert '"retrieval_query"' not in combined
    assert '"retrieval_queries"' not in combined
    assert '"source_span"' not in combined


def test_framework_scenario_answer_offline_contract_flags_raw_payload():
    rows = [
        {
            "id": "raw-leak",
            "answer": RAW_QUERY_SENTINEL,
            "citations": [],
                "refused": False,
                "meta": {
                    "retriever": RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE,
                    "scenario_route": {"decision": "scenario_decomposed"},
                "scenario_issue_evidence": [{"issue_id": "issue_1"}],
                "ranked_chunk_issue_support": [
                    {
                        "chunk_id": "chunk-1",
                        "scenario_issue_ids": ["issue_1"],
                        "scenario_supported_issue_ids": ["issue_1"],
                    }
                ],
            },
        }
    ]

    checks = _candidate_contract(rows)

    assert checks["candidate_retriever_used"] is True
    assert checks["scenario_supported_issue_ids_present"] is True
    assert checks["candidate_payload_redacted"] is False
