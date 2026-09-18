"""Fail-closed, offline freeze of a reviewed sealed holdout candidate."""

from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import subprocess
import tempfile
from urllib.parse import unquote, urlparse
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

import fitz
import yaml

from scripts.audit_sealed_holdout_v2_9router import PROMPTS, case_citation_ids
from scripts.build_sealed_holdout_v2_review import build_review_queue, load_review_inputs, resolve_pdf_paths, validate_decisions
from traffic_eval.holdout_v2.registry import build_registry, case_overlap_reasons
from traffic_eval.holdout_v2.validation import HOLDOUT_V2_QUOTAS, validate_candidate
from traffic_rag.query_understanding.legal_evidence_profiles import PROFILES


DEFAULT_PROTOCOL = {
    "candidate_variant": "hybrid_bm25_full_e5_base_structural_anchor_structural_children_rrf",
    "retrieval_top_k": 10, "context_chunks": 18, "context_chars": 1200,
    "answer_model": "ag/gemini-3-flash", "temperature": 0,
    "thresholds": {
        "any_recall_at_10": .95, "mean_relevant_chunk_recall_at_10": .85,
        "supporting_doc_recall_at_10": .95, "per_group_any_recall_at_10": .80,
        "citation_faithfulness_rate": .98, "expected_citation_hit_rate": .95,
        "mean_required_fact_coverage": .90, "insufficient_context_ack_rate": .90,
        "unsupported_decisive_claim_count": 0, "retrieval_latency_ms_p95": 500.0,
        "answer_latency_ms_p95": 20000.0, "api_error_rate": .05,
    },
    "individual_retry_allowed": False,
    "infrastructure_failure": "Invalidate whole run above API error threshold; retry only after documented root cause.",
}


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _tree_sha(path: Path) -> str:
    if path.is_file():
        return _sha(path)
    if not path.is_dir():
        raise ValueError("vector cache missing")
    files = sorted(p for p in path.rglob("*") if p.is_file())
    if not files:
        raise ValueError("vector cache empty")
    digest = hashlib.sha256()
    for file in files:
        digest.update(file.relative_to(path).as_posix().encode("utf-8"))
        digest.update(bytes.fromhex(_sha(file)))
    return digest.hexdigest()


def _json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def _rows(path: Path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def _check_audits(paths: tuple[Path, Path], cases: list[dict]) -> tuple[dict, dict]:
    ids = {case["id"] for case in cases}
    case_hashes = {case["id"]: hashlib.sha256(json.dumps(case, ensure_ascii=False, sort_keys=True).encode("utf-8")).hexdigest()
                   for case in cases}
    output = []
    for number, path in enumerate(paths, 1):
        rows = _rows(path)
        actual = [row.get("case_id") for row in rows]
        if len(rows) != len(ids) or len(set(actual)) != len(actual) or set(actual) != ids:
            raise ValueError(f"audit pass {number} coverage mismatch")
        expected_prompt = hashlib.sha256(PROMPTS[number].encode()).hexdigest()
        if any(row.get("audit_pass") != number or row.get("prompt_sha256") != expected_prompt
               or row.get("case_sha256") != case_hashes.get(row.get("case_id"))
               or row.get("verdict") not in {"pass", "risk", "fail"}
               or not str(row.get("model_id") or "").strip()
               or not isinstance(row.get("reasons"), list)
               or any(not isinstance(reason, str) for reason in row["reasons"])
               for row in rows):
            raise ValueError(f"audit pass {number} invalid row")
        output.append({row["case_id"]: row for row in rows})
    return output[0], output[1]


def _verify_pdf_pages(cases: list[dict], chunks: dict, pdf_dir: Path) -> None:
    doc_ids = {str(chunks[cid].get("doc_id") or "") for case in cases
               for cid in case_citation_ids(case) if cid in chunks}
    paths = resolve_pdf_paths(pdf_dir, doc_ids)
    for doc_id, uri in paths.items():
        parsed = urlparse(uri)
        raw_path = unquote(parsed.path)
        path = Path(raw_path.lstrip("/")) if os.name == "nt" else Path(raw_path)
        with fitz.open(path) as pdf:
            if not pdf.page_count:
                raise ValueError(f"empty PDF: {doc_id}")
            for case in cases:
                for cid in case_citation_ids(case):
                    chunk = chunks.get(cid)
                    if chunk and str(chunk.get("doc_id") or "") == doc_id:
                        page = chunk.get("page_start")
                        if not isinstance(page, int) or isinstance(page, bool) or not 1 <= page <= pdf.page_count:
                            raise ValueError(f"PDF page out of bounds: {doc_id}:{cid}")


def freeze_holdout(*, cases, validation, output_dir, inputs, protocol=None):
    """Freeze only from independently inspectable source paths; legacy claims are ignored."""
    root = Path(output_dir)
    frozen = root / "frozen"
    try:
        if frozen.exists() or (root / "official-run").exists():
            raise ValueError("existing frozen bundle or official run")
        required = ("candidate", "corpus", "vector_cache", "pdf_dir", "audit_1", "audit_2", "decisions", "observed", "generation_run")
        if any(key not in inputs for key in required):
            raise ValueError("missing independent freeze inputs")
        paths = {key: Path(inputs[key]) for key in required if key != "observed"}
        generation = _json(paths["generation_run"])
        if not generation.get("model") or generation.get("seed") is None or generation.get("accepted") != 60 \
                or generation.get("accepted_by_type") != HOLDOUT_V2_QUOTAS or not isinstance(generation.get("rejected"), list):
            raise ValueError("generation provenance incomplete")
        rejection_counts = Counter()
        for row in generation["rejected"]:
            if not isinstance(row, dict):
                raise ValueError("invalid generation rejection row")
            reasons = row.get("reasons", row.get("reason"))
            if isinstance(reasons, str):
                reasons = [reasons]
            if not isinstance(reasons, list) or not reasons or any(not isinstance(reason, str) or not reason for reason in reasons):
                raise ValueError("invalid generation rejection reason")
            rejection_counts.update(set(reasons))
        observed = [Path(value) for value in inputs["observed"]]
        if not observed or any(not path.is_file() for path in observed):
            raise ValueError("observed registry inputs missing")
        candidate = yaml.safe_load(paths["candidate"].read_text(encoding="utf-8"))
        source_cases = candidate["cases"]
        if not isinstance(source_cases, list) or not source_cases or len(source_cases) != len(cases) or source_cases != list(cases):
            raise ValueError("candidate mismatch")
        ids = [case.get("id") for case in source_cases]
        if any(not isinstance(case_id, str) or not case_id for case_id in ids) or len(ids) != len(set(ids)):
            raise ValueError("candidate IDs invalid")
        chunks_list = _rows(paths["corpus"])
        chunks = {str(row["chunk_id"]): row for row in chunks_list}
        if len(chunks) != len(chunks_list):
            raise ValueError("duplicate corpus chunk IDs")
        audit_1, audit_2 = _check_audits((paths["audit_1"], paths["audit_2"]), source_cases)
        _, merged = load_review_inputs(paths["candidate"], paths["audit_1"], paths["audit_2"])
        queue = build_review_queue(merged)
        decisions = _json(paths["decisions"])
        if not isinstance(decisions, list) or validate_decisions(decisions, queue):
            raise ValueError("human review incomplete")
        # An edit invalidates both model audits. Never trust a self-attested revalidation flag.
        if any(row["verdict"] != "approve" for row in decisions):
            raise ValueError("edits/rejects require replacement candidate and two fresh audits")
        reviewed = {row["case_id"] for row in decisions}
        if not set(queue) <= reviewed:
            raise ValueError("human review sample incomplete")
        if any(row["verdict"] != "pass" for audit in (audit_1, audit_2) for row in audit.values()):
            raise ValueError("unresolved audit risk")
        datasets = [yaml.safe_load(path.read_text(encoding="utf-8")) for path in observed]
        registry = build_registry(datasets=datasets, chunks_by_id=chunks,
                                  profile_targets={str(cid) for profile in PROFILES for cid in profile.target_chunk_ids})
        overlap = {case["id"]: case_overlap_reasons(case, registry, chunks) for case in source_cases}
        if any(overlap.values()):
            raise ValueError("contamination detected")
        _verify_pdf_pages(source_cases, chunks, paths["pdf_dir"])
        report = validate_candidate(cases=source_cases, chunks_by_id=chunks,
                                    pdf_doc_ids={str(row.get("doc_id") or "") for row in chunks.values()},
                                    registry=registry, audit_pass_1=audit_1, audit_pass_2=audit_2,
                                    reviewed_ids=reviewed, enforce_quota=True)
        if not report.pass_ or len(source_cases) != 60:
            raise ValueError("structural validation failed: " + ",".join(report.errors))
        if protocol is not None and protocol != DEFAULT_PROTOCOL:
            raise ValueError("protocol differs from preregistration")
        repo = Path(__file__).resolve().parents[2]
        commit = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=repo, text=True).strip()
        if not re.fullmatch(r"[0-9a-f]{40}", commit):
            raise ValueError("invalid git commit")
        script_paths = {name: repo / rel for name, rel in {
            "generator": "scripts/build_sealed_holdout_v2_candidate.py",
            "validator": "traffic_eval/holdout_v2/validation.py",
            "registry": "traffic_eval/holdout_v2/registry.py",
            "audit": "scripts/audit_sealed_holdout_v2_9router.py",
            "review": "scripts/build_sealed_holdout_v2_review.py",
            "freeze": "traffic_eval/holdout_v2/freeze.py",
            "config": "traffic_rag/query_understanding/legal_evidence_profiles.py",
            "retrieval_benchmark": "traffic_rag/eval_ablation/retrieval_benchmark.py",
            "answer_benchmark": "traffic_rag/eval_ablation/answer_benchmark.py",
            "retrieval_candidate": "traffic_eval/retrieval/phase4_targeted_rerank.py",
            "e5_candidate": "traffic_eval/retrieval/embedding_vector_ablation.py",
            "router_answer": "scripts/run_gold_scale_answer_9router.py",
            "official_run": "traffic_eval/holdout_v2/official_run.py",
            "official_adapter": "traffic_eval/holdout_v2/official_adapter.py",
            "official_cli": "scripts/run_sealed_holdout_v2.py",
        }.items()}
        root.mkdir(parents=True, exist_ok=True)
        staged = Path(tempfile.mkdtemp(prefix=".frozen-", dir=root))
        try:
            (staged / "holdout.yaml").write_text(yaml.safe_dump({"cases": source_cases}, allow_unicode=True, sort_keys=True), encoding="utf-8")
            (staged / "protocol.json").write_text(json.dumps(DEFAULT_PROTOCOL, ensure_ascii=False, indent=2, sort_keys=True), encoding="utf-8")
            contamination = {"overlap_count": 0, "rejected_by_reason": dict(sorted(rejection_counts.items())),
                             "rejected_total": len(generation["rejected"]), "checked_cases": 60}
            (staged / "contamination-report.json").write_text(json.dumps(contamination, indent=2), encoding="utf-8")
            hashes = {name: _sha(staged / name) for name in ("holdout.yaml", "protocol.json", "contamination-report.json")}
            manifest = {"freeze_commit": commit, "frozen_at": datetime.now(timezone.utc).isoformat(),
                        "official_run_count": 0, "case_count": 60,
                        "question_type_counts": dict(Counter(case["question_type"] for case in source_cases)),
                        "answerable_counts": dict(Counter(str(case.get("answerable")) for case in source_cases)),
                        "human_review_count": len(reviewed), "human_review_ids": sorted(reviewed),
                        "audit_models": sorted({row["model_id"] for audit in (audit_1, audit_2) for row in audit.values()}),
                        "generation": generation,
                        "hashes": hashes, "corpus_sha256": _sha(paths["corpus"]),
                        "vector_cache_sha256": _tree_sha(paths["vector_cache"]),
                        "vector_cache_path": str(paths["vector_cache"].resolve()),
                        "source_hashes": {key: _sha(path) for key, path in paths.items() if path.is_file()},
                        "source_paths": {key: str(path.resolve()) for key, path in paths.items() if path.is_file()},
                        "observed_hashes": {str(path.resolve()): _sha(path) for path in observed},
                        "script_hashes": {name: _sha(path) for name, path in script_paths.items()}}
            (staged / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True), encoding="utf-8")
            (staged / "manifest.sha256").write_text(_sha(staged / "manifest.json") + "\n", encoding="utf-8")
            staged.rename(frozen)
        finally:
            if staged.exists():
                shutil.rmtree(staged)
        return {"frozen": True, "path": str(frozen)}
    except (ValueError, KeyError, TypeError, OSError, fitz.FileDataError) as exc:
        return {"frozen": False, "errors": [str(exc)]}


def verify_frozen_bundle(output_dir, *, expected_manifest_sha256: str | None = None):
    """Check integrity against current files; operator must anchor manifest digest externally."""
    frozen = Path(output_dir) / "frozen"
    try:
        manifest = _json(frozen / "manifest.json")
        if expected_manifest_sha256 is not None and _sha(frozen / "manifest.json") != expected_manifest_sha256:
            raise ValueError("operator manifest anchor mismatch")
        if (frozen / "manifest.sha256").read_text(encoding="utf-8").strip() != _sha(frozen / "manifest.json"):
            raise ValueError("manifest checksum mismatch")
        if manifest.get("official_run_count") != 0:
            raise ValueError("run count changed")
        for name, digest in manifest["hashes"].items():
            if name not in {"holdout.yaml", "protocol.json", "contamination-report.json"} or _sha(frozen / name) != digest:
                raise ValueError(f"checksum mismatch: {name}")
        if set(manifest["hashes"]) != {"holdout.yaml", "protocol.json", "contamination-report.json"}:
            raise ValueError("incomplete checksums")
        if _json(frozen / "protocol.json") != DEFAULT_PROTOCOL:
            raise ValueError("protocol mismatch")
        if manifest.get("case_count") != 60 or manifest.get("question_type_counts") != HOLDOUT_V2_QUOTAS:
            raise ValueError("manifest quota mismatch")
        source_paths = manifest["source_paths"]
        source_hashes = manifest["source_hashes"]
        if set(source_paths) != set(source_hashes) or not source_paths:
            raise ValueError("source manifest incomplete")
        for key, path in source_paths.items():
            if _sha(Path(path)) != source_hashes[key]:
                raise ValueError(f"source changed: {key}")
        if source_hashes.get("corpus") != manifest.get("corpus_sha256"):
            raise ValueError("corpus hash mismatch")
        for path, digest in manifest["observed_hashes"].items():
            if _sha(Path(path)) != digest:
                raise ValueError("observed source changed")
        if _tree_sha(Path(manifest["vector_cache_path"])) != manifest["vector_cache_sha256"]:
            raise ValueError("vector cache changed")
        repo = Path(__file__).resolve().parents[2]
        scripts = {
            "generator": "scripts/build_sealed_holdout_v2_candidate.py",
            "validator": "traffic_eval/holdout_v2/validation.py",
            "registry": "traffic_eval/holdout_v2/registry.py",
            "audit": "scripts/audit_sealed_holdout_v2_9router.py",
            "review": "scripts/build_sealed_holdout_v2_review.py",
            "freeze": "traffic_eval/holdout_v2/freeze.py",
            "config": "traffic_rag/query_understanding/legal_evidence_profiles.py",
            "retrieval_benchmark": "traffic_rag/eval_ablation/retrieval_benchmark.py",
            "answer_benchmark": "traffic_rag/eval_ablation/answer_benchmark.py",
            "retrieval_candidate": "traffic_eval/retrieval/phase4_targeted_rerank.py",
            "e5_candidate": "traffic_eval/retrieval/embedding_vector_ablation.py",
            "router_answer": "scripts/run_gold_scale_answer_9router.py",
            "official_run": "traffic_eval/holdout_v2/official_run.py",
            "official_adapter": "traffic_eval/holdout_v2/official_adapter.py",
            "official_cli": "scripts/run_sealed_holdout_v2.py",
        }
        if set(manifest["script_hashes"]) != set(scripts):
            raise ValueError("script manifest incomplete")
        for key, rel in scripts.items():
            if _sha(repo / rel) != manifest["script_hashes"][key]:
                raise ValueError(f"load-bearing code changed: {key}")
        return {"passed": True}
    except (ValueError, KeyError, OSError) as exc:
        return {"passed": False, "errors": [str(exc)]}
