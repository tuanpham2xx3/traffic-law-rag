import hashlib
import json
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace

import pytest

from tools import rf15_live_gemini_benchmark as benchmark
from tools.rf15_live_gemini_benchmark import (
    ARTIFACT_SCHEMA,
    DEFAULT_RELEASE_MANIFEST,
    EXPECTED_CASE_COUNT,
    actual_outcome,
    assert_case,
    execute,
    load_release_bundle,
    merge_reports,
    provider_call_count,
    provider_call_upper_bound,
    redact,
    safe_response_projection,
    select_cases,
    validate_loopback_base_url,
)


@pytest.fixture(scope="module")
def bundle():
    return load_release_bundle()


def _clean(bundle):
    return replace(bundle, runtime={**dict(bundle.runtime), "dirty": False})


def _attested_lab_info(bundle, **overrides):
    info = {
        "lab_only": True,
        "configured": True,
        "key_pool_size": 1,
        "provider_rpm": 15,
        "release_tuple_sha256": bundle.release_tuple_sha256,
        "runtime_commit": bundle.runtime["commit"],
        "corpus_fingerprint": bundle.release_tuple["runtime_corpus"][
            "fingerprint"
        ],
        "profile_registry_sha256": bundle.release_tuple["profile_registry"][
            "sha256"
        ],
        "runtime_version": bundle.release_tuple["runtime"]["runtime_version"],
        "model_id": bundle.release_tuple["runtime"]["default_model_id"],
        "prompt_version": bundle.release_tuple["runtime"]["prompt_version"],
    }
    info.update(overrides)
    return info


def _case_for_mode(bundle, mode: str, *, outcome: str | None = None):
    for case in bundle.fixture_rows:
        contract = bundle.contracts_by_id[str(case["id"])]
        if contract["mode"] == mode and (
            outcome is None
            or contract["outcome_contract"]["expected_outcome"] == outcome
        ):
            return dict(case), dict(contract)
    raise AssertionError(f"missing fixture mode {mode}")


def _matching_response(
    case,
    contract,
    *,
    unsafe: bool = False,
    provider_calls: int | None = None,
):
    route = dict(contract["route_contract"])
    evidence = dict(contract["evidence_contract"])
    outcome = dict(contract["outcome_contract"])
    expected_citations = list(evidence.get("citation_ids") or [])
    leaves = []
    for index, profile_id in enumerate(evidence.get("profile_ids") or []):
        target = next(
            (
                citation
                for citation in expected_citations
                if profile_id in {
                    profile.profile_id
                    for profile in __import__(
                        "traffic_rag.query_understanding.legal_evidence_profiles",
                        fromlist=["PROFILES"],
                    ).PROFILES
                    if citation in profile.target_chunk_ids
                }
            ),
            expected_citations[index : index + 1][0]
            if expected_citations[index : index + 1]
            else None,
        )
        leaves.append(
            {
                "case_id": f"case-{index}",
                "issue_id": f"issue-{index}",
                "disposition": "answer",
                "evidence_profile_id": profile_id,
                "citation_ids": [target] if target else [],
                "retrieval_trace_id": f"safe:{index}",
                "action_evidence_verdict": "passed",
            }
        )
    if provider_calls is None:
        provider_calls = (
            0
            if contract["mode"] == "root_policy"
            else max(1, len(evidence.get("profile_ids") or []))
        )
    response = {
        "ok": outcome["expected_outcome"] != "refuse",
        "status": "completed",
        "answer": "raw answer must never persist" if unsafe else "",
        "source_verdict": outcome["source_verdict"],
        "citations": expected_citations,
        "raw_prompt": "AIzaThisMustNeverPersist123456789" if unsafe else None,
        "provider_payload": {"authorization": "Bearer secret"} if unsafe else None,
        "benchmark": {
            "plan": {
                "decision": route["expected_route"],
                "required_slots": list(
                    dict(case.get("expected_plan") or {}).get(
                        "required_slots", []
                    )
                ),
            },
            "leaf_provenance": leaves,
            "provider": {
                "model_id": (
                    "gemini-3.1-flash-lite" if provider_calls > 0 else None
                ),
                "provider_attempts": provider_calls,
            },
            "retrieval": {"variant": "rf15", "chunk_ids": expected_citations},
            "source_verification": {"verdict": outcome["source_verdict"]},
            "execution_envelope": {
                "rf15_route": route["expected_route"],
                "provider_call_count": provider_calls,
                "trace_present": True,
            },
            "trace": [
                {
                    "raw_prompt": "AIzaTraceMustNeverPersist123456789",
                    "message": case["query"],
                }
            ],
        },
    }
    return response


def test_checked_in_release_bundle_is_exactly_reviewed_300(bundle) -> None:
    assert len(bundle.fixture_rows) == EXPECTED_CASE_COUNT
    assert len(bundle.contracts_by_id) == EXPECTED_CASE_COUNT
    assert len(bundle.release_tuple_sha256) == 64
    assert (
        bundle.release_tuple["runtime_corpus"]["content_tree_hash_mode"]
        == "canonical_lf_path_sha256_v1"
    )
    assert (
        bundle.release_tuple["fixture"]["sha256"]
        == "e93eba21394a4132d6496e47a2c2dd32e6976d98d9a821efaa52116d5afa9fe8"
    )


def test_release_manifest_hash_drift_fails_closed(tmp_path: Path) -> None:
    payload = json.loads(DEFAULT_RELEASE_MANIFEST.read_text(encoding="utf-8"))
    payload["fixture"]["sha256"] = "0" * 64
    changed = tmp_path / "rf15_release_manifest.json"
    changed.write_text(json.dumps(payload), encoding="utf-8")
    with pytest.raises(ValueError, match="fixture canonical hash drift"):
        load_release_bundle(changed)


def test_attested_commit_cannot_override_git_checkout(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    actual = "a" * 40
    monkeypatch.setattr(benchmark, "_has_git_metadata", lambda: True)
    monkeypatch.setattr(
        benchmark.subprocess,
        "run",
        lambda *_args, **_kwargs: SimpleNamespace(returncode=0),
    )
    monkeypatch.setattr(
        benchmark,
        "git_metadata",
        lambda: {"commit": actual, "dirty": False},
    )

    with pytest.raises(
        ValueError,
        match="attested runtime commit does not match Git HEAD",
    ):
        benchmark._runtime_identity(
            baseline_commit="c" * 40,
            attested_runtime_commit="b" * 40,
        )


def test_attested_source_checkout_must_be_clean(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    actual = "a" * 40
    monkeypatch.setattr(benchmark, "_has_git_metadata", lambda: True)
    monkeypatch.setattr(
        benchmark.subprocess,
        "run",
        lambda *_args, **_kwargs: SimpleNamespace(returncode=0),
    )
    monkeypatch.setattr(
        benchmark,
        "git_metadata",
        lambda: {"commit": actual, "dirty": True},
    )

    with pytest.raises(ValueError, match="source checkout must be clean"):
        benchmark._runtime_identity(
            baseline_commit="c" * 40,
            attested_runtime_commit=actual,
        )


def test_extracted_release_requires_matching_commit_marker(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    commit = "a" * 40
    monkeypatch.setattr(benchmark, "ROOT", tmp_path)
    (tmp_path / ".release-git-commit").write_text(
        commit + "\n",
        encoding="ascii",
    )

    assert benchmark._runtime_identity(
        baseline_commit="c" * 40,
        attested_runtime_commit=commit,
    ) == {"commit": commit, "dirty": False}
    with pytest.raises(ValueError, match="commit marker mismatch"):
        benchmark._runtime_identity(
            baseline_commit="c" * 40,
            attested_runtime_commit="b" * 40,
        )


def test_three_deterministic_shards_cover_300_once_in_fixture_order(bundle) -> None:
    shards = [
        select_cases(
            bundle,
            max_cases=300,
            shard_index=index,
            shard_count=3,
            evaluation_mode="deterministic_preflight",
        )
        for index in range(3)
    ]
    assert [len(shard) for shard in shards] == [100, 100, 100]
    ids = [str(case["id"]) for shard in shards for case in shard]
    assert len(ids) == len(set(ids)) == 300
    expected = [str(case["id"]) for case in bundle.fixture_rows]
    reconstructed = [
        str(shards[index % 3][index // 3]["id"]) for index in range(300)
    ]
    assert reconstructed == expected


def test_offline_preflight_never_calls_network_or_claims_live_contract_pass(
    bundle, tmp_path: Path, monkeypatch
) -> None:
    monkeypatch.setattr(
        "tools.rf15_live_gemini_benchmark.request_json",
        lambda *_args, **_kwargs: (_ for _ in ()).throw(
            AssertionError("network called")
        ),
    )
    cases = [dict(item) for item in bundle.fixture_rows[:3]]
    report = tmp_path / "offline"
    summary = execute(
        cases,
        bundle=bundle,
        base_url="http://not-used.invalid",
        report_dir=report,
        evaluation_mode="deterministic_preflight",
    )
    assert summary["decision"] == "rf15_deterministic_preflight_pass"
    assert summary["provider_call_limit"] == 0
    assert summary["provider_call_observed_count"] == 0
    assert summary["contract_assertion_pass_count"] == 0
    assert summary["contract_assertion_not_executed_count"] == 3
    assert summary["official_full_300_evidence"] is False
    assert (report / "checksums.json").is_file()
    rows = [
        json.loads(line)
        for line in (report / "cases.jsonl").read_text(
            encoding="utf-8"
        ).splitlines()
    ]
    assert all(row["actual_outcome"] == "not_executed" for row in rows)


def test_live_mode_requires_clean_runtime_before_network(
    bundle, tmp_path: Path, monkeypatch
) -> None:
    dirty = replace(bundle, runtime={**dict(bundle.runtime), "dirty": True})
    monkeypatch.setattr(
        "tools.rf15_live_gemini_benchmark.request_json",
        lambda *_args, **_kwargs: (_ for _ in ()).throw(
            AssertionError("network called")
        ),
    )
    with pytest.raises(RuntimeError, match="dirty=false"):
        execute(
            [dict(bundle.fixture_rows[0])],
            bundle=dirty,
            base_url="http://127.0.0.1:8910",
            report_dir=tmp_path / "live",
            evaluation_mode="live_provider",
            max_provider_calls=1,
        )


def test_live_mode_requires_explicit_provider_budget(
    bundle, tmp_path: Path, monkeypatch
) -> None:
    monkeypatch.setattr(
        "tools.rf15_live_gemini_benchmark.request_json",
        lambda *_args, **_kwargs: (_ for _ in ()).throw(
            AssertionError("network called")
        ),
    )
    with pytest.raises(ValueError, match="explicit max-provider-calls"):
        execute(
            [dict(bundle.fixture_rows[0])],
            bundle=_clean(bundle),
            base_url="http://127.0.0.1:8910",
            report_dir=tmp_path / "live",
            evaluation_mode="live_provider",
            max_provider_calls=0,
        )


@pytest.mark.parametrize(
    "url",
    [
        "https://127.0.0.1:8910",
        "http://example.com:8910",
        "http://user:secret@127.0.0.1:8910",
        "http://127.0.0.1",
        "http://127.0.0.1:8910/path",
    ],
)
def test_lab_url_must_be_explicit_loopback_http(url: str) -> None:
    with pytest.raises(ValueError):
        validate_loopback_base_url(url)
    assert (
        validate_loopback_base_url("http://127.0.0.1:8910")
        == "http://127.0.0.1:8910"
    )


def test_provider_budget_admission_stops_before_multi_leaf_call(
    bundle, tmp_path: Path, monkeypatch
) -> None:
    case, contract = _case_for_mode(bundle, "rf15_multi_leaf")
    bound = provider_call_upper_bound(contract, key_pool_size=1)
    assert bound >= 2
    calls: list[str] = []

    def fake_request(_base, path, _payload=None, **_kwargs):
        calls.append(path)
        if path == "/benchmark-info":
            return _attested_lab_info(bundle)
        raise AssertionError("chat call exceeded admission budget")

    monkeypatch.setattr(
        "tools.rf15_live_gemini_benchmark.request_json", fake_request
    )
    summary = execute(
        [case],
        bundle=_clean(bundle),
        base_url="http://127.0.0.1:8910",
        report_dir=tmp_path / "budgeted",
        evaluation_mode="live_provider",
        max_provider_calls=bound - 1,
    )
    assert calls == ["/benchmark-info"]
    assert summary["executed_case_count"] == 0
    assert summary["stop_reason"] == "provider_call_budget_exhausted"
    assert summary["provider_call_reserved_upper_bound"] == 0


def test_live_artifact_is_secret_free_and_uses_only_reviewed_oracle_at_assertion(
    bundle, tmp_path: Path, monkeypatch
) -> None:
    case, contract = _case_for_mode(bundle, "rf15_single_leaf")
    raw = _matching_response(case, contract, unsafe=True)

    def fake_request(_base, path, payload=None, **_kwargs):
        if path == "/benchmark-info":
            return _attested_lab_info(bundle)
        assert payload == {"message": case["query"], "context": []}
        return raw

    monkeypatch.setattr(
        "tools.rf15_live_gemini_benchmark.request_json", fake_request
    )
    report = tmp_path / "live"
    summary = execute(
        [case],
        bundle=_clean(bundle),
        base_url="http://127.0.0.1:8910",
        report_dir=report,
        evaluation_mode="live_provider",
        max_provider_calls=1,
    )
    assert summary["decision"] == "rf15_live_provider_pass"
    assert summary["contract_assertion_pass_count"] == 1
    assert summary["provider_call_reserved_upper_bound"] == 1
    assert summary["provider_call_observed_count"] == 1
    serialized = "\n".join(
        path.read_text(encoding="utf-8")
        for path in report.iterdir()
        if path.is_file()
    )
    assert case["query"] not in serialized
    assert "raw answer must never persist" not in serialized
    assert "AIzaThisMustNeverPersist" not in serialized
    assert "Bearer secret" not in serialized
    assert '"provider_payload":' not in serialized
    row = json.loads((report / "cases.jsonl").read_text(encoding="utf-8"))
    assert len(row["query_sha256"]) == 64
    assert "trace" not in row["safe_response"]["benchmark"]


def test_required_lab_attestation_mismatch_fails_before_chat(
    bundle, tmp_path: Path, monkeypatch
) -> None:
    case, _contract = _case_for_mode(bundle, "root_policy", outcome="clarify")
    calls: list[str] = []

    def fake_request(_base, path, _payload=None, **_kwargs):
        calls.append(path)
        assert path == "/benchmark-info"
        return _attested_lab_info(bundle, corpus_fingerprint="drifted")

    monkeypatch.setattr(
        "tools.rf15_live_gemini_benchmark.request_json", fake_request
    )
    with pytest.raises(RuntimeError, match="attestation drift"):
        execute(
            [case],
            bundle=_clean(bundle),
            base_url="http://127.0.0.1:8910",
            report_dir=tmp_path / "attested",
            evaluation_mode="live_provider",
            max_provider_calls=1,
        )
    assert calls == ["/benchmark-info"]


def test_missing_lab_attestation_blocks_before_chat(
    bundle, tmp_path: Path, monkeypatch
) -> None:
    case, _contract = _case_for_mode(bundle, "root_policy", outcome="clarify")
    calls: list[str] = []

    def fake_request(_base, path, _payload=None, **_kwargs):
        calls.append(path)
        assert path == "/benchmark-info"
        return {
            "lab_only": True,
            "configured": True,
            "key_pool_size": 1,
            "provider_rpm": 15,
        }

    monkeypatch.setattr(
        "tools.rf15_live_gemini_benchmark.request_json", fake_request
    )
    with pytest.raises(RuntimeError, match="attestation missing"):
        execute(
            [case],
            bundle=_clean(bundle),
            base_url="http://127.0.0.1:8910",
            report_dir=tmp_path / "missing-attestation",
            evaluation_mode="live_provider",
            max_provider_calls=1,
        )
    assert calls == ["/benchmark-info"]


@pytest.mark.parametrize(
    "field",
    ["runtime_version", "model_id", "prompt_version"],
)
def test_exposed_lab_runtime_identity_mismatch_blocks_before_chat(
    bundle, tmp_path: Path, monkeypatch, field: str
) -> None:
    case, _contract = _case_for_mode(bundle, "root_policy", outcome="clarify")
    calls: list[str] = []

    def fake_request(_base, path, _payload=None, **_kwargs):
        calls.append(path)
        assert path == "/benchmark-info"
        return _attested_lab_info(bundle, **{field: "drifted"})

    monkeypatch.setattr(
        "tools.rf15_live_gemini_benchmark.request_json", fake_request
    )
    with pytest.raises(RuntimeError, match=f"attestation drift: {field}"):
        execute(
            [case],
            bundle=_clean(bundle),
            base_url="http://127.0.0.1:8910",
            report_dir=tmp_path / field,
            evaluation_mode="live_provider",
            max_provider_calls=1,
        )
    assert calls == ["/benchmark-info"]


def test_reviewed_contract_assertion_detects_profile_and_citation_drift(
    bundle,
) -> None:
    case, contract = _case_for_mode(bundle, "rf15_single_leaf")
    response = safe_response_projection(_matching_response(case, contract))
    assert assert_case(
        case,
        contract,
        response,
        expected_model_id="gemini-3.1-flash-lite",
    ) == []
    response["citations"] = ["outside-reviewed-contract"]
    response["benchmark"]["leaf_provenance"][0][
        "evidence_profile_id"
    ] = "wrong-profile"
    failures = assert_case(case, contract, response)
    assert "citation_contract_mismatch" in failures
    assert "evidence_profile_set_mismatch" in failures


def test_safe_projection_keeps_only_attempted_profile_ids(bundle) -> None:
    case, contract = _case_for_mode(bundle, "rf15_single_leaf")
    response = _matching_response(case, contract, unsafe=True)
    response["benchmark"]["execution_envelope"][
        "attempted_profile_ids"
    ] = ["speeding_motorcycle_over_20"]
    response["benchmark"]["execution_envelope"]["raw_query"] = case[
        "query"
    ]

    projected = safe_response_projection(response)

    assert projected["benchmark"]["execution_envelope"][
        "attempted_profile_ids"
    ] == ["speeding_motorcycle_over_20"]
    assert (
        "raw_query"
        not in projected["benchmark"]["execution_envelope"]
    )
    assert case["query"] not in json.dumps(projected)


def test_applicable_deterministic_answer_may_use_zero_provider_calls(
    bundle,
) -> None:
    case, contract = _case_for_mode(bundle, "rf15_single_leaf")
    response = safe_response_projection(
        _matching_response(case, contract, provider_calls=0)
    )
    assert provider_call_count(response) == 0
    assert assert_case(
        case,
        contract,
        response,
        expected_model_id="gemini-3.1-flash-lite",
    ) == []


def test_actual_provider_answer_records_positive_observed_calls(bundle) -> None:
    case, contract = _case_for_mode(bundle, "rf15_single_leaf")
    response = safe_response_projection(
        _matching_response(case, contract, provider_calls=1)
    )
    assert provider_call_count(response) == 1
    assert assert_case(
        case,
        contract,
        response,
        expected_model_id="gemini-3.1-flash-lite",
    ) == []


def test_root_policy_outcome_is_distinct_and_cost_free(bundle) -> None:
    case, contract = _case_for_mode(bundle, "root_policy", outcome="clarify")
    response = safe_response_projection(_matching_response(case, contract))
    assert actual_outcome(response) == "clarify"
    assert provider_call_count(response) == 0
    assert assert_case(case, contract, response) == []


def test_resume_requires_same_tuple_and_skips_completed_ids(
    bundle, tmp_path: Path
) -> None:
    prior = tmp_path / "prior"
    execute(
        [dict(bundle.fixture_rows[0])],
        bundle=bundle,
        base_url="http://unused.invalid",
        report_dir=prior,
        evaluation_mode="deterministic_preflight",
    )
    selected = select_cases(
        bundle,
        max_cases=2,
        shard_index=0,
        shard_count=1,
        resume_report=prior,
        evaluation_mode="deterministic_preflight",
    )
    assert [row["id"] for row in selected] == [bundle.fixture_rows[1]["id"]]

    manifest_path = prior / "run_manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    manifest["release_tuple_sha256"] = "0" * 64
    manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
    with pytest.raises(ValueError, match="release tuple mismatch"):
        select_cases(
            bundle,
            max_cases=2,
            shard_index=0,
            shard_count=1,
            resume_report=prior,
            evaluation_mode="deterministic_preflight",
        )


def _write_live_shard(
    report: Path, bundle, cases, *, latency_ms: float = 10
) -> None:
    report.mkdir()
    manifest = {
        "artifact_schema": ARTIFACT_SCHEMA,
        "evaluation_mode": "live_provider",
        "release_tuple": dict(bundle.release_tuple),
        "release_tuple_sha256": bundle.release_tuple_sha256,
        "runtime": {**dict(bundle.runtime), "dirty": False},
        "benchmark_config_fingerprint": hashlib.sha256(
            str(report).encode()
        ).hexdigest(),
    }
    (report / "run_manifest.json").write_text(
        json.dumps(manifest), encoding="utf-8"
    )
    rows = [
        {
            "artifact_schema": ARTIFACT_SCHEMA,
            "release_tuple_sha256": bundle.release_tuple_sha256,
            "id": str(case["id"]),
            "contract_assertion_status": "passed",
            "passed": True,
            "assertion_failures": [],
            "latency_ms": latency_ms,
        }
        for case in cases
    ]
    (report / "cases.jsonl").write_text(
        "".join(json.dumps(row) + "\n" for row in rows),
        encoding="utf-8",
    )
    (report / "failures.jsonl").write_text("", encoding="utf-8")
    (report / "summary.json").write_text(
        json.dumps(
            {
                "decision": "rf15_live_provider_pass",
                "release_tuple_sha256": bundle.release_tuple_sha256,
                "fail_count": 0,
                "provider_error_count": 0,
                "stopped_early": False,
                "provider_call_limit": 100,
                "provider_call_reserved_upper_bound": 80,
                "provider_call_observed_count": 40,
            }
        ),
        encoding="utf-8",
    )
    (report / "README.md").write_text("safe report\n", encoding="utf-8")
    names = (
        "run_manifest.json",
        "cases.jsonl",
        "failures.jsonl",
        "summary.json",
        "README.md",
    )
    (report / "checksums.json").write_text(
        json.dumps(
            {
                "schema_version": "rf15-benchmark-checksums-v1",
                "files": {
                    name: hashlib.sha256((report / name).read_bytes()).hexdigest()
                    for name in names
                },
            }
        ),
        encoding="utf-8",
    )


def test_merge_three_live_shards_requires_exact_unique_300_and_same_tuple(
    bundle, tmp_path: Path
) -> None:
    clean = _clean(bundle)
    reports = []
    for index in range(3):
        report = tmp_path / f"shard-{index}"
        _write_live_shard(
            report,
            clean,
            [
                case
                for position, case in enumerate(clean.fixture_rows)
                if position % 3 == index
            ],
        )
        reports.append(report)
    output = tmp_path / "merged"
    summary = merge_reports(
        reports,
        output_dir=output,
        bundle=clean,
    )
    assert summary["decision"] == "rf15_live_300_merged_pass"
    assert summary["official_full_300_evidence"] is True
    assert summary["executed_case_count"] == 300
    merged_ids = [
        json.loads(line)["id"]
        for line in (output / "cases.jsonl").read_text(
            encoding="utf-8"
        ).splitlines()
    ]
    assert merged_ids == [str(case["id"]) for case in clean.fixture_rows]
    assert (output / "checksums.json").is_file()


def test_merge_rejects_duplicate_case_ids(bundle, tmp_path: Path) -> None:
    clean = _clean(bundle)
    first = tmp_path / "first"
    second = tmp_path / "second"
    _write_live_shard(first, clean, clean.fixture_rows[:1])
    _write_live_shard(second, clean, clean.fixture_rows[:1])
    with pytest.raises(ValueError, match="duplicate case IDs"):
        merge_reports(
            [first, second],
            output_dir=tmp_path / "merged",
            bundle=clean,
        )


def test_merge_rejects_source_checksum_tampering(
    bundle, tmp_path: Path
) -> None:
    clean = _clean(bundle)
    report = tmp_path / "source"
    _write_live_shard(report, clean, clean.fixture_rows)
    with (report / "cases.jsonl").open("a", encoding="utf-8") as handle:
        handle.write("\n")
    with pytest.raises(ValueError, match="checksum mismatch"):
        merge_reports(
            [report],
            output_dir=tmp_path / "merged",
            bundle=clean,
        )


def test_merge_enforces_latency_slo(bundle, tmp_path: Path) -> None:
    clean = _clean(bundle)
    report = tmp_path / "slow"
    _write_live_shard(
        report,
        clean,
        clean.fixture_rows,
        latency_ms=6_000,
    )
    with pytest.raises(ValueError, match="latency SLO"):
        merge_reports(
            [report],
            output_dir=tmp_path / "merged",
            bundle=clean,
        )


def test_redaction_removes_secret_names_and_values() -> None:
    value = redact(
        {
            "api_key": "AIzaShouldDisappear123456789012345",
            "raw_provider_payload": "secret",
            "safe": "Bearer: token-that-must-disappear",
            "safe_counter": 7,
        }
    )
    serialized = json.dumps(value)
    assert "ShouldDisappear" not in serialized
    assert "token-that-must-disappear" not in serialized
    assert "secret" not in serialized
    assert value["safe_counter"] == 7
