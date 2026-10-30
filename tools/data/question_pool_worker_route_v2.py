"""Worker route v2: preserve transport failures when no wire receipt exists."""
from __future__ import annotations
import json
from pathlib import Path
from tools.data.question_pool_worker_route import load_config
from tools.data.question_pool_coverage_execution_v3_2 import _post_router


def make_sender(folder, config=None, post=None):
    cfg = load_config() if config is None else config
    folder = Path(folder)
    post = _post_router if post is None else post

    def send(prompt, name):
        try:
            result = post(folder, prompt, name, model=cfg["model"], timeout_seconds=cfg["timeout_seconds"])
        except Exception as exc:
            return {"ok": False, "model": cfg["model"], "requested_model": cfg["model"],
                    "error": type(exc).__name__, "detail": str(exc)[:500]}
        if not isinstance(result, dict):
            return {"ok": False, "model": cfg["model"], "requested_model": cfg["model"],
                    "error": "invalid_transport_result", "detail": type(result).__name__}
        wire_path = folder / (name + ".wire.json")
        if result.get("ok") is not True:
            # Preserve the actual HTTP/timeout/parse failure. A missing wire is
            # expected when transport failed before receiving an upstream body.
            return {**result, "ok": False, "requested_model": cfg["model"]}
        if not wire_path.is_file():
            failed = dict(result)
            failed.pop("response", None)
            return {**failed, "ok": False, "requested_model": cfg["model"],
                    "error": "wire_receipt_missing", "detail": "transport reported success without a wire receipt"}
        try:
            wire = json.loads(wire_path.read_text(encoding="utf-8"))
            if not isinstance(wire, dict) or wire.get("model") not in cfg["actual_models"]:
                raise ValueError("actual_model_mismatch")
            choices = wire.get("choices")
            if not isinstance(choices, list) or len(choices) != 1 or not isinstance(choices[0], dict):
                raise ValueError("invalid_choices")
            if choices[0].get("finish_reason") != "stop":
                raise ValueError("incomplete_response")
        except Exception as exc:
            failed = dict(result)
            failed.pop("response", None)
            return {**failed, "ok": False, "requested_model": cfg["model"],
                    "error": "model_route_unverified", "detail": str(exc)[:300]}
        return {**result, "actual_model": wire["model"], "requested_model": cfg["model"]}

    return send


def make_client(folder, budget_root, policy, env_file=None, post=None):
    from tools.data.question_pool_semantic_review import BoundedClient
    cfg = load_config(env_file=env_file)
    return BoundedClient(folder, cfg["model"], send=make_sender(folder, cfg, post),
                         budget_root=budget_root, policy=policy)
