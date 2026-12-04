import copy
import json
from pathlib import Path

import yaml

from traffic_eval.answer.eval import run
from traffic_eval.gold_v2.core import (
    corpus_chunk_ids,
    duplicate_issues,
    evaluate_answer,
    forbidden_claim_match,
    load_cases,
    load_yaml,
    review_log_issues,
    validate_case,
    workflow_transition_allowed,
)
from traffic_eval.gold_v2.audit import audit, load_legacy, migrate_case
from traffic_eval.gold_v2.backlog import build_slots
from traffic_eval.gold_v2.apply_reviews import apply_reviews
from traffic_eval.gold_v2.apply_corrections import apply_corrections
from traffic_eval.gold_v2.merge import merge_datasets
from traffic_eval.gold_v2.merge_reviews import merge_review_batches
from traffic_eval.gold_v2.apply_batch_corrections import apply_batch_corrections
from traffic_eval.gold_v2.close_backlog import close_backlog
from traffic_eval.gold_v2.workbook import coverage_report


SCHEMA = load_yaml(Path("evals/gold/schema-v2.yaml"))
TAXONOMY = load_yaml(Path("evals/gold/taxonomy.yaml"))
KNOWN = corpus_chunk_ids()


def migrated_cases():
    return [migrate_case(path, case) for path, case in load_legacy()]


def test_legacy_audit_counts_are_explicit():
    report = audit(load_legacy())
    assert report["legacy_entries"] == 43
    assert report["retrieval_eligible"] == 40
    assert report["answerable"] == 40
    assert report["unanswerable"] == 3


def test_all_migrated_drafts_pass_schema_integrity():
    cases = migrated_cases()
    issues = []
    for case in cases:
        issues.extend(validate_case(case, schema=SCHEMA, taxonomy=TAXONOMY, known_chunk_ids=KNOWN))
    assert issues == []
    assert duplicate_issues(cases) == []


def test_approval_gate_fails_closed():
    case = migrated_cases()[0]
    issues = validate_case(case, schema=SCHEMA, taxonomy=TAXONOMY, known_chunk_ids=KNOWN, require_approval=True)
    codes = {issue.code for issue in issues}
    assert {"adversarial_not_passed", "source_not_passed", "human_not_approved"} <= codes


def test_answerable_case_requires_exact_chunks():
    case = migrated_cases()[0]
    case["relevant_chunk_ids"] = ["MISSING::chunk"]
    issues = validate_case(case, schema=SCHEMA, taxonomy=TAXONOMY, known_chunk_ids=KNOWN)
    assert "missing_chunk" in {issue.code for issue in issues}


def test_workflow_rejects_skipped_gate():
    assert workflow_transition_allowed("drafted", "adversarial_reviewed")
    assert not workflow_transition_allowed("drafted", "human_approved")
    assert not workflow_transition_allowed("frozen", "drafted")


def test_split_leakage_is_critical():
    first = migrated_cases()[0]
    second = copy.deepcopy(first)
    second["id"] = "another_id"
    second["split"] = "test"
    issues = duplicate_issues([first, second])
    assert any(issue.code == "split_leakage" and issue.severity == "critical" for issue in issues)


def test_intent_group_allows_two_evaluation_layers_in_same_split():
    first = migrated_cases()[0]
    second = copy.deepcopy(first)
    second["id"] = "answer_layer"
    second["intent_id"] = "answer_intent"
    first["intent_group_id"] = second["intent_group_id"] = "shared_legal_intent"
    first["evaluation_layer"] = "retrieval"
    second["evaluation_layer"] = "answer"
    assert duplicate_issues([first, second]) == []


def test_review_log_enforces_evidence_and_separation():
    case = migrated_cases()[0]
    case["review"] = {
        "devil_advocate_status": "passed",
        "source_check_status": "passed",
        "human_approval": "approved",
        "reviewer": "expert-a",
    }
    empty_issues = review_log_issues([case], {"reviews": []})
    assert len([issue for issue in empty_issues if issue.code == "missing_review_evidence"]) == 3
    author = case["source_provenance"]["author"]
    log = {
        "reviews": [
            {"case_id": case["id"], "role": "devils_advocate", "reviewer": "agent-a3", "verdict": "passed"},
            {"case_id": case["id"], "role": "source_verifier", "reviewer": author, "verdict": "passed"},
            {"case_id": case["id"], "role": "human_approver", "reviewer": "expert-a", "verdict": "passed"},
        ]
    }
    issues = review_log_issues([case], log)
    assert any(issue.code == "separation_of_duties" for issue in issues)


def test_deterministic_answer_metrics_cover_fact_citation_and_refusal():
    case = migrated_cases()[0]
    result = evaluate_answer(
        case,
        case["expected_answer"],
        citations=case["expected_citations"],
        refused=False,
    )
    assert result["required_fact_recall"] == 1.0
    assert result["forbidden_claim_rate"] == 0.0
    assert result["citation_recall"] == 1.0
    assert result["citation_precision"] == 1.0
    assert result["refusal_correct"] is True


def test_forbidden_claim_match_respects_negation_scope_and_units():
    assert not forbidden_claim_match(
        "Khong can tai khoan dinh danh dien tu muc do 2.",
        "- Chu xe dung tai khoan dinh danh dien tu muc do 2.",
    )["triggered"]


def test_forbidden_claim_match_respects_overtaking_signal_polarity():
    forbidden = "Xe trước bật tín hiệu rẽ trái để cho xe sau vượt."
    correct = "Nếu không đủ an toàn, xe trước bật tín hiệu rẽ trái để báo chưa được vượt."

    assert not forbidden_claim_match(forbidden, correct)["triggered"]
    assert not forbidden_claim_match(
        forbidden,
        "Xe trước bật tín hiệu rẽ phải để báo cho xe sau biết được vượt.",
    )["triggered"]
    assert forbidden_claim_match(
        "Khong can tai khoan dinh danh dien tu muc do 2.",
        "- Khong can tai khoan dinh danh dien tu muc do 2.",
    )["triggered"]
    assert not forbidden_claim_match(
        "Toan bo Dieu 4 Nghi dinh 100 bi bai bo.",
        "- Chi cac diem b, e, g khoan 2 Dieu 4 Nghi dinh 100 bi bai bo.",
    )["triggered"]
    assert forbidden_claim_match(
        "Toan bo Dieu 4 Nghi dinh 100 bi bai bo.",
        "- Toan bo Dieu 4 Nghi dinh 100 bi bai bo.",
    )["triggered"]
    assert not forbidden_claim_match(
        "Thoi gian lam bai la 25 phut.",
        "- Thoi gian lam bai la 19 phut va nguong dat la 23/25 diem.",
    )["triggered"]
    assert forbidden_claim_match(
        "Thoi gian lam bai la 25 phut.",
        "- Thoi gian lam bai la 25 phut.",
    )["triggered"]
    assert not forbidden_claim_match(
        "Vẫn trừ điểm giấy phép đang bị tước quyền sử dụng.",
        "- Không trừ điểm khi giấy phép đang trong thời hạn bị tước quyền sử dụng.",
    )["triggered"]
    assert not forbidden_claim_match(
        "A1 va D1 co cung thoi gian, so cau va nguong diem.",
        "A1 va D1 co su khac biet: A1 19 phut, trong khi D1 26 phut.",
    )["triggered"]
    assert not forbidden_claim_match(
        "Khoan 3 Dieu 10 da co hieu luc vao 01/06/2025.",
        "Tai ngay 01/06/2025, chua the vien dan khoan 3 Dieu 10 nhu mot quy dinh da co hieu luc.",
    )["triggered"]
    assert not forbidden_claim_match(
        "Khoan 3 Dieu 10 da co hieu luc vao 01/06/2025.",
        "Khong the vien dan khoan 3 Dieu 10 nhu mot quy dinh da co hieu luc tai ngay 01/06/2025.",
    )["triggered"]
    assert not forbidden_claim_match(
        "Khoan 3 Dieu 10 da co hieu luc vao 01/06/2025.",
        "Tai ngay 01/06/2025, khoan 3 Dieu 10 chua phat sinh hieu luc.",
    )["triggered"]


def test_forbidden_claim_match_respects_pass_fail_polarity_for_elimination_question():
    forbidden = "Đủ tổng điểm thì vẫn đạt dù trả lời sai câu điểm liệt."
    correct = "Dù đủ ngưỡng điểm nhưng trả lời sai câu điểm liệt thì vẫn không đạt yêu cầu."

    assert not forbidden_claim_match(forbidden, correct)["triggered"]
    assert forbidden_claim_match(
        forbidden,
        "Đủ tổng điểm thì vẫn đạt dù trả lời sai câu điểm liệt.",
    )["triggered"]
    assert not forbidden_claim_match(
        "Moi thu tuc dang ky xe truc tuyen deu khong phai dua xe den kiem tra.",
        "Khi cong dan Viet Nam cap moi dang ky truc tuyen toan trinh thi khong phai dua xe den kiem tra.",
    )["triggered"]


def test_fact_recall_treats_full_million_amounts_as_million_wording():
    case = {
        "id": "money-equivalence",
        "answerable": True,
        "required_facts": [{"text": "Nguong thap bi phat 6-8 trieu dong; nguong cao bi phat 30-40 trieu dong."}],
        "forbidden_claims": [],
        "expected_citations": [],
    }

    result = evaluate_answer(
        case,
        "Muc phat cho hanh vi o nguong dau la tu 6.000.000 dong den 8.000.000 dong; "
        "trong khi muc phat o nguong cao la tu 30.000.000 dong den 40.000.000 dong.",
    )

    assert result["facts"][0]["passed"] is True


def test_fact_recall_accepts_reviewed_legal_acronym_paraphrase():
    case = {
        "id": "gplx-acronym-paraphrase",
        "answerable": True,
        "required_facts": [{"text": "GPLX co 12 diem."}],
        "forbidden_claims": [],
        "expected_citations": [],
    }

    result = evaluate_answer(case, "Tong so diem quan ly ban dau cua giay phep lai xe la 12 diem.")

    assert result["facts"][0]["passed"] is True


def test_fact_recall_accepts_minimum_wait_and_pass_condition_paraphrase():
    case = {
        "id": "minimum-wait-paraphrase",
        "answerable": True,
        "required_facts": [{"text": "Thoi gian cho toi thieu la 06 thang va phai kiem tra dat yeu cau."}],
        "forbidden_claims": [],
        "expected_citations": [],
    }

    result = evaluate_answer(
        case,
        "Sau it nhat 06 thang, nguoi do duoc tham gia kiem tra; neu dat yeu cau thi duoc phuc hoi diem.",
    )

    assert result["facts"][0]["passed"] is True


def test_fact_recall_paraphrase_guard_rejects_wrong_duration_or_missing_condition():
    case = {
        "id": "minimum-wait-guard",
        "answerable": True,
        "required_facts": [{"text": "Thoi gian cho toi thieu la 06 thang va phai kiem tra dat yeu cau."}],
        "forbidden_claims": [],
        "expected_citations": [],
    }

    wrong_duration = evaluate_answer(case, "Sau it nhat 03 thang va kiem tra dat yeu cau.")
    missing_condition = evaluate_answer(case, "Sau it nhat 06 thang thi duoc phuc hoi diem.")

    assert wrong_duration["facts"][0]["passed"] is False
    assert missing_condition["facts"][0]["passed"] is False


def test_answer_eval_reports_missing_responses(tmp_path):
    gold = tmp_path / "gold.yaml"
    cases = migrated_cases()[:2]
    gold.write_text(yaml.safe_dump({"cases": cases}, allow_unicode=True), encoding="utf-8")
    responses = tmp_path / "responses.jsonl"
    responses.write_text(
        json.dumps(
            {
                "id": cases[0]["id"],
                "answer": cases[0]["expected_answer"],
                "citations": cases[0]["expected_citations"],
                "refused": False,
            },
            ensure_ascii=False,
        )
        + "\n",
        encoding="utf-8",
    )
    report = run([gold], responses)
    assert report["gold_cases"] == 2
    assert report["evaluated_cases"] == 1
    assert report["missing_response_ids"] == [cases[1]["id"]]


def test_generated_dev_and_manifest_are_consistent():
    dev_cases = load_cases([Path("evals/gold/dev.yaml")])
    validation_cases = load_cases([Path("evals/gold/validation.yaml")])
    test_cases = load_cases([Path("evals/gold/test.yaml")])
    manifest = json.loads(Path("evals/gold/manifest.json").read_text(encoding="utf-8"))
    assert len(dev_cases) == 70
    assert len(validation_cases) == 20
    assert len(test_cases) == 30
    assert manifest["splits"]["dev"]["entries"] == 70
    assert manifest["splits"]["validation"]["entries"] == 20
    assert manifest["splits"]["test"]["entries"] == 30
    assert manifest["sealed_test_released"] is True
    assert manifest["sealed_test_status"] == "consumed_for_rc1_decision_replace_before_future_tuning"


def test_review_projection_only_advances_cases_that_pass_both_agent_gates():
    dataset = {"cases": migrated_cases()[:2]}
    first, second = dataset["cases"]
    log = {
        "reviews": [
            {"case_id": first["id"], "role": "devils_advocate", "verdict": "passed"},
            {"case_id": first["id"], "role": "source_verifier", "verdict": "passed"},
            {"case_id": second["id"], "role": "devils_advocate", "verdict": "passed"},
            {"case_id": second["id"], "role": "source_verifier", "verdict": "changes_requested"},
        ]
    }
    updated = apply_reviews(dataset, log)
    assert updated["cases"][0]["status"] == "source_verified"
    assert updated["cases"][1]["status"] == "drafted"


def test_pilot_correction_resets_review_and_supports_rename():
    case = migrated_cases()[0]
    old_id = case["id"]
    dataset = {"cases": [case]}
    corrections = {
        "corrections": {
            old_id: {
                "new_id": "renamed_case",
                "question": "Câu hỏi đã sửa?",
                "expected_answer": "Đáp án đã sửa.",
            }
        },
        "intent_groups": {},
    }
    pilot = {"case_ids": [old_id]}
    updated, updated_pilot = apply_corrections(dataset, corrections, pilot)
    assert updated["cases"][0]["id"] == "renamed_case"
    assert updated["cases"][0]["status"] == "drafted"
    assert updated["cases"][0]["review"]["source_check_status"] == "pending"
    assert updated_pilot["case_ids"] == ["renamed_case"]


def test_merge_keeps_synthetic_provenance_and_cannot_preapprove():
    case = migrated_cases()[0]
    case["id"] = "new_case"
    case["split"] = "validation"
    case["source_provenance"]["origin"] = "synthetic-gap-fill"
    merged = merge_datasets({"cases": []}, {"cases": [case]}, expected_split="validation")
    assert len(merged["cases"]) == 1
    bad = copy.deepcopy(case)
    bad["id"] = "bad_case"
    bad["review"]["human_approval"] = "approved"
    try:
        merge_datasets({"cases": []}, {"cases": [bad]}, expected_split="validation")
    except ValueError as exc:
        assert "pre-approved" in str(exc)
    else:
        raise AssertionError("pre-approved synthetic case must be rejected")


def test_merge_review_batches_is_idempotent():
    canonical = {"reviews": []}
    batch = {"reviewed_at": "2026-06-24", "records": [{"case_id": "x", "role": "source_verifier", "reviewer": "a4", "verdict": "passed", "issues": []}]}
    merged = merge_review_batches(canonical, [batch, batch])
    assert len(merged["reviews"]) == 1
    assert merged["reviews"][0]["timestamp"] == "2026-06-24"


def test_batch_correction_resets_only_target_case():
    cases = migrated_cases()[:2]
    first_id = cases[0]["id"]
    datasets = [{"cases": cases}]
    updated = apply_batch_corrections(datasets, {"corrected_at": "2026-06-24", "corrections": {first_id: {"question": "Câu đã sửa?"}}})
    assert updated[0]["cases"][0]["question"] == "Câu đã sửa?"
    assert updated[0]["cases"][0]["review"]["source_check_status"] == "pending"
    assert updated[0]["cases"][1]["status"] == "drafted"


def test_coverage_report_exposes_remaining_work():
    cases = load_cases([Path("evals/gold/dev.yaml"), Path("evals/gold/validation.yaml"), Path("evals/gold/test.yaml")])
    report = coverage_report(cases, TAXONOMY)
    assert report["current_intents"] == 120
    assert report["target_intents"] == 120
    assert report["remaining_intents"] == 0
    assert report["reasoning"]["adversarial"]["remaining"] == 0
    slots = build_slots(report)
    assert slots == []


def test_gold_v2_draft_reaches_planned_120_case_matrix():
    cases = load_cases([Path("evals/gold/dev.yaml"), Path("evals/gold/validation.yaml"), Path("evals/gold/test.yaml")])
    assert len(cases) == 120
    assert sum(case["split"] == "dev" for case in cases) == 70
    assert sum(case["split"] == "validation" for case in cases) == 20
    assert sum(case["split"] == "test" for case in cases) == 30
    assert sum(case["reasoning_type"] == "single_hop" for case in cases) == 50
    assert sum(case["reasoning_type"] == "multi_hop" for case in cases) == 25
    assert sum(case["reasoning_type"] == "temporal" for case in cases) == 20
    assert sum(case["reasoning_type"] == "refusal" for case in cases) == 15
    assert sum(case["reasoning_type"] == "adversarial" for case in cases) == 10


def test_close_backlog_marks_source_verified_case():
    case = migrated_cases()[0]
    case["id"] = "new_case"
    case["backlog_slot_id"] = "slot_1"
    case["status"] = "source_verified"
    case["source_provenance"]["origin"] = "synthetic-gap-fill"
    backlog = {"slots": [{"slot_id": "slot_1", "split": "dev", "status": "awaiting_real_question"}]}
    updated = close_backlog(backlog, [case])
    assert updated["slots"][0]["status"] == "source_verified"
    assert updated["slots"][0]["case_id"] == "new_case"
