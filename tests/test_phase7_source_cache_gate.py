import json
from pathlib import Path

import yaml

from traffic_eval.gates.phase7_source_cache_gate import main


def _write_jsonl(path: Path, rows: list[dict]) -> None:
    path.write_text("\n".join(json.dumps(row, ensure_ascii=False) for row in rows) + "\n", encoding="utf-8")


def test_phase7_gate_writes_artifacts_with_mock_gemini(tmp_path):
    chunk_id = "DOC-1::dieu_1::0001"
    chunks = tmp_path / "chunks.jsonl"
    _write_jsonl(
        chunks,
        [
            {
                "chunk_id": chunk_id,
                "doc_id": "DOC-1",
                "official_symbol": "1/2026/TT",
                "title": "Doc 1",
                "topics": ["penalty_points"],
                "article_path": {"article": "Dieu 1"},
                "text": "Muc phat la 100 dong.",
                "enriched_text": "DOC-1 Muc phat la 100 dong.",
            }
        ],
    )
    manifest = tmp_path / "manifest.yaml"
    manifest.write_text(
        yaml.safe_dump(
            {
                "entries": [
                    {
                        "relative_path": "DOC-1.pdf",
                        "doc_id": "DOC-1",
                        "official_symbol": "1/2026/TT",
                        "title": "Doc 1",
                        "status": "active",
                    }
                ]
            }
        ),
        encoding="utf-8",
    )
    lookup = tmp_path / "lookup.json"
    lookup.write_text("{}", encoding="utf-8")
    bm25 = tmp_path / "bm25.json"
    bm25.write_text("{}", encoding="utf-8")
    validity = tmp_path / "validity.yaml"
    validity.write_text("documents: {}\nchunks: {}\n", encoding="utf-8")
    gold = tmp_path / "gold.yaml"
    gold.write_text(
        yaml.safe_dump(
            {
                "cases": [
                    {
                        "id": "case-1",
                        "split": "dev",
                        "question": "Muc phat la bao nhieu?",
                        "answerable": True,
                        "domain": "penalty_points",
                        "reasoning_type": "single_hop",
                        "required_facts": [{"text": "Muc phat la 100 dong.", "supported_by": [chunk_id]}],
                        "expected_citations": [chunk_id],
                        "forbidden_claims": ["Muc phat la 200 dong."],
                    }
                ]
            },
            sort_keys=False,
        ),
        encoding="utf-8",
    )
    out_dir = tmp_path / "out"

    rc = main(
        [
            "--gold",
            str(gold),
            "--chunks",
            str(chunks),
            "--manifest",
            str(manifest),
            "--lookup",
            str(lookup),
            "--bm25",
            str(bm25),
            "--validity",
            str(validity),
            "--out-dir",
            str(out_dir),
            "--retriever",
            "bm25_safe_router",
            "--top-k",
            "1",
            "--rank-depth",
            "1",
            "--max-context-chunks",
            "1",
        ]
    )

    assert rc == 0
    report = json.loads((out_dir / "phase7-report.json").read_text(encoding="utf-8"))
    assert report["decision"] == "phase7_pass_shadow_only"
    assert report["checks"]["source_verification_pass_rate_100"] is True
    assert (out_dir / "phase7-summary.md").exists()
    assert (out_dir / "phase7-cases.csv").exists()
    assert (out_dir / "phase7-debug-replay.jsonl").exists()
