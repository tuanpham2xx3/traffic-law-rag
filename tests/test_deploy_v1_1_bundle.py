"""Verification tests for Traffic-RAG v1.1 deployment packaging and Daytona templates."""

from __future__ import annotations

from pathlib import Path
import tomllib

from tools.deploy.build_v1_1_release_bundle import is_forbidden_path, verify_onnx_manifest
from traffic_rag.config import SECRET_NAME_RE, load_production_config
from traffic_rag.runtime.gemini import load_env_file


REPO_ROOT = Path(__file__).resolve().parents[1]


def test_forbidden_path_guard_blocks_secrets_and_allows_templates() -> None:
    forbidden = (
        ".env",
        "config/gemini.keys.env",
        "config/r2.test.env",
        "config/telegram.test.env",
        "deploy/daytona/production.env",
        "deploy/cloudflare/.wrangler/cache/wrangler-account.json",
        "phapluat.pem",
        "secrets/prod.key",
        "state/runtime.sqlite3",
        "data/locked-test.jsonl",
        "reports/locked_test_receipt.json",
    )
    for rel in forbidden:
        assert is_forbidden_path(rel) is not None, f"expected '{rel}' to be blocked"

    allowed = (
        ".env.example",
        "deploy/daytona/production.env.example",
        "config/gemini.keys.env.example",
        "config/clarification_intents.yaml",
        "models/legal-reranker-int8/MANIFEST.json",
        "frontend/.env.example",
    )
    for rel in allowed:
        assert is_forbidden_path(rel) is None, f"expected '{rel}' to be allowed"


def test_pyproject_production_extras_include_onnx_runtime_deps() -> None:
    pyproject = tomllib.loads((REPO_ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    prod_deps = pyproject["project"]["optional-dependencies"]["production"]
    joined = "\n".join(prod_deps).lower()
    for pkg in ("fastapi", "uvicorn", "numpy", "onnxruntime", "tokenizers"):
        assert pkg in joined, f"missing '{pkg}' in [project.optional-dependencies].production"


def test_daytona_production_env_example_validates_v1_1_reranker_and_p4() -> None:
    env = load_env_file(REPO_ROOT / "deploy" / "daytona" / "production.env.example")
    assert env["TRAFFIC_RAG_RERANKER_ENABLED"] == "true"
    assert env["TRAFFIC_RAG_CLAIM_EVIDENCE_UNION_ENABLED"] == "true"
    assert env["TRAFFIC_RAG_ARTICLE_CLAUSE_EXPANSION_ENABLED"] == "true"
    assert env["TRAFFIC_RAG_PARSER_V2_MODE"] == "serve"
    assert env["TRAFFIC_RAG_RERANKER_MODEL_PATH"] == "/home/daytona/traffic-rag/models/legal-reranker-int8/model-int8.onnx"

    public_env = {
        name: value
        for name, value in env.items()
        if not (name.startswith("TRAFFIC_RAG_") and SECRET_NAME_RE.search(name))
    }
    public_env.pop("TRAFFIC_RAG_ENV", None)
    cfg = load_production_config(public_env)
    assert cfg.reranker_enabled is True
    assert cfg.claim_evidence_union_enabled is True
    assert cfg.article_clause_expansion_enabled is True


def test_canonical_onnx_manifest_verifies_sha256() -> None:
    model_dir = REPO_ROOT / "models" / "legal-reranker-int8"
    info = verify_onnx_manifest(model_dir, require_weights=False)
    assert info["file_count"] == 6
    assert info["verified_count"] >= 4
    assert info["model_file"] == "model-int8.onnx"
    assert info["model_sha256"] == "6e40bc00744e654b3b2fb9aa83200f35c82d548bfc8ffc510d69d453482e0052"
    if (model_dir / "model-int8.onnx").is_file() and (model_dir / "tokenizer.json").is_file():
        full_info = verify_onnx_manifest(model_dir, require_weights=True)
        assert full_info["weights_present"] is True
        assert full_info["verified_count"] == 6
