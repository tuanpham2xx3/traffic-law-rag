"""Create immutable, scope-disjoint review assignments for held source scopes."""
from __future__ import annotations

import json
from pathlib import Path

from tools.data.all33_answer_units import ROOT, load_jsonl, write_stage

V3 = ROOT / "reports/train432-pretrain-v3"
SCREEN = V3 / "07-held-scope-exposure-screen-v1"
PACKETS = SCREEN / "review-packets.jsonl"
OUT = V3 / "07-held-scope-review-shards-v1"
SHARDS = ("a", "b", "c")


def main() -> None:
    if OUT.exists():
        raise FileExistsError(f"immutable_output_exists:{OUT}")
    packets = load_jsonl(PACKETS)
    if len(packets) != 169 or len({p["scope_id"] for p in packets}) != len(packets):
        raise ValueError("expected_169_unique_held_scopes")
    if any(p.get("scope", {}).get("evaluation_authorized") is not False for p in packets):
        raise ValueError("source_packet_already_authorized")

    assigned: dict[str, list[dict]] = {s: [] for s in SHARDS}
    totals = {s: 0 for s in SHARDS}
    for packet in sorted(packets, key=lambda p: (-len(p["candidates"]), p["scope_id"])):
        shard = min(SHARDS, key=lambda s: (totals[s], s))
        assigned[shard].append(packet)
        totals[shard] += len(packet["candidates"])

    files = {f"reviewer-{s}.jsonl": assigned[s] for s in SHARDS}
    summary = {
        "schema": "train432-held-scope-exposure-human-review-shards-v1",
        "source_scope_count": len(packets), "candidate_scope_pairs": sum(totals.values()),
        "shards": {s: {"scope_count": len(assigned[s]), "candidate_pairs": totals[s],
                       "scope_ids": [p["scope_id"] for p in assigned[s]]}
                   for s in SHARDS},
        "scope_assignments_disjoint": True,
        "evaluation_authorized": False, "questions_authored": 0, "train_admitted": False,
    }
    write_stage(OUT, {**files, "summary.json": summary}, schema=summary["schema"],
                inputs=[SCREEN / "manifest.json", PACKETS, Path(__file__)], passed=True)
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
