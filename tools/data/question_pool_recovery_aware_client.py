"""Opt-in BoundedClient adapter that honors strictly verified recoveries.

The pinned historical BoundedClient remains byte-for-byte unchanged. This
adapter changes only its consecutive-failure counter; recovery proof is
replayed from immutable request/result/SSE and derived artifacts.
"""
from __future__ import annotations

import json
from types import MethodType
from pathlib import Path

from tools.data.question_pool_campaign import digest
from tools.data.question_pool_provider_recovery import verified_completed_response
from tools.data.question_pool_semantic_review import BoundedClient, write


class RecoveryAwareBoundedClient(BoundedClient):
    def request(self, prompt, probe=False):
        receipts = list(self.budget_root.rglob("*.request.json"))
        prior = [json.loads(path.read_text(encoding="utf-8")) for path in receipts]
        reservation = len(prompt.encode("utf-8")) + 8024
        if len(prior) >= self.config["request_limit"] or sum(row["reservation"] for row in prior) + reservation > self.config["token_reservation_limit"]:
            raise RuntimeError("STOP_BUDGET")
        if probe and sum(bool(row["probe"]) for row in prior) >= self.config.get("probe_limit", 3):
            raise RuntimeError("STOP_PROBE_LIMIT")
        completed = [
            path for path in sorted(self.budget_root.rglob("api-*.json"), key=lambda path: path.stat().st_mtime_ns)
            if not path.name.endswith((".request.json", ".wire.json", ".recovery.json", ".parsed.json", ".evidence.json"))
        ]
        failures = 0
        for result_path in reversed(completed):
            result = json.loads(result_path.read_text(encoding="utf-8"))
            if result.get("ok") is True or verified_completed_response(result_path, self.config["model"]):
                break
            failures += 1
        if failures >= 3:
            raise RuntimeError("STOP_PROVIDER_THREE_FAILURES")
        name = "api-" + str(len(prior)).zfill(3) + "-" + digest(prompt)[:16]
        write(self.root / (name + ".request.json"), {
            "model": self.config["model"], "prompt": prompt,
            "prompt_sha256": __import__("hashlib").sha256(prompt.encode("utf-8")).hexdigest(),
            "probe": probe, "reservation": reservation, "state": "reserved_before_send",
            "client_adapter": "recovery-aware-v1",
        })
        result = self.send(prompt, name)
        write(self.root / (name + ".json"), result)
        return result, name


def bind_recovery_aware_counter(client):
    """Use the current route factory client; override only its failure counter."""
    client.request = MethodType(RecoveryAwareBoundedClient.request, client)
    return client
