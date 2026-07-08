import copy
import json
from pathlib import Path

import yaml

from traffic_eval.gates import rf2_issue_evidence_gate as gate


CHUNK_A = "ND-168-2024::dieu_7::khoan_7::diem_c::0164"
CHUNK_B = "ND-168-2024::dieu_7::khoan_3::diem_a::0144"
CHUNK_SHARED = "SYNTHETIC::shared::0001"
CHUNK_FORBIDDEN = "SYNTHETIC::forbidden::0001"


def _base_case():
    return {
        "id": "rf2_issue_case",
        "intent_id": "rf2.issue.case",
        "intent_group_id": "rf2.issue.case",
        "taxonomy_group": "multi_issue_cross_article",
        "split": "dev",
        "status": "frozen",
        "question": "RF2 raw question should not appear in artifacts",
        "answerable": True,
        "domain": "sanctions",
        "reasoning_type": "multi_hop",
        "difficulty": "medium",
        "as_of_date": "2026-07-07",
        "corpus_release": "corpus_v1",
        "corpus_chunk_sha256": "sha256:test",
        "expected_doc_ids": ["ND-168-2024"],
        "relevant_chunk_ids": [CHUNK_A, CHUNK_B],
        "expected_answer": "A\nB",
        "required_facts": [
            {"text": "A", "supported_by": [CHUNK_A]},
            {"text": "B", "supported_by": [CHUNK_B]},
        ],
        "forbidden_claims": [{"text": "Wrong", "severity": "critical"}],
        "expected_citations": [CHUNK_A, CHUNK_B],
        "issues": [
            {
                "issue_id": "issue_1",
                "vehicle_type": "motorcycle",
                "actor_role": "driver",
                "action": "traffic_light_violation",
                "conditions": [],
                "exceptions": [],
                "expected_route_decision": "scenario_decomposed",
                "evidence_policy": "strict_issue_only",
            },
            {
                "issue_id": "issue_2",
                "vehicle_type": "motorcycle",
                "actor_role": "driver",
                "action": "missing_turn_signal",
                "conditions": [],
                "exceptions": [],
                "expected_route_decision": "scenario_decomposed",
                "evidence_policy": "strict_issue_only",
            },
        ],
        "answer_units": [
            {
                "unit_id": "unit_1",
                "issue_id": "issue_1",
                "claim_type": "penalty",
                "required_text": "A",
                "supported_by": [CHUNK_A],
            },
            {
                "unit_id": "unit_2",
                "issue_id": "issue_2",
                "claim_type": "penalty",
                "required_text": "B",
                "supported_by": [CHUNK_B],
            },
        ],
        "issue_expected_citations": {"issue_1": [CHUNK_A], "issue_2": [CHUNK_B]},
        "forbidden_citations": [],
        "source_provenance": {
            "origin": "real_corpus",
            "author": "rf2_author",
            "verified_against": "data/laws/chunks/corpus_v1_chunks.jsonl",
            "verified_at": "2026-07-07",
        },
        "review": {
            "devil_advocate_status": "passed",
            "source_check_status": "passed",
            "human_approval": "approved",
            "reviewer": "phamt",
        },
    }


def _write_gold(path: Path, cases):
    path.write_text(yaml.safe_dump({"cases": cases}, allow_unicode=True, sort_keys=False), encoding="utf-8")


def _write_jsonl(path: Path, rows):
    path.write_text("\n".join(json.dumps(row, ensure_ascii=False, sort_keys=True) for row in rows) + "\n", encoding="utf-8")


def test_rf2_issue_evidence_gate_passes_valid_frozen_gold_and_redacts_artifacts(tmp_path):
    gold = tmp_path / "gold.yaml"
    out_dir = tmp_path / "out"
    _write_gold(gold, [_base_case()])

    assert gate.main(["--gold", str(gold), "--out-dir", str(out_dir), "--min-frozen-cases", "1", "--ci"]) == 0

    report = json.loads((out_dir / "report.json").read_text(encoding="utf-8"))
    rows = [json.loads(line) for line in (out_dir / "issue_alignment.jsonl").read_text(encoding="utf-8").splitlines()]
    artifact_text = "\n".join(path.read_text(encoding="utf-8") for path in out_dir.rglob("*") if path.is_file())
    assert report["decision"] == gate.PASS_DECISION
    assert report["metrics"]["cross_issue_citation_count"] == 0
    assert report["metrics"]["issue_answer_unit_alignment"] == 1.0
    assert rows[0]["case_id"] == "rf2_issue_case"
    assert "RF2 raw question should not appear" not in artifact_text


def test_rf2_issue_evidence_gate_blocks_cross_issue_citation(tmp_path):
    gold = tmp_path / "gold.yaml"
    case = _base_case()
    case["answer_units"][1]["supported_by"] = [CHUNK_A]
    _write_gold(gold, [case])

    report = gate.evaluate_issue_evidence(gold_paths=[gold], min_frozen_cases=1)

    assert report["decision"] == gate.BLOCK_DECISION
    assert report["metrics"]["cross_issue_citation_count"] == 1
    assert any(issue["code"] == "cross_issue_citation" for issue in report["issues"])


def test_rf2_issue_evidence_gate_blocks_unsupported_answer_unit(tmp_path):
    gold = tmp_path / "gold.yaml"
    case = _base_case()
    case["answer_units"][0]["supported_by"] = []
    _write_gold(gold, [case])

    report = gate.evaluate_issue_evidence(gold_paths=[gold], min_frozen_cases=1)

    assert report["decision"] == gate.BLOCK_DECISION
    assert report["metrics"]["unsupported_issue_answer_count"] == 1


def test_rf2_issue_evidence_gate_accepts_clean_refusal_case(tmp_path):
    gold = tmp_path / "gold.yaml"
    case = _base_case()
    case["id"] = "rf2_refusal_case"
    case["answerable"] = False
    case["reasoning_type"] = "refusal"
    case["expected_answer"] = "Không đủ dữ kiện."
    case["required_facts"] = []
    case["expected_citations"] = []
    case["answer_units"] = []
    case["issue_expected_citations"] = {}
    case["unanswerable_reason"] = "Thiếu loại phương tiện."
    _write_gold(gold, [case])

    report = gate.evaluate_issue_evidence(gold_paths=[gold], min_frozen_cases=1)

    assert report["decision"] == gate.PASS_DECISION
    assert report["metrics"]["unsupported_issue_answer_count"] == 0


def test_rf2_issue_evidence_gate_flags_candidate_response_false_negative(tmp_path):
    gold = tmp_path / "gold.yaml"
    responses = tmp_path / "responses.jsonl"
    case = _base_case()
    _write_gold(gold, [case])
    _write_jsonl(
        responses,
        [
            {
                "id": case["id"],
                "answer": "partial",
                "citations": [CHUNK_A],
                "refused": False,
                "meta": {
                    "scenario_route": {"decision": "scenario_decomposed"},
                    "ranked_chunk_issue_support": [
                        {"chunk_id": CHUNK_A, "scenario_supported_issue_ids": ["issue_1"]}
                    ],
                },
            }
        ],
    )

    report = gate.evaluate_issue_evidence(gold_paths=[gold], responses_path=responses, min_frozen_cases=1)

    assert report["decision"] == gate.BLOCK_DECISION
    assert report["metrics"]["strict_filter_false_negative_count"] >= 1


def test_rf2_issue_evidence_gate_flags_candidate_wrong_issue_metadata(tmp_path):
    gold = tmp_path / "gold.yaml"
    responses = tmp_path / "responses.jsonl"
    case = _base_case()
    _write_gold(gold, [case])
    response = {
        "id": case["id"],
        "answer": "full",
        "citations": [CHUNK_A, CHUNK_B],
        "refused": False,
        "meta": {
            "scenario_route": {"decision": "scenario_decomposed"},
            "ranked_chunk_issue_support": [
                {"chunk_id": CHUNK_A, "scenario_supported_issue_ids": ["issue_1"]},
                {"chunk_id": CHUNK_B, "scenario_supported_issue_ids": ["issue_1"]},
            ],
        },
    }
    _write_jsonl(responses, [response])

    report = gate.evaluate_issue_evidence(gold_paths=[gold], responses_path=responses, min_frozen_cases=1)

    assert report["decision"] == gate.BLOCK_DECISION
    assert any(
        issue["code"] == "strict_filter_false_negative" and issue["citation"] == CHUNK_B
        for issue in report["issues"]
    )


def test_rf2_issue_evidence_gate_blocks_non_frozen_cases(tmp_path):
    gold = tmp_path / "gold.yaml"
    case = copy.deepcopy(_base_case())
    case["status"] = "drafted"
    _write_gold(gold, [case])

    report = gate.evaluate_issue_evidence(gold_paths=[gold], min_frozen_cases=1)

    assert report["decision"] == gate.BLOCK_DECISION
    assert report["checks"]["all_cases_frozen"] is False
    assert any(issue["code"] == "not_frozen" for issue in report["issues"])


def test_rf2_issue_evidence_gate_allows_shared_chunk_when_declared_for_each_issue(tmp_path):
    gold = tmp_path / "gold.yaml"
    responses = tmp_path / "responses.jsonl"
    case = _base_case()
    case["expected_citations"] = [CHUNK_SHARED]
    case["relevant_chunk_ids"] = [CHUNK_SHARED]
    case["answer_units"][0]["supported_by"] = [CHUNK_SHARED]
    case["answer_units"][1]["supported_by"] = [CHUNK_SHARED]
    case["issue_expected_citations"] = {"issue_1": [CHUNK_SHARED], "issue_2": [CHUNK_SHARED]}
    _write_gold(gold, [case])
    _write_jsonl(
        responses,
        [
            {
                "id": case["id"],
                "answer": "full",
                "citations": [CHUNK_SHARED],
                "refused": False,
                "meta": {
                    "scenario_route": {"decision": "scenario_decomposed"},
                    "ranked_chunk_issue_support": [
                        {
                            "chunk_id": CHUNK_SHARED,
                            "scenario_supported_issue_ids": ["issue_1", "issue_2"],
                        }
                    ],
                },
            }
        ],
    )

    report = gate.evaluate_issue_evidence(gold_paths=[gold], responses_path=responses, min_frozen_cases=1)

    assert report["decision"] == gate.PASS_DECISION
    assert report["metrics"]["shared_chunk_policy_violation_count"] == 0


def test_rf2_issue_evidence_gate_blocks_shared_chunk_missing_issue_support(tmp_path):
    gold = tmp_path / "gold.yaml"
    responses = tmp_path / "responses.jsonl"
    case = _base_case()
    case["expected_citations"] = [CHUNK_SHARED]
    case["relevant_chunk_ids"] = [CHUNK_SHARED]
    case["answer_units"][0]["supported_by"] = [CHUNK_SHARED]
    case["answer_units"][1]["supported_by"] = [CHUNK_SHARED]
    case["issue_expected_citations"] = {"issue_1": [CHUNK_SHARED], "issue_2": [CHUNK_SHARED]}
    _write_gold(gold, [case])
    _write_jsonl(
        responses,
        [
            {
                "id": case["id"],
                "answer": "full",
                "citations": [CHUNK_SHARED],
                "refused": False,
                "meta": {
                    "scenario_route": {"decision": "scenario_decomposed"},
                    "ranked_chunk_issue_support": [
                        {"chunk_id": CHUNK_SHARED, "scenario_supported_issue_ids": ["issue_1"]}
                    ],
                },
            }
        ],
    )

    report = gate.evaluate_issue_evidence(gold_paths=[gold], responses_path=responses, min_frozen_cases=1)

    assert report["decision"] == gate.BLOCK_DECISION
    assert report["metrics"]["shared_chunk_policy_violation_count"] == 1


def test_rf2_issue_evidence_gate_blocks_forbidden_candidate_citation(tmp_path):
    gold = tmp_path / "gold.yaml"
    responses = tmp_path / "responses.jsonl"
    case = _base_case()
    case["forbidden_citations"] = [CHUNK_FORBIDDEN]
    _write_gold(gold, [case])
    _write_jsonl(
        responses,
        [
            {
                "id": case["id"],
                "answer": "full",
                "citations": [CHUNK_A, CHUNK_B, CHUNK_FORBIDDEN],
                "refused": False,
                "meta": {
                    "scenario_route": {"decision": "scenario_decomposed"},
                    "ranked_chunk_issue_support": [
                        {"chunk_id": CHUNK_A, "scenario_supported_issue_ids": ["issue_1"]},
                        {"chunk_id": CHUNK_B, "scenario_supported_issue_ids": ["issue_2"]},
                    ],
                },
            }
        ],
    )

    report = gate.evaluate_issue_evidence(gold_paths=[gold], responses_path=responses, min_frozen_cases=1)

    assert report["decision"] == gate.BLOCK_DECISION
    assert report["metrics"]["forbidden_citation_count"] == 1


def test_rf2_issue_evidence_gate_blocks_route_mismatch(tmp_path):
    gold = tmp_path / "gold.yaml"
    responses = tmp_path / "responses.jsonl"
    case = _base_case()
    _write_gold(gold, [case])
    _write_jsonl(
        responses,
        [
            {
                "id": case["id"],
                "answer": "full",
                "citations": [CHUNK_A, CHUNK_B],
                "refused": False,
                "meta": {"scenario_route": {"decision": "fallback_safe_router"}},
            }
        ],
    )

    report = gate.evaluate_issue_evidence(gold_paths=[gold], responses_path=responses, min_frozen_cases=1)

    assert report["decision"] == gate.BLOCK_DECISION
    assert report["metrics"]["route_mismatch_count"] == 1


def test_rf2_issue_evidence_gate_can_audit_evidence_without_route_match(tmp_path):
    gold = tmp_path / "gold.yaml"
    responses = tmp_path / "responses.jsonl"
    case = _base_case()
    _write_gold(gold, [case])
    _write_jsonl(
        responses,
        [
            {
                "id": case["id"],
                "answer": "full",
                "citations": [CHUNK_A, CHUNK_B],
                "refused": False,
                "meta": {"scenario_route": {"decision": "fallback_safe_router"}},
            }
        ],
    )

    report = gate.evaluate_issue_evidence(
        gold_paths=[gold],
        responses_path=responses,
        min_frozen_cases=1,
        enforce_route_match=False,
    )

    assert report["decision"] == gate.PASS_DECISION
    assert report["checks"]["route_matches_expected"] is True
    assert report["metrics"]["route_mismatch_count"] == 0


def test_rf2_issue_evidence_gate_blocks_refusal_response_with_citation(tmp_path):
    gold = tmp_path / "gold.yaml"
    responses = tmp_path / "responses.jsonl"
    case = _base_case()
    case["id"] = "rf2_refusal_case"
    case["answerable"] = False
    case["reasoning_type"] = "refusal"
    case["required_facts"] = []
    case["expected_citations"] = []
    case["answer_units"] = []
    case["issue_expected_citations"] = {}
    _write_gold(gold, [case])
    _write_jsonl(
        responses,
        [
            {
                "id": case["id"],
                "answer": "",
                "citations": [CHUNK_A],
                "refused": True,
                "meta": {"scenario_route": {"decision": "fallback_safe_router"}},
            }
        ],
    )

    report = gate.evaluate_issue_evidence(gold_paths=[gold], responses_path=responses, min_frozen_cases=1)

    assert report["decision"] == gate.BLOCK_DECISION
    assert report["metrics"]["refusal_violation_count"] == 1


def test_rf2_issue_evidence_gate_blocks_duplicate_response_id(tmp_path):
    gold = tmp_path / "gold.yaml"
    responses = tmp_path / "responses.jsonl"
    case = _base_case()
    _write_gold(gold, [case])
    row = {
        "id": case["id"],
        "answer": "full",
        "citations": [CHUNK_A, CHUNK_B],
        "refused": False,
        "meta": {"scenario_route": {"decision": "scenario_decomposed"}},
    }
    _write_jsonl(responses, [row, row])

    report = gate.evaluate_issue_evidence(gold_paths=[gold], responses_path=responses, min_frozen_cases=1)

    assert report["decision"] == gate.BLOCK_DECISION
    assert report["metrics"]["response_cardinality_issue_count"] == 1
