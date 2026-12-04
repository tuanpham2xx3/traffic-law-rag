"""Combine exact unchanged v3 reviews with corrected changed-row v4 reviews."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

H = Path("reports/reranker-balanced-v1/source-expansion-v1/tvpl-crosscheck-v1/amendment-harness-v1")
V3_DRAFT = H / "source-relative-question-next50-followon-draft-v3/questions.jsonl"
V4_DRAFT = H / "source-relative-question-next50-followon-draft-v4/questions.jsonl"
V3_REVIEW = H / "source-relative-question-next50-followon-review-agent-v3/reviews.jsonl"
V4_REVIEW_DIR = H / "source-relative-question-next50-followon-review-agent-v4"
OUT = H / "source-relative-question-next50-followon-review-agent-v4-combined-v1"


def sha_bytes(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def sha(path: Path) -> str:
    return sha_bytes(path.read_bytes())


def read_jsonl(path: Path) -> list[tuple[bytes, dict[str, Any]]]:
    return [(line, json.loads(line)) for line in path.read_bytes().splitlines() if line.strip()]


def read_rows(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def write_json(path: Path, value: Any) -> None:
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def run(root: Path) -> dict[str, Any]:
    out = root / OUT
    if out.exists():
        raise FileExistsError(out)
    v3 = read_jsonl(root / V3_DRAFT)
    v4 = read_jsonl(root / V4_DRAFT)
    if len(v3) != 50 or len(v4) != 50:
        raise ValueError("expected_50_v3_and_v4_rows")
    v3_by_id = {r["case"]["id"]: (raw, r) for raw, r in v3}
    v4_by_id = {r["case"]["id"]: (raw, r) for raw, r in v4}
    if set(v3_by_id) != set(v4_by_id):
        raise ValueError("question_id_set_changed")
    v3_reviews = {r["id"]: r for r in read_rows(root / V3_REVIEW)}
    current = json.loads((root / V4_REVIEW_DIR / "CURRENT.json").read_text(encoding="utf-8"))
    if current.get("initial_receipt") != "INVALIDATED_DO_NOT_USE":
        raise ValueError("v4_review_current_pointer_not_explicit")
    v4_review_file = root / V4_REVIEW_DIR / current["reviews"]
    v4_reviews = {r["id"]: r for r in read_rows(v4_review_file)}
    changed = {qid for qid in v4_by_id if v3_by_id[qid][0] != v4_by_id[qid][0]}
    if len(changed) != 9 or set(v4_reviews) != changed:
        raise ValueError({"changed_ids": sorted(changed), "reviewed_ids": sorted(v4_reviews)})

    combined = []
    for qid in sorted(v4_by_id):
        raw, row = v4_by_id[qid]
        review = v4_reviews[qid] if qid in changed else v3_reviews[qid]
        expected_hash = sha_bytes(raw)
        if review.get("raw_row_sha256") != expected_hash:
            raise ValueError(f"exact_row_hash_mismatch:{qid}")
        if review.get("verdict") != "PASS" or review.get("train_admitted") is not False:
            raise ValueError(f"independent_review_not_pass:{qid}")
        if review.get("provider_calls") != 0:
            raise ValueError(f"provider_calls_not_zero:{qid}")
        if review.get("canonical_family", review.get("family")) != row["packet"]["canonical_family"]:
            raise ValueError(f"family_mismatch:{qid}")
        combined.append({
            **review,
            "id": qid,
            "review_revision": "v4-corrected-review" if qid in changed else "v3-pass-carried-by-exact-raw-row-hash",
            "raw_row_sha256": expected_hash,
            "reviewer": "/root/next50_replacement_candidates",
            "provider_calls": 0,
            "train_admitted": False,
        })
    if len(combined) != 50 or len({r["id"] for r in combined}) != 50:
        raise ValueError("combined_review_count_invalid")

    out.mkdir(parents=True)
    review_path = out / "reviews.jsonl"
    review_path.write_text("".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in combined), encoding="utf-8")
    summary = {
        "schema": "source-relative-next50-followon-independent-review-combined-v1",
        "gate": "PASS_INDEPENDENT_SOURCE_RELATIVE_QUESTION_REVIEW",
        "questions": 50,
        "pass": 50,
        "hold": 0,
        "carried_forward_after_exact_raw_hash_match": 41,
        "re_reviewed_changed_rows": 9,
        "changed_ids": sorted(changed),
        "provider_calls": 0,
        "train_admitted": False,
        "current_law_certified": False,
        "note": "V3 holds are not carried forward; all nine changed rows use the corrected v4 review selected by CURRENT.json.",
    }
    write_json(out / "summary.json", summary)
    inputs = [root / V3_DRAFT, root / V4_DRAFT, root / V3_REVIEW,
              root / V4_REVIEW_DIR / "CURRENT.json", v4_review_file,
              root / V4_REVIEW_DIR / current["manifest"]]
    manifest = {
        "schema": "source-relative-next50-followon-independent-review-combined-manifest-v1",
        "inputs": {str(p.resolve()): sha(p) for p in inputs},
        "outputs": {p.name: sha(p) for p in out.iterdir() if p.is_file() and p.name != "manifest.json"},
        "provider_calls": 0,
        "train_admitted": False,
    }
    write_json(out / "manifest.json", manifest)
    return summary


if __name__ == "__main__":
    repo = Path(__file__).resolve().parents[2]
    print(json.dumps(run(repo), ensure_ascii=False, indent=2))
