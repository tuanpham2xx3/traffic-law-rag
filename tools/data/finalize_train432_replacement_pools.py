"""Freeze actual retrieval pools, reviewed labels, and context-group witnesses."""
import json

from tools.data.all33_answer_units import load_jsonl
from tools.data.train432_readiness_artifacts import snapshot, encode, jsonl, verify_snapshot
from tools.data.verify_train432_replacement_pools import RAW, REVIEWS, ACCEPTED, verify


def verify_accepted_pools() -> list[str]:
    errors = verify_snapshot(ACCEPTED, {"pools.jsonl", "judgments.jsonl", "context-groups.jsonl", "STATUS.json"})
    sources = {
        "pools.jsonl": (RAW / "pools.jsonl").read_bytes(),
        "judgments.jsonl": jsonl([r for p in (REVIEWS / "reviewer-validation.jsonl", REVIEWS / "reviewer-test.jsonl") for r in load_jsonl(p)]),
        "context-groups.jsonl": jsonl([r for p in sorted(REVIEWS.glob("context-groups-*.jsonl")) for r in load_jsonl(p)]),
        "STATUS.json": encode(verify()),
    }
    for name, expected in sources.items():
        path = ACCEPTED / name
        if not path.is_file() or path.read_bytes() != expected:
            errors.append(f"accepted_pool_byte_mismatch:{name}")
    return errors


def main() -> None:
    status = verify()
    if status["gate"] != "PASS_REPLACEMENT_POOL_REVIEW":
        raise ValueError(json.dumps(status, ensure_ascii=False))
    review_paths = [REVIEWS / "reviewer-validation.jsonl", REVIEWS / "reviewer-test.jsonl"]
    group_paths = sorted(REVIEWS.glob("context-groups-*.jsonl"))
    labels = [r for p in review_paths for r in load_jsonl(p)]
    groups = [r for p in group_paths for r in load_jsonl(p)]
    snapshot(ACCEPTED, {"pools.jsonl": (RAW / "pools.jsonl").read_bytes(), "judgments.jsonl": jsonl(labels), "context-groups.jsonl": jsonl(groups), "STATUS.json": encode(status)}, [RAW / "pools.jsonl", RAW / "manifest.json", *review_paths, *group_paths])
    print(json.dumps(status, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
