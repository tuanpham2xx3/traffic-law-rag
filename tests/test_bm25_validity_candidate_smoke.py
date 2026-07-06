import json
from pathlib import Path

import yaml

from traffic_eval.gates import bm25_validity_candidate_smoke as smoke
from traffic_rag.corpus_release import build_manifest, write_manifest


def _write_tiny_release(tmp_path: Path) -> tuple[Path, Path]:
    release = tmp_path / "release"
    release.mkdir()
    chunks = [
        {
            "chunk_id": "future",
            "doc_id": "TT-105-2026-BCA",
            "official_symbol": "105/2026/TT-BCA",
            "article_path": {"article": "Dieu 6"},
            "heading_chain": ["Dieu 6. Hieu luc thi hanh"],
            "text": "co hieu luc thi hanh dang ky xe",
            "effective_date": "2026-07-01",
            "effective_date_verified": True,
            "status_hint": "future_effective",
        },
        {
            "chunk_id": "current",
            "doc_id": "TT-79-2024-BCA",
            "official_symbol": "79/2024/TT-BCA",
            "article_path": {"article": "Dieu 38"},
            "heading_chain": ["Dieu 38. Hieu luc thi hanh"],
            "text": "co hieu luc thi hanh dang ky xe",
            "effective_date": "2025-01-01",
            "effective_date_verified": True,
            "status_hint": "in_force",
        },
    ]
    (release / "corpus_v1_chunks.jsonl").write_text(
        "\n".join(json.dumps(row, ensure_ascii=False) for row in chunks) + "\n",
        encoding="utf-8",
    )
    (release / "corpus_v1_bm25.json").write_text("{}\n", encoding="utf-8")
    (release / "corpus_v1_lookup.json").write_text("{}\n", encoding="utf-8")
    write_manifest(release, build_manifest(release, corpus_version="tiny-validity"))
    gold = tmp_path / "gold.yaml"
    gold.write_text(
        yaml.safe_dump(
            {
                "cases": [
                    {
                        "id": "tiny_validity",
                        "type": "validity_lookup",
                        "query": "dang ky xe co hieu luc khi nao",
                        "query_date": "2026-06-24",
                        "expected_chunk_id": "current",
                        "expected_location": {"doc_id": "TT-79-2024-BCA", "article": "38"},
                    }
                ]
            },
            sort_keys=False,
            allow_unicode=True,
        ),
        encoding="utf-8",
    )
    return release, gold


def test_tiny_smoke_gate_writes_required_artifacts(tmp_path: Path):
    release, gold = _write_tiny_release(tmp_path)
    out = tmp_path / "out"

    code = smoke.main(
        [
            "--release-dir",
            str(release),
            "--gold",
            str(gold),
            "--out-dir",
            str(out),
            "--min-exact-recall-at-10",
            "0",
            "--min-recall-at-10",
            "1",
            "--min-validity-recall-at-10",
            "1",
            "--max-latency-p95-ms",
            "10000",
            "--require-manifest",
            "--ci",
        ]
    )

    assert code == 0
    for name in ["report.json", "runs.jsonl", "summary.md", "decision.md"]:
        assert (out / name).is_file()
    report = json.loads((out / "report.json").read_text(encoding="utf-8"))
    assert report["decision"] == "candidate_smoke_pass"
    assert report["checks"]["query_strategy_normalized_rerank"] is True
    assert report["checks"]["query_date_applied"] is True
    assert "query" not in report["candidate"]["rows"][0]
