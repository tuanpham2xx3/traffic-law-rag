from __future__ import annotations

import hashlib
import json
import re
import sys
from collections import Counter
from pathlib import Path

from tokenizers import Tokenizer

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from tools.data.amendment_train_labels import fact_revision
from tools.data.question_pool_admission_guard import load_source_gate

SHORTLIST = HERE / "shortlist-v2.jsonl"
DECISIONS = HERE / "codex-decisions-v2.jsonl"
SUMMARY = HERE / "summary-review-v2.json"
MANIFEST = HERE / "manifest-review-v2.json"
ELIGIBLE = ROOT / "reports/question-pool-source-coverage-risk-closure-v1/dataset-source-eligible138.jsonl"
LABELS = ROOT / "reports/question-pool-current-label-ledger-v2/per-question-ledger.jsonl"
V66 = ROOT / "reports/question-pool-negative-fact-rebind-v1/negative-ledger-v66-codex.jsonl"
CHUNKS = ROOT / "reports/reranker-balanced-v1/source-expansion-v1/tvpl-crosscheck-v1/amendment-harness-v1/train-chunk-revision-v2/chunks.jsonl"
TOKENIZER = Path(r"C:\PROJECT\GP-corpus-clean-v2\models\legal-reranker-v2-int8\tokenizer.json")


def sha_bytes(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def sha(path: Path) -> str:
    return sha_bytes(path.read_bytes())


def jl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8-sig").splitlines() if line.strip()]


def normalized(value: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"<!--\s*tc_page:[^>]*-->", " ", value)).strip()


def source_relation(body: str, source_text: str) -> str:
    body_n, source_n = normalized(body), normalized(source_text)
    if body_n and body_n in source_n:
        return "exact_contiguous_text"
    cursor = 0
    segments = [normalized(part) for part in re.split(r"\n+", body) if normalized(part)]
    for segment in segments:
        pos = source_n.find(segment, cursor)
        if pos < 0:
            return "not_found_in_order"
        cursor = pos + len(segment)
    return "ordered_source_segments_with_gaps" if segments else "empty_excerpt"


def frontmatter_status(text: str) -> str | None:
    match = re.match(r"^---\s*\n(.*?)\n---\s*\n", text, flags=re.S)
    if not match:
        return None
    status = re.search(r"^status:\s*(.*?)\s*$", match.group(1), flags=re.M)
    return status.group(1) if status else None


def main() -> None:
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    for rel, expected in manifest["inputs"].items():
        path = Path(rel) if Path(rel).is_absolute() else ROOT / rel
        assert path.is_file() and sha(path) == expected, f"input_hash:{rel}"
    for name, expected in manifest["outputs"].items():
        path = HERE / name
        assert path.is_file() and sha(path) == expected, f"output_hash:{name}"
    assert manifest["reviewer"] == "Codex /root" and manifest["provider_calls"] == 0
    assert manifest["controller_admission"] is False and manifest["train_admitted"] is False

    rows, decisions = jl(SHORTLIST), jl(DECISIONS)
    eligible = {r["id"]: r for r in jl(ELIGIBLE)}
    labels = {r["id"]: r for r in jl(LABELS)}
    v66 = {r["question_id"]: r for r in jl(V66)}
    chunks = {r["chunk_id"]: r for r in jl(CHUNKS)}
    assert len(rows) == len(decisions) == 49
    assert len({r["candidate_id"] for r in rows}) == len(rows)
    assert {r["candidate_id"] for r in rows} == {r["candidate_id"] for r in decisions}
    decision_map = {r["candidate_id"]: r for r in decisions}
    gate = load_source_gate(ROOT)
    codex_prior = {d["candidate_id"]: d for d in jl(ROOT / "reports/question-pool-negative-remine-v56-codex/codex-decisions-v2.jsonl")}
    tokenizer = Tokenizer.from_file(str(TOKENIZER))
    tokenizer.no_padding()
    tokenizer.no_truncation()

    # Independently reconstruct which exact positive rows need supplements.
    needs: dict[str, int] = {}
    for qid, proof in eligible.items():
        witness_ids = {w["chunk_id"] for w in proof["split_witnesses"]}
        positive_decisions = [d for d in proof["latest_admission_family_decisions"] if d.get("chunk_id") in witness_ids]
        if not positive_decisions or not all(d.get("train_admitted") is True and d.get("split") == "train" for d in positive_decisions):
            continue
        positive_groups = {d.get("source_group_id") or d.get("component_id") for d in positive_decisions}
        positive_family = proof["canonical_family"]
        used_groups, used_families, existing_ids = set(positive_groups), {positive_family}, set()
        label_negatives = {n["id"]: n for n in labels[qid].get("negatives", []) if n.get("label") == "negative"}
        old = v66[qid]
        review_rows = old["verified_historical_negative_reviews"] + old["codex_rejudgments_and_replacements"]
        for review in review_rows:
            cid = review["candidate_id"]
            historical = label_negatives.get(cid, {})
            old_decision = codex_prior.get(cid, {})
            family = old_decision.get("canonical_family") or historical.get("candidate_family")
            chunk_id = old_decision.get("chunk_id") or next(iter(historical.get("chunk_ids", [])), None)
            source = gate.chunks.get(chunk_id, {}) if chunk_id else {}
            group = old_decision.get("source_group_id") or old_decision.get("component_id") or source.get("source_group_id") or source.get("component_id")
            if group and family and group not in positive_groups and family != positive_family:
                existing_ids.add(cid)
                used_groups.add(group)
                used_families.add(family)
        n = max(0, 2 - len(existing_ids))
        if n:
            needs[qid] = n
    assert len(needs) == 37 and sum(needs.values()) == 49
    assert {r["question_id"] for r in rows} == set(needs)

    additions: dict[str, int] = {}
    relation_counts: Counter[str] = Counter()
    source_status_counts: Counter[str] = Counter()
    for row in rows:
        qid, cid = row["question_id"], row["candidate_id"]
        label, proof, decision = labels[qid], eligible[qid], decision_map[cid]
        chunk = chunks[row["chunk_id"]]
        source_path = Path(row["source_md"])
        assert source_path.is_file() and sha(source_path) == row["source_revision_sha256"] == chunk["source_revision_sha256"]
        assert chunk["text"] == row["candidate_passage_visible"]
        assert sha_bytes(chunk["text"].encode("utf-8")) == row["candidate_passage_sha256"] == decision["candidate_passage_sha256"]
        assert sha_bytes(json.dumps(chunk, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")) == row["candidate_chunk_row_sha256"] == decision["candidate_chunk_row_sha256"]
        source_text = source_path.read_text(encoding="utf-8")
        relation = source_relation(chunk["text"], source_text)
        status = frontmatter_status(source_text)
        assert relation in {"exact_contiguous_text", "ordered_source_segments_with_gaps"}, f"source_excerpt_missing:{cid}"
        assert decision["source_excerpt_relation"] == relation
        assert decision["source_frontmatter_status"] == status and status
        assert decision["source_document_approval"] == "pending_existing_document_review"
        relation_counts[relation] += 1
        source_status_counts[status] += 1
        assert row["query"] == label["query"] and row["required_facts"] == label["required_facts"]
        assert row["query_sha256"] == hashlib.sha256(label["query"].encode("utf-8")).hexdigest()
        assert row["fact_revision_sha256"] == fact_revision(label["required_facts"])
        encoded = tokenizer.encode(row["query"], row["candidate_passage_visible"])
        assert len(encoded.ids) == row["pair_tokens"] == decision["pair_tokens"] and row["pair_tokens"] <= 384
        source_gate_row = gate.chunks[row["chunk_id"]]
        assert source_gate_row["train_admitted"] is True and source_gate_row["split"] == "train"
        assert source_gate_row.get("reason") in {"new_source_requires_labeling", "reviewed_expansion_authoring_v1", "current_labels_and_protected_scope_independently_verified"}
        group = source_gate_row.get("source_group_id") or source_gate_row.get("component_id")
        family = source_gate_row.get("canonical_family")
        assert group == row["source_group_id"] and family == row["canonical_family"]
        witness_ids = {w["chunk_id"] for w in proof["split_witnesses"]}
        positive_decisions = [d for d in proof["latest_admission_family_decisions"] if d.get("chunk_id") in witness_ids]
        positive_groups = {d.get("source_group_id") or d.get("component_id") for d in positive_decisions}
        assert all(d.get("train_admitted") is True and d.get("split") == "train" for d in positive_decisions)
        assert group not in positive_groups and family != proof["canonical_family"]
        gate.require(proof, "negative", [{"id": row["chunk_id"], "canonical_family": family, "chunk_id": row["chunk_id"], "source_group_id": group}])

        assert decision["reviewer"] == "Codex /root" and decision["verdict"] == "negative"
        assert decision["support"] == "none" and decision["supported_fact_indices"] == []
        assert decision["uncertain"] is False and decision["needs_external_context"] is False
        assert decision["query_sha256"] == row["query_sha256"] and decision["fact_revision_sha256"] == row["fact_revision_sha256"]
        assert decision["source_group_id"] == group and decision["canonical_family"] == family
        assert decision["controller_admission"] is False and decision["train_admitted"] is False
        assert len(decision["reviewer_note"]) >= 20
        additions[qid] = additions.get(qid, 0) + 1

    assert additions == needs
    assert "amendment-wave-019::independent-codex-v67::1" not in decision_map
    summary = json.loads(SUMMARY.read_text(encoding="utf-8"))
    assert summary["decisions"] == 49 and summary["provider_calls"] == 0
    assert summary["source_excerpt_relation_counts"] == dict(sorted(relation_counts.items()))
    assert summary["source_frontmatter_status_counts"] == dict(sorted(source_status_counts.items()))
    assert summary["source_document_approval"] == "pending_existing_document_review"
    assert summary["controller_admission"] is False and summary["train_admitted"] is False
    print("PASS V2 review: 49/49 source/hash/token/group-family gates and Codex semantic dispositions verified; one V1 false negative excluded; no controller/TRAIN admission.")


if __name__ == "__main__":
    main()
