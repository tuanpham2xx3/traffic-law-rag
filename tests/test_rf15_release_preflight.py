import hashlib
import json
import subprocess
from pathlib import Path

import pytest

from traffic_eval.rf15_coverage.execution_contract import (
    build_canonical_text_tree,
    sha256_canonical_text_file,
)
from traffic_eval.gates.rf15_release_preflight import (
    build_report,
    runtime_corpus_inventory_errors,
)
from tools.build_rf15_release_manifest import build_manifest


def test_checked_in_release_manifest_passes_preflight():
    report = build_report()
    assert report["decision"] == "rf15_release_preflight_pass"
    assert report["canary_authorized"] is False
    assert report["semantic_errors"] == []


def test_extracted_archive_accepts_full_candidate_without_git_metadata(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    manifest = json.loads(
        Path(
            "data/laws/eval/rf15/fixtures/rf15_release_manifest.json"
        ).read_text(encoding="utf-8")
    )

    def git_must_not_run(*args, **kwargs):
        raise AssertionError("an extracted archive must not require .git")

    monkeypatch.setattr(
        "traffic_eval.gates.rf15_release_preflight.subprocess.run",
        git_must_not_run,
    )
    monkeypatch.setattr(
        "traffic_eval.gates.rf15_release_preflight.runtime_contract_report",
        lambda _path, *, candidate_runtime_commit=None: {
            "decision": "rf15_runtime_contract_pass",
            "candidate_git_commit": (
                candidate_runtime_commit or manifest["git_commit"]
            ),
            "manifest_release_tuple_sha256": (
                manifest["release_tuple_sha256"]
            ),
        },
    )

    exact = build_report(runtime_git_commit=manifest["git_commit"])
    descendant_candidate = build_report(runtime_git_commit="f" * 40)
    invalid = build_report(runtime_git_commit="f" * 39)

    assert exact["release_identity_attested"] is True
    assert exact["release_identity_errors"] == []
    assert descendant_candidate["release_identity_attested"] is True
    assert descendant_candidate["candidate_git_commit"] == "f" * 40
    assert descendant_candidate["authorization"]["authorized"] is False
    assert invalid["release_identity_attested"] is False
    assert invalid["release_identity_errors"] == ["candidate_git_commit_invalid"]
    assert invalid["semantic_errors"] == []


@pytest.mark.parametrize(
    ("identity_override", "expected_error"),
    (
        (
            {"candidate_git_commit": "f" * 40},
            "subgate_identity_mismatch:runtime_contract_candidate",
        ),
        (
            {"manifest_release_tuple_sha256": "f" * 64},
            "subgate_identity_mismatch:runtime_contract_manifest",
        ),
    ),
)
def test_runtime_subgate_identity_must_match_preflight_candidate(
    monkeypatch: pytest.MonkeyPatch,
    identity_override: dict[str, str],
    expected_error: str,
) -> None:
    manifest = json.loads(
        Path(
            "data/laws/eval/rf15/fixtures/rf15_release_manifest.json"
        ).read_text(encoding="utf-8")
    )
    head = subprocess.check_output(
        ("git", "rev-parse", "HEAD"),
        text=True,
        encoding="utf-8",
    ).strip()
    runtime_report = {
        "decision": "rf15_runtime_contract_pass",
        "candidate_git_commit": head,
        "manifest_release_tuple_sha256": manifest["release_tuple_sha256"],
        **identity_override,
    }
    monkeypatch.setattr(
        "traffic_eval.gates.rf15_release_preflight.runtime_contract_report",
        lambda *_args, **_kwargs: runtime_report,
    )

    report = build_report()

    assert report["decision"] == "rf15_release_preflight_blocked"
    assert expected_error in report["semantic_errors"]


def test_release_manifest_hash_drift_blocks(tmp_path):
    source = json.loads(open("data/laws/eval/rf15/fixtures/rf15_release_manifest.json", encoding="utf-8").read())
    source["fixture"]["sha256"] = "0" * 64
    path = tmp_path / "manifest.json"
    path.write_text(json.dumps(source), encoding="utf-8")
    report = build_report(path)
    assert report["decision"] == "rf15_release_preflight_blocked"
    assert "fixture_hash_mismatch" in report["errors"]


def test_release_hash_is_stable_across_lf_and_crlf(tmp_path):
    source = open(
        "data/laws/eval/rf15/fixtures/rf15_v2_corpus_300.candidates.jsonl",
        "rb",
    ).read()
    crlf = tmp_path / "fixture.jsonl"
    crlf.write_bytes(source.replace(b"\n", b"\r\n"))
    assert sha256_canonical_text_file(crlf) == sha256_canonical_text_file(
        Path("data/laws/eval/rf15/fixtures/rf15_v2_corpus_300.candidates.jsonl")
    )


def test_release_manifest_builder_pins_complete_reviewed_tuple():
    manifest = build_manifest()
    assert manifest["schema_version"] == "rf15-release-manifest-v3"
    assert manifest["hash_mode"] == "canonical_lf_sha256"
    assert manifest["fixture"]["case_count"] == 300
    assert manifest["contract"]["case_count"] == 300
    assert manifest["promotion_manifest"]["approved_count"] == 300
    assert manifest["profile_registry"]["profile_count"] == 15
    assert manifest["runtime_corpus"]["content_tree"]["hash_mode"] == (
        "canonical_lf_path_sha256_v1"
    )
    assert len(manifest["runtime_corpus"]["content_tree"]["files"]) == 4
    assert len(manifest["release_tuple_sha256"]) == 64


def test_source_content_tree_accepts_lf_normalization_and_rejects_semantic_drift(
    tmp_path: Path,
) -> None:
    root = tmp_path / "corpus"
    root.mkdir()
    (root / "corpus_v1_lookup.json").write_bytes(
        b"{\r\n  \"reviewed\": true\r\n}\r\n"
    )
    (root / "corpus_v1_chunks.jsonl").write_bytes(b"{\"chunk_id\":\"c-1\"}\n")

    first = build_canonical_text_tree(
        root,
        ["corpus_v1_chunks.jsonl", "corpus_v1_lookup.json"],
    )
    (root / "corpus_v1_lookup.json").write_bytes(
        b"{\n  \"reviewed\": true\n}\n"
    )
    normalized_lf = build_canonical_text_tree(
        root,
        ["corpus_v1_lookup.json", "corpus_v1_chunks.jsonl"],
    )
    (root / "corpus_v1_lookup.json").write_bytes(
        b"{\n  \"reviewed\": false\n}\n"
    )
    tampered = build_canonical_text_tree(
        root,
        ["corpus_v1_lookup.json", "corpus_v1_chunks.jsonl"],
    )

    assert first == normalized_lf
    assert tampered != first


def test_corpus_content_drift_blocks_preflight(tmp_path):
    source = json.loads(
        open(
            "data/laws/eval/rf15/fixtures/rf15_release_manifest.json",
            encoding="utf-8",
        ).read()
    )
    source["runtime_corpus"]["content_tree"]["sha256"] = "0" * 64
    path = tmp_path / "manifest.json"
    path.write_text(json.dumps(source), encoding="utf-8")

    report = build_report(path)

    assert report["decision"] == "rf15_release_preflight_blocked"
    assert "runtime_corpus_content_tree_mismatch" in report["errors"]


def test_non_chunks_runtime_artifact_tamper_fails_manifest_inventory(
    tmp_path: Path,
) -> None:
    corpus = tmp_path / "corpus"
    corpus.mkdir()
    lookup = corpus / "corpus_v1_lookup.json"
    lookup.write_bytes(b'{"lookup":"reviewed"}\n')
    expected_sha = hashlib.sha256(lookup.read_bytes()).hexdigest()
    fingerprint = hashlib.sha256(
        f"corpus_v1_lookup.json:{expected_sha}".encode("utf-8")
    ).hexdigest()
    manifest = {
        "fingerprint": fingerprint,
        "required_files": ["corpus_v1_lookup.json"],
        "files": [
            {
                "path": "corpus_v1_lookup.json",
                "sha256": expected_sha,
                "size_bytes": lookup.stat().st_size,
            }
        ],
    }

    assert runtime_corpus_inventory_errors(corpus, manifest) == []

    lookup.write_bytes(b'{"lookup":"tampered-and-longer"}\n')
    errors = runtime_corpus_inventory_errors(corpus, manifest)
    assert "runtime_corpus_file_hash_mismatch" in errors
    assert "runtime_corpus_file_size_mismatch" in errors
