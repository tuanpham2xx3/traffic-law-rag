import json

import yaml

from traffic_eval.gates.rf15_claim_selector_holdout_gate import run_holdout


CHUNK_ID = "TT-79-2024-BCA::dieu_14::khoan_1::0001"


def _write_inputs(tmp_path, *, status: str = "frozen"):
    chunks = tmp_path / "chunks.jsonl"
    chunks.write_text(
        json.dumps(
            {
                "chunk_id": CHUNK_ID,
                "doc_id": "TT-79-2024-BCA",
                "content_hash": "sha256:test",
                "article_path": {"article": "Điều 14", "clause": "1"},
                "text": "Đăng ký xe trực tuyến được thực hiện trên dịch vụ công.",
            },
            ensure_ascii=False,
        )
        + "\n",
        encoding="utf-8",
    )
    holdout = tmp_path / "holdout.yaml"
    holdout.write_text(
        yaml.safe_dump(
            {
                "status": status,
                "approval_authority": "Gold Owner",
                "cases": [
                    {
                        "id": "H-001",
                        "question": "Đăng ký xe trực tuyến",
                        "answerable": True,
                        "expected_citations": [CHUNK_ID],
                    }
                ],
            },
            allow_unicode=True,
        ),
        encoding="utf-8",
    )
    return holdout, chunks


def test_frozen_holdout_passes_without_raw_question_in_artifacts(tmp_path) -> None:
    holdout, chunks = _write_inputs(tmp_path)
    result = run_holdout(holdout_path=holdout, chunks_path=chunks, out_dir=tmp_path / "out", hmac_key="test")

    assert result["report"]["decision"] == "pass"
    artifact_text = "\n".join(path.read_text(encoding="utf-8") for path in (tmp_path / "out").iterdir())
    assert "Đăng ký xe trực tuyến" not in artifact_text
    assert result["report"]["redaction"]["raw_query_persisted"] is False


def test_unfrozen_holdout_is_blocked(tmp_path) -> None:
    holdout, chunks = _write_inputs(tmp_path, status="draft")
    result = run_holdout(holdout_path=holdout, chunks_path=chunks, out_dir=tmp_path / "out", hmac_key="test")

    assert result["report"]["decision"] == "blocked_preflight"
