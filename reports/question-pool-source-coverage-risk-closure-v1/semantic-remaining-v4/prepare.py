"""Build an immutable, source-bound semantic-review wave from unfinished bodies."""
from __future__ import annotations

import hashlib
import json
from collections import Counter
from pathlib import Path

ROOT = Path.cwd()
OUT = ROOT / "reports/question-pool-source-coverage-risk-closure-v1/semantic-remaining-v4"
BUD = ROOT / "reports/question-pool-semantic-review-v1"
BASE = ROOT / "reports/question-pool-coverage-receipt-ledger-v1"
V2 = ROOT / "reports/question-pool-source-coverage-risk-closure-v1/semantic-smaller-v2"
V3 = ROOT / "reports/question-pool-source-coverage-risk-closure-v1/semantic-retry3-v3"
LIMIT_REQUESTS = 700
LIMIT_TOKENS = 15_000_000

PROMPT = (ROOT / V2.relative_to(ROOT) / "prompt.json")


def sha_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha(path: Path) -> str:
    return sha_bytes(path.read_bytes())


def read(path: Path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def rows(path: Path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8-sig").splitlines() if line.strip()]


def jsonl(path: Path, values):
    # Keep insertion order: prompt_sha256 is over this exact default JSON serialization.
    path.write_text("".join(json.dumps(x, ensure_ascii=False) + "\n" for x in values), encoding="utf-8")


def main():
    if OUT.exists() and any(p.name not in {"prepare.py", "run.py", "verify.py", "__pycache__"} for p in OUT.iterdir()):
        raise SystemExit("immutable_revision_already_exists")
    OUT.mkdir(parents=True, exist_ok=True)

    old_packets = rows(V2 / "semantic-review-packets.jsonl")
    all_bodies = [b for p in old_packets for b in p["bodies"]]
    if len(all_bodies) != 555 or len({b["id"] for b in all_bodies}) != 555:
        raise SystemExit("source_body_inventory_not_555_unique")

    completed = {}
    for rev in (V2, V3):
        for row in rows(rev / "body-verdicts.jsonl"):
            if row.get("verdict_effective") == "complete_local" and row.get("schema_valid") is True:
                completed[row["id"]] = {"revision": rev.name, "body_row": row}
    expected_completed = {b["id"] for b in all_bodies if b["id"] in completed}
    if len(expected_completed) != 9:
        raise SystemExit(f"completed_body_count_unexpected:{len(expected_completed)}")
    remaining = [b for b in all_bodies if b["id"] not in expected_completed]
    if len(remaining) != 546:
        raise SystemExit(f"remaining_body_count_unexpected:{len(remaining)}")

    prompt = read(PROMPT)["prompt"]
    batches = [remaining[:3]]
    tail = remaining[3:]
    batches.extend(tail[i:i + 6] for i in range(0, len(tail), 6))
    packets = []
    for i, bodies in enumerate(batches):
        serialized = json.dumps(bodies, ensure_ascii=False)
        packets.append({
            "batch": i,
            "kind": "pilot_3_body" if i == 0 else "bulk_max_6_body",
            "body_ids": [b["id"] for b in bodies],
            "bodies": bodies,
            "packet_sha256": sha_bytes(json.dumps(bodies, ensure_ascii=False, sort_keys=True).encode()),
            "prompt_sha256": sha_bytes((prompt + serialized).encode()),
            "reservation": len((prompt + serialized).encode()) + 8024,
        })
    if len(packets) != 92 or sum(len(p["bodies"]) for p in packets) != 546:
        raise SystemExit("batch_plan_count_mismatch")

    existing = []
    for path in BUD.rglob("*.request.json"):
        req = read(path)
        if type(req.get("reservation")) is not int:
            raise SystemExit(f"bad_existing_reservation:{path}")
        existing.append({"path": str(path.relative_to(ROOT)), "reservation": req["reservation"]})
    prior_tokens = sum(r["reservation"] for r in existing)
    planned_tokens = sum(p["reservation"] for p in packets)
    # Keep 8 call slots available for the plan-authorized one-time smaller retry.
    projected_requests = len(existing) + len(packets)
    projected_tokens = prior_tokens + planned_tokens
    preflight = {
        "revision": "semantic-remaining-v4",
        "source_scope": "unreviewed bodies only from bounded 92-family source-relative Silver scope",
        "source_bodies_total": 555,
        "previous_complete_body_count": 9,
        "remaining_body_count": len(remaining),
        "remaining_unit_count": sum(len(b["units"]) for b in remaining),
        "batches": len(packets),
        "pilot_body_count": 3,
        "bulk_max_bodies_per_batch": 6,
        "prior_shared_requests": len(existing),
        "prior_shared_reserved_tokens": prior_tokens,
        "planned_requests": len(packets),
        "planned_reserved_tokens": planned_tokens,
        "projected_requests": projected_requests,
        "projected_reserved_tokens": projected_tokens,
        "retry_slots_reserved": LIMIT_REQUESTS - projected_requests,
        "request_limit": LIMIT_REQUESTS,
        "token_reservation_limit": LIMIT_TOKENS,
        "feasible": projected_requests <= LIMIT_REQUESTS and projected_tokens <= LIMIT_TOKENS,
        "timeout_seconds": 90,
        "actual_model_required": "gemini-3.8-flash-n",
        "train_admitted": False,
        "denominator_verified": False,
    }
    if not preflight["feasible"]:
        raise SystemExit("cumulative_provider_preflight_failed")

    inputs = [V2 / "semantic-review-packets.jsonl", V2 / "body-verdicts.jsonl", V2 / "coverage-summary.json",
              V2 / "prompt.json", V3 / "body-verdicts.jsonl", V3 / "coverage-summary.json",
              BASE / "units.silver.jsonl", BASE / "body-dispositions.jsonl"]
    input_hashes = {str(p.relative_to(ROOT)): sha(p) for p in inputs}
    jsonl(OUT / "semantic-review-packets.jsonl", packets)
    jsonl(OUT / "completed-body-carryover.jsonl", [
        {"id": body_id, "revision": value["revision"], "body_row": value["body_row"], "train_admitted": False}
        for body_id, value in sorted(completed.items())
    ])
    (OUT / "prompt.txt").write_text(prompt, encoding="utf-8")
    (OUT / "preflight.json").write_text(json.dumps(preflight, ensure_ascii=False, indent=2), encoding="utf-8")
    (OUT / "input-hashes.json").write_text(json.dumps(input_hashes, ensure_ascii=False, indent=2), encoding="utf-8")
    manifest = {
        "schema": "semantic-remaining-v4-manifest-v1",
        "inputs": input_hashes,
        "outputs": {p.name: sha(p) for p in (OUT / "semantic-review-packets.jsonl", OUT / "completed-body-carryover.jsonl", OUT / "prompt.txt", OUT / "preflight.json")},
        "immutable_inputs_preserved": True,
        "train_admitted": False,
    }
    (OUT / "manifest-v1.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(preflight, ensure_ascii=False))


if __name__ == "__main__":
    main()
