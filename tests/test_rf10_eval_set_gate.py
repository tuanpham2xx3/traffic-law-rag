import json
from pathlib import Path

import yaml

from traffic_eval.gates.rf10_eval_set_gate import build_report, write_artifacts
from traffic_rag.eval_ablation.schemas import MODEL_LOCK, normalize_case


def test_normalize_case_maps_validity_and_citation_fields(tmp_path: Path) -> None:
    source = tmp_path / "gold.yaml"
    source.write_text("cases: []\n", encoding="utf-8")
    case = {
        "id": "val_case",
        "query": "Nghị định 168 còn hiệu lực không?",
        "category": "validity_effective_date",
        "required_facts": ["Có hiệu lực."],
        "relevant_chunk_ids": ["ND-168-2024::dieu_53::khoan_1::0981"],
        "expected_status_at_query_time": "active",
    }

    normalized = normalize_case(case, source).to_dict()

    assert normalized["query_group"] == "validity_guard"
    assert normalized["expected_route_family"] == "exact_validity"
    assert normalized["expected_validity_behavior"] == "current"
    assert normalized["expected_articles"] == ["dieu_53"]
    assert normalized["expected_clauses"] == ["khoan_1"]


def test_normalize_case_maps_scenario_validity_when_validity_is_situational(tmp_path: Path) -> None:
    source = tmp_path / "gold.yaml"
    source.write_text("cases: []\n", encoding="utf-8")
    case = {
        "id": "license_expired",
        "query": "Giay phep lai xe het han thi con hieu luc khong?",
        "category": "validity_license",
        "expected_status_at_query_time": "invalid",
        "required_facts": ["Expired license is not valid."],
        "relevant_chunk_ids": ["LAW-TTATGTDB-2024::dieu_57::khoan_7::diem_a::0351"],
    }

    normalized = normalize_case(case, source).to_dict()

    assert normalized["query_group"] == "scenario_validity"
    assert normalized["expected_route_family"] == "scenario"
    assert normalized["expected_validity_behavior"] == "expired"


def test_normalize_case_uses_supporting_text_as_retrieval_only_fact(tmp_path: Path) -> None:
    source = tmp_path / "gold.yaml"
    source.write_text("cases: []\n", encoding="utf-8")
    case = {
        "id": "retrieval_case",
        "question": "Xe máy vượt đèn đỏ bị phạt theo căn cứ nào?",
        "supporting_text": ["Mức phạt nằm trong Điều 7 Nghị định 168/2024/NĐ-CP."],
        "relevant_chunk_ids": ["ND-168-2024::dieu_7::khoan_7::diem_c::0164"],
    }

    normalized = normalize_case(case, source).to_dict()

    assert normalized["expected_required_facts"] == [
        "Mức phạt nằm trong Điều 7 Nghị định 168/2024/NĐ-CP."
    ]
    assert "expected_required_facts" not in normalized["missing_gold_fields"]


def test_eval_set_gate_writes_normalization_artifacts(tmp_path: Path) -> None:
    source = tmp_path / "gold.yaml"
    source.write_text(
        yaml.safe_dump(
            {
                "cases": [
                    {
                        "id": "scenario",
                        "query": "Tôi đi xe máy vượt đèn đỏ thì sao?",
                        "group": "single_action_scenario",
                        "required_facts": ["Mức phạt xe máy vượt đèn đỏ."],
                        "relevant_chunk_ids": ["ND-168-2024::dieu_7::khoan_7::diem_c::0164"],
                    }
                ]
            },
            allow_unicode=True,
        ),
        encoding="utf-8",
    )
    out_dir = tmp_path / "out"

    report = build_report([source], min_final_cases=100)
    write_artifacts(out_dir, report)

    normalized = json.loads((out_dir / "eval_cases_normalized.json").read_text(encoding="utf-8"))
    assert report["decision"] == "rf10_eval_set_needs_gold_review"
    assert report["summary"]["case_count"] == 1
    assert normalized[0]["query_group"] == "natural_scenario"
    assert (out_dir / "eval_set_freeze_report.md").is_file()
    assert (out_dir / "missing_requirements.json").is_file()
    missing = json.loads((out_dir / "missing_requirements.json").read_text(encoding="utf-8"))
    assert {row["requirement"] for row in missing["missing"]} >= {
        "case_count_min_final",
        "required_fact_gold_min_threshold",
    }
    assert MODEL_LOCK == "gemini-3.1-flash-lite"
