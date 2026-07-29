"""Fail-closed RF15 release-manifest preflight gate."""
from __future__ import annotations

import argparse
import hashlib
import hmac
import json
import re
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
from traffic_eval.gates.rf15_runtime_contract_gate import (
    build_report as runtime_contract_report,
)
from traffic_rag.corpus_release import sha256_file

DEFAULT_MANIFEST = Path("data/laws/eval/rf15/fixtures/rf15_release_manifest.json")
_FULL_GIT_COMMIT_RE = re.compile(r"^[0-9a-f]{40}$")
_SHA256_RE = re.compile(r"^[0-9a-f]{64}$")


def runtime_corpus_inventory_errors(
    corpus_dir: Path,
    manifest: object,
) -> list[str]:
    """Validate an external runtime release using its raw-byte manifest.

    Do not apply this to the Git checkout: its text attributes normalize LF.
    Source preflight uses the manifest's canonical-LF content tree instead.
    """

    if not isinstance(manifest, dict):
        return ["runtime_corpus_manifest_invalid"]
    records = manifest.get("files")
    required = manifest.get("required_files")
    if (
        not isinstance(records, list)
        or not records
        or not isinstance(required, list)
        or not required
        or any(not isinstance(name, str) or not name for name in required)
    ):
        return ["runtime_corpus_file_inventory_invalid"]

    errors: list[str] = []
    normalized: list[tuple[str, str]] = []
    observed_paths: set[str] = set()
    resolved_root = corpus_dir.resolve()
    for record in records:
        if not isinstance(record, dict):
            errors.append("runtime_corpus_file_inventory_invalid")
            continue
        name = record.get("path")
        expected_sha = record.get("sha256")
        expected_size = record.get("size_bytes")
        if (
            not isinstance(name, str)
            or not name.strip()
            or name in observed_paths
            or not isinstance(expected_sha, str)
            or _SHA256_RE.fullmatch(expected_sha) is None
            or isinstance(expected_size, bool)
            or not isinstance(expected_size, int)
            or expected_size < 0
        ):
            errors.append("runtime_corpus_file_inventory_invalid")
            continue
        relative = Path(name.replace("\\", "/"))
        if relative.is_absolute() or ".." in relative.parts:
            errors.append("runtime_corpus_file_inventory_invalid")
            continue
        path = (resolved_root / relative).resolve()
        try:
            path.relative_to(resolved_root)
        except ValueError:
            errors.append("runtime_corpus_file_inventory_invalid")
            continue
        observed_paths.add(name)
        normalized.append((name, expected_sha))
        if not path.is_file():
            errors.append("runtime_corpus_file_missing")
            continue
        if path.stat().st_size != expected_size:
            errors.append("runtime_corpus_file_size_mismatch")
        if sha256_file(path) != expected_sha:
            errors.append("runtime_corpus_file_hash_mismatch")

    if any(name not in observed_paths for name in required):
        errors.append("runtime_corpus_required_inventory_invalid")
    expected_fingerprint = manifest.get("fingerprint")
    fingerprint_input = "\n".join(
        f"{name}:{sha256}" for name, sha256 in sorted(normalized)
    )
    observed_fingerprint = hashlib.sha256(
        fingerprint_input.encode("utf-8")
    ).hexdigest()
    if (
        not isinstance(expected_fingerprint, str)
        or not hmac.compare_digest(
            expected_fingerprint.casefold(),
            observed_fingerprint,
        )
    ):
        errors.append("runtime_corpus_fingerprint_invalid")
    return sorted(set(errors))


def build_report(
    manifest_path: Path = DEFAULT_MANIFEST,
    *,
    evidence_dir: Path = DEFAULT_EVIDENCE_DIR,
    runtime_git_commit: str | None = None,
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
    # The checked-in manifest pins the reviewed RF15 baseline. In a source
    # checkout, prove that baseline is an ancestor of the exact candidate HEAD.
    # An extracted archive has no .git directory, so promotion supplies that
    # already-checked candidate commit; external evidence binds it exactly.
    baseline = str(manifest.get("git_commit") or "")
    release_identity_errors: list[str] = []
    normalized_runtime_commit = str(runtime_git_commit or "").strip().casefold()
    baseline_ancestor_verified = False
    if runtime_git_commit is not None:
        if _FULL_GIT_COMMIT_RE.fullmatch(normalized_runtime_commit) is None:
            release_identity_errors.append("candidate_git_commit_invalid")
    else:
        head_result = subprocess.run(
            ["git", "rev-parse", "--verify", "HEAD"],
            capture_output=True,
            text=True,
            check=False,
        )
        normalized_runtime_commit = head_result.stdout.strip().casefold()
        if (
            head_result.returncode != 0
            or _FULL_GIT_COMMIT_RE.fullmatch(normalized_runtime_commit) is None
        ):
            release_identity_errors.append("candidate_git_commit_invalid")
        elif not baseline or subprocess.run(
            ["git", "merge-base", "--is-ancestor", baseline, normalized_runtime_commit],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            check=False,
        ).returncode != 0:
            release_identity_errors.append("git_commit_mismatch")
        else:
            baseline_ancestor_verified = True
    release_identity_attested = (
        _FULL_GIT_COMMIT_RE.fullmatch(normalized_runtime_commit) is not None
        and not release_identity_errors
    )
    runtime_contract_commit = None
    if runtime_git_commit is not None and release_identity_attested:
        runtime_contract_commit = normalized_runtime_commit
    runtime_contract = runtime_contract_report(
        manifest_path,
        candidate_runtime_commit=runtime_contract_commit,
    )
    subgates = {
        "execution_contract": execution_contract_report(
            fixture=Path(str(dict(manifest.get("fixture") or {}).get("path") or "")),
            contract=Path(str(dict(manifest.get("contract") or {}).get("path") or "")),
        ),
        "profile_registry": profile_registry_report(),
        "disposition_coverage": disposition_report(),
        "runtime_contract": runtime_contract,
    }
    for name, report in subgates.items():
        if not str(report.get("decision") or "").endswith("_pass"):
            errors.append(f"subgate_blocked:{name}")
    if (
        str(runtime_contract.get("decision") or "").endswith("_pass")
        and release_identity_attested
    ):
        if not hmac.compare_digest(
            str(runtime_contract.get("candidate_git_commit") or "").casefold(),
            normalized_runtime_commit,
        ):
            errors.append(
                "subgate_identity_mismatch:runtime_contract_candidate"
            )
        if not hmac.compare_digest(
            str(
                runtime_contract.get("manifest_release_tuple_sha256") or ""
            ).casefold(),
            computed_release_tuple,
        ):
            errors.append(
                "subgate_identity_mismatch:runtime_contract_manifest"
            )
    semantic_errors = list(errors)
    errors.extend(release_identity_errors)
    authorization = build_authorization_report(
        release_tuple_sha256=computed_release_tuple,
        candidate_git_commit=normalized_runtime_commit,
        evidence_dir=evidence_dir,
    )
    canary_authorized = not errors and authorization["authorized"] is True
    sealed_runtime_identity = {
        "corpus_manifest_sha256": (
            corpus.get("manifest_sha256") if isinstance(corpus, dict) else None
        ),
        "corpus_fingerprint": (
            corpus.get("fingerprint") if isinstance(corpus, dict) else None
        ),
        "corpus_release_id": (
            corpus.get("release_id") if isinstance(corpus, dict) else None
        ),
        "runtime_version": (
            runtime.get("runtime_version") if isinstance(runtime, dict) else None
        ),
        "prompt_version": (
            runtime.get("prompt_version") if isinstance(runtime, dict) else None
        ),
        "default_model_id": (
            runtime.get("default_model_id") if isinstance(runtime, dict) else None
        ),
    }
    return {
        "decision": "rf15_release_preflight_pass" if not errors else "rf15_release_preflight_blocked",
        "errors": errors,
        "semantic_errors": semantic_errors,
        "release_identity_errors": release_identity_errors,
        "release_identity_attested": release_identity_attested,
        "candidate_git_commit": (
            normalized_runtime_commit if release_identity_attested else None
        ),
        "baseline_ancestor_verified": baseline_ancestor_verified,
        "subgates": subgates,
        "release_tuple_sha256": computed_release_tuple or None,
        "sealed_runtime_identity": sealed_runtime_identity,
        "canary_authorized": canary_authorized,
        "authorization": authorization,
        "blocking_external_evidence": list(authorization["blockers"]),
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--manifest", type=Path, default=DEFAULT_MANIFEST)
    parser.add_argument("--evidence-dir", type=Path, default=DEFAULT_EVIDENCE_DIR)
    parser.add_argument("--release-git-commit")
    args = parser.parse_args()
    report = build_report(
        args.manifest,
        evidence_dir=args.evidence_dir,
        runtime_git_commit=args.release_git_commit,
    )
    print(json.dumps(report, ensure_ascii=False, sort_keys=True))
    return 0 if not report["errors"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
