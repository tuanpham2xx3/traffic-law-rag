"""RF13 rollback rehearsal helpers."""

from __future__ import annotations

from dataclasses import replace
from typing import Any

from traffic_rag.runtime.rf13_flags import RF13Flags
from traffic_rag.runtime.rf13_observation import timestamp
from traffic_rag.runtime.rf13_rollout import assign_request, kill_switch_route


def rollback_rehearsal(flags: RF13Flags, *, request_id: str = "rf13-rollback-probe") -> dict[str, Any]:
    enabled = replace(flags, rf13_enabled=True, shadow_mode=False, canary_percent=5.0, kill_switch=False)
    killed = replace(enabled, canary_percent=0.0, kill_switch=True)
    before = assign_request(
        request_id=request_id,
        conversation_id="rf13-rollback-candidate-1",
        intent="legal-location",
        flags=enabled,
    )
    after = assign_request(
        request_id=f"{request_id}-kill",
        conversation_id="rf13-rollback-candidate-1",
        intent="legal-location",
        flags=killed,
    )
    log = {
        "campaign": "RF13",
        "rollback_route": kill_switch_route(),
        "events": [
            {
                "event": "pre_rollback_probe",
                "request_id": before.request_id,
                "served_route": before.served_route,
                "served_variant": before.served_variant,
                "pass": before.served_variant in {"rf13_candidate", "rf12_2_stable_control"},
                "timestamp": timestamp(),
            },
            {
                "event": "kill_switch_enabled",
                "request_id": after.request_id,
                "served_route": after.served_route,
                "served_variant": after.served_variant,
                "pass": after.reason == "kill_switch" and after.served_route == kill_switch_route(),
                "timestamp": timestamp(),
            },
        ],
    }
    return {
        "passed": all(event["pass"] for event in log["events"]),
        "before": before.to_dict(),
        "after_kill_switch": after.to_dict(),
        "log": log,
    }
