import json
from pathlib import Path

import pytest
import yaml

from traffic_eval.gates import h2_final_retrieval_gate as h2


def test_validate_official_requires_h1_manifest_for_holdout():
    with pytest.raises(ValueError, match="requires --h1-manifest"):
        h2.validate_official_inputs([Path("evals/gold/h1/holdout-frozen.yaml")], None)


def test_valid_decisions_are_closed_set():
    assert h2.VALID_DECISIONS == {"final_retrieval_pass", "keep_frozen_control", "invalid_run"}


def _write_tiny_chunks_and_gold(tmp_path):
    chunks = tmp_path / "chunks.jsonl"
    chunks.write_text(
        json.dumps({"chunk_id": "c1", "doc_id": "LAW-DUONGBO-2024", "text": "Luat Duong bo hieu luc", "topics": []})
        + "\n",
        encoding="utf-8",
    )
    gold = tmp_path / "dev.yaml"
    gold.write_text(
        """
cases:
- id: tiny
  split: dev
  question: "Luat Duong bo hieu luc"
  expected_doc_ids: ["LAW-DUONGBO-2024"]
  relevant_chunk_ids: ["c1"]
""",
        encoding="utf-8",
    )
    return chunks, gold


def test_h2_tiny_gate_writes_required_artifacts(tmp_path):
    chunks, gold = _write_tiny_chunks_and_gold(tmp_path)
    out = tmp_path / "out"
    code = h2.main(["--mode", "rehearsal", "--chunks", str(chunks), "--gold", str(gold), "--out-dir", str(out)])
    assert code == 0
    for name in [
        "h2-control-run.jsonl",
        "h2-c1-run.jsonl",
        "h2-per-case-comparison.csv",
        "h2-metrics-summary.yaml",
        "h2-determinism-report.yaml",
        "h2-freeze-manifest.yaml",
        "h2-final-decision.md",
    ]:
        assert (out / name).is_file()
    summary = yaml.safe_load((out / "h2-metrics-summary.yaml").read_text(encoding="utf-8"))
    assert summary["decision"] in h2.VALID_DECISIONS


def test_protocol_validation_blocks_hash_mismatch(tmp_path):
    chunks, gold = _write_tiny_chunks_and_gold(tmp_path)
    protocol = tmp_path / "protocol.yaml"
    protocol.write_text(
        yaml.safe_dump(
            {
                "candidate": {"name": h2.CANDIDATE},
                "control": {"name": h2.CONTROL},
                "reference": {"name": h2.REFERENCE},
                "inputs": {"corpus": {"path": str(chunks), "sha256": "not-a-real-hash"}},
                "run_config": {"top_k": 10, "repeats": 3, "c2_reranker_allowed": False},
                "thresholds": {"sla_p95_ms": h2.SLA_P95_MS},
                "valid_decisions": sorted(h2.VALID_DECISIONS),
            },
            sort_keys=False,
        ),
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="protocol corpus hash mismatch"):
        h2.main(
            [
                "--mode",
                "rehearsal",
                "--chunks",
                str(chunks),
                "--gold",
                str(gold),
                "--protocol",
                str(protocol),
                "--out-dir",
                str(tmp_path / "out"),
            ]
        )


def test_official_refuses_nonempty_output_dir(tmp_path):
    chunks, gold = _write_tiny_chunks_and_gold(tmp_path)
    out = tmp_path / "official"
    out.mkdir()
    (out / "existing.txt").write_text("do not overwrite", encoding="utf-8")
    with pytest.raises(ValueError, match="already contains files"):
        h2.main(["--mode", "official", "--chunks", str(chunks), "--gold", str(gold), "--out-dir", str(out)])
