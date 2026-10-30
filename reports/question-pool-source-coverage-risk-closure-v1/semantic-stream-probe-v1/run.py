from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

from tools.data.question_pool_campaign import sha
from tools.data.question_pool_gemini_repair_worker import provider_lock
from tools.data.question_pool_worker_route import load_config, make_client
from tools.data.question_pool_stream_transport import stream_post

ROOT = Path.cwd()
OUT = ROOT / "reports/question-pool-source-coverage-risk-closure-v1/semantic-stream-probe-v1"
BUD = ROOT / "reports/question-pool-semantic-review-v1"
RAW = BUD / "coverage-semantic-stream-probe-v1/raw"


def read(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def main():
    pre = read(OUT / "preflight.json")
    if pre.get("feasible") is not True:
        raise SystemExit("STOP_PREFLIGHT_NOT_FEASIBLE")
    for key, expected in pre["input_hashes"].items():
        source = {
            "prompt_template": ROOT / "reports/question-pool-source-coverage-risk-closure-v1/semantic-remaining-v6/prompt.txt",
            "base_manifest": ROOT / "reports/question-pool-source-coverage-risk-closure-v1/semantic-remaining-v6/manifest-v1.json",
            "base_packets": ROOT / "reports/question-pool-source-coverage-risk-closure-v1/semantic-remaining-v6/semantic-review-packets.jsonl",
            "base_body_verdicts": ROOT / "reports/question-pool-source-coverage-risk-closure-v1/semantic-remaining-v6/body-verdicts.jsonl",
        }[key]
        if sha(source) != expected:
            raise SystemExit("STOP_PINNED_INPUT_DRIFT:" + key)
    if sha(OUT / "prompt.txt") != pre["prompt_sha256"]:
        raise SystemExit("STOP_PROMPT_HASH_DRIFT")
    cfg = load_config()
    if cfg["model"] != pre["model"] or list(cfg["actual_models"]) != pre["actual_models"] or cfg["timeout_seconds"] != 90:
        raise SystemExit("STOP_WORKER_ROUTE_DRIFT")
    current_requests = list(BUD.rglob("*.request.json"))
    current_reserved = sum(read(p)["reservation"] for p in current_requests)
    if len(current_requests) != pre["prior_requests"] or current_reserved != pre["prior_reserved_tokens"]:
        raise SystemExit("STOP_SHARED_BUDGET_CHANGED_REBUILD_PREFLIGHT")
    if RAW.exists() and any(RAW.iterdir()):
        raise SystemExit("STOP_OUTPUT_EXISTS_NEW_REVISION_REQUIRED")
    RAW.mkdir(parents=True, exist_ok=True)
    policy = {
        "request_limit": 700,
        "token_reservation_limit": 15_000_000,
        "authorization": "One-body stream transport-only probe under user-approved cumulative risk-closure budget; no semantic promotion or training.",
    }
    client = make_client(RAW, BUD, policy, post=stream_post)
    prompt = (OUT / "prompt.txt").read_text(encoding="utf-8")
    with provider_lock(BUD):
        result, request_id = client.request(prompt)
    raw_json = RAW / (request_id + ".json")
    wire = RAW / (request_id + ".wire.json")
    sse = RAW / (request_id + ".sse.raw")
    receipt = {
        "revision": "semantic-stream-probe-v1",
        "request_id": request_id,
        "selected_body": pre["selected_body"],
        "selected_body_sha256": pre["body_sha256"],
        "unit_ids": pre["unit_ids"],
        "prompt_sha256": pre["prompt_sha256"],
        "requested_model": cfg["model"],
        "actual_model": result.get("actual_model"),
        "finish_reason": result.get("finish_reason"),
        "ok": result.get("ok") is True,
        "seconds": result.get("seconds"),
        "reported_tokens": result.get("usage", {}).get("total_tokens"),
        "files": {p.name: sha(p) for p in (raw_json, wire, sse) if p.is_file()},
        "preflight_sha256": sha(OUT / "preflight.json"),
        "training_admitted": False,
        "coverage_promotion": False,
        "root_semantic_review_pending": True,
    }
    (OUT / "attempt-receipt.json").write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(receipt, ensure_ascii=False, indent=2))
    checked = __import__("subprocess").run([sys.executable, str(OUT / "verify.py")], capture_output=True, text=True, encoding="utf-8")
    print(checked.stdout)
    if checked.returncode:
        print(checked.stderr, file=sys.stderr)
        raise SystemExit(checked.returncode)


if __name__ == "__main__":
    main()
