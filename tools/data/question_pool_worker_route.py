import os
import json
import argparse
from pathlib import Path


def _parse_env_file(path):
    result = {}
    try:
        text = Path(path).read_text(encoding="utf-8")
    except FileNotFoundError:
        return result
    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        if "=" not in line:
            continue
        key, _, val = line.partition("=")
        key = key.strip()
        val = val.strip()
        if len(val) >= 2 and val[0] in ('"', "'") and val[-1] == val[0]:
            val = val[1:-1]
        result[key] = val
    return result


def load_config(env_file=None, environ=None):
    if env_file is None:
        root = Path(__file__).resolve().parent.parent.parent
        env_file = root / ".env"
    file_vals = _parse_env_file(env_file)
    if environ is None:
        file_vals.update(os.environ)
    elif environ:
        file_vals.update(environ)
    # environ={} means no os.environ overrides
    env = file_vals

    model = env.get("QUESTION_POOL_WORKER_MODEL", "").strip()
    if not model:
        raise ValueError("Missing QUESTION_POOL_WORKER_MODEL")

    aliases_raw = env.get("QUESTION_POOL_WORKER_ACTUAL_MODELS", "").strip()
    if not aliases_raw:
        raise ValueError("Missing QUESTION_POOL_WORKER_ACTUAL_MODELS")
    actual_models = tuple(a.strip() for a in aliases_raw.split(",") if a.strip())
    if not actual_models:
        raise ValueError("QUESTION_POOL_WORKER_ACTUAL_MODELS is empty")

    timeout_raw = env.get("QUESTION_POOL_WORKER_TIMEOUT_SECONDS", "90").strip()
    try:
        timeout_seconds = int(timeout_raw)
    except ValueError:
        raise ValueError(f"QUESTION_POOL_WORKER_TIMEOUT_SECONDS must be integer, got {timeout_raw!r}")
    if not (1 <= timeout_seconds <= 90):
        raise ValueError(f"QUESTION_POOL_WORKER_TIMEOUT_SECONDS must be 1..90, got {timeout_seconds}")

    return {"model": model, "actual_models": actual_models, "timeout_seconds": timeout_seconds}


def make_sender(folder, config=None, post=None):
    cfg = load_config() if config is None else config
    folder = Path(folder)
    if post is None:
        from tools.data.question_pool_coverage_execution_v3_2 import _post_router
        post = _post_router
    def send(prompt, name):
        result = {}
        try:
            result = post(folder, prompt, name, model=cfg["model"], timeout_seconds=cfg["timeout_seconds"])
            wire = json.loads((folder / (name + ".wire.json")).read_text(encoding="utf-8"))
            if not isinstance(result, dict) or result.get("ok") is not True:
                raise ValueError("transport_or_parse_failed")
            if not isinstance(wire, dict) or wire.get("model") not in cfg["actual_models"]:
                raise ValueError("actual_model_mismatch")
            choices = wire.get("choices")
            if not isinstance(choices, list) or len(choices) != 1 or not isinstance(choices[0], dict):
                raise ValueError("invalid_choices")
            if choices[0].get("finish_reason") != "stop":
                raise ValueError("incomplete_response")
            return {**result, "actual_model":wire["model"], "requested_model":cfg["model"]}
        except Exception as exc:
            failed = dict(result) if isinstance(result, dict) else {}
            failed.pop("response", None)
            return {**failed, "ok":False, "error":"model_route_unverified", "detail":str(exc)[:200]}
    return send


def make_client(folder, budget_root, policy, env_file=None, post=None):
    from tools.data.question_pool_semantic_review import BoundedClient
    cfg = load_config(env_file=env_file)
    sender = make_sender(folder, cfg, post)
    return BoundedClient(folder, cfg["model"], send=sender, budget_root=budget_root, policy=policy)


def _main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--env-file")
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--legacy")
    parser.add_argument("--prompt-file", type=Path)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--budget-root", type=Path)
    args = parser.parse_args()
    if args.legacy:
        parser.error("legacy_execution_disabled_use_current_route")
    cfg = load_config(args.env_file)
    if args.check or args.prompt_file is None:
        print(json.dumps(cfg))
        return
    if args.output is None or args.budget_root is None:
        parser.error("--output and --budget-root required for provider requests")
    if args.output.exists():
        parser.error("new_output_revision_required")
    from tools.data.question_pool_gemini_repair_worker import provider_lock
    policy = {"request_limit":600,"token_reservation_limit":15000000,"authorization":"Current route cleanup; cumulative budget retained"}
    client = make_client(args.output, args.budget_root, policy, env_file=args.env_file)
    with provider_lock(args.budget_root):
        result, name = client.request(args.prompt_file.read_text(encoding="utf-8"))
    print(json.dumps({"request_id":name,"ok":result.get("ok"),"actual_model":result.get("actual_model"),"error":result.get("error")}))


if __name__ == "__main__":
    _main()
