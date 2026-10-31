from __future__ import annotations

import hashlib
import json
import re
import sys
from pathlib import Path
from typing import Any

from tokenizers import Tokenizer

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from tools.data.amendment_train_labels import fact_revision
from tools.data.question_pool_admission_guard import load_source_gate

LABELS = ROOT / "reports/question-pool-current-label-ledger-v2/per-question-ledger.jsonl"
ELIGIBLE = ROOT / "reports/question-pool-source-coverage-risk-closure-v1/dataset-source-eligible138.jsonl"
V66 = ROOT / "reports/question-pool-negative-fact-rebind-v1/negative-ledger-v66-codex.jsonl"
V66_MANIFEST = ROOT / "reports/question-pool-negative-fact-rebind-v1/manifest-v66.json"
DECISIONS = ROOT / "reports/question-pool-negative-remine-v56-codex/codex-decisions-v2.jsonl"
CHUNKS = ROOT / "reports/reranker-balanced-v1/source-expansion-v1/tvpl-crosscheck-v1/amendment-harness-v1/train-chunk-revision-v2/chunks.jsonl"
TOKENIZER = Path(r"C:\PROJECT\GP-corpus-clean-v2\models\legal-reranker-v2-int8\tokenizer.json")
OUT = HERE / "shortlist-v2.jsonl"
SUMMARY = HERE / "summary-v2.json"
MANIFEST = HERE / "manifest-v2.json"

# V1 false-negative found by source-level Codex review: this chunk states the exact rental-contract required fact.
REJECTED_BY_REVIEW = {("amendment-wave-019", "ND-158-2024-PART1::dieu_56::khoan_2::diem_b::0601")}

STOP = set("theo khoản điều điểm nghị định thông tư quy định trường hợp nội dung được phải nào những gì khi cho của và trong trên đối với tại đây hoặc các một từ không có đến là về để thực hiện trách nhiệm".split())


def sha_bytes(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def sha(path: Path) -> str:
    return sha_bytes(path.read_bytes())


def text_hash(value: str) -> str:
    return sha_bytes(value.encode("utf-8"))


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8-sig").splitlines() if line.strip()]


def terms(value: str) -> set[str]:
    return {w for w in re.findall(r"[\w]+", value.casefold(), re.UNICODE) if len(w) >= 3 and w not in STOP}


def main() -> None:
    labels = {row["id"]: row for row in read_jsonl(LABELS)}
    eligible = {row["id"]: row for row in read_jsonl(ELIGIBLE)}
    v66 = {row["question_id"]: row for row in read_jsonl(V66)}
    codex = {row["candidate_id"]: row for row in read_jsonl(DECISIONS)}
    chunks = {row["chunk_id"]: row for row in read_jsonl(CHUNKS)}
    gate = load_source_gate(ROOT)
    tokenizer = Tokenizer.from_file(str(TOKENIZER))
    tokenizer.no_padding()
    tokenizer.no_truncation()

    needs: list[dict[str, Any]] = []
    for qid, audit in v66.items():
        proof = eligible[qid]
        witness_ids = {w["chunk_id"] for w in proof["split_witnesses"]}
        positive_decisions = [d for d in proof["latest_admission_family_decisions"] if d.get("chunk_id") in witness_ids]
        if not positive_decisions or not all(d.get("train_admitted") is True and d.get("split") == "train" for d in positive_decisions):
            continue
        positive_groups = {d.get("source_group_id") or d.get("component_id") for d in positive_decisions}
        positive_family = proof["canonical_family"]
        used_groups, used_families, used_ids = set(positive_groups), {positive_family}, set()
        label_negatives = {n["id"]: n for n in labels[qid].get("negatives", [])}
        for review in audit["verified_historical_negative_reviews"] + audit["codex_rejudgments_and_replacements"]:
            candidate_id = review["candidate_id"]
            historical = label_negatives.get(candidate_id, {})
            decision = codex.get(candidate_id, {})
            family = decision.get("canonical_family") or historical.get("candidate_family")
            chunk_id = decision.get("chunk_id") or next(iter(historical.get("chunk_ids", [])), None)
            source = gate.chunks.get(chunk_id, {}) if chunk_id else {}
            group = decision.get("source_group_id") or decision.get("component_id") or source.get("source_group_id") or source.get("component_id")
            if group and family and group not in positive_groups and family != positive_family:
                used_groups.add(group)
                used_families.add(family)
                used_ids.add(candidate_id)
        count = len(used_ids)
        if count < 2:
            needs.append({"question_id": qid, "need": 2 - count, "positive_groups": sorted(positive_groups), "positive_family": positive_family,
                          "used_groups": sorted(used_groups), "used_families": sorted(used_families), "used_ids": sorted(used_ids)})

    pool = []
    for chunk_id, source in gate.chunks.items():
        if source.get("train_admitted") is not True or source.get("split") != "train":
            continue
        chunk = chunks.get(chunk_id)
        if not chunk:
            continue
        passage = chunk.get("text") or ""
        if len(passage) < 75 or re.search(r"\.{5,}|\[[ ]{2,}\]|_{4,}", passage):
            continue
        source_group = source.get("source_group_id") or source.get("component_id")
        family = source.get("canonical_family")
        source_md_value = chunk.get("source_md")
        if not source_group or not family or not source_md_value:
            continue
        source_md = Path(source_md_value)
        if not source_md.is_absolute():
            source_md = ROOT / source_md
        source_revision_hash = chunk.get("source_revision_sha256")
        if not source_md.is_file() or not source_revision_hash or sha(source_md) != source_revision_hash:
            continue
        pool.append((chunk_id, family, source_group, passage, chunk, source_md, source_revision_hash))

    selected: list[dict[str, Any]] = []
    globally_used: set[str] = set()
    for request in needs:
        qid = request["question_id"]
        label = labels[qid]
        target = terms(label["query"] + " " + " ".join(label["required_facts"]))
        candidates = []
        for chunk_id, family, group, passage, chunk, source_md, source_revision_hash in pool:
            if (qid, chunk_id) in REJECTED_BY_REVIEW or chunk_id in globally_used or group in request["used_groups"] or family in request["used_families"]:
                continue
            if any(fact and fact in passage for fact in label["required_facts"]):
                continue
            encoded = tokenizer.encode(label["query"], passage)
            if len(encoded.ids) > 384:
                continue
            overlap = len(terms(passage) & target)
            jaccard = overlap / max(1, len(terms(passage) | target))
            candidates.append((abs(overlap - 2), jaccard, chunk_id, family, group, passage, chunk, source_md, source_revision_hash, len(encoded.ids)))
        candidates.sort(key=lambda item: (item[0], item[1], item[2]))
        for number, item in enumerate(candidates[: request["need"]], 1):
            _, jaccard, chunk_id, family, group, passage, chunk, source_md, source_revision_hash, pair_tokens = item
            gate.require(eligible[qid], "negative", [{"id": chunk_id, "canonical_family": family, "chunk_id": chunk_id, "source_group_id": group}])
            selected.append({
                "question_id": qid,
                "candidate_id": f"{qid}::independent-codex-v68::{number}",
                "chunk_id": chunk_id,
                "canonical_family": family,
                "source_group_id": group,
                "positive_family": request["positive_family"],
                "positive_source_groups": request["positive_groups"],
                "source_md": str(source_md),
                "source_revision_sha256": source_revision_hash,
                "candidate_passage_visible": passage,
                "candidate_passage_sha256": text_hash(passage),
                "candidate_chunk_row_sha256": sha_bytes(json.dumps(chunk, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")),
                "query": label["query"],
                "query_sha256": text_hash(label["query"]),
                "required_facts": label["required_facts"],
                "fact_revision_sha256": fact_revision(label["required_facts"]),
                "pair_tokens": pair_tokens,
                "selection": {"content_word_overlap": len(terms(passage) & target), "jaccard": round(jaccard, 6), "ranking": "deterministic lexical diagnostic only"},
                "label": "candidate_pending_codex_semantic_review",
                "controller_admission": False,
                "train_admitted": False,
            })
            request["used_groups"].append(group)
            request["used_families"].append(family)
            globally_used.add(chunk_id)
    if len(selected) != sum(item["need"] for item in needs):
        raise ValueError("independent_candidate_shortlist_incomplete")
    HERE.mkdir(parents=True, exist_ok=True)
    OUT.write_text("".join(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n" for row in selected), encoding="utf-8")
    summary = {
        "schema": "question-pool-independent-negative-shortlist-v2",
        "status": "PROPOSALS_ONLY_PENDING_CODEX_REVIEW",
        "reviewer": None,
        "questions_needing_independent_negatives": len(needs),
        "questions_eligible_by_current_positive_train_decision": 66,
        "proposed_candidates": len(selected),
        "v1_rejected_candidate_count": len(REJECTED_BY_REVIEW),
        "v1_rejection_reason": "The passage explicitly requires a vehicle rental contract, matching the required fact; it cannot be labeled negative.",
        "minimum_two_independent_source_group_family_negative_targets": 66,
        "provider_calls": 0,
        "controller_admission": False,
        "train_admitted": False,
    }
    SUMMARY.write_text(json.dumps(summary, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    inputs = [LABELS, ELIGIBLE, V66, V66_MANIFEST, DECISIONS, CHUNKS, TOKENIZER, ROOT / "tools/data/question_pool_admission_guard.py", ROOT / "tools/data/amendment_train_labels.py", HERE / "build_v2.py"]
    manifest = {"schema": "question-pool-independent-negative-shortlist-v2-manifest", "inputs": {p.relative_to(ROOT).as_posix() if p.is_relative_to(ROOT) else str(p): sha(p) for p in inputs}, "outputs": {p.name: sha(p) for p in (OUT, SUMMARY)}, "provider_calls": 0, "controller_admission": False, "train_admitted": False}
    MANIFEST.write_text(json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, sort_keys=True))


if __name__ == "__main__":
    main()
