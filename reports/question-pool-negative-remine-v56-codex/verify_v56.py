from __future__ import annotations

import hashlib
import json
from pathlib import Path

from tools.data.amendment_train_promotion import _verify_manifest
from tools.data.question_pool_admission_guard import load_source_gate

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
H = Path("reports/reranker-balanced-v1/source-expansion-v1/tvpl-crosscheck-v1/amendment-harness-v1")


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read_jsonl(path: Path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def main():
    manifest = json.loads((HERE / "manifest.json").read_text(encoding="utf-8"))
    summary = json.loads((HERE / "summary.json").read_text(encoding="utf-8"))
    shortlist = read_jsonl(HERE / "candidate-shortlist.jsonl")
    assert manifest["provider_calls"] == summary["provider_calls"] == 0
    assert manifest["train_admitted"] is summary["train_admitted"] is False
    for key, item in summary["inputs"].items():
        path = ROOT / item["path"]
        assert path.is_file() and sha(path) == item["sha256"], f"input_hash_mismatch:{key}"
        assert manifest["inputs"][key] == item
    for name, expected in manifest["outputs"].items():
        assert sha(HERE / name) == expected, f"output_hash_mismatch:{name}"

    admission = ROOT / H / "source-relative-wave24-train-admission-v2"
    assert not _verify_manifest(ROOT, admission)
    decisions = {row["chunk_id"]: row for row in json.loads((admission / "split-decisions.json").read_text(encoding="utf-8"))}
    gate = load_source_gate(ROOT)
    eligible = {row["id"]: row for row in read_jsonl(ROOT / "reports/question-pool-source-coverage-risk-closure-v1/dataset-source-eligible138.jsonl")}
    blocked_families = {row["canonical_family"] for row in read_jsonl(ROOT / "reports/question-pool-source-coverage-risk-closure-v1/source-block-ledger.jsonl")}
    assert len(shortlist) == 48
    for question in shortlist:
        assert question["question_id"] in eligible
        assert question["reviewer"] == "Codex pending"
        assert len(question["candidates"]) == 20
        assert question["current_admitted_negative_count"] < 2
        per_q = set()
        for candidate in question["candidates"]:
            cid = candidate["chunk_id"]
            assert cid not in per_q
            per_q.add(cid)
            assert candidate["canonical_family"] != question["canonical_family"]
            assert candidate["canonical_family"] not in blocked_families
            assert candidate["train_admitted"] is True and candidate["split"] == "train"
            assert candidate["body_sha256"] == hashlib.sha256(candidate["text"].encode("utf-8")).hexdigest()
            exact = decisions.get(cid)
            assert exact and exact.get("split") == "train" and exact.get("train_admitted") is True
            assert gate.chunks.get(cid, {}).get("train_admitted") is True
            gate.require(eligible[question["question_id"]], "negative", [{"id": "v56-check", "canonical_family": candidate["canonical_family"], "chunk_id": cid}])
    assert summary["candidate_pool"]["unique_exact_chunks"] == 543
    assert summary["replacement_queue"]["shortlist_candidates"] == 960
    assert summary["replacement_queue"]["semantic_verdicts"] == 0
    print("PASS: v56 shortlist has 48 deficient questions × 20 exact source chunks; every candidate is current train_admitted=true, outside blocked families, and semantically unlabeled.")


if __name__ == "__main__":
    main()
