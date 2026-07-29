"""Fail-closed RF15 release-manifest preflight gate."""
from __future__ import annotations

import argparse
import json
import subprocess
from pathlib import Path

from traffic_eval.gates.rf15_canary_authorization import (
    DEFAULT_EVIDENCE_DIR,
    build_authorization_report,
)
from traffic_eval.rf15_coverage.execution_contract import (
    build_canonical_text_tree,
    load_jsonl,
    sha256_canonical_text_file,
)
from traffic_eval.rf15_coverage.release_identity import rf15_release_tuple_sha256
from traffic_eval.gates.rf15_execution_contract_gate import build_report as execution_contract_report
from traffic_eval.gates.rf15_profile_registry_gate import build_report as profile_registry_report
from traffic_eval.gates.rf15_disposition_coverage_gate import build_report as disposition_report

DEFAULT_MANIFEST = Path("data/laws/eval/rf15/fixtures/rf15_release_manifest.json")


def build_report(
    manifest_path: Path = DEFAULT_MANIFEST,
    *,
    evidence_dir: Path = DEFAULT_EVIDENCE_DIR,
) -> dict[str, object]:
    errors: list[str] = []
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {"decision": "rf15_release_preflight_blocked", "errors": ["manifest_unreadable"]}
    if manifest.get("schema_version") != "rf15-release-manifest-v3":
        errors.append("manifest_schema_invalid")
    if manifest.get("hash_mode") != "canonical_lf_sha256":
        errors.append("manifest_hash_mode_invalid")
    try:
        computed_release_tuple = rf15_release_tuple_sha256(manifest)
    except (TypeError, ValueError):
        computed_release_tuple = ""
        errors.append("release_tuple_invalid")
    if computed_release_tuple != manifest.get("release_tuple_sha256"):
        errors.append("release_tuple_hash_mismatch")
    for name in ("fixture", "contract"):
        entry = manifest.get(name)
        if not isinstance(entry, dict):
            errors.append(f"{name}_missing")
            continue
        path = Path(str(entry.get("path") or ""))
        if not path.is_file():
            errors.append(f"{name}_file_missing")
        elif sha256_canonical_text_file(path) != entry.get("sha256"):
            errors.append(f"{name}_hash_mismatch")
        else:
            try:
                if len(load_jsonl(path)) != entry.get("case_count"):
                    errors.append(f"{name}_case_count_mismatch")
            except (OSError, UnicodeDecodeError, ValueError, json.JSONDecodeError):
                errors.append(f"{name}_content_invalid")
    for name in ("promotion_manifest", "profile_registry"):
        entry = manifest.get(name)
        if not isinstance(entry, dict):
            errors.append(f"{name}_missing")
            continue
        path = Path(str(entry.get("path") or ""))
        if not path.is_file():
            errors.append(f"{name}_file_missing")
        elif sha256_canonical_text_file(path) != entry.get("sha256"):
            errors.append(f"{name}_hash_mismatch")
    corpus = manifest.get("runtime_corpus")
    if not isinstance(corpus, dict):
        errors.append("runtime_corpus_missing")
    else:
        corpus_path = Path(str(corpus.get("manifest_path") or ""))
        if not corpus_path.is_file():
            errors.append("runtime_corpus_manifest_missing")
        elif sha256_canonical_text_file(corpus_path) != corpus.get("manifest_sha256"):
            errors.append("runtime_corpus_manifest_hash_mismatch")
        else:
            try:
                corpus_payload = json.loads(corpus_path.read_text(encoding="utf-8"))
            except (OSError, UnicodeDecodeError, json.JSONDecodeError):
                errors.append("runtime_corpus_manifest_invalid")
            else:
                if corpus_payload.get("corpus_version") != corpus.get("release_id"):
                    errors.append("runtime_corpus_release_mismatch")
                if corpus_payload.get("fingerprint") != corpus.get("fingerprint"):
                    errors.append("runtime_corpus_fingerprint_mismatch")
                content_tree = corpus.get("content_tree")
                manifest_files = corpus_payload.get("files")
                if (
                    not isinstance(content_tree, dict)
                    or not isinstance(manifest_files, list)
                    or not manifest_files
                    or any(
                        not isinstance(item, dict)
                        or not isinstance(item.get("path"), str)
                        or not item["path"].strip()
                        for item in manifest_files
                    )
                ):
                    errors.append("runtime_corpus_content_tree_missing")
                else:
                    try:
                        expected_paths = [
                            item["path"]
                            for item in manifest_files
                        ]
                        observed_tree = build_canonical_text_tree(
                            corpus_path.parent,
                            expected_paths,
                        )
                    except (OSError, TypeError, ValueError):
                        errors.append("runtime_corpus_content_tree_invalid")
                    else:
                        if observed_tree != content_tree:
                            errors.append("runtime_corpus_content_tree_mismatch")
    runtime = manifest.get("runtime")
    if not isinstance(runtime, dict) or not all(
        str(runtime.get(key) or "").strip()
        for key in ("runtime_version", "prompt_version", "default_model_id")
    ):
        errors.append("runtime_identity_invalid")
    controls = manifest.get("required_controls")
    if not isinstance(controls, dict) or controls.get("rollback_retriever") != "bm25_safe_router":
        errors.append("rollback_control_invalid")
    if not isinstance(controls, dict) or controls.get("rf11_legal_location_only") is not True:
        errors.append("rf11_scope_control_invalid")
    # The manifest pins the reviewed RF15 runtime baseline.  The preflight
    # gate itself may be committed later, so require the pinned commit to be
    # an ancestor of HEAD rather than requiring an impossible self-reference.
    baseline = str(manifest.get("git_commit") or "")
    if not baseline or subprocess.run(
        ["git", "merge-base", "--is-ancestor", baseline, "HEAD"],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        check=False,
    ).returncode != 0:
        errors.append("git_commit_mismatch")
    subgates = {
        "execution_contract": execution_contract_report(
            fixture=Path(str(dict(manifest.get("fixture") or {}).get("path") or "")),
            contract=Path(str(dict(manifest.get("contract") or {}).get("path") or "")),
        ),
        "profile_registry": profile_registry_report(),
        "disposition_coverage": disposition_report(),
    }
    for name, report in subgates.items():
        if not str(report.get("decision") or "").endswith("_pass"):
            errors.append(f"subgate_blocked:{name}")
    authorization = build_authorization_report(
        release_tuple_sha256=computed_release_tuple,
        evidence_dir=evidence_dir,
    )
    canary_authorized = not errors and authorization["authorized"] is True
    return {
        "decision": "rf15_release_preflight_pass" if not errors else "rf15_release_preflight_blocked",
        "errors": errors,
        "subgates": subgates,
        "release_tuple_sha256": computed_release_tuple or None,
        "canary_authorized": canary_authorized,
        "authorization": authorization,
        "blocking_external_evidence": list(authorization["blockers"]),
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--manifest", type=Path, default=DEFAULT_MANIFEST)
    parser.add_argument("--evidence-dir", type=Path, default=DEFAULT_EVIDENCE_DIR)
    args = parser.parse_args()
    report = build_report(args.manifest, evidence_dir=args.evidence_dir)
    print(json.dumps(report, ensure_ascii=False, sort_keys=True))
    return 0 if not report["errors"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
