import argparse
from pathlib import Path

from traffic_eval.gates.rf10_setup_gate import build_inventory, write_artifacts
from traffic_rag.eval_ablation import schemas


def test_setup_gate_reports_missing_paths(tmp_path: Path) -> None:
    args = argparse.Namespace(
        clean_checkpoint="missing-rf10-test-tag",
        corpus_chunks=tmp_path / "missing_chunks.jsonl",
        bm25_index=tmp_path / "missing_bm25.json",
        lookup=tmp_path / "missing_lookup.json",
        corpus_manifest=tmp_path / "missing_manifest.json",
        validity_metadata=tmp_path / "missing_validity.yaml",
        location_metadata=tmp_path / "missing_documents.yaml",
        eval_source=[tmp_path / "missing_gold.yaml"],
        graphiti_evidence=[tmp_path / "missing_graphiti.json"],
        gemini_env=Path("config/gemini.keys.env"),
        retrieval_only_approved=True,
    )

    report = build_inventory(args)

    requirements = {row["requirement"] for row in report["missing"]}
    assert report["decision"] == "rf10_setup_blocked"
    assert "clean_checkpoint_tag" in requirements
    assert "corpus_chunks_path" in requirements
    assert "eval_set_gold_source" in requirements


def test_setup_gate_writes_phase_artifacts(tmp_path: Path) -> None:
    gemini_env = tmp_path / "gemini.keys.env"
    gemini_env.write_text(f"GEMINI_PRIMARY_MODEL={schemas.MODEL_LOCK}\n", encoding="utf-8")
    args = argparse.Namespace(
        clean_checkpoint=schemas.DEFAULT_CLEAN_CHECKPOINT,
        corpus_chunks=schemas.DEFAULT_CORPUS_CHUNKS,
        bm25_index=schemas.DEFAULT_BM25_INDEX,
        lookup=schemas.DEFAULT_LOOKUP,
        corpus_manifest=schemas.DEFAULT_CORPUS_MANIFEST,
        validity_metadata=schemas.DEFAULT_VALIDITY_METADATA,
        location_metadata=schemas.DEFAULT_LOCATION_METADATA,
        eval_source=list(schemas.DEFAULT_EVAL_SOURCES),
        graphiti_evidence=list(schemas.DEFAULT_GRAPHITI_EVIDENCE),
        gemini_env=gemini_env,
        retrieval_only_approved=True,
    )
    report = build_inventory(args)
    out_dir = tmp_path / "setup"
    write_artifacts(out_dir, report)

    assert (out_dir / "setup_inventory.json").is_file()
    assert (out_dir / "missing_requirements.json").is_file()
    assert (out_dir / "setup_summary.md").is_file()
    assert report["gemini"]["model_id"] == schemas.MODEL_LOCK
