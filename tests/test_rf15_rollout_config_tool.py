import json

import pytest

from tools.ops.rf15_rollout_config import build_rollout_fragment, main
from traffic_rag.runtime.rf15_rollout import RF15RolloutConfig


def test_tool_fragment_builds_the_same_sealed_runtime_config() -> None:
    fragment = build_rollout_fragment(
        mode="canary",
        canary_percent=1.0,
        kill_switch=False,
        config_version="rf15-demo-canary-v1",
        rollout_step="rf15:canary:1",
    )
    runtime = RF15RolloutConfig(
        mode=fragment["TRAFFIC_RAG_RF15_MODE"],
        canary_percent=float(fragment["TRAFFIC_RAG_RF15_CANARY_PERCENT"]),
        kill_switch=fragment["TRAFFIC_RAG_RF15_KILL_SWITCH"] == "true",
        config_version=fragment["TRAFFIC_RAG_RF15_CONFIG_VERSION"],
        rollout_step=fragment["TRAFFIC_RAG_RF15_ROLLOUT_STEP"],
        config_fingerprint=fragment["TRAFFIC_RAG_RF15_CONFIG_FINGERPRINT"],
    )

    assert runtime.is_valid is True


def test_tool_rejects_mode_percent_mismatch() -> None:
    with pytest.raises(ValueError, match="serve_percent_must_be_100"):
        build_rollout_fragment(
            mode="serve",
            canary_percent=10.0,
            kill_switch=False,
            config_version="rf15-demo-serve-v1",
            rollout_step="rf15:serve",
        )


def test_cli_output_is_secret_free_and_machine_readable(capsys) -> None:
    assert main(
        [
            "--mode",
            "off",
            "--canary-percent",
            "0",
            "--kill-switch",
            "--config-version",
            "rf15-demo-off-v2",
            "--rollout-step",
            "rf15:off",
            "--format",
            "json",
        ]
    ) == 0

    payload = json.loads(capsys.readouterr().out)
    rendered = json.dumps(payload).casefold()
    assert payload["TRAFFIC_RAG_RF15_KILL_SWITCH"] == "true"
    assert "assignment_secret" not in rendered
    assert "api_key" not in rendered
    assert len(payload["TRAFFIC_RAG_RF15_CONFIG_FINGERPRINT"]) == 64
