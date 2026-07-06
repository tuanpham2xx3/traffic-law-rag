import json
from pathlib import Path

import yaml

from traffic_corpus.chunking.gold_v2_migrate import convert_cases, main


def test_gold_v2_converter_remaps_chunk_id_by_canonical_location():
    chunks = [
        {
            "chunk_id": "TT-79-2024-BCA::dieu_6::khoan_3::0043",
            "doc_id": "TT-79-2024-BCA",
            "article_path": {"article": "Dieu 6", "clause": "3"},
            "text": "online registration",
            "validity": {},
        }
    ]
    cases = [
        {
            "id": "case",
            "split": "dev",
            "question": "dang ky xe online co can dua xe den kiem tra khong",
            "answerable": True,
            "domain": "vehicle_registration",
            "reasoning_type": "single_hop",
            "difficulty": "easy",
            "as_of_date": "2026-07-06",
            "expected_doc_ids": ["TT-79-2024-BCA"],
            "relevant_chunk_ids": ["TT-79-2024-BCA::dieu_6::khoan_3::0042"],
            "_source_path": "evals/gold/dev.yaml",
        },
        {
            "id": "refusal",
            "split": "dev",
            "question": "phi cau duong nam 2026 la bao nhieu",
            "answerable": False,
            "domain": "out_of_scope",
            "reasoning_type": "refusal",
            "relevant_chunk_ids": [],
        },
    ]
    converted, report = convert_cases(cases, chunks)
    assert report["input_cases"] == 2
    assert report["source_cases_converted"] == 1
    assert report["emitted_cases"] == 2
    assert report["converted_cases"] == 2
    assert report["skipped_cases"] == 1
    assert report["remapped_chunk_refs"] == 1
    assert converted[0]["expected_chunk_id"] == "TT-79-2024-BCA::dieu_6::khoan_3::0043"
    assert converted[0]["expected_location"] == {"doc_id": "TT-79-2024-BCA", "article": "6", "clause": "3"}
    assert converted[1]["type"] == "exact_citation_lookup"
    assert converted[1]["query"] == "khoan 3 Dieu 6 79/2024"
    assert converted[1]["expected_chunk_id"] == "TT-79-2024-BCA::dieu_6::khoan_3::0043"
    assert converted[1]["domain"] == "vehicle_registration"
    assert converted[1]["reasoning_type"] == "single_hop"
    assert converted[1]["difficulty"] == "easy"


def test_gold_v2_converter_cli_writes_yaml_and_reports(tmp_path):
    chunks_path = tmp_path / "chunks.jsonl"
    chunks = [
        {
            "chunk_id": "DOC::dieu_1::khoan_1::0001",
            "doc_id": "DOC",
            "article_path": {"article": "Dieu 1", "clause": "1"},
            "status_hint": "in_force",
            "effective_date": "2025-01-01",
            "effective_date_verified": True,
            "validity": {"status_hint": "in_force", "effective_date": "2025-01-01"},
        }
    ]
    chunks_path.write_text("\n".join(json.dumps(row, ensure_ascii=False) for row in chunks) + "\n", encoding="utf-8")
    gold_path = tmp_path / "gold.yaml"
    gold_path.write_text(
        yaml.safe_dump(
            {
                "cases": [
                    {
                        "id": "temporal",
                        "split": "validation",
                        "question": "van ban nay co hieu luc khi nao",
                        "answerable": True,
                        "domain": "validity_effective_date",
                        "reasoning_type": "temporal",
                        "difficulty": "medium",
                        "as_of_date": "2026-07-06",
                        "expected_doc_ids": ["DOC"],
                        "relevant_chunk_ids": ["DOC::dieu_1::khoan_1::0001"],
                    }
                ]
            },
            allow_unicode=True,
            sort_keys=False,
        ),
        encoding="utf-8",
    )
    out = tmp_path / "out.yaml"
    report_json = tmp_path / "report.json"
    report_md = tmp_path / "report.md"
    assert (
        main(
            [
                "--gold",
                str(gold_path),
                "--chunks",
                str(chunks_path),
                "--out",
                str(out),
                "--report-json",
                str(report_json),
                "--report-md",
                str(report_md),
            ]
        )
        == 0
    )
    written = yaml.safe_load(out.read_text(encoding="utf-8"))
    assert written["cases"][0]["type"] == "validity_lookup"
    assert written["cases"][0]["expected_validity"]["status_hint"] == "in_force"
    assert written["cases"][1]["type"] == "exact_citation_lookup"
    assert written["cases"][1]["query"] == "khoan 1 Dieu 1 DOC"
    assert report_json.exists()
    assert report_md.exists()
