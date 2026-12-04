from __future__ import annotations

import hashlib
import json
from pathlib import Path

from tools.data.question_pool_campaign import sha
from tools.data.question_pool_worker_route import load_config

ROOT = Path.cwd()
BASE = ROOT / "reports/question-pool-source-coverage-risk-closure-v1/semantic-remaining-v10"
OUT = ROOT / "reports/question-pool-source-coverage-risk-closure-v1/semantic-remaining-v10-retry1"
BUD = ROOT / "reports/question-pool-semantic-review-v1"
FAILED_ID = "api-608-1a095f729064e0bd"


def rows(path: Path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8-sig").splitlines() if line.strip()]


def main():
    if any((OUT / name).exists() for name in ("packets.jsonl", "preflight.json", "manifest.json")):
        raise SystemExit("immutable_revision_exists_new_revision_required")
    OUT.mkdir(parents=True, exist_ok=True)
    source_packets = rows(BASE / "packets.jsonl")
    failed = next((p for p in source_packets if p["batch"] == 0), None)
    if not failed or len(failed["bodies"]) != 6:
        raise SystemExit("failed_batch_packet_missing")
    request_file = next((BUD / "coverage-semantic-risk-v10/raw").glob(FAILED_ID + ".request.json"))
    result_file = request_file.with_name(FAILED_ID + ".json")
    sse_file = request_file.with_name(FAILED_ID + ".sse.raw")
    request = json.loads(request_file.read_text(encoding="utf-8"))
    result = json.loads(result_file.read_text(encoding="utf-8"))
    if result.get("ok") is not False or request.get("model") != "ag/gemini-3.8-flash-high" or not sse_file.is_file():
        raise SystemExit("failed_request_evidence_invalid")
    # AGENTS latency rule: exactly one retry, reduced from six source bodies to three.
    bodies = failed["bodies"][:3]
    prefix = (BASE / "prompt.txt").read_text(encoding="utf-8")
    prompt = prefix + json.dumps(bodies, ensure_ascii=False, sort_keys=True)
    packet = {
        "batch": 0, "kind": "single_smaller_retry_of_api608", "body_ids": [b["id"] for b in bodies],
        "bodies": bodies,
        "packet_sha256": hashlib.sha256(json.dumps(bodies, ensure_ascii=False, sort_keys=True).encode("utf-8")).hexdigest(),
        "prompt_sha256": hashlib.sha256(prompt.encode("utf-8")).hexdigest(),
        "reservation": len(prompt.encode("utf-8")) + 8024,
    }
    request_files = list(BUD.rglob("*.request.json"))
    prior = [json.loads(p.read_text(encoding="utf-8")) for p in request_files]
    pending = [b for p in source_packets for b in p["bodies"] if b["id"] not in set(packet["body_ids"])]
    continuation = []
    for start in range(0, len(pending), 6):
        body_group = pending[start:start+6]
        continuation.append(len((prefix + json.dumps(body_group, ensure_ascii=False, sort_keys=True)).encode("utf-8")) + 8024)
    planned_all = packet["reservation"] + sum(continuation)
    cfg = load_config()
    if cfg["model"] != "ag/gemini-3.8-flash-high" or cfg["actual_models"] != ("gemini-3.8-flash-n",) or cfg["timeout_seconds"] != 90:
        raise SystemExit("worker_route_drift")
    if len(request_files) != 609 or request_file.name != FAILED_ID + ".request.json":
        raise SystemExit("cumulative_request_count_drift")
    preflight = {
        "revision": "semantic-remaining-v10-retry1", "purpose": "one allowed smaller retry after api608 six-body timeout; Silver only",
        "failed_request_id": FAILED_ID, "failed_request_sha256": sha(request_file), "failed_result_sha256": sha(result_file),
        "failed_sse_sha256": sha(sse_file), "failed_sse_bytes": sse_file.stat().st_size,
        "retry_body_count": len(bodies), "retry_body_ids": packet["body_ids"], "retry_reservation": packet["reservation"],
        "remaining_bodies_after_retry": len(pending), "continuation_requests_after_retry": len(continuation),
        "planned_requests": 1, "planned_total_with_continuation": 1 + len(continuation),
        "prior_requests": len(prior), "prior_reserved_tokens": sum(x["reservation"] for x in prior),
        "planned_reserved_tokens": planned_all, "projected_requests": len(prior) + 1 + len(continuation),
        "projected_reserved_tokens": sum(x["reservation"] for x in prior) + planned_all,
        "limits": {"requests": 700, "reserved_tokens": 15_000_000}, "retry_slots_after_plan": 700 - len(prior) - 1 - len(continuation),
        "requested_model": cfg["model"], "actual_models": list(cfg["actual_models"]), "timeout_seconds": cfg["timeout_seconds"],
        "feasible": len(prior) + 1 + len(continuation) <= 700 and sum(x["reservation"] for x in prior) + planned_all <= 15_000_000,
        "train_admitted": False, "dataset_promotion": False,
        "input_hashes": {
            "reports/question-pool-source-coverage-risk-closure-v1/semantic-remaining-v10/manifest.json": sha(BASE / "manifest.json"),
            "reports/question-pool-source-coverage-risk-closure-v1/semantic-remaining-v10/packets.jsonl": sha(BASE / "packets.jsonl"),
            "reports/question-pool-source-coverage-risk-closure-v1/semantic-remaining-v10/prompt.txt": sha(BASE / "prompt.txt"),
            "reports/question-pool-semantic-review-v1/coverage-semantic-risk-v10/raw/" + FAILED_ID + ".request.json": sha(request_file),
            "reports/question-pool-semantic-review-v1/coverage-semantic-risk-v10/raw/" + FAILED_ID + ".json": sha(result_file),
            "reports/question-pool-semantic-review-v1/coverage-semantic-risk-v10/raw/" + FAILED_ID + ".sse.raw": sha(sse_file),
            "tools/data/question_pool_stream_transport_v2.py": sha(ROOT / "tools/data/question_pool_stream_transport_v2.py"),
            "tools/data/question_pool_provider_recovery.py": sha(ROOT / "tools/data/question_pool_provider_recovery.py"),
            "tools/data/question_pool_recovery_aware_client.py": sha(ROOT / "tools/data/question_pool_recovery_aware_client.py"),
            "tools/data/question_pool_semantic_review.py": sha(ROOT / "tools/data/question_pool_semantic_review.py"),
            "tests/test_question_pool_provider_recovery.py": sha(ROOT / "tests/test_question_pool_provider_recovery.py"),
            "reports/question-pool-source-coverage-risk-closure-v1/semantic-remaining-v10-retry1/prepare.py": sha(OUT / "prepare.py"),
            "reports/question-pool-source-coverage-risk-closure-v1/semantic-remaining-v10-retry1/run.py": sha(OUT / "run.py"),
            "reports/question-pool-source-coverage-risk-closure-v1/semantic-remaining-v10-retry1/verify.py": sha(OUT / "verify.py"),
        },
    }
    (OUT / "packets.jsonl").write_bytes((json.dumps(packet, ensure_ascii=False, sort_keys=True) + "\n").encode("utf-8"))
    (OUT / "prompt.txt").write_bytes(prefix.encode("utf-8"))
    (OUT / "continuation-preview.json").write_text(json.dumps({"remaining_body_ids": [b["id"] for b in pending], "continuation_requests": len(continuation), "batch_size": 6, "retry_body_ids": packet["body_ids"], "no_provider_calls": True}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="")
    (OUT / "preflight.json").write_text(json.dumps(preflight, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="")
    manifest = {"revision": preflight["revision"], "inputs": preflight["input_hashes"], "outputs": {"packets.jsonl": sha(OUT / "packets.jsonl"), "prompt.txt": sha(OUT / "prompt.txt"), "continuation-preview.json": sha(OUT / "continuation-preview.json")}, "training_admitted": False}
    (OUT / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="")
    print(json.dumps(preflight, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
