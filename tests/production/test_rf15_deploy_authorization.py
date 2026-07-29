from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest

import traffic_rag.deploy_check as deploy_check
from traffic_rag.config import RF15Mode, seal_rf15_config_fingerprint
from traffic_rag.runtime import PROMPT_VERSION, RUNTIME_VERSION


RELEASE_COMMIT = "a" * 40
CORPUS_RELEASE_ID = "rf15-test-corpus-v1"
CORPUS_LOOKUP_BYTES = b'{"lookup":"reviewed"}\n'
CORPUS_LOOKUP_SHA256 = hashlib.sha256(CORPUS_LOOKUP_BYTES).hexdigest()
CORPUS_FINGERPRINT = hashlib.sha256(
    f"corpus_v1_lookup.json:{CORPUS_LOOKUP_SHA256}".encode("utf-8")
).hexdigest()
CORPUS_MANIFEST_TEXT = json.dumps(
    {
        "schema_version": "corpus-v1",
        "corpus_version": CORPUS_RELEASE_ID,
        "fingerprint": CORPUS_FINGERPRINT,
        "required_files": ["corpus_v1_lookup.json"],
        "files": [
            {
                "path": "corpus_v1_lookup.json",
                "sha256": CORPUS_LOOKUP_SHA256,
                "size_bytes": len(CORPUS_LOOKUP_BYTES),
            }
        ],
    },
    ensure_ascii=False,
    indent=2,
) + "\n"
CORPUS_MANIFEST_SHA256 = hashlib.sha256(
    CORPUS_MANIFEST_TEXT.encode("utf-8")
).hexdigest()


def _demo_env(tmp_path: Path) -> dict[str, str]:
    corpus_dir = tmp_path / "corpus" / "current"
    corpus_dir.mkdir(parents=True, exist_ok=True)
    (corpus_dir / "corpus-manifest.json").write_text(
        CORPUS_MANIFEST_TEXT,
        encoding="utf-8",
        newline="\n",
    )
    (corpus_dir / "corpus_v1_lookup.json").write_bytes(CORPUS_LOOKUP_BYTES)
    return {
        "TRAFFIC_RAG_ENV": "production",
        "TRAFFIC_RAG_APP_MODE": "demo_ip",
        "TRAFFIC_RAG_HISTORY_BACKEND": "sqlite_demo",
        "TRAFFIC_RAG_DEMO_IDENTITY_MODE": "ip_plus_cookie",
        "TRAFFIC_RAG_PUBLIC_HOST": "demo.example.test",
        "TRAFFIC_RAG_API_HOST": "demo-api.example.test",
        "TRAFFIC_RAG_OPS_HOST": "demo-ops.example.test",
        "TRAFFIC_RAG_ALLOWED_ORIGIN": "https://demo.example.test",
        "TRAFFIC_RAG_ROOT": str(tmp_path),
        "TRAFFIC_RAG_SESSION_SECRET": "s" * 40,
        "TRAFFIC_RAG_TURNSTILE_SECRET": "turnstile-secret",
        "TRAFFIC_RAG_DEMO_IDENTITY_SECRET": "i" * 40,
        "TRAFFIC_RAG_CHAT_ENCRYPTION_KEY": (
            "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA="
        ),
        "TRAFFIC_RAG_CF_ACCESS_ISSUER": "https://team.cloudflareaccess.com",
        "TRAFFIC_RAG_CF_ACCESS_AUDIENCE": "demo-ops-audience",
        "TRAFFIC_RAG_CF_ACCESS_OWNER_EMAIL": "owner@example.test",
        "TRAFFIC_RAG_CF_ACCESS_JWKS_URL": (
            "https://team.cloudflareaccess.com/cdn-cgi/access/certs"
        ),
        "GEMINI_API_KEYS": "gemini-test-key",
        "TELEGRAM_BOT_TOKEN": "123456:telegram-token",
        "TELEGRAM_ALERT_CHAT_ID": "-1001234567890",
    }


def _with_rf15(
    env: dict[str, str],
    *,
    mode: RF15Mode,
    percent: float,
) -> str:
    version = "rf15-deploy-test-v1"
    step = f"rf15:{mode.value}"
    fingerprint = seal_rf15_config_fingerprint(
        mode=mode,
        canary_percent=percent,
        kill_switch=False,
        config_version=version,
        rollout_step=step,
    )
    env.update(
        {
            "TRAFFIC_RAG_RF15_MODE": mode.value,
            "TRAFFIC_RAG_RF15_CANARY_PERCENT": str(percent),
            "TRAFFIC_RAG_RF15_KILL_SWITCH": "false",
            "TRAFFIC_RAG_RF15_CONFIG_VERSION": version,
            "TRAFFIC_RAG_RF15_ROLLOUT_STEP": step,
            "TRAFFIC_RAG_RF15_CONFIG_FINGERPRINT": fingerprint,
            "TRAFFIC_RAG_RF15_ASSIGNMENT_SECRET": "r" * 40,
        }
    )
    return fingerprint


def _write_env(path: Path, env: dict[str, str]) -> Path:
    path.write_text(
        "\n".join(f"{key}={value}" for key, value in env.items()) + "\n",
        encoding="utf-8",
    )
    return path


def _report(
    *,
    fingerprint: str = "b" * 64,
    authorized: bool = True,
    max_percent: float | None = 1.0,
    semantic_errors: list[str] | None = None,
    identity_attested: bool = True,
    blockers: list[str] | None = None,
    sealed_overrides: dict[str, object] | None = None,
) -> dict[str, object]:
    semantic = list(semantic_errors or [])
    sealed_runtime_identity: dict[str, object] = {
        "corpus_manifest_sha256": CORPUS_MANIFEST_SHA256,
        "corpus_fingerprint": CORPUS_FINGERPRINT,
        "corpus_release_id": CORPUS_RELEASE_ID,
        "runtime_version": RUNTIME_VERSION,
        "prompt_version": PROMPT_VERSION,
        "default_model_id": "gemini-3.1-flash-lite",
    }
    sealed_runtime_identity.update(sealed_overrides or {})
    return {
        "decision": (
            "rf15_release_preflight_pass"
            if not semantic
            else "rf15_release_preflight_blocked"
        ),
        "errors": semantic,
        "semantic_errors": semantic,
        "release_identity_errors": (
            [] if identity_attested else ["git_commit_mismatch"]
        ),
        "release_identity_attested": identity_attested,
        "candidate_git_commit": (
            RELEASE_COMMIT if identity_attested else None
        ),
        "sealed_runtime_identity": sealed_runtime_identity,
        "canary_authorized": authorized and not semantic,
        "authorization": {
            "authorized": authorized,
            "blockers": list(blockers or []),
            "rollout_config_fingerprint": fingerprint,
            "candidate_git_commit": RELEASE_COMMIT,
            "max_canary_percent": max_percent,
        },
    }


@pytest.mark.parametrize("mode", [RF15Mode.OFF, RF15Mode.SHADOW])
def test_off_and_shadow_allow_archive_without_git_after_semantic_pass(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    mode: RF15Mode,
) -> None:
    env = _demo_env(tmp_path)
    if mode == RF15Mode.SHADOW:
        _with_rf15(env, mode=mode, percent=0)
    env_file = _write_env(tmp_path / f"{mode.value}.env", env)
    calls = 0
    original_load = deploy_check.load_production_config

    def counted_load(values):
        nonlocal calls
        calls += 1
        return original_load(values)

    monkeypatch.setattr(deploy_check, "load_production_config", counted_load)
    monkeypatch.setattr(
        deploy_check,
        "build_rf15_release_report",
        lambda *args, **kwargs: _report(
            authorized=False,
            max_percent=None,
            identity_attested=False,
            blockers=["external_evidence_missing"],
        ),
    )

    assert deploy_check.main(["--env-file", str(env_file)]) == 0
    assert calls == 1


def test_semantic_preflight_blocks_even_off_mode(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    env_file = _write_env(tmp_path / "off.env", _demo_env(tmp_path))
    monkeypatch.setattr(
        deploy_check,
        "build_rf15_release_report",
        lambda *args, **kwargs: _report(
            authorized=False,
            semantic_errors=["manifest_unreadable"],
            identity_attested=False,
        ),
    )

    with pytest.raises(SystemExit, match="semantic release preflight blocked"):
        deploy_check.main(["--env-file", str(env_file)])


def test_canary_requires_external_evidence_and_exact_release_identity(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    env = _demo_env(tmp_path)
    _with_rf15(env, mode=RF15Mode.CANARY, percent=1)
    env_file = _write_env(tmp_path / "canary.env", env)

    monkeypatch.setattr(
        deploy_check,
        "build_rf15_release_report",
        lambda *args, **kwargs: _report(
            authorized=False,
            blockers=["rf15-canary-approval.json:missing_or_unreadable"],
        ),
    )
    with pytest.raises(SystemExit, match="not authorized"):
        deploy_check.main(
            [
                "--env-file",
                str(env_file),
                "--release-git-commit",
                RELEASE_COMMIT,
            ]
        )

    monkeypatch.setattr(
        deploy_check,
        "build_rf15_release_report",
        lambda *args, **kwargs: _report(identity_attested=False),
    )
    with pytest.raises(SystemExit, match="exact release identity"):
        deploy_check.main(
            [
                "--env-file",
                str(env_file),
                "--release-git-commit",
                RELEASE_COMMIT,
            ]
        )


def test_canary_fingerprint_and_traffic_ceiling_are_enforced(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    env = _demo_env(tmp_path)
    fingerprint = _with_rf15(env, mode=RF15Mode.CANARY, percent=1)
    env_file = _write_env(tmp_path / "canary.env", env)
    argv = [
        "--env-file",
        str(env_file),
        "--release-git-commit",
        RELEASE_COMMIT,
    ]

    monkeypatch.setattr(
        deploy_check,
        "build_rf15_release_report",
        lambda *args, **kwargs: _report(fingerprint="c" * 64),
    )
    with pytest.raises(SystemExit, match="fingerprint mismatch"):
        deploy_check.main(argv)

    monkeypatch.setattr(
        deploy_check,
        "build_rf15_release_report",
        lambda *args, **kwargs: _report(
            fingerprint=fingerprint,
            max_percent=0.5,
        ),
    )
    with pytest.raises(SystemExit, match="exceeds approval"):
        deploy_check.main(argv)

    monkeypatch.setattr(
        deploy_check,
        "build_rf15_release_report",
        lambda *args, **kwargs: _report(
            fingerprint=fingerprint,
            max_percent=1.0,
        ),
    )
    assert deploy_check.main(argv) == 0


def test_initial_canary_approval_cannot_authorize_serve(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    env = _demo_env(tmp_path)
    fingerprint = _with_rf15(env, mode=RF15Mode.SERVE, percent=100)
    env_file = _write_env(tmp_path / "serve.env", env)
    monkeypatch.setattr(
        deploy_check,
        "build_rf15_release_report",
        lambda *args, **kwargs: _report(
            fingerprint=fingerprint,
            max_percent=1.0,
        ),
    )

    with pytest.raises(SystemExit, match="initial canary approval cannot authorize serve"):
        deploy_check.main(
            [
                "--env-file",
                str(env_file),
                "--release-git-commit",
                RELEASE_COMMIT,
            ]
        )


def test_active_runtime_corpus_must_match_sealed_manifest(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    env = _demo_env(tmp_path)
    fingerprint = _with_rf15(env, mode=RF15Mode.CANARY, percent=1)
    corpus_manifest = tmp_path / "corpus" / "current" / "corpus-manifest.json"
    drifted = json.loads(CORPUS_MANIFEST_TEXT)
    drifted["fingerprint"] = "e" * 64
    corpus_manifest.write_text(
        json.dumps(drifted, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    env_file = _write_env(tmp_path / "corpus-drift.env", env)
    monkeypatch.setattr(
        deploy_check,
        "build_rf15_release_report",
        lambda *args, **kwargs: _report(fingerprint=fingerprint),
    )

    with pytest.raises(SystemExit, match="runtime identity mismatch"):
        deploy_check.main(
            [
                "--env-file",
                str(env_file),
                "--release-git-commit",
                RELEASE_COMMIT,
            ]
        )


def test_active_runtime_corpus_file_tamper_is_blocked(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    env = _demo_env(tmp_path)
    fingerprint = _with_rf15(env, mode=RF15Mode.CANARY, percent=1)
    (tmp_path / "corpus" / "current" / "corpus_v1_lookup.json").write_bytes(
        b'{"lookup":"tampered-and-longer"}\n'
    )
    env_file = _write_env(tmp_path / "corpus-file-drift.env", env)
    monkeypatch.setattr(
        deploy_check,
        "build_rf15_release_report",
        lambda *args, **kwargs: _report(fingerprint=fingerprint),
    )

    with pytest.raises(SystemExit, match="runtime_corpus_file_hash_mismatch"):
        deploy_check.main(
            [
                "--env-file",
                str(env_file),
                "--release-git-commit",
                RELEASE_COMMIT,
            ]
        )


@pytest.mark.parametrize(
    ("field", "value", "expected"),
    [
        ("default_model_id", "gemini-drift", "model_id"),
        ("runtime_version", "runtime-drift", "runtime_version"),
        ("prompt_version", "prompt-drift", "prompt_version"),
    ],
)
def test_active_model_prompt_and_runtime_must_match_sealed_identity(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    field: str,
    value: str,
    expected: str,
) -> None:
    env = _demo_env(tmp_path)
    fingerprint = _with_rf15(env, mode=RF15Mode.CANARY, percent=1)
    env_file = _write_env(tmp_path / f"{field}.env", env)
    monkeypatch.setattr(
        deploy_check,
        "build_rf15_release_report",
        lambda *args, **kwargs: _report(
            fingerprint=fingerprint,
            sealed_overrides={field: value},
        ),
    )

    with pytest.raises(SystemExit, match=expected):
        deploy_check.main(
            [
                "--env-file",
                str(env_file),
                "--release-git-commit",
                RELEASE_COMMIT,
            ]
        )


def test_actual_gemini_provider_model_must_match_sealed_identity(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    env = _demo_env(tmp_path)
    env["GEMINI_PRIMARY_MODEL"] = "gemini-provider-drift"
    fingerprint = _with_rf15(env, mode=RF15Mode.CANARY, percent=1)
    env_file = _write_env(tmp_path / "provider-model.env", env)
    monkeypatch.setattr(
        deploy_check,
        "build_rf15_release_report",
        lambda *args, **kwargs: _report(fingerprint=fingerprint),
    )

    with pytest.raises(SystemExit, match="model_id"):
        deploy_check.main(
            [
                "--env-file",
                str(env_file),
                "--release-git-commit",
                RELEASE_COMMIT,
            ]
        )


def test_lowercase_placeholders_are_rejected_before_preflight(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    env = _demo_env(tmp_path)
    env["GEMINI_API_KEYS"] = "change_me"
    env_file = _write_env(tmp_path / "placeholder.env", env)
    preflight_called = False

    def unexpected_preflight(*args, **kwargs):
        nonlocal preflight_called
        preflight_called = True
        return _report()

    monkeypatch.setattr(
        deploy_check,
        "build_rf15_release_report",
        unexpected_preflight,
    )

    with pytest.raises(SystemExit, match="missing required production values"):
        deploy_check.main(["--env-file", str(env_file)])
    assert preflight_called is False


def test_manifest_and_evidence_paths_are_configurable_without_secrets(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    env = _demo_env(tmp_path)
    env["TRAFFIC_RAG_RF15_RELEASE_MANIFEST_PATH"] = "ignored-manifest.json"
    env["TRAFFIC_RAG_RF15_AUTHORIZATION_EVIDENCE_DIR"] = "ignored-evidence"
    env_file = _write_env(tmp_path / "paths.env", env)
    manifest = tmp_path / "external-manifest.json"
    evidence = tmp_path / "external-evidence"
    observed: dict[str, object] = {}

    def capture(manifest_path, *, evidence_dir, runtime_git_commit):
        observed.update(
            {
                "manifest": manifest_path,
                "evidence": evidence_dir,
                "commit": runtime_git_commit,
            }
        )
        return _report(authorized=False, identity_attested=False)

    monkeypatch.setattr(deploy_check, "build_rf15_release_report", capture)

    assert (
        deploy_check.main(
            [
                "--env-file",
                str(env_file),
                "--rf15-manifest",
                str(manifest),
                "--rf15-evidence-dir",
                str(evidence),
            ]
        )
        == 0
    )
    assert observed == {
        "manifest": manifest,
        "evidence": evidence,
        "commit": None,
    }


def test_promotion_script_refuses_dirty_tree_and_attests_exact_archive() -> None:
    script = Path("deploy/demo-local/promote-current-workspace.ps1").read_text(
        encoding="utf-8"
    )
    run_api = Path("deploy/demo-local/run-api.sh").read_text(encoding="utf-8")
    preflight = Path("deploy/demo-local/preflight.sh").read_text(encoding="utf-8")

    assert "status --porcelain=v1 --untracked-files=all" in script
    assert "Refusing deployment from a dirty worktree" in script
    assert script.count("archive --format=tar") == 2
    assert "Get-FileHash" in script
    assert "RF15 semantic release preflight failed in the source checkout" in script
    assert "TRAFFIC_RAG_RELEASE_GIT_COMMIT='$headCommit'" in script
    assert 'printf \'%s\\n\' \'$headCommit\' > "`$RELEASE/.release-git-commit"' in script
    assert '.release-id"' in script
    assert 'export TRAFFIC_RAG_RELEASE_GIT_COMMIT' in run_api
    assert 'export TRAFFIC_RAG_RELEASE_ID' in run_api
    assert "^[0-9a-f]{40}$" in run_api
    assert 'grep -Eq \'^[0-9a-f]{40}$\'' in preflight
    assert 'export TRAFFIC_RAG_RELEASE_GIT_COMMIT=' in preflight
