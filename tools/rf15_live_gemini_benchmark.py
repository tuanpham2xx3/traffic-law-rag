"""Reproducible RF15 300-case benchmark runner.

The runner is intentionally a client of the loopback-only RAG Lab.  It never
accepts an API key and never persists a query, answer, prompt, provider payload
or chat context.  Provider credentials stay inside the separately configured
Lab process.

Two evaluation modes are deliberately distinct:

* ``deterministic_preflight`` validates the reviewed fixture/contract tuple
  and planner isolation without making a network/provider call.
* ``live_provider`` evaluates safe Lab responses against the reviewed
  contract.  It requires a clean Git checkout and an explicit provider-call
  budget.

Partial reports are append-only and can be resumed by case ID.  A resume or
merge fails closed if the immutable release tuple differs.
"""
from __future__ import annotations

import argparse
import hashlib
import hmac
import json
import math
import re
import subprocess
import sys
import time
from collections import Counter
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable, Mapping, Sequence
from urllib.error import HTTPError, URLError
from urllib.parse import urlparse
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from traffic_corpus.chunking.bm25 import strip_vietnamese_accents
from traffic_eval.rf15_coverage.execution_contract import (
    build_canonical_text_tree,
    load_jsonl,
    sha256_canonical_text_file,
    validate_contract_rows,
)
from traffic_eval.rf15_coverage.release_identity import (
    rf15_release_tuple_sha256,
)
from traffic_rag.query_understanding.legal_evidence_profiles import PROFILES
from traffic_rag.query_understanding.rf15_multi_planner import build_legal_answer_plan


DEFAULT_RELEASE_MANIFEST = (
    ROOT / "data/laws/eval/rf15/fixtures/rf15_release_manifest.json"
)
# Live evidence stays outside the Git worktree. Otherwise the first shard's
# untracked report would make the second shard correctly fail dirty=false.
DEFAULT_REPORT_ROOT = ROOT.parent / f"{ROOT.name}-rf15-artifacts"
ARTIFACT_SCHEMA = "rf15-benchmark-artifact-v2"
RELEASE_TUPLE_SCHEMA = "rf15-benchmark-release-tuple-v1"
EXPECTED_CASE_COUNT = 300
EVALUATION_MODES = {"deterministic_preflight", "live_provider"}
OUTCOMES = {"answer", "partial_clarify", "clarify", "unsupported_scope", "refuse"}
PROFILE_TARGETS = {
    profile.profile_id: set(profile.target_chunk_ids) for profile in PROFILES
}
SENSITIVE_KEY_PATTERNS = (
    "api_key",
    "apikey",
    "authorization",
    "cookie",
    "raw_prompt",
    "raw_response",
    "raw_answer",
    "provider_payload",
    "request_headers",
    "chat_context",
)
SECRET_VALUE_PATTERN = re.compile(
    r"AIza[\w-]{20,}|(?:api[_ -]?key|authorization|bearer)\s*[:=]\s*\S+",
    flags=re.IGNORECASE,
)
_FULL_GIT_COMMIT_RE = re.compile(r"^[0-9a-f]{40}$")


@dataclass(frozen=True)
class ReleaseBundle:
    """Validated inputs and immutable identity for one benchmark candidate."""

    manifest_path: Path
    fixture_path: Path
    contract_path: Path
    fixture_rows: tuple[dict[str, Any], ...]
    contracts_by_id: Mapping[str, dict[str, Any]]
    release_tuple: Mapping[str, Any]
    release_tuple_sha256: str
    manifest_release_tuple_sha256: str
    runtime: Mapping[str, Any]


def _canonical_json_bytes(value: Any) -> bytes:
    return json.dumps(
        value,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")


def _payload_sha256(value: Any) -> str:
    return hashlib.sha256(_canonical_json_bytes(value)).hexdigest()


def _write_text_lf(path: Path, value: str) -> None:
    path.write_bytes(value.replace("\r\n", "\n").replace("\r", "\n").encode("utf-8"))


def _write_json(path: Path, value: Any) -> None:
    _write_text_lf(
        path,
        json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2) + "\n",
    )


def _repo_file(value: Any, *, label: str) -> Path:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{label} path is missing")
    relative = Path(value.replace("\\", "/"))
    if relative.is_absolute() or ".." in relative.parts:
        raise ValueError(f"{label} path must stay inside the repository")
    root = ROOT.resolve()
    path = (root / relative).resolve()
    try:
        path.relative_to(root)
    except ValueError as exc:
        raise ValueError(f"{label} path escapes the repository") from exc
    if not path.is_file():
        raise ValueError(f"{label} file does not exist: {relative.as_posix()}")
    return path


def _git(*args: str) -> str:
    try:
        return subprocess.check_output(
            ("git", *args),
            cwd=ROOT,
            text=True,
            encoding="utf-8",
            errors="replace",
            stderr=subprocess.DEVNULL,
        ).strip()
    except (OSError, subprocess.CalledProcessError) as exc:
        raise ValueError(f"git metadata unavailable: {' '.join(args)}") from exc


def git_metadata() -> dict[str, Any]:
    commit = _git("rev-parse", "HEAD")
    status = _git("status", "--porcelain", "--untracked-files=all")
    return {
        "commit": commit,
        "dirty": bool(status),
    }


def _has_git_metadata() -> bool:
    return (ROOT / ".git").exists()


def _runtime_identity(
    *,
    baseline_commit: str,
    attested_runtime_commit: str | None,
) -> dict[str, Any]:
    """Resolve candidate identity without allowing a source-checkout bypass."""

    normalized_attestation = (
        str(attested_runtime_commit).strip().casefold()
        if attested_runtime_commit is not None
        else None
    )
    if (
        normalized_attestation is not None
        and _FULL_GIT_COMMIT_RE.fullmatch(normalized_attestation) is None
    ):
        raise ValueError("attested runtime commit must be a full Git SHA")

    if not _has_git_metadata():
        if normalized_attestation is None:
            raise ValueError(
                "extracted release requires an attested runtime commit"
            )
        marker = ROOT / ".release-git-commit"
        try:
            marker_commit = marker.read_text(encoding="ascii").strip().casefold()
        except (OSError, UnicodeDecodeError) as exc:
            raise ValueError(
                "extracted release commit marker is unavailable"
            ) from exc
        if (
            _FULL_GIT_COMMIT_RE.fullmatch(marker_commit) is None
            or not hmac.compare_digest(marker_commit, normalized_attestation)
        ):
            raise ValueError("extracted release commit marker mismatch")
        return {
            "commit": normalized_attestation,
            "dirty": False,
        }

    if subprocess.run(
        ("git", "merge-base", "--is-ancestor", baseline_commit, "HEAD"),
        cwd=ROOT,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        check=False,
    ).returncode != 0:
        raise ValueError("release manifest baseline commit is not an ancestor")
    runtime = git_metadata()
    if (
        normalized_attestation is not None
        and not hmac.compare_digest(
            str(runtime["commit"]).casefold(),
            normalized_attestation,
        )
    ):
        raise ValueError("attested runtime commit does not match Git HEAD")
    if normalized_attestation is not None and runtime.get("dirty") is not False:
        raise ValueError("attested source checkout must be clean")
    return runtime


def _verify_hash_entry(
    manifest: Mapping[str, Any],
    name: str,
    *,
    count_field: str | None = None,
    expected_count: int | None = None,
) -> tuple[Path, Mapping[str, Any]]:
    entry = manifest.get(name)
    if not isinstance(entry, dict):
        raise ValueError(f"release manifest is missing {name}")
    path = _repo_file(entry.get("path"), label=name)
    observed = sha256_canonical_text_file(path)
    if observed != entry.get("sha256"):
        raise ValueError(f"{name} canonical hash drift")
    if count_field is not None and expected_count is not None:
        if entry.get(count_field) != expected_count:
            raise ValueError(f"{name} {count_field} must be {expected_count}")
    return path, entry


def load_release_bundle(
    manifest_path: Path = DEFAULT_RELEASE_MANIFEST,
    *,
    attested_runtime_commit: str | None = None,
) -> ReleaseBundle:
    """Validate and freeze the checked-in 300-case release tuple.

    All text hashes use canonical LF bytes.  The corpus identity uses the
    canonical path/content tree from the release manifest; path size, mtime and
    checkout-specific line endings are never used as release evidence.

    ``attested_runtime_commit`` is reserved for a clean extracted deployment
    archive whose caller already verified the source checkout.  Live benchmark
    callers omit it and must prove Git ancestry and cleanliness locally.
    """

    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ValueError("RF15 release manifest is unreadable") from exc
    if not isinstance(manifest, dict):
        raise ValueError("RF15 release manifest must be a JSON object")
    if manifest.get("schema_version") != "rf15-release-manifest-v3":
        raise ValueError("unsupported RF15 release manifest schema")
    if manifest.get("hash_mode") != "canonical_lf_sha256":
        raise ValueError("RF15 release manifest must use canonical LF hashes")

    fixture_path, fixture_entry = _verify_hash_entry(
        manifest,
        "fixture",
        count_field="case_count",
        expected_count=EXPECTED_CASE_COUNT,
    )
    contract_path, contract_entry = _verify_hash_entry(
        manifest,
        "contract",
        count_field="case_count",
        expected_count=EXPECTED_CASE_COUNT,
    )
    promotion_path, promotion_entry = _verify_hash_entry(
        manifest,
        "promotion_manifest",
        count_field="approved_count",
        expected_count=EXPECTED_CASE_COUNT,
    )
    profile_path, profile_entry = _verify_hash_entry(manifest, "profile_registry")

    fixture_rows = load_jsonl(fixture_path)
    contract_rows = load_jsonl(contract_path)
    if len(fixture_rows) != EXPECTED_CASE_COUNT:
        raise ValueError(
            f"fixture must contain exactly {EXPECTED_CASE_COUNT} cases"
        )
    if len(contract_rows) != EXPECTED_CASE_COUNT:
        raise ValueError(
            f"contract must contain exactly {EXPECTED_CASE_COUNT} cases"
        )
    contract_errors = validate_contract_rows(fixture_rows, contract_rows)
    if contract_errors:
        preview = "; ".join(contract_errors[:10])
        raise ValueError(f"reviewed execution contract is invalid: {preview}")

    fixture_ids = tuple(str(row["id"]) for row in fixture_rows)
    contract_ids = tuple(str(row["id"]) for row in contract_rows)
    if fixture_ids != contract_ids:
        raise ValueError("fixture/contract order or IDs drifted")
    if len(set(fixture_ids)) != EXPECTED_CASE_COUNT:
        raise ValueError("fixture IDs are not unique")

    corpus = manifest.get("runtime_corpus")
    if not isinstance(corpus, dict):
        raise ValueError("release manifest is missing runtime_corpus")
    corpus_manifest_path = _repo_file(
        corpus.get("manifest_path"),
        label="runtime_corpus.manifest",
    )
    if (
        sha256_canonical_text_file(corpus_manifest_path)
        != corpus.get("manifest_sha256")
    ):
        raise ValueError("runtime corpus manifest canonical hash drift")
    try:
        corpus_payload = json.loads(
            corpus_manifest_path.read_text(encoding="utf-8")
        )
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ValueError("runtime corpus manifest is invalid") from exc
    if corpus_payload.get("corpus_version") != corpus.get("release_id"):
        raise ValueError("runtime corpus release ID drift")
    if corpus_payload.get("fingerprint") != corpus.get("fingerprint"):
        raise ValueError("runtime corpus fingerprint drift")
    content_tree = corpus.get("content_tree")
    corpus_files = corpus_payload.get("files")
    if not isinstance(content_tree, dict) or not isinstance(corpus_files, list):
        raise ValueError("runtime corpus canonical content tree is missing")
    try:
        observed_tree = build_canonical_text_tree(
            corpus_manifest_path.parent,
            [str(item["path"]) for item in corpus_files if isinstance(item, dict)],
        )
    except (KeyError, OSError, TypeError, ValueError) as exc:
        raise ValueError("runtime corpus canonical content tree is invalid") from exc
    if observed_tree != content_tree:
        raise ValueError("runtime corpus canonical content tree drift")

    runtime_identity = manifest.get("runtime")
    if not isinstance(runtime_identity, dict) or not all(
        isinstance(runtime_identity.get(key), str)
        and runtime_identity[key].strip()
        for key in ("runtime_version", "prompt_version", "default_model_id")
    ):
        raise ValueError("release runtime identity is incomplete")

    baseline_commit = str(manifest.get("git_commit") or "")
    if not baseline_commit:
        raise ValueError("release manifest baseline Git commit is missing")
    runtime = _runtime_identity(
        baseline_commit=baseline_commit,
        attested_runtime_commit=attested_runtime_commit,
    )
    manifest_tuple_sha256 = rf15_release_tuple_sha256(manifest)
    if manifest_tuple_sha256 != manifest.get("release_tuple_sha256"):
        raise ValueError("release manifest tuple hash drift")
    release_tuple = {
        "schema_version": RELEASE_TUPLE_SCHEMA,
        "release_manifest_sha256": sha256_canonical_text_file(manifest_path),
        "release_manifest_schema": manifest["schema_version"],
        "release_manifest_baseline_commit": baseline_commit,
        "candidate_runtime_commit": runtime["commit"],
        "fixture": {
            "sha256": fixture_entry["sha256"],
            "case_count": EXPECTED_CASE_COUNT,
        },
        "contract": {
            "sha256": contract_entry["sha256"],
            "case_count": EXPECTED_CASE_COUNT,
        },
        "promotion_manifest": {
            "sha256": promotion_entry["sha256"],
            "approved_count": EXPECTED_CASE_COUNT,
        },
        "profile_registry": {
            "sha256": profile_entry["sha256"],
            "profile_count": profile_entry.get("profile_count"),
            "applicability_rule_count": profile_entry.get(
                "applicability_rule_count"
            ),
        },
        "runtime_corpus": {
            "release_id": corpus["release_id"],
            "manifest_sha256": corpus["manifest_sha256"],
            "fingerprint": corpus["fingerprint"],
            "content_tree_sha256": content_tree["sha256"],
            "content_tree_hash_mode": content_tree["hash_mode"],
        },
        "runtime": {
            "runtime_version": runtime_identity["runtime_version"],
            "prompt_version": runtime_identity["prompt_version"],
            "default_model_id": runtime_identity["default_model_id"],
        },
    }
    return ReleaseBundle(
        manifest_path=manifest_path.resolve(),
        fixture_path=fixture_path,
        contract_path=contract_path,
        fixture_rows=fixture_rows,
        contracts_by_id={
            str(row["id"]): dict(row) for row in contract_rows
        },
        release_tuple=release_tuple,
        release_tuple_sha256=_payload_sha256(release_tuple),
        manifest_release_tuple_sha256=manifest_tuple_sha256,
        runtime=runtime,
    )


def _sensitive_key(name: Any) -> bool:
    folded = str(name).casefold().replace("-", "_").replace(" ", "_")
    return any(token in folded for token in SENSITIVE_KEY_PATTERNS)


def redact(value: Any) -> Any:
    """Defense-in-depth redaction for already allow-listed artifact values."""

    if isinstance(value, dict):
        return {
            str(key): "[REDACTED]" if _sensitive_key(key) else redact(item)
            for key, item in value.items()
        }
    if isinstance(value, (list, tuple)):
        return [redact(item) for item in value]
    if isinstance(value, str) and SECRET_VALUE_PATTERN.search(value):
        return "[REDACTED]"
    return value


def validate_loopback_base_url(base_url: str) -> str:
    parsed = urlparse(base_url)
    if parsed.scheme != "http":
        raise ValueError("RAG Lab URL must use loopback HTTP")
    if parsed.hostname not in {"127.0.0.1", "localhost", "::1"}:
        raise ValueError("RAG Lab URL must resolve to an explicit loopback host")
    if parsed.username or parsed.password or parsed.query or parsed.fragment:
        raise ValueError("RAG Lab URL must not contain credentials or query data")
    if parsed.path not in {"", "/"}:
        raise ValueError("RAG Lab URL must not contain an application path")
    try:
        port = parsed.port
    except ValueError as exc:
        raise ValueError("RAG Lab URL contains an invalid port") from exc
    if port is None:
        raise ValueError("RAG Lab URL must include an explicit port")
    return base_url.rstrip("/")


def request_json(
    base_url: str,
    path: str,
    payload: dict[str, Any] | None = None,
    *,
    timeout: float = 90.0,
) -> dict[str, Any]:
    data = (
        json.dumps(payload, ensure_ascii=False).encode("utf-8")
        if payload is not None
        else None
    )
    request = Request(
        validate_loopback_base_url(base_url) + path,
        data=data,
        headers={"Content-Type": "application/json"} if data else {},
        method="POST" if data else "GET",
    )
    with urlopen(request, timeout=timeout) as response:
        body = json.loads(response.read().decode("utf-8"))
    if not isinstance(body, dict):
        raise ValueError("RAG Lab returned a non-object JSON response")
    return body


def _string_list(value: Any) -> list[str]:
    if not isinstance(value, (list, tuple)):
        return []
    return [str(item) for item in value if isinstance(item, str)]


def safe_response_projection(response: Mapping[str, Any]) -> dict[str, Any]:
    """Allow-list the only Lab response fields permitted in artifacts."""

    benchmark = (
        dict(response.get("benchmark") or {})
        if isinstance(response.get("benchmark"), dict)
        else {}
    )
    plan = (
        dict(benchmark.get("plan") or {})
        if isinstance(benchmark.get("plan"), dict)
        else {}
    )
    provider = (
        dict(benchmark.get("provider") or {})
        if isinstance(benchmark.get("provider"), dict)
        else {}
    )
    retrieval = (
        dict(benchmark.get("retrieval") or {})
        if isinstance(benchmark.get("retrieval"), dict)
        else {}
    )
    source = (
        dict(benchmark.get("source_verification") or {})
        if isinstance(benchmark.get("source_verification"), dict)
        else {}
    )
    envelope = (
        dict(benchmark.get("execution_envelope") or {})
        if isinstance(benchmark.get("execution_envelope"), dict)
        else {}
    )
    safe_leaves = []
    for item in benchmark.get("leaf_provenance") or []:
        if not isinstance(item, dict):
            continue
        safe_leaves.append(
            {
                key: item.get(key)
                for key in (
                    "case_id",
                    "scenario_id",
                    "issue_id",
                    "disposition",
                    "required_action",
                    "evidence_profile_id",
                    "citation_ids",
                    "citations",
                    "source_verdict",
                    "verifier_pass",
                    "action_evidence_verdict",
                    "failure_subclass",
                    "query_sha256",
                    "canonical_query_sha256",
                    "retrieval_trace_id",
                    "retriever_variant",
                )
                if item.get(key) is not None
            }
        )
    projected = {
        "ok": bool(response.get("ok")),
        "status": str(response.get("status") or ""),
        "source_verdict": str(response.get("source_verdict") or ""),
        "citations": _string_list(response.get("citations")),
        "benchmark": {
            "plan": {
                "decision": plan.get("decision"),
                "case_count": plan.get("case_count"),
                "issue_count": plan.get("issue_count"),
                "partial": bool(plan.get("partial")),
                "reason_codes": _string_list(plan.get("reason_codes")),
                "required_slots": _string_list(plan.get("required_slots")),
                "terminal_disposition": plan.get("terminal_disposition"),
            },
            "leaf_provenance": safe_leaves,
            "provider": {
                "model_id": provider.get("model_id"),
                "provider_attempts": provider.get("provider_attempts"),
                "latency_ms": provider.get("latency_ms"),
                "provider_error_class": provider.get("provider_error_class"),
            },
            "retrieval": {
                "variant": retrieval.get("variant"),
                "chunk_ids": _string_list(retrieval.get("chunk_ids")),
            },
            "source_verification": {
                "verdict": source.get("verdict"),
                "issue_codes": _string_list(source.get("issue_codes")),
                "failure_subclass": source.get("failure_subclass"),
            },
            "execution_envelope": {
                "rf15_route": envelope.get("rf15_route"),
                "scope_classification": envelope.get("scope_classification"),
                "recognized_actions": _string_list(
                    envelope.get("recognized_actions")
                ),
                "missing_slots": _string_list(envelope.get("missing_slots")),
                "profile_ids": _string_list(envelope.get("profile_ids")),
                "attempted_profile_ids": _string_list(
                    envelope.get("attempted_profile_ids")
                ),
                "reason_codes": _string_list(envelope.get("reason_codes")),
                "retrieval_call_count": envelope.get("retrieval_call_count"),
                "provider_call_count": envelope.get("provider_call_count"),
                "trace_present": bool(envelope.get("trace_present")),
            },
        },
    }
    return redact(projected)


def actual_outcome(response: Mapping[str, Any]) -> str:
    benchmark = dict(response.get("benchmark") or {})
    leaves = [
        dict(item)
        for item in benchmark.get("leaf_provenance") or []
        if isinstance(item, dict)
    ]
    dispositions = {
        str(item.get("disposition") or "answer") for item in leaves
    }
    citations = _string_list(response.get("citations"))
    source_verdict = str(response.get("source_verdict") or "")
    if source_verdict == "unsupported_scope":
        return "unsupported_scope"
    if dispositions and dispositions <= {"unsupported_scope", "not_applicable"}:
        return "unsupported_scope"
    if "clarify" in dispositions or source_verdict == "clarification_required":
        return "partial_clarify" if citations else "clarify"
    if "unsupported_scope" in dispositions or "not_applicable" in dispositions:
        return "partial_clarify" if citations else "unsupported_scope"
    if bool(response.get("ok")) and source_verdict in {"passed", "not_required"}:
        return "answer"
    return "refuse"


def completion_status(outcome: str) -> str:
    return {
        "partial_clarify": "partial",
        "clarify": "needs_clarification",
        "unsupported_scope": "unsupported_scope",
        "refuse": "refused",
    }.get(outcome, "complete")


def _leaf_citations(leaf: Mapping[str, Any]) -> set[str]:
    return set(
        _string_list(leaf.get("citation_ids"))
        or _string_list(leaf.get("citations"))
    )


def _action_terms(action: str) -> set[str]:
    folded = strip_vietnamese_accents(action)
    # "tin hieu" alone also occurs in turn-signal actions, so match the
    # specific turn-indication family first.
    if (
        "xi nhan" in folded
        or "bao re" in folded
        or "bao hieu khi chuyen huong" in folded
    ):
        return {"xi nhan", "bao re", "bao hieu khi chuyen huong"}
    if "den" in folded or "tin hieu" in folded:
        return {"den do", "den tin hieu", "khong chap hanh"}
    if "cho qua so nguoi" in folded:
        return {"cho qua so nguoi", "cho theo tu 03"}
    if "mu bao hiem" in folded:
        return {"mu bao hiem"}
    return {folded}


def assert_focused_leaf_queries(query: str) -> list[str]:
    """Check deterministic planner output for sibling-action leakage."""

    plan = build_legal_answer_plan(query)
    problems: list[str] = []
    for case in plan.cases:
        for leaf in case.issues:
            focused = strip_vietnamese_accents(str(leaf.retrieval_query or ""))
            for sibling in case.issues:
                if sibling.issue_id == leaf.issue_id:
                    continue
                if any(
                    term and term in focused
                    for term in _action_terms(sibling.action)
                ):
                    problems.append(
                        "focused_query_contains_sibling_action:"
                        f"{leaf.issue_id}:{sibling.issue_id}"
                    )
    return sorted(set(problems))


def deterministic_case_issues(
    case: Mapping[str, Any],
    contract: Mapping[str, Any],
) -> list[str]:
    """Evaluate deterministic invariants without pretending to run Gemini."""

    issues: list[str] = []
    if str(case.get("id")) != str(contract.get("id")):
        issues.append("fixture_contract_id_mismatch")
    if case.get("expected_outcome") != (
        dict(contract.get("outcome_contract") or {}).get("expected_outcome")
    ):
        issues.append("fixture_contract_outcome_mismatch")
    try:
        issues.extend(assert_focused_leaf_queries(str(case.get("query") or "")))
    except Exception as exc:  # fail closed without serializing exception text
        issues.append(f"deterministic_planner_error:{type(exc).__name__}")
    return sorted(set(issues))


def provider_call_count(response: Mapping[str, Any]) -> int:
    benchmark = dict(response.get("benchmark") or {})
    provider = dict(benchmark.get("provider") or {})
    envelope = dict(benchmark.get("execution_envelope") or {})
    values: list[int] = []
    for raw in (
        provider.get("provider_attempts"),
        envelope.get("provider_call_count"),
    ):
        try:
            values.append(max(0, int(raw or 0)))
        except (TypeError, ValueError):
            values.append(0)
    return max(values or [0])


def provider_call_upper_bound(
    contract: Mapping[str, Any],
    *,
    key_pool_size: int,
) -> int:
    """Conservative admission bound for the Lab's one-attempt-per-key pool."""

    if contract.get("mode") == "root_policy":
        return 0
    route = dict(contract.get("route_contract") or {})
    evidence = dict(contract.get("evidence_contract") or {})
    occurrences = route.get("required_action_occurrences")
    profile_ids = evidence.get("profile_ids")
    leaf_count = max(
        1,
        len(occurrences) if isinstance(occurrences, list) else 0,
        len(profile_ids) if isinstance(profile_ids, list) else 0,
    )
    return leaf_count * max(1, int(key_pool_size))


def assert_case(
    case: Mapping[str, Any],
    contract: Mapping[str, Any],
    response: Mapping[str, Any],
    *,
    expected_model_id: str | None = None,
) -> list[str]:
    """Compare one allow-listed live response with the reviewed contract."""

    issues: list[str] = []
    benchmark = dict(response.get("benchmark") or {})
    plan = dict(benchmark.get("plan") or {})
    provider = dict(benchmark.get("provider") or {})
    retrieval = dict(benchmark.get("retrieval") or {})
    leaves = [
        dict(item)
        for item in benchmark.get("leaf_provenance") or []
        if isinstance(item, dict)
    ]
    route_contract = dict(contract.get("route_contract") or {})
    evidence_contract = dict(contract.get("evidence_contract") or {})
    outcome_contract = dict(contract.get("outcome_contract") or {})

    if (
        str(retrieval.get("variant") or "") == "not_used_gemma_basic"
        or str(response.get("source_verdict") or "") == "not_required"
    ):
        issues.append("invalid_lab_route")
    if actual_outcome(response) != outcome_contract.get("expected_outcome"):
        issues.append("outcome_mismatch")
    if str(response.get("source_verdict") or "") != str(
        outcome_contract.get("source_verdict") or ""
    ):
        issues.append("source_verdict_mismatch")
    expected_route = str(route_contract.get("expected_route") or "")
    observed_route = str(plan.get("decision") or "")
    if expected_route and observed_route != expected_route:
        issues.append("route_mismatch")

    expected_completion = str(
        case.get("expected_completion")
        or completion_status(str(outcome_contract.get("expected_outcome") or ""))
    )
    if completion_status(actual_outcome(response)) != expected_completion:
        issues.append("completion_mismatch")
    expected_slots = sorted(
        str(slot)
        for slot in dict(case.get("expected_plan") or {}).get(
            "required_slots", []
        )
    )
    actual_slots = sorted(str(slot) for slot in plan.get("required_slots") or [])
    if expected_slots != actual_slots:
        issues.append("required_slots_mismatch")

    expected_profiles = set(_string_list(evidence_contract.get("profile_ids")))
    actual_profiles = {
        str(leaf.get("evidence_profile_id"))
        for leaf in leaves
        if leaf.get("evidence_profile_id")
    }
    if expected_profiles != actual_profiles:
        issues.append("evidence_profile_set_mismatch")

    expected_citations = set(
        _string_list(evidence_contract.get("citation_ids"))
    )
    actual_citations = set(_string_list(response.get("citations")))
    if expected_citations != actual_citations:
        issues.append("citation_contract_mismatch")

    if contract.get("mode") == "root_policy":
        if leaves:
            issues.append("root_policy_created_leaf")
        if actual_citations:
            issues.append("root_policy_has_citation")
        if provider_call_count(response):
            issues.append("root_policy_provider_call")

    for leaf in leaves:
        disposition = str(leaf.get("disposition") or "answer")
        citations = _leaf_citations(leaf)
        profile_id = str(leaf.get("evidence_profile_id") or "")
        if disposition != "answer":
            if citations or not str(
                leaf.get("retrieval_trace_id") or "policy:"
            ).startswith("policy:"):
                issues.append("non_answer_leaf_retrieval_or_citation")
            continue
        if profile_id in PROFILE_TARGETS and not (
            citations & PROFILE_TARGETS[profile_id]
        ):
            issues.append("citation_profile_mismatch")
        foreign = (
            set().union(
                *(
                    targets
                    for other, targets in PROFILE_TARGETS.items()
                    if other != profile_id
                )
            )
            if profile_id
            else set()
        )
        if citations & foreign:
            issues.append("cross_action_citation")
        if leaf.get("action_evidence_verdict") not in {
            "passed",
            "not_required",
            None,
        }:
            issues.append("leaf_action_evidence_failed")

    call_count = provider_call_count(response)
    if provider.get("provider_error_class"):
        issues.append("provider_error")
    # Provider calls are observed facts, not a minimum target. Some reviewed
    # applicable paths use the runtime's deterministic verified answer and
    # legitimately make zero Gemini calls. Root-policy paths are the strict
    # zero-call invariant; positive calls remain bounded by execute().
    if expected_model_id and call_count > 0:
        observed_model = str(provider.get("model_id") or "")
        if observed_model != expected_model_id:
            issues.append("provider_model_mismatch")
    try:
        issues.extend(assert_focused_leaf_queries(str(case.get("query") or "")))
    except Exception as exc:
        issues.append(f"deterministic_planner_error:{type(exc).__name__}")
    return sorted(set(issues))


def percentile(values: Sequence[float], fraction: float) -> float | None:
    if not values:
        return None
    ordered = sorted(values)
    index = min(
        len(ordered) - 1,
        max(0, math.ceil(len(ordered) * fraction) - 1),
    )
    return ordered[index]


def _safe_lab_info(
    info: Mapping[str, Any],
    *,
    bundle: ReleaseBundle,
) -> dict[str, Any]:
    if info.get("lab_only") is not True or info.get("configured") is not True:
        raise RuntimeError("loopback RAG Lab is not configured")
    try:
        key_pool_size = int(info.get("key_pool_size") or 0)
        provider_rpm = int(info.get("provider_rpm") or 0)
    except (TypeError, ValueError) as exc:
        raise RuntimeError("RAG Lab returned invalid safe capacity metadata") from exc
    if key_pool_size < 1 or provider_rpm < 1:
        raise RuntimeError("RAG Lab key-pool capacity is unavailable")

    # A clean runner checkout does not prove that a separately running Lab
    # serves the same code/corpus.  Official live evidence therefore requires
    # the Lab itself to attest the immutable tuple before the first /chat.
    required_attestation = {
        "release_tuple_sha256": bundle.release_tuple_sha256,
        "runtime_commit": bundle.runtime["commit"],
        "corpus_fingerprint": bundle.release_tuple["runtime_corpus"][
            "fingerprint"
        ],
        "profile_registry_sha256": bundle.release_tuple["profile_registry"][
            "sha256"
        ],
    }
    missing = sorted(set(required_attestation) - set(info))
    if missing:
        raise RuntimeError(
            "RAG Lab attestation missing: " + ",".join(missing)
        )
    for key, expected in required_attestation.items():
        if str(info.get(key) or "") != str(expected):
            raise RuntimeError(f"RAG Lab attestation drift: {key}")

    # These identities are already transitively pinned by the tuple, but a
    # Lab that exposes them must agree exactly as defense in depth.
    runtime_identity = bundle.release_tuple["runtime"]
    optional_identity = {
        "runtime_version": runtime_identity["runtime_version"],
        "model_id": runtime_identity["default_model_id"],
        "default_model_id": runtime_identity["default_model_id"],
        "prompt_version": runtime_identity["prompt_version"],
    }
    attested = set(required_attestation)
    for key, expected in optional_identity.items():
        if key in info:
            attested.add(key)
            if str(info.get(key) or "") != str(expected):
                raise RuntimeError(f"RAG Lab attestation drift: {key}")
    return {
        "lab_only": True,
        "configured": True,
        "key_pool_size": key_pool_size,
        "provider_rpm": provider_rpm,
        "attested_fields": sorted(attested),
    }


def _selection_hash(cases: Sequence[Mapping[str, Any]]) -> str:
    return _payload_sha256([str(case["id"]) for case in cases])


def _build_run_manifest(
    *,
    bundle: ReleaseBundle,
    cases: Sequence[Mapping[str, Any]],
    evaluation_mode: str,
    rpm: int,
    max_provider_calls: int,
    shard_index: int,
    shard_count: int,
    lab_info: Mapping[str, Any] | None,
) -> dict[str, Any]:
    safe_config = {
        "evaluation_mode": evaluation_mode,
        "rpm": rpm if evaluation_mode == "live_provider" else 0,
        "max_provider_calls": (
            max_provider_calls if evaluation_mode == "live_provider" else 0
        ),
        "shard_index": shard_index,
        "shard_count": shard_count,
        "selected_case_count": len(cases),
        "selected_case_ids_sha256": _selection_hash(cases),
        "lab": dict(lab_info or {}),
    }
    return {
        "artifact_schema": ARTIFACT_SCHEMA,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "evaluation_mode": evaluation_mode,
        "release_tuple": dict(bundle.release_tuple),
        "release_tuple_sha256": bundle.release_tuple_sha256,
        "runtime": dict(bundle.runtime),
        "benchmark_config": safe_config,
        "benchmark_config_fingerprint": _payload_sha256(safe_config),
        "privacy": {
            "artifact_policy": "safe_allowlist_v1",
            "raw_request_material_excluded": True,
            "raw_generation_material_excluded": True,
            "credentials_excluded": True,
        },
    }


def _append_jsonl(handle: Any, row: Mapping[str, Any]) -> None:
    handle.write(
        json.dumps(row, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
        + "\n"
    )
    handle.flush()


def _file_checksums(report_dir: Path, names: Iterable[str]) -> dict[str, str]:
    result: dict[str, str] = {}
    for name in names:
        path = report_dir / name
        if path.is_file():
            result[name] = hashlib.sha256(path.read_bytes()).hexdigest()
    return result


def _finalize_checksums(report_dir: Path) -> None:
    checksums = {
        "schema_version": "rf15-benchmark-checksums-v1",
        "files": _file_checksums(
            report_dir,
            (
                "run_manifest.json",
                "cases.jsonl",
                "failures.jsonl",
                "summary.json",
                "README.md",
            ),
        ),
    }
    _write_json(report_dir / "checksums.json", checksums)


def _validate_report_checksums(report_dir: Path) -> dict[str, str]:
    path = report_dir / "checksums.json"
    if not path.is_file():
        raise ValueError("source report is missing checksums.json")
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ValueError("source report checksums are unreadable") from exc
    files = payload.get("files")
    required = {
        "run_manifest.json",
        "cases.jsonl",
        "failures.jsonl",
        "summary.json",
        "README.md",
    }
    if (
        payload.get("schema_version") != "rf15-benchmark-checksums-v1"
        or not isinstance(files, dict)
        or set(files) != required
    ):
        raise ValueError("source report checksum schema is invalid")
    observed = _file_checksums(report_dir, sorted(required))
    if observed != files:
        raise ValueError("source report checksum mismatch")
    return observed


def execute(
    cases: Sequence[dict[str, Any]],
    *,
    bundle: ReleaseBundle,
    base_url: str,
    report_dir: Path,
    evaluation_mode: str,
    concurrency: int = 1,
    rpm: int = 15,
    max_provider_calls: int = 0,
    stop_after_provider_errors: int = 5,
    shard_index: int = 0,
    shard_count: int = 1,
) -> dict[str, Any]:
    """Execute an offline preflight or a budgeted loopback live benchmark."""

    if evaluation_mode not in EVALUATION_MODES:
        raise ValueError(f"unsupported evaluation mode: {evaluation_mode}")
    if concurrency != 1:
        raise ValueError("concurrency must remain 1 for deterministic pacing")
    if not 1 <= rpm <= 15:
        raise ValueError("rpm must be between 1 and 15")
    if stop_after_provider_errors < 1:
        raise ValueError("stop-after-provider-errors must be positive")
    if report_dir.exists():
        raise ValueError("report directory already exists")
    if evaluation_mode == "live_provider":
        try:
            report_dir.resolve().relative_to(ROOT.resolve())
        except ValueError:
            pass
        else:
            raise ValueError(
                "live report directory must be outside the Git worktree"
            )

    info: dict[str, Any] | None = None
    if evaluation_mode == "live_provider":
        if bundle.runtime.get("dirty") is not False:
            raise RuntimeError("live provider benchmark requires dirty=false")
        if max_provider_calls < 1:
            raise ValueError(
                "live provider benchmark requires explicit max-provider-calls"
            )
        validate_loopback_base_url(base_url)
        info = _safe_lab_info(
            request_json(base_url, "/benchmark-info", timeout=10),
            bundle=bundle,
        )
        if rpm > int(info["provider_rpm"]):
            raise ValueError("configured rpm exceeds the Lab safe capacity")
    elif max_provider_calls != 0:
        raise ValueError(
            "deterministic preflight must use a zero provider-call budget"
        )

    report_dir.mkdir(parents=True, exist_ok=False)
    run_manifest = _build_run_manifest(
        bundle=bundle,
        cases=cases,
        evaluation_mode=evaluation_mode,
        rpm=rpm,
        max_provider_calls=max_provider_calls,
        shard_index=shard_index,
        shard_count=shard_count,
        lab_info=info,
    )
    _write_json(report_dir / "run_manifest.json", run_manifest)
    _write_text_lf(report_dir / "cases.jsonl", "")
    _write_text_lf(report_dir / "failures.jsonl", "")

    rows: list[dict[str, Any]] = []
    failures: list[dict[str, Any]] = []
    provider_errors = 0
    observed_provider_calls = 0
    reserved_provider_calls = 0
    stop_reason: str | None = None
    expected_model_id = str(
        bundle.release_tuple["runtime"]["default_model_id"]
    )

    with (
        (report_dir / "cases.jsonl").open(
            "a", encoding="utf-8", newline="\n"
        ) as cases_handle,
        (report_dir / "failures.jsonl").open(
            "a", encoding="utf-8", newline="\n"
        ) as failures_handle,
    ):
        for position, case in enumerate(cases):
            case_id = str(case["id"])
            contract = bundle.contracts_by_id.get(case_id)
            if contract is None:
                raise ValueError(f"missing contract for selected case {case_id}")

            provider_bound = 0
            if evaluation_mode == "live_provider":
                provider_bound = provider_call_upper_bound(
                    contract,
                    key_pool_size=int(dict(info or {}).get("key_pool_size") or 1),
                )
                if reserved_provider_calls + provider_bound > max_provider_calls:
                    stop_reason = "provider_call_budget_exhausted"
                    break
                reserved_provider_calls += provider_bound

            started = time.monotonic()
            if evaluation_mode == "deterministic_preflight":
                response: dict[str, Any] = {}
                deterministic_issues = deterministic_case_issues(case, contract)
                assertion_failures = list(deterministic_issues)
                actual = "not_executed"
                safe_response: dict[str, Any] = {}
                status = "deterministic_checked"
                call_count = 0
            else:
                deterministic_issues = deterministic_case_issues(case, contract)
                try:
                    raw_response = request_json(
                        base_url,
                        "/chat",
                        {"message": case["query"], "context": []},
                    )
                    safe_response = safe_response_projection(raw_response)
                    assertion_failures = assert_case(
                        case,
                        contract,
                        safe_response,
                        expected_model_id=expected_model_id,
                    )
                except (
                    HTTPError,
                    URLError,
                    TimeoutError,
                    json.JSONDecodeError,
                    ValueError,
                ) as exc:
                    safe_response = {
                        "ok": False,
                        "status": "failed",
                        "source_verdict": "transport_error",
                        "citations": [],
                        "benchmark": {},
                    }
                    assertion_failures = [
                        f"transport_error:{type(exc).__name__}"
                    ]
                response = safe_response
                actual = actual_outcome(safe_response)
                status = (
                    "completed" if safe_response.get("ok") else "failed"
                )
                call_count = provider_call_count(safe_response)
                if call_count > provider_bound:
                    assertion_failures = sorted(
                        set(
                            [
                                *assertion_failures,
                                "provider_call_bound_exceeded",
                            ]
                        )
                    )
                observed_provider_calls += call_count
                provider = dict(
                    dict(safe_response.get("benchmark") or {}).get("provider")
                    or {}
                )
                if (
                    provider.get("provider_error_class")
                    or any(
                        issue.startswith(("provider_", "transport_error:"))
                        for issue in assertion_failures
                    )
                ):
                    provider_errors += 1

            elapsed_ms = round((time.monotonic() - started) * 1000, 2)
            row = {
                "artifact_schema": ARTIFACT_SCHEMA,
                "release_tuple_sha256": bundle.release_tuple_sha256,
                "sequence": position,
                "id": case_id,
                "category": str(case.get("category") or ""),
                "query_sha256": hashlib.sha256(
                    str(case.get("query") or "").encode("utf-8")
                ).hexdigest(),
                "contract_mode": str(contract.get("mode") or ""),
                "evaluation_mode": evaluation_mode,
                "expected_outcome": str(
                    dict(contract.get("outcome_contract") or {}).get(
                        "expected_outcome"
                    )
                    or ""
                ),
                "actual_outcome": actual,
                "contract_assertion_status": (
                    "not_executed"
                    if evaluation_mode == "deterministic_preflight"
                    else ("passed" if not assertion_failures else "failed")
                ),
                "deterministic_check_status": (
                    "passed"
                    if not deterministic_issues
                    else "failed"
                ),
                "passed": not assertion_failures,
                "assertion_failures": assertion_failures,
                "status": status,
                "provider_call_observed_count": call_count,
                "provider_call_reserved_upper_bound": provider_bound,
                "latency_ms": elapsed_ms,
                "safe_response": response,
            }
            row = redact(row)
            rows.append(row)
            _append_jsonl(cases_handle, row)
            if assertion_failures:
                failure = {
                    **row,
                    "failure_reason": assertion_failures[0],
                }
                failures.append(failure)
                _append_jsonl(failures_handle, failure)
            if provider_errors >= stop_after_provider_errors:
                stop_reason = "provider_error_threshold"
                break
            if (
                evaluation_mode == "live_provider"
                and position + 1 < len(cases)
            ):
                time.sleep(60.0 / rpm)

    latencies = [float(row["latency_ms"]) for row in rows]
    contract_pass_count = sum(
        row["contract_assertion_status"] == "passed" for row in rows
    )
    deterministic_pass_count = sum(
        row["deterministic_check_status"] == "passed" for row in rows
    )
    complete_selection = len(rows) == len(cases)
    if evaluation_mode == "deterministic_preflight":
        decision = (
            "rf15_deterministic_preflight_pass"
            if complete_selection and not failures
            else "rf15_deterministic_preflight_blocked"
        )
    else:
        decision = (
            "rf15_live_provider_pass"
            if complete_selection and not failures and provider_errors == 0
            else "rf15_live_provider_blocked"
        )
    summary = {
        "artifact_schema": ARTIFACT_SCHEMA,
        "decision": decision,
        "evaluation_mode": evaluation_mode,
        "release_tuple_sha256": bundle.release_tuple_sha256,
        "benchmark_config_fingerprint": run_manifest[
            "benchmark_config_fingerprint"
        ],
        "selected_case_count": len(cases),
        "executed_case_count": len(rows),
        "pass_count": sum(bool(row["passed"]) for row in rows),
        "fail_count": len(failures),
        "contract_assertion_pass_count": contract_pass_count,
        "contract_assertion_not_executed_count": sum(
            row["contract_assertion_status"] == "not_executed" for row in rows
        ),
        "deterministic_check_pass_count": deterministic_pass_count,
        "by_category": dict(
            Counter(str(row["category"]) for row in rows)
        ),
        "by_outcome": dict(
            Counter(str(row["actual_outcome"]) for row in rows)
        ),
        "provider_call_limit": (
            max_provider_calls if evaluation_mode == "live_provider" else 0
        ),
        "provider_call_reserved_upper_bound": reserved_provider_calls,
        "provider_call_observed_count": observed_provider_calls,
        "provider_error_count": provider_errors,
        "p50_latency_ms": percentile(latencies, 0.50),
        "p95_latency_ms": percentile(latencies, 0.95),
        "p99_latency_ms": percentile(latencies, 0.99),
        "stopped_early": not complete_selection,
        "stop_reason": stop_reason,
        "runtime": dict(bundle.runtime),
        # Official M6 evidence is emitted only by merge_reports(), which
        # requires exact 300-ID coverage and rejects duplicate/mixed shards.
        "official_full_300_evidence": False,
    }
    _write_json(report_dir / "summary.json", summary)
    _write_text_lf(
        report_dir / "README.md",
        "# RF15 benchmark artifact\n\n"
        "This artifact is secret-free and bound to the release tuple in "
        "`run_manifest.json`. It intentionally excludes raw queries, answers, "
        "prompts, provider payloads, chat context and API keys. "
        "`deterministic_preflight` is not live-provider evidence.\n",
    )
    _finalize_checksums(report_dir)
    return summary


def _load_report_identity(
    report_dir: Path,
    *,
    bundle: ReleaseBundle,
    expected_mode: str,
) -> dict[str, Any]:
    manifest_path = report_dir / "run_manifest.json"
    cases_path = report_dir / "cases.jsonl"
    if not manifest_path.is_file() or not cases_path.is_file():
        raise ValueError("prior report is missing run_manifest.json or cases.jsonl")
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ValueError("prior report manifest is unreadable") from exc
    if manifest.get("artifact_schema") != ARTIFACT_SCHEMA:
        raise ValueError("prior report artifact schema mismatch")
    if manifest.get("release_tuple_sha256") != bundle.release_tuple_sha256:
        raise ValueError("prior report release tuple mismatch")
    if manifest.get("release_tuple") != bundle.release_tuple:
        raise ValueError("prior report release tuple payload drift")
    if manifest.get("evaluation_mode") != expected_mode:
        raise ValueError("prior report evaluation mode mismatch")
    return manifest


def _read_jsonl_ids(path: Path) -> set[str]:
    result: set[str] = set()
    for number, line in enumerate(
        path.read_text(encoding="utf-8").splitlines(), start=1
    ):
        if not line.strip():
            continue
        try:
            row = json.loads(line)
        except json.JSONDecodeError as exc:
            raise ValueError(f"invalid report JSONL at line {number}") from exc
        case_id = str(row.get("id") or "")
        if not case_id or case_id in result:
            raise ValueError("report contains a missing or duplicate case ID")
        result.add(case_id)
    return result


def select_cases(
    bundle: ReleaseBundle,
    *,
    max_cases: int,
    shard_index: int,
    shard_count: int,
    only_ids: set[str] | None = None,
    resume_report: Path | None = None,
    failed_from: Path | None = None,
    evaluation_mode: str,
) -> list[dict[str, Any]]:
    if not 1 <= max_cases <= EXPECTED_CASE_COUNT:
        raise ValueError(f"max-cases must be between 1 and {EXPECTED_CASE_COUNT}")
    if shard_count < 1 or not 0 <= shard_index < shard_count:
        raise ValueError("invalid shard index/count")
    cases = list(bundle.fixture_rows[:max_cases])
    cases = [
        dict(case)
        for index, case in enumerate(cases)
        if index % shard_count == shard_index
    ]
    available = {str(case["id"]) for case in cases}
    if only_ids is not None:
        unknown = only_ids - available
        if unknown:
            raise ValueError(
                f"unknown or out-of-shard fixture IDs: {','.join(sorted(unknown))}"
            )
        cases = [case for case in cases if str(case["id"]) in only_ids]
    if resume_report is not None:
        _load_report_identity(
            resume_report,
            bundle=bundle,
            expected_mode=evaluation_mode,
        )
        completed = _read_jsonl_ids(resume_report / "cases.jsonl")
        cases = [case for case in cases if str(case["id"]) not in completed]
    if failed_from is not None:
        _load_report_identity(
            failed_from,
            bundle=bundle,
            expected_mode=evaluation_mode,
        )
        failures_path = failed_from / "failures.jsonl"
        if not failures_path.is_file():
            raise ValueError("failed-from report is missing failures.jsonl")
        failed_ids = _read_jsonl_ids(failures_path)
        cases = [case for case in cases if str(case["id"]) in failed_ids]
    return cases


def merge_reports(
    report_dirs: Sequence[Path],
    *,
    output_dir: Path,
    bundle: ReleaseBundle,
) -> dict[str, Any]:
    """Merge complete live shards in fixture order and reject mixed evidence."""

    if not report_dirs:
        raise ValueError("at least one report directory is required")
    if output_dir.exists():
        raise ValueError("merge output directory already exists")
    if bundle.runtime.get("dirty") is not False:
        raise ValueError("live benchmark merge requires dirty=false")
    try:
        output_dir.resolve().relative_to(ROOT.resolve())
    except ValueError:
        pass
    else:
        raise ValueError("merge output directory must be outside the Git worktree")
    rows_by_id: dict[str, dict[str, Any]] = {}
    source_reports: list[dict[str, Any]] = []
    for report_dir in report_dirs:
        source_checksums = _validate_report_checksums(report_dir)
        manifest = _load_report_identity(
            report_dir,
            bundle=bundle,
            expected_mode="live_provider",
        )
        if dict(manifest.get("runtime") or {}).get("dirty") is not False:
            raise ValueError("cannot merge a dirty live benchmark")
        summary_path = report_dir / "summary.json"
        if not summary_path.is_file():
            raise ValueError("source report is missing summary.json")
        summary = json.loads(summary_path.read_text(encoding="utf-8"))
        if (
            summary.get("decision") != "rf15_live_provider_pass"
            or summary.get("fail_count") != 0
            or summary.get("provider_error_count") != 0
            or summary.get("stopped_early") is not False
            or summary.get("release_tuple_sha256")
            != bundle.release_tuple_sha256
        ):
            raise ValueError("source report summary is not a complete live pass")
        for line in (report_dir / "cases.jsonl").read_text(
            encoding="utf-8"
        ).splitlines():
            if not line.strip():
                continue
            row = json.loads(line)
            case_id = str(row.get("id") or "")
            if not case_id or case_id in rows_by_id:
                raise ValueError("source reports contain duplicate case IDs")
            if row.get("release_tuple_sha256") != bundle.release_tuple_sha256:
                raise ValueError("source row release tuple mismatch")
            if (
                row.get("contract_assertion_status") != "passed"
                or row.get("passed") is not True
                or row.get("assertion_failures") not in ([], ())
            ):
                raise ValueError("source report contains a non-passing case")
            rows_by_id[case_id] = row
        source_reports.append(
            {
                "report_sha256": _payload_sha256(
                    source_checksums
                ),
                "benchmark_config_fingerprint": manifest.get(
                    "benchmark_config_fingerprint"
                ),
                "provider_call_limit": summary.get("provider_call_limit"),
                "provider_call_reserved_upper_bound": summary.get(
                    "provider_call_reserved_upper_bound"
                ),
                "provider_call_observed_count": summary.get(
                    "provider_call_observed_count"
                ),
            }
        )

    ordered_ids = [str(row["id"]) for row in bundle.fixture_rows]
    missing = set(ordered_ids) - set(rows_by_id)
    extra = set(rows_by_id) - set(ordered_ids)
    if missing or extra or len(rows_by_id) != EXPECTED_CASE_COUNT:
        raise ValueError(
            "merged live evidence must cover exactly the reviewed 300 IDs"
        )

    output_dir.mkdir(parents=True, exist_ok=False)
    merge_config = {
        "evaluation_mode": "live_provider_merged",
        "source_report_count": len(report_dirs),
        "source_report_sha256": [
            item["report_sha256"] for item in source_reports
        ],
    }
    run_manifest = {
        "artifact_schema": ARTIFACT_SCHEMA,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "evaluation_mode": "live_provider_merged",
        "release_tuple": dict(bundle.release_tuple),
        "release_tuple_sha256": bundle.release_tuple_sha256,
        "runtime": dict(bundle.runtime),
        "benchmark_config": merge_config,
        "benchmark_config_fingerprint": _payload_sha256(merge_config),
        "source_reports": source_reports,
        "privacy": {
            "artifact_policy": "safe_allowlist_v1",
            "raw_request_material_excluded": True,
            "raw_generation_material_excluded": True,
            "credentials_excluded": True,
        },
    }
    _write_json(output_dir / "run_manifest.json", run_manifest)
    ordered_rows = [rows_by_id[case_id] for case_id in ordered_ids]
    _write_text_lf(
        output_dir / "cases.jsonl",
        "".join(
            json.dumps(
                row,
                ensure_ascii=False,
                sort_keys=True,
                separators=(",", ":"),
            )
            + "\n"
            for row in ordered_rows
        ),
    )
    _write_text_lf(output_dir / "failures.jsonl", "")
    latencies = [float(row.get("latency_ms") or 0) for row in ordered_rows]
    p95_latency = percentile(latencies, 0.95)
    p99_latency = percentile(latencies, 0.99)
    if (
        p95_latency is None
        or p99_latency is None
        or p95_latency > 5_000
        or p99_latency > 10_000
    ):
        raise ValueError("merged live evidence exceeds the RF15 latency SLO")
    summary = {
        "artifact_schema": ARTIFACT_SCHEMA,
        "decision": "rf15_live_300_merged_pass",
        "evaluation_mode": "live_provider_merged",
        "release_tuple_sha256": bundle.release_tuple_sha256,
        "benchmark_config_fingerprint": run_manifest[
            "benchmark_config_fingerprint"
        ],
        "selected_case_count": EXPECTED_CASE_COUNT,
        "executed_case_count": EXPECTED_CASE_COUNT,
        "pass_count": EXPECTED_CASE_COUNT,
        "fail_count": 0,
        "contract_assertion_pass_count": EXPECTED_CASE_COUNT,
        "provider_call_limit": sum(
            int(item.get("provider_call_limit") or 0)
            for item in source_reports
        ),
        "provider_call_reserved_upper_bound": sum(
            int(item.get("provider_call_reserved_upper_bound") or 0)
            for item in source_reports
        ),
        "provider_call_observed_count": sum(
            int(item.get("provider_call_observed_count") or 0)
            for item in source_reports
        ),
        "p50_latency_ms": percentile(latencies, 0.50),
        "p95_latency_ms": p95_latency,
        "p99_latency_ms": p99_latency,
        "runtime": dict(bundle.runtime),
        "official_full_300_evidence": True,
    }
    _write_json(output_dir / "summary.json", summary)
    _write_text_lf(
        output_dir / "README.md",
        "# RF15 merged live-provider benchmark\n\n"
        "Exactly 300 unique reviewed case IDs were merged in fixture order. "
        "All source reports carried the same immutable release tuple and "
        "dirty=false runtime metadata. No raw query, answer, prompt, context, "
        "provider payload or API key is present.\n",
    )
    _finalize_checksums(output_dir)
    return summary


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Run or merge the governed RF15 300-case benchmark"
    )
    parser.add_argument(
        "--release-manifest",
        type=Path,
        default=DEFAULT_RELEASE_MANIFEST,
    )
    parser.add_argument("--report-dir", type=Path)
    parser.add_argument(
        "--merge-reports",
        type=Path,
        nargs="+",
        help="Merge complete live shard report directories; makes no network call",
    )
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument(
        "--offline",
        action="store_true",
        help="Deterministic preflight only (default; zero provider calls)",
    )
    mode.add_argument(
        "--live-provider",
        action="store_true",
        help="Use the configured loopback RAG Lab",
    )
    parser.add_argument("--base-url", default="http://127.0.0.1:8910")
    parser.add_argument("--max-cases", type=int, default=EXPECTED_CASE_COUNT)
    parser.add_argument("--shard-index", type=int, default=0)
    parser.add_argument("--shard-count", type=int, default=1)
    parser.add_argument("--concurrency", type=int, default=1)
    parser.add_argument("--rpm", type=int, default=15)
    parser.add_argument(
        "--max-provider-calls",
        type=int,
        default=0,
        help="Required positive hard admission budget for --live-provider",
    )
    parser.add_argument("--stop-after-provider-errors", type=int, default=5)
    parser.add_argument("--resume-report", type=Path)
    parser.add_argument("--failed-from", type=Path)
    parser.add_argument("--only-ids")
    return parser


def main() -> int:
    args = _build_parser().parse_args()
    bundle = load_release_bundle(args.release_manifest)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    if args.merge_reports:
        if args.live_provider or args.resume_report or args.failed_from:
            raise ValueError("merge mode cannot execute or resume provider calls")
        output_dir = (
            args.report_dir
            or DEFAULT_REPORT_ROOT / f"merged-{stamp}"
        )
        summary = merge_reports(
            args.merge_reports,
            output_dir=output_dir,
            bundle=bundle,
        )
    else:
        evaluation_mode = (
            "live_provider"
            if args.live_provider
            else "deterministic_preflight"
        )
        requested_ids = (
            {
                item.strip()
                for item in str(args.only_ids).split(",")
                if item.strip()
            }
            if args.only_ids
            else None
        )
        cases = select_cases(
            bundle,
            max_cases=args.max_cases,
            shard_index=args.shard_index,
            shard_count=args.shard_count,
            only_ids=requested_ids,
            resume_report=args.resume_report,
            failed_from=args.failed_from,
            evaluation_mode=evaluation_mode,
        )
        report_dir = (
            args.report_dir
            or DEFAULT_REPORT_ROOT / stamp
        )
        summary = execute(
            cases,
            bundle=bundle,
            base_url=args.base_url,
            report_dir=report_dir,
            evaluation_mode=evaluation_mode,
            concurrency=args.concurrency,
            rpm=args.rpm,
            max_provider_calls=args.max_provider_calls,
            stop_after_provider_errors=args.stop_after_provider_errors,
            shard_index=args.shard_index,
            shard_count=args.shard_count,
        )
        output_dir = report_dir
    print(
        json.dumps(
            {
                "report_dir": str(output_dir),
                "decision": summary["decision"],
                "evaluation_mode": summary["evaluation_mode"],
                "release_tuple_sha256": summary["release_tuple_sha256"],
                "executed_case_count": summary["executed_case_count"],
                "pass_count": summary["pass_count"],
                "fail_count": summary["fail_count"],
                "provider_call_observed_count": summary.get(
                    "provider_call_observed_count", 0
                ),
            },
            ensure_ascii=False,
            sort_keys=True,
        )
    )
    return 0 if not summary["fail_count"] and not summary.get("stopped_early") else 1


if __name__ == "__main__":
    raise SystemExit(main())
