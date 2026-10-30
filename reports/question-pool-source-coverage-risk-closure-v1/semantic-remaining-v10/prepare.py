from __future__ import annotations

import hashlib
import json
from pathlib import Path

from tools.data.question_pool_campaign import digest, sha
from tools.data.question_pool_worker_route import load_config

ROOT = Path.cwd()
BASE = ROOT / "reports/question-pool-source-coverage-risk-closure-v1/semantic-remaining-v6"
RECOVERY = ROOT / "reports/question-pool-source-coverage-risk-closure-v1/semantic-stream-recovery-v1"
OUT = ROOT / "reports/question-pool-source-coverage-risk-closure-v1/semantic-remaining-v10"
BUD = ROOT / "reports/question-pool-semantic-review-v1"
RECOVERED_BODY = "LAW-DUONGBO-2024::dieu_54::coverage_batch_1|sourcebody:3a467307c8aef2412e10546a"


def rows(path: Path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8-sig").splitlines() if line.strip()]


def main():
    if any((OUT / name).exists() for name in ("packets.jsonl", "preflight.json", "manifest.json")):
        raise SystemExit("immutable_revision_exists_new_revision_required")
    OUT.mkdir(parents=True, exist_ok=True)
    root_review = json.loads((RECOVERY / "root-review.json").read_text(encoding="utf-8"))
    recovery = json.loads((RECOVERY / "recovery-receipt.json").read_text(encoding="utf-8"))
    if root_review.get("verdict") != "PASS_SOURCE_RELATIVE_SUPPORT_FOR_THIS_ONE_UNIT" or recovery.get("coverage_promotion") is not False:
        raise SystemExit("stream_pilot_root_gate_missing")
    statuses = {x["id"]: x["verdict_effective"] for x in rows(BASE / "body-verdicts.jsonl")}
    packets_in = rows(BASE / "semantic-review-packets.jsonl")
    pending = []
    for packet in packets_in:
        for body in packet["bodies"]:
            if statuses.get(body["id"]) == "unreviewed_blocked" and body["id"] != RECOVERED_BODY:
                pending.append(body)
    if len(pending) != 527 or len({b["id"] for b in pending}) != 527:
        raise SystemExit(f"pending_body_count_drift:{len(pending)}")
    template = (BASE / "prompt.txt").read_text(encoding="utf-8")
    batches, batch_size = [], 6
    for start in range(0, len(pending), batch_size):
        bodies = pending[start : start + batch_size]
        content = json.dumps(bodies, ensure_ascii=False, sort_keys=True)
        prompt = template + content
        batches.append({
            "batch": len(batches), "kind": "stream_bulk_max6", "body_ids": [b["id"] for b in bodies],
            "bodies": bodies, "packet_sha256": hashlib.sha256(json.dumps(bodies, ensure_ascii=False, sort_keys=True).encode("utf-8")).hexdigest(),
            "prompt_sha256": hashlib.sha256(prompt.encode("utf-8")).hexdigest(), "reservation": len(prompt.encode("utf-8")) + 8024,
        })
    req_files = list(BUD.rglob("*.request.json"))
    prior = [json.loads(p.read_text(encoding="utf-8")) for p in req_files]
    cfg = load_config()
    if cfg["model"] != "ag/gemini-3.8-flash-high" or cfg["actual_models"] != ("gemini-3.8-flash-n",) or cfg["timeout_seconds"] != 90:
        raise SystemExit("worker_route_drift")
    planned_tokens = sum(b["reservation"] for b in batches)
    implementation_files = {
        "reports/question-pool-source-coverage-risk-closure-v1/semantic-remaining-v10/prepare.py": OUT / "prepare.py",
        "reports/question-pool-source-coverage-risk-closure-v1/semantic-remaining-v10/run.py": OUT / "run.py",
        "reports/question-pool-source-coverage-risk-closure-v1/semantic-remaining-v10/verify.py": OUT / "verify.py",
        "tools/data/question_pool_stream_transport_v2.py": ROOT / "tools/data/question_pool_stream_transport_v2.py",
        "tools/data/question_pool_provider_recovery.py": ROOT / "tools/data/question_pool_provider_recovery.py",
        "tools/data/question_pool_recovery_aware_client.py": ROOT / "tools/data/question_pool_recovery_aware_client.py",
        "tools/data/question_pool_worker_route.py": ROOT / "tools/data/question_pool_worker_route.py",
        "tools/data/question_pool_semantic_review.py": ROOT / "tools/data/question_pool_semantic_review.py",
        "tests/test_question_pool_stream_transport_v2.py": ROOT / "tests/test_question_pool_stream_transport_v2.py",
        "tests/test_question_pool_provider_recovery.py": ROOT / "tests/test_question_pool_provider_recovery.py",
        "reports/question-pool-source-coverage-risk-closure-v1/semantic-stream-recovery-v1/recovery-receipt.json": RECOVERY / "recovery-receipt.json",
        "reports/question-pool-source-coverage-risk-closure-v1/semantic-remaining-v10/stream-transport-tests-v2.json": OUT / "stream-transport-tests-v2.json",
        "reports/question-pool-source-coverage-risk-closure-v1/semantic-remaining-v10/stream-pilot-root-gate.json": OUT / "stream-pilot-root-gate.json",
        "reports/question-pool-source-coverage-risk-closure-v1/semantic-remaining-v10/regression-tests-v1.json": OUT / "regression-tests-v1.json",
    }
    if any(not path.is_file() for path in implementation_files.values()):
        raise SystemExit("implementation_artifact_missing_before_preflight")
    implementation_hashes = {rel: sha(path) for rel, path in implementation_files.items()}
    all_inputs = {
        "reports/question-pool-source-coverage-risk-closure-v1/semantic-remaining-v6/manifest-v1.json": sha(BASE / "manifest-v1.json"),
        "reports/question-pool-source-coverage-risk-closure-v1/semantic-remaining-v6/semantic-review-packets.jsonl": sha(BASE / "semantic-review-packets.jsonl"),
        "reports/question-pool-source-coverage-risk-closure-v1/semantic-remaining-v6/body-verdicts.jsonl": sha(BASE / "body-verdicts.jsonl"),
        "reports/question-pool-source-coverage-risk-closure-v1/semantic-remaining-v6/prompt.txt": sha(BASE / "prompt.txt"),
        "reports/question-pool-source-coverage-risk-closure-v1/semantic-stream-recovery-v1/recovery-receipt.json": sha(RECOVERY / "recovery-receipt.json"),
        "reports/question-pool-source-coverage-risk-closure-v1/semantic-stream-recovery-v1/root-review.json": sha(RECOVERY / "root-review.json"),
        **implementation_hashes,
    }
    preflight = {
        "revision": "semantic-remaining-v10", "scope": "527 still-unreviewed bodies / exact carried v6 source scope; bounded 92-family Silver review only",
        "pending_bodies": len(pending), "batch_size": batch_size, "planned_requests": len(batches),
        "prior_requests": len(prior), "prior_reserved_tokens": sum(x["reservation"] for x in prior),
        "planned_reserved_tokens": planned_tokens, "projected_requests": len(prior) + len(batches),
        "projected_reserved_tokens": sum(x["reservation"] for x in prior) + planned_tokens,
        "limits": {"requests": 700, "reserved_tokens": 15_000_000}, "remaining_request_slots": 700 - len(prior) - len(batches),
        "retry_slots_reserved": 700 - len(prior) - len(batches), "timeout_seconds": 90,
        "requested_model": cfg["model"], "actual_models": list(cfg["actual_models"]),
        "stream_policy": "SSE raw bytes retained; clean EOF accepted only with finish_reason=stop; [DONE] recorded if present",
        "pilot_root_gate_sha256": sha(RECOVERY / "recovery-receipt.json"),
        "feasible": len(prior) + len(batches) <= 700 and sum(x["reservation"] for x in prior) + planned_tokens <= 15_000_000,
        "train_admitted": False, "dataset_promotion": False, "whole_corpus_denominator_verified": False,
        "input_hashes": all_inputs,
    }
    (OUT / "packets.jsonl").write_bytes("".join(json.dumps(b, ensure_ascii=False, sort_keys=True) + "\n" for b in batches).encode("utf-8"))
    (OUT / "prompt.txt").write_bytes(template.encode("utf-8"))
    (OUT / "preflight.json").write_text(json.dumps(preflight, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="")
    manifest = {"revision": "semantic-remaining-v10", "inputs": preflight["input_hashes"], "outputs": {"packets.jsonl": sha(OUT / "packets.jsonl"), "prompt.txt": sha(OUT / "prompt.txt")},
                "bodies": len(pending), "batches": len(batches), "recovered_body_carryover": RECOVERED_BODY, "training_admitted": False}
    (OUT / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="")
    print(json.dumps(preflight, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
