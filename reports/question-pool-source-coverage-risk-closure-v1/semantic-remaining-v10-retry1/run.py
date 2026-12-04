from __future__ import annotations

import hashlib
import json
import subprocess
import sys
import time
from pathlib import Path

from tools.data.question_pool_campaign import sha
from tools.data.question_pool_gemini_repair_worker import provider_lock
from tools.data.question_pool_worker_route import load_config, make_client
from tools.data.question_pool_stream_transport_v2 import stream_post
from tools.data.question_pool_recovery_aware_client import bind_recovery_aware_counter

ROOT = Path.cwd()
OUT = ROOT / "reports/question-pool-source-coverage-risk-closure-v1/semantic-remaining-v10-retry1"
BUD = ROOT / "reports/question-pool-semantic-review-v1"
RAW = BUD / "coverage-semantic-risk-v10-retry1/raw"


def read(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def rows(path: Path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8-sig").splitlines() if line.strip()]


def dump_rows(path: Path, values):
    path.write_bytes("".join(json.dumps(x, ensure_ascii=False, sort_keys=True) + "\n" for x in values).encode("utf-8"))


def validate_startup():
    pre, manifest = read(OUT / "preflight.json"), read(OUT / "manifest.json")
    if pre.get("feasible") is not True:
        raise RuntimeError("STOP_PREFLIGHT_NOT_FEASIBLE")
    if manifest.get("outputs") != {"packets.jsonl": sha(OUT / "packets.jsonl"), "prompt.txt": sha(OUT / "prompt.txt"), "continuation-preview.json": sha(OUT / "continuation-preview.json")}:
        raise RuntimeError("STOP_PACKET_MANIFEST_DRIFT")
    for rel, expected in manifest["inputs"].items():
        path = ROOT / rel
        if not path.is_file() or sha(path) != expected:
            raise RuntimeError("STOP_PINNED_INPUT_DRIFT:" + rel)
    if not (OUT / "stream-pilot-root-gate.json").is_file():
        raise RuntimeError("STOP_STREAM_PILOT_GATE_MISSING")
    gate = read(OUT / "stream-pilot-root-gate.json")
    rec_path = ROOT / gate["recovery_receipt_path"]
    review_path = ROOT / gate["root_review_path"]
    if gate.get("gate") != "PASS_STREAM_TRANSPORT_AND_ONE_BODY_SOURCE_REVIEW" or sha(rec_path) != gate.get("recovery_receipt_sha256") or sha(review_path) != gate.get("root_review_sha256"):
        raise RuntimeError("STOP_STREAM_PILOT_GATE_INVALID")
    test_report = ROOT / gate["transport_test_report"]
    if not test_report.is_file() or sha(test_report) != gate.get("transport_test_sha256") or read(test_report).get("status") != "PASS":
        raise RuntimeError("STOP_STREAM_TRANSPORT_TEST_EVIDENCE_INVALID")
    cfg = load_config()
    if cfg["model"] != pre["requested_model"] or list(cfg["actual_models"]) != pre["actual_models"] or cfg["timeout_seconds"] != 90:
        raise RuntimeError("STOP_WORKER_ROUTE_DRIFT")
    reqs = list(BUD.rglob("*.request.json"))
    reservations = sum(read(p)["reservation"] for p in reqs)
    if len(reqs) != pre["prior_requests"] or reservations != pre["prior_reserved_tokens"]:
        raise RuntimeError("STOP_SHARED_BUDGET_CHANGED_REBUILD_PREFLIGHT")
    if len(reqs) + len(rows(OUT / "packets.jsonl")) > pre["limits"]["requests"] or reservations + pre["planned_reserved_tokens"] > pre["limits"]["reserved_tokens"]:
        raise RuntimeError("STOP_CUMULATIVE_BUDGET_EXCEEDED")
    attempts_path = OUT / "attempts.jsonl"
    if attempts_path.exists() and attempts_path.stat().st_size:
        raise RuntimeError("STOP_RESUME_REQUIRES_NEW_RECONCILED_REVISION")
    if RAW.exists() and any(RAW.iterdir()):
        raise RuntimeError("STOP_RAW_OUTPUT_EXISTS_NEW_REVISION_REQUIRED")
    return pre, cfg


def main():
    if sys.argv[1:] != ["--all"]:
        raise SystemExit("usage: run.py --all")
    pre, cfg = validate_startup()
    packets = rows(OUT / "packets.jsonl")
    attempts_path = OUT / "attempts.jsonl"
    attempts = []
    RAW.mkdir(parents=True, exist_ok=True)
    client = bind_recovery_aware_counter(make_client(
        RAW,
        BUD,
        {"request_limit": 700, "token_reservation_limit": 15_000_000,
         "authorization": "User-approved risk-closure cumulative cap; bounded source-relative Silver review only; no training or coverage promotion."},
        post=stream_post,
    ))
    prefix = (OUT / "prompt.txt").read_text(encoding="utf-8")
    verifier = OUT / "verify.py"
    for packet in packets:
        prompt = prefix + json.dumps(packet["bodies"], ensure_ascii=False, sort_keys=True)
        if hashlib.sha256(prompt.encode("utf-8")).hexdigest() != packet["prompt_sha256"]:
            raise RuntimeError("STOP_PROMPT_HASH_MISMATCH_BEFORE_SEND")
        with provider_lock(BUD):
            result, request_id = client.request(prompt)
        raw_path = RAW / (request_id + ".json")
        attempt = {
            "batch": packet["batch"], "kind": packet["kind"], "packet_sha256": packet["packet_sha256"],
            "prompt_sha256": packet["prompt_sha256"], "body_ids": packet["body_ids"], "request_id": request_id,
            "raw": str(raw_path), "raw_sha256": sha(raw_path), "ok": result.get("ok") is True,
            "actual_model": result.get("actual_model"), "error": result.get("error"), "seconds": result.get("seconds"),
            "reported_tokens": result.get("usage", {}).get("total_tokens"),
        }
        attempts.append(attempt)
        dump_rows(attempts_path, attempts)
        checked = subprocess.run([sys.executable, str(verifier)], capture_output=True, text=True, encoding="utf-8")
        if checked.stdout:
            print(checked.stdout.strip(), flush=True)
        if checked.returncode:
            print(checked.stderr[:1000], file=sys.stderr, flush=True)
            raise RuntimeError("STOP_CHECKPOINT_VERIFIER_FAILED")
        summary = read(OUT / "coverage-summary.json")
        print(json.dumps({"request_id": request_id, "batch": packet["batch"], "bodies": len(packet["bodies"]), "ok": attempt["ok"], "actual_model": attempt["actual_model"], "seconds": attempt["seconds"], "reported_tokens": attempt["reported_tokens"], "summary_errors": summary["errors"]}, ensure_ascii=False), flush=True)
        if not attempt["ok"] or summary["errors"]:
            raise RuntimeError("STOP_THIS_STREAM_REVISION_ON_FAILED_OR_INVALID_RECEIPT; preserve raw response and reservation")
        time.sleep(0.5)


if __name__ == "__main__":
    main()
