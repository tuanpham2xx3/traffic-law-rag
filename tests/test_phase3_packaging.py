"""Phase 3 verification tests for canonical ONNX packaging, env defaults, and local scripts."""

from __future__ import annotations

import hashlib
import json
import math
import subprocess
from pathlib import Path

import pytest

from traffic_rag.config import load_production_config
from traffic_rag.runtime.gemini import load_env_file
from traffic_rag.runtime.onnx_reranker import OnnxCrossEncoderReranker
from traffic_rag.runtime.retriever import config_from_env

REPO_ROOT = Path(__file__).resolve().parents[1]
MODEL_DIR = REPO_ROOT / "models" / "legal-reranker-int8"
MANIFEST_PATH = MODEL_DIR / "MANIFEST.json"

REQUIRED_MODEL_FILES = {
    "model-int8.onnx",
    "config.json",
    "sentencepiece.bpe.model",
    "special_tokens_map.json",
    "tokenizer.json",
    "tokenizer_config.json",
}

REMOVED_DUPLICATE_ONNX_PATHS = (
    REPO_ROOT / "reports" / "train332-colab-v1" / "baseline" / "model-int8.onnx",
    REPO_ROOT / "reports" / "train332-colab-v2" / "baseline" / "model-int8.onnx",
    REPO_ROOT / "reports" / "train382-experiment-bundle-v1" / "baseline" / "model-int8.onnx",
)


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def test_canonical_model_manifest_and_hashes_match() -> None:
    assert MANIFEST_PATH.is_file()
    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))

    assert manifest["model_id"] == "legal-reranker-int8"
    assert manifest["model_file"] == "model-int8.onnx"

    entries = manifest["files"]
    assert isinstance(entries, list)
    recorded_names = {item["path"] for item in entries}
    assert REQUIRED_MODEL_FILES.issubset(recorded_names)

    gitignored_weights = {"model-int8.onnx", "tokenizer.json"}
    for item in entries:
        target = MODEL_DIR / item["path"]
        if not target.is_file() and item["path"] in gitignored_weights:
            continue
        assert target.is_file(), f"Missing packaged file: {target}"
        assert target.stat().st_size == item["size_bytes"]
        assert _sha256_file(target) == item["sha256"]


def test_large_model_artifacts_are_gitignored() -> None:
    ten_mb = 10 * 1024 * 1024
    for path in MODEL_DIR.rglob("*"):
        if not path.is_file() or path.stat().st_size < ten_mb:
            continue
        rel = path.relative_to(REPO_ROOT).as_posix()
        res = subprocess.run(
            ["git", "-C", str(REPO_ROOT), "check-ignore", "-q", rel],
            check=False,
        )
        assert res.returncode == 0, f"Large file >= 10 MB is not gitignored: {rel}"


def test_duplicate_onnx_files_removed() -> None:
    for duplicate in REMOVED_DUPLICATE_ONNX_PATHS:
        assert not duplicate.exists(), f"Duplicate ONNX file still exists: {duplicate}"


def test_onnx_cross_encoder_reranker_loads_and_scores_canonical_model() -> None:
    model_path = MODEL_DIR / "model-int8.onnx"
    if not model_path.is_file() or not (MODEL_DIR / "tokenizer.json").is_file():
        pytest.skip("Canonical ONNX weights not present in clean git checkout")
    reranker = OnnxCrossEncoderReranker(model_path)
    scores = reranker.score(
        "Vượt đèn đỏ bị phạt bao nhiêu tiền?",
        [
            "Phạt tiền từ 18.000.000 đồng đến 20.000.000 đồng đối với người điều khiển xe ô tô không chấp hành hiệu lệnh của đèn tín hiệu giao thông.",
            "Thủ tục cấp đổi giấy phép lái xe hạng B1 thực hiện tại cơ quan công an.",
        ],
    )
    assert len(scores) == 2
    assert all(isinstance(score, float) and math.isfinite(score) for score in scores)
    assert scores[0] > scores[1]


def test_env_example_documents_opt_in_p4_flags_and_parses_cleanly() -> None:
    env_example = REPO_ROOT / ".env.example"
    assert env_example.is_file()
    values = load_env_file(env_example)

    for key in (
        "TRAFFIC_RAG_RERANKER_ENABLED",
        "TRAFFIC_RAG_RERANKER_MODEL_PATH",
        "TRAFFIC_RAG_CLAIM_EVIDENCE_UNION_ENABLED",
        "TRAFFIC_RAG_ARTICLE_CLAUSE_EXPANSION_ENABLED",
        "TRAFFIC_RAG_ARTICLE_CLAUSE_PULL_MAX",
    ):
        assert key in values, f"Missing {key} in .env.example"

    assert values["TRAFFIC_RAG_RERANKER_MODEL_PATH"] == "models/legal-reranker-int8/model-int8.onnx"

    retriever_cfg = config_from_env(values)
    assert retriever_cfg.reranker_enabled is False
    assert retriever_cfg.claim_evidence_union_enabled is False
    assert retriever_cfg.article_clause_expansion_enabled is False
    assert retriever_cfg.article_clause_pull_max_per_article == 3

    prod_cfg = load_production_config(values)
    assert prod_cfg.claim_evidence_union_enabled is False
    assert prod_cfg.article_clause_expansion_enabled is False
    assert prod_cfg.article_clause_pull_max_per_article == 3


def test_verify_script_and_deploy_references_present() -> None:
    verify_script = REPO_ROOT / "scripts" / "verify_and_run_local.ps1"
    assert verify_script.is_file()
    script_text = verify_script.read_text(encoding="utf-8")
    assert "-VerifyOnly" in script_text or "[switch]$VerifyOnly" in script_text
    assert "MANIFEST.json" in script_text
    assert "traffic_rag.corpus_release" in script_text

    promote_script = REPO_ROOT / "deploy" / "local-production-like" / "promote-current-workspace.ps1"
    promote_text = promote_script.read_text(encoding="utf-8")
    assert "traffic-rag-production-runtime-v5" in promote_text
    assert "r2-runtime-adapter-v3-reference-anchors" in promote_text
