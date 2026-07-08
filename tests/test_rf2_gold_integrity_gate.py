import copy
import json
from pathlib import Path

import yaml

from traffic_eval.gates import rf2_gold_integrity_gate as gate


def _base_case():
    return {
        "id": "rf2_test_case",
        "intent_id": "rf2.test.intent",
        "intent_group_id": "rf2.test.intent",
        "taxonomy_group": "single_issue_direct_penalty",
        "split": "dev",
        "status": "drafted",
        "question": "Toi di xe may vuot den do thi bi phat bao nhieu? RF1_RAW_QUERY_SHOULD_NOT_LEAK",
        "answerable": True,
        "domain": "sanctions",
        "reasoning_type": "single_hop",
        "difficulty": "easy",
        "as_of_date": "2026-07-07",
        "corpus_release": "corpus_v1",
        "corpus_chunk_sha256": "sha256:867f118c724c6d5859100643caa31f470e03da89080f710668ed647b5eecf7f5",
        "expected_doc_ids": ["ND-168-2024"],
        "relevant_chunk_ids": ["ND-168-2024::dieu_7::khoan_7::diem_c::0164"],
        "expected_answer": "Nguoi dieu khien xe may khong chap hanh hieu lenh cua den tin hieu giao thong bi phat tien tu 4.000.000 den 6.000.000 dong.",
        "required_facts": [
            {
                "text": "Nguoi dieu khien xe may khong chap hanh hieu lenh cua den tin hieu giao thong bi phat tien tu 4.000.000 den 6.000.000 dong.",
                "supported_by": ["ND-168-2024::dieu_7::khoan_7::diem_c::0164"],
            }
        ],
        "forbidden_claims": [{"text": "Khong bi phat tien.", "severity": "critical"}],
        "expected_citations": ["ND-168-2024::dieu_7::khoan_7::diem_c::0164"],
        "issues": [
            {
                "issue_id": "issue_1",
                "vehicle_type": "motorcycle",
                "actor_role": "driver",
                "action": "traffic_light_violation",
                "conditions": ["red_light"],
                "exceptions": [],
                "expected_route_decision": "scenario_decomposed",
                "evidence_policy": "strict_issue_only",
            }
        ],
        "answer_units": [
            {
                "unit_id": "unit_1",
                "issue_id": "issue_1",
                "claim_type": "penalty",
                "required_text": "Bi phat tien tu 4.000.000 den 6.000.000 dong.",
                "supported_by": ["ND-168-2024::dieu_7::khoan_7::diem_c::0164"],
            }
        ],
        "issue_expected_citations": {"issue_1": ["ND-168-2024::dieu_7::khoan_7::diem_c::0164"]},
        "forbidden_citations": ["ND-168-2024::dieu_7::khoan_3::diem_a::0144"],
        "source_provenance": {
            "origin": "real_corpus",
            "author": "author-a",
            "verified_against": "data/laws/chunks/corpus_v1_chunks.jsonl",
            "verified_at": "2026-07-07",
        },
        "review": {
            "devil_advocate_status": "pending",
            "source_check_status": "pending",
            "human_approval": "pending",
            "reviewer": "",
        },
    }


def _write_gold(path: Path, cases):
    path.write_text(yaml.safe_dump({"cases": cases}, allow_unicode=True, sort_keys=False), encoding="utf-8")


def test_rf2_gold_integrity_passes_small_valid_fixture_without_leaking_raw_query(tmp_path):
    gold = tmp_path / "gold.yaml"
    out_dir = tmp_path / "out"
    _write_gold(gold, [_base_case()])

    assert gate.main(["--gold", str(gold), "--out-dir", str(out_dir), "--min-cases", "1", "--min-critical-group-count", "0", "--ci"]) == 0

    report = json.loads((out_dir / "report.json").read_text(encoding="utf-8"))
    rows = [json.loads(line) for line in (out_dir / "rows.jsonl").read_text(encoding="utf-8").splitlines()]
    artifact_text = "\n".join(path.read_text(encoding="utf-8") for path in out_dir.rglob("*") if path.is_file())
    assert report["decision"] == "rf2_gold_integrity_pass"
    assert rows[0]["query_sha256"]
    assert "question" not in rows[0]
    assert "RF1_RAW_QUERY_SHOULD_NOT_LEAK" not in artifact_text


def test_rf2_gold_integrity_blocks_missing_issue_citation(tmp_path):
    gold = tmp_path / "gold.yaml"
    case = _base_case()
    case.pop("issue_expected_citations")
    _write_gold(gold, [case])

    report = gate.evaluate_gold(gold_paths=[gold], min_cases=1, min_critical_group_count=0)

    assert report["decision"] == "rf2_gold_integrity_blocked"
    assert report["checks"]["rf2_required_fields_present"] is False
    assert any(issue["code"] == "missing_rf2_field" for issue in report["issues"])


def test_rf2_gold_integrity_detects_split_leakage_by_intent_group(tmp_path):
    gold = tmp_path / "gold.yaml"
    first = _base_case()
    second = copy.deepcopy(first)
    second["id"] = "rf2_test_case_other_split"
    second["split"] = "test"
    _write_gold(gold, [first, second])

    report = gate.evaluate_gold(gold_paths=[gold], min_cases=1, min_critical_group_count=0)

    assert report["decision"] == "rf2_gold_integrity_blocked"
    assert report["checks"]["duplicate_or_split_leakage_zero"] is False
