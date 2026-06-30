import json
from pathlib import Path

import pytest

from traffic_rag.runtime.gemini import load_env_file
from tools.ops.phase10_validate_closeout import main as closeout_main
from traffic_rag.deploy_check import main as deploy_check_main


ROOT = Path(__file__).resolve().parents[2]
DAYTONA = ROOT / "deploy" / "daytona"
PROMOTION = ROOT / "deploy" / "promotion"


def _production_env_text() -> str:
    env = load_env_file(DAYTONA / "production.env.example")
    env.update(
        {
            "GEMINI_API_KEYS": "gemini-key-one,gemini-key-two",
            "TRAFFIC_RAG_SESSION_SECRET": "x" * 40,
            "TRAFFIC_RAG_TURNSTILE_SECRET": "turnstile-secret",
            "TRAFFIC_RAG_CF_ACCESS_OWNER_EMAIL": "owner@example.test",
            "TRAFFIC_RAG_CF_ACCESS_ISSUER": "https://team.cloudflareaccess.com",
            "TRAFFIC_RAG_CF_ACCESS_AUDIENCE": "access-audience",
            "TRAFFIC_RAG_CF_ACCESS_JWKS_URL": "https://team.cloudflareaccess.com/cdn-cgi/access/certs",
            "TELEGRAM_BOT_TOKEN": "123456:telegram-token",
            "TELEGRAM_ALERT_CHAT_ID": "-1001234567890",
            "R2_ENDPOINT_URL": "https://example-account.r2.cloudflarestorage.com",
            "AWS_ACCESS_KEY_ID": "r2-access",
            "AWS_SECRET_ACCESS_KEY": "r2-secret",
            "TRAFFIC_RAG_SUPABASE_SERVICE_ROLE_KEY": "supabase-service-role-token",
            "TRAFFIC_RAG_CHAT_ENCRYPTION_KEY": "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=",
        }
    )
    return "\n".join(f"{key}={value}" for key, value in env.items()) + "\n"


def test_daytona_production_env_template_uses_runtime_secret_names() -> None:
    env = load_env_file(DAYTONA / "production.env.example")

    assert env["TRAFFIC_RAG_ENV"] == "production"
    assert "TRAFFIC_RAG_SESSION_SECRET" in env
    assert env["TRAFFIC_RAG_HISTORY_ENABLED"] == "true"
    assert "TRAFFIC_RAG_SUPABASE_SERVICE_ROLE_KEY" in env
    assert "TRAFFIC_RAG_CHAT_ENCRYPTION_KEY" in env
    assert "TRAFFIC_RAG_TURNSTILE_SECRET" in env
    assert "TRAFFIC_RAG_CF_ACCESS_ISSUER" in env
    assert "TRAFFIC_RAG_CF_ACCESS_AUDIENCE" in env
    assert "TURNSTILE_SECRET" not in env
    assert "CLOUDFLARE_ACCESS_ISS" not in env
    assert env["TRAFFIC_RAG_CLOUDFLARED_PROTOCOL"] == "http2"
    assert env["TRAFFIC_RAG_DEPLOYMENT_RUNTIME"] == "direct_python"
    assert env["TRAFFIC_RAG_PROCESS_SUPERVISOR"] == "supervisor_daytona_entrypoint"
    assert env["TRAFFIC_RAG_ROLLBACK_RETRIEVER"] == "bm25_safe_router"


def test_deploy_check_accepts_filled_env_and_rejects_placeholders(tmp_path: Path) -> None:
    good = tmp_path / "production.env"
    good.write_text(_production_env_text(), encoding="utf-8")

    assert deploy_check_main(["--env-file", str(good)]) == 0

    bad = tmp_path / "bad.env"
    bad.write_text((DAYTONA / "production.env.example").read_text(encoding="utf-8"), encoding="utf-8")
    with pytest.raises(SystemExit) as error:
        deploy_check_main(["--env-file", str(bad)])
    assert "missing required production values" in str(error.value)
    assert "TRAFFIC_RAG_SUPABASE_SERVICE_ROLE_KEY" in str(error.value)
    assert "TRAFFIC_RAG_CHAT_ENCRYPTION_KEY" in str(error.value)


def test_daytona_scripts_lock_deployment_contract() -> None:
    supervisor = (DAYTONA / "supervisord.conf").read_text(encoding="utf-8")
    preflight = (DAYTONA / "preflight.sh").read_text(encoding="utf-8")
    smoke = (DAYTONA / "smoke.sh").read_text(encoding="utf-8")
    be11_apply = (DAYTONA / "apply-be11-supabase.sh").read_text(encoding="utf-8")
    be11_smoke = (DAYTONA / "be11-history-smoke.sh").read_text(encoding="utf-8")
    be12a_smoke = (DAYTONA / "be12a-product-smoke.sh").read_text(encoding="utf-8")
    be12a_smoke_py = (ROOT / "tools" / "ops" / "be12a_product_smoke.py").read_text(encoding="utf-8")

    assert ". /home/daytona/traffic-rag/secrets/production.env" in supervisor
    assert "--protocol http2" in supervisor
    assert "127.0.0.1 --port 8000 --workers 1" in supervisor
    assert "docker" not in supervisor.casefold()
    assert "systemd" not in supervisor.casefold()
    assert "traffic_rag.corpus_release validate" in preflight
    assert "--protocol http2" in preflight
    assert "TRAFFIC_RAG_SKIP_PUBLIC_SMOKE" in smoke
    assert "TRAFFIC_RAG_SUPABASE_DB_URL" in be11_apply
    assert "202606300001_be11_chat_history.sql" in be11_apply
    assert "202606300002_be12a_product_analytics.sql" in be11_apply
    assert "tools.ops.be11_history_smoke" in be11_smoke
    assert "tools.ops.be12a_product_smoke" in be12a_smoke
    assert "TRAFFIC_RAG_BE12A_OPS_ACCESS_JWT" in be12a_smoke_py
    assert "TRAFFIC_RAG_BE11_USER_A_JWT" in be12a_smoke_py
    assert "ops reports summary did not include the smoke usage row" in be12a_smoke_py
    for name in (
        "bootstrap.sh",
        "install-release.sh",
        "entrypoint.sh",
        "rollback-app.sh",
        "rollback-corpus.sh",
        "apply-be11-supabase.sh",
        "be11-history-smoke.sh",
        "be12a-product-smoke.sh",
    ):
        assert (DAYTONA / name).is_file()


def test_promotion_templates_and_closeout_cli_fail_closed(tmp_path: Path) -> None:
    deployment = json.loads((PROMOTION / "deployment-evidence.example.json").read_text(encoding="utf-8"))
    assert set(deployment) == {
        "environment",
        "config_fingerprint",
        "deployed_version",
        "traffic_control_verified",
        "metrics_verified",
        "alerts_verified",
        "stabilization_passed",
        "rollback_verified",
        "completed_traffic_steps",
        "minimum_observation_minutes",
        "minimum_eligible_requests_each_step",
        "safety_gates_passed",
        "runtime_default_candidate",
    }
    assert deployment["completed_traffic_steps"] == [1, 5, 10, 25, 50, 100]

    closeout = tmp_path / "closeout.json"
    closeout.write_text((PROMOTION / "closeout-evidence.example.json").read_text(encoding="utf-8"), encoding="utf-8")
    with pytest.raises(SystemExit) as error:
        raise SystemExit(
            closeout_main(
                [
                    "--evidence",
                    str(closeout),
                    "--expected-config-fingerprint",
                    "a" * 64,
                ]
            )
        )
    assert error.value.code == 2
