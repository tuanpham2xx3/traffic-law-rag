import json
from pathlib import Path

from traffic_rag.corpus_release import build_manifest, write_manifest
from traffic_eval.gates.bm25_validity_shadow_gate import (
    DECISION_ADVANCE_TO_CANARY,
    DECISION_KEEP_SHADOW,
    main,
)


def _write_jsonl(path: Path, rows: list[dict]) -> None:
    path.write_text("\n".join(json.dumps(row, ensure_ascii=False) for row in rows) + "\n", encoding="utf-8")


def _release(tmp_path: Path) -> Path:
    release = tmp_path / "release"
    release.mkdir()
    _write_jsonl(
        release / "corpus_v1_chunks.jsonl",
        [
            {
                "chunk_id": "ND-168-2024::dieu_32::khoan_1::diem_b::0583",
                "doc_id": "ND-168-2024",
                "title": "Nghi dinh 168",
                "text": "ND-168-2024 diem b khoan 1 Dieu 32 Nghi dinh 168 quy dinh ve kiem dinh khi thai xe may.",
                "article_path": {"article": "Dieu 32", "clause": "1", "point": "b"},
                "validity": {
                    "effective_date": "2025-01-01",
                    "effective_date_verified": True,
                    "status_hint": "conditional_effective_date",
                    "conditional_validity": {"special_case": True},
                },
                "effective_date": "2025-01-01",
                "effective_date_verified": True,
                "status_hint": "conditional_effective_date",
                "topics": ["vehicle_inspection"],
            }
        ],
    )
    (release / "corpus_v1_lookup.json").write_text("{}", encoding="utf-8")
    (release / "corpus_v1_bm25.json").write_text("{}", encoding="utf-8")
    write_manifest(release, build_manifest(release, corpus_version="test-release"))
    return release


def _gold(tmp_path: Path) -> Path:
    gold = tmp_path / "gold.yaml"
    gold.write_text(
        """
description: shadow gate fixture
default_query_date: "2026-07-06"
cases:
  - id: exact
    type: exact_citation_lookup
    query: "diem b khoan 1 Dieu 32 Nghi dinh 168 quy dinh gi"
    expected_chunk_id: "ND-168-2024::dieu_32::khoan_1::diem_b::0583"
    expected_location: {doc_id: "ND-168-2024", article: "32", clause: "1", point: "b"}
  - id: validity
    type: validity_lookup
    query: "diem b khoan 1 Dieu 32 Nghi dinh 168 co hieu luc khi nao"
    expected_chunk_id: "ND-168-2024::dieu_32::khoan_1::diem_b::0583"
    expected_location: {doc_id: "ND-168-2024", article: "32", clause: "1", point: "b"}
    expected_validity: {status_hint: "conditional_effective_date", conditional_special_case: true, effective_date_verified: true}
""".strip()
        + "\n",
        encoding="utf-8",
    )
    return gold


def test_bm25_validity_shadow_gate_keeps_shadow_without_owner_approval(tmp_path):
    out_dir = tmp_path / "shadow"

    rc = main(["--release-dir", str(_release(tmp_path)), "--gold", str(_gold(tmp_path)), "--out-dir", str(out_dir), "--ci"])

    assert rc == 0
    report = json.loads((out_dir / "report.json").read_text(encoding="utf-8"))
    assert report["decision"] == DECISION_KEEP_SHADOW
    assert report["scope"]["production_default_changed"] is False
    assert report["checks"]["control_served_in_shadow"] is True
    assert report["checks"]["exact_citation_included"] is True
    assert report["checks"]["exact_no_wrong_top1"] is True
    assert (out_dir / "runs.jsonl").exists()
    assert (out_dir / "summary.md").exists()
    assert (out_dir / "decision.md").exists()


def test_bm25_validity_shadow_gate_can_advance_only_with_owner_approval(tmp_path):
    out_dir = tmp_path / "shadow"

    rc = main(
        [
            "--release-dir",
            str(_release(tmp_path)),
            "--gold",
            str(_gold(tmp_path)),
            "--out-dir",
            str(out_dir),
            "--owner-approved",
            "--ci",
        ]
    )

    assert rc == 0
    report = json.loads((out_dir / "report.json").read_text(encoding="utf-8"))
    assert report["decision"] == DECISION_ADVANCE_TO_CANARY


def test_bm25_validity_shadow_artifacts_are_redacted(tmp_path):
    out_dir = tmp_path / "shadow"

    assert main(["--release-dir", str(_release(tmp_path)), "--gold", str(_gold(tmp_path)), "--out-dir", str(out_dir)]) == 0

    combined = "\n".join(path.read_text(encoding="utf-8") for path in out_dir.glob("*") if path.is_file())
    assert "raw_query" not in combined
    assert "raw_prompt" not in combined
    assert "provider_payload" not in combined
    assert "GEMINI_API_KEY" not in combined
