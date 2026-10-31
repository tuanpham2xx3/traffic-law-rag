from __future__ import annotations

import hashlib
import json
import re
import sys
from collections import Counter
from pathlib import Path
from typing import Any

from tokenizers import Tokenizer

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from tools.data.amendment_train_labels import fact_revision
from tools.data.question_pool_admission_guard import load_source_gate
from tools.data.question_pool_current_admission import ready_row

LABELS = ROOT / "reports/question-pool-current-label-ledger-v2/per-question-ledger.jsonl"
ELIGIBLE = ROOT / "reports/question-pool-source-coverage-risk-closure-v1/dataset-source-eligible138.jsonl"
V66 = ROOT / "reports/question-pool-negative-fact-rebind-v1/negative-ledger-v66-codex.jsonl"
POSITIVE = ROOT / "reports/question-pool-positive-source-audit-v1/positive-source-audit-v1.jsonl"
REBIND = ROOT / "reports/question-pool-source-rebind-v4/source-rebind.jsonl"
SHORTLIST = HERE / "shortlist-v2.jsonl"
CODEx = HERE / "codex-decisions-v2.jsonl"
OLD_CODEX = ROOT / "reports/question-pool-negative-remine-v56-codex/codex-decisions-v2.jsonl"
CHUNKS = ROOT / "reports/reranker-balanced-v1/source-expansion-v1/tvpl-crosscheck-v1/amendment-harness-v1/train-chunk-revision-v2/chunks.jsonl"
TOKENIZER_PATH = Path(r"C:\PROJECT\GP-corpus-clean-v2\models\legal-reranker-v2-int8\tokenizer.json")
OUT = HERE / "negative-package-v67.jsonl"
SUMMARY = HERE / "summary-v67.json"
MANIFEST = HERE / "manifest-v67.json"


def sha_bytes(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def sha(path: Path) -> str:
    return sha_bytes(path.read_bytes())


def read(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8-sig").splitlines() if line.strip()]


def norm(value: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"<!--\s*tc_page:[^>]*-->", " ", value)).strip()


def excerpt_relation(body: str, source_text: str) -> str:
    b, s = norm(body), norm(source_text)
    if b and b in s:
        return "exact_contiguous_text"
    cursor = 0
    segments = [norm(part) for part in re.split(r"\n+", body) if norm(part)]
    for segment in segments:
        position = s.find(segment, cursor)
        if position < 0:
            return "not_found_in_order"
        cursor = position + len(segment)
    return "ordered_source_segments_with_gaps" if segments else "empty_excerpt"


def status_from(text: str) -> str | None:
    match = re.match(r"^---\s*\n(.*?)\n---\s*\n", text, flags=re.S)
    if not match:
        return None
    result = re.search(r"^status:\s*(.*?)\s*$", match.group(1), flags=re.M)
    return result.group(1) if result else None


def main() -> None:
    labels = {r["id"]: r for r in read(LABELS)}
    eligible = {r["id"]: r for r in read(ELIGIBLE)}
    v66 = {r["question_id"]: r for r in read(V66)}
    positive_audit = {r["question_id"]: r for r in read(POSITIVE)}
    rebind = {r["id"]: r for r in read(REBIND)}
    shortlist = read(SHORTLIST)
    new_reviews = {r["candidate_id"]: r for r in read(CODEx)}
    old_reviews = {r["candidate_id"]: r for r in read(OLD_CODEX)}
    chunks = {r["chunk_id"]: r for r in read(CHUNKS)}
    gate = load_source_gate(ROOT)
    tokenizer = Tokenizer.from_file(str(TOKENIZER_PATH))
    tokenizer.no_padding()
    tokenizer.no_truncation()
    shortlist_by_q: dict[str, list[dict[str, Any]]] = {}
    for row in shortlist:
        shortlist_by_q.setdefault(row["question_id"], []).append(row)
    reviewed_negative_by_q: dict[str, list[dict[str, Any]]] = {}
    for decision in new_reviews.values():
        reviewed_negative_by_q.setdefault(decision["question_id"], []).append(decision)

    package: list[dict[str, Any]] = []
    candidate_reviewers: Counter[str] = Counter()
    negative_source_statuses: Counter[str] = Counter()
    positive_source_statuses: Counter[str] = Counter()
    relation_counts: Counter[str] = Counter()
    structural_pass = 0
    retained_old = 0
    added = 0
    excluded_nonindependent = 0

    for qid, proof in eligible.items():
        if positive_audit[qid]["exact_positive_train_decision"] is not True:
            continue
        label = labels[qid]
        fact_hash = fact_revision(label["required_facts"])
        audit = positive_audit[qid]
        witness_ids = {w["chunk_id"] for w in proof["split_witnesses"]}
        positive_decisions = [d for d in proof["latest_admission_family_decisions"] if d.get("chunk_id") in witness_ids]
        if not positive_decisions or not all(d.get("train_admitted") is True and d.get("split") == "train" for d in positive_decisions):
            raise ValueError(f"positive_train_decision_changed:{qid}")
        positive_groups = {d.get("source_group_id") or d.get("component_id") for d in positive_decisions}
        if len(positive_groups) != 1:
            raise ValueError(f"positive_source_group_ambiguous:{qid}")
        positive_group = next(iter(positive_groups))
        positive_chunk = chunks.get(audit["positive_chunk_id"])
        if not positive_chunk or sha_bytes(positive_chunk["text"].encode("utf-8")) != audit["positive_body_sha256"]:
            raise ValueError(f"positive_chunk_body_mismatch:{qid}")
        source_markdown = Path(audit["source_markdown"])
        if not source_markdown.is_absolute():
            source_markdown = ROOT / source_markdown
        if not source_markdown.is_file() or sha(source_markdown) != audit["source_markdown_sha256"]:
            raise ValueError(f"positive_source_hash_mismatch:{qid}")
        positive_source_text = source_markdown.read_text(encoding="utf-8")
        positive_status = status_from(positive_source_text)
        if not positive_status or excerpt_relation(positive_chunk["text"], positive_source_text) not in {"exact_contiguous_text", "ordered_source_segments_with_gaps"}:
            raise ValueError(f"positive_source_excerpt_unverified:{qid}")
        positive_source_statuses[positive_status] += 1

        label_negatives = {r["id"]: r for r in label.get("negatives", []) if r.get("label") == "negative"}
        old_verified = v66[qid]["verified_historical_negative_reviews"] + v66[qid]["codex_rejudgments_and_replacements"]
        negatives: list[dict[str, Any]] = []
        for review in old_verified:
            cid = review["candidate_id"]
            old = label_negatives.get(cid)
            if old is None:
                raise ValueError(f"old_negative_label_missing:{qid}:{cid}")
            prior_decision = old_reviews.get(cid, {})
            chunk_id = prior_decision.get("chunk_id") or next(iter(old.get("chunk_ids", [])), None)
            source_decision = gate.chunks.get(chunk_id, {}) if chunk_id else {}
            family = prior_decision.get("canonical_family") or old.get("candidate_family") or source_decision.get("canonical_family")
            group = prior_decision.get("source_group_id") or prior_decision.get("component_id") or source_decision.get("source_group_id") or source_decision.get("component_id")
            # Invalid same-family/group negatives are excluded rather than kept in a train row.
            if not group or not family or group in positive_groups or family == proof["canonical_family"]:
                excluded_nonindependent += 1
                continue
            chunk = chunks.get(chunk_id)
            passage = old.get("passage") or ""
            if not chunk or chunk.get("text") != passage:
                raise ValueError(f"old_negative_chunk_text_mismatch:{qid}:{cid}")
            if source_decision.get("train_admitted") is not True or source_decision.get("split") != "train":
                raise ValueError(f"old_negative_source_not_current_train:{qid}:{cid}")
            encoded = tokenizer.encode(label["query"], passage)
            if len(encoded.ids) > 384:
                raise ValueError(f"old_negative_pair_over_384:{qid}:{cid}")
            source_path = Path(chunk["source_md"])
            if not source_path.is_absolute():
                source_path = ROOT / source_path
            if not source_path.is_file() or sha(source_path) != chunk.get("source_revision_sha256"):
                raise ValueError(f"old_negative_source_markdown_hash_mismatch:{qid}:{cid}")
            source_text = source_path.read_text(encoding="utf-8")
            relation = excerpt_relation(passage, source_text)
            source_status = status_from(source_text)
            if relation not in {"exact_contiguous_text", "ordered_source_segments_with_gaps"} or not source_status:
                raise ValueError(f"old_negative_source_excerpt_unverified:{qid}:{cid}")
            negative_source_statuses[source_status] += 1
            relation_counts[relation] += 1
            negatives.append({
                "candidate_id": cid,
                "chunk_id": chunk_id,
                "canonical_family": family,
                "source_group_id": group,
                "passage": passage,
                "visible_sha": sha_bytes(passage.encode("utf-8")),
                "query_sha256": hashlib.sha256(label["query"].encode("utf-8")).hexdigest(),
                "fact_revision_sha256": fact_hash,
                "pair_tokens": len(encoded.ids),
                "source_markdown": str(source_path),
                "source_markdown_sha256": sha(source_path),
                "source_excerpt_relation": relation,
                "source_frontmatter_status": source_status,
                "source_document_approval": "pending_existing_document_review",
                "verdict": "negative",
                "support": "none",
                "uncertain": False,
                "needs_external_context": False,
                "review_receipt": review,
                "reviewer": review.get("reviewer") or review.get("actual_model") or "Codex /root",
                "controller_admission": False,
                "train_admitted": False,
            })
            candidate_reviewers[negatives[-1]["reviewer"]] += 1
            retained_old += 1

        for row in shortlist_by_q.get(qid, []):
            decision = new_reviews.get(row["candidate_id"])
            if not decision:
                raise ValueError(f"new_negative_review_missing:{qid}:{row['candidate_id']}")
            if row["source_group_id"] in positive_groups or row["canonical_family"] == proof["canonical_family"]:
                raise ValueError(f"new_negative_not_independent:{qid}:{row['candidate_id']}")
            if decision["verdict"] != "negative" or decision["support"] != "none" or decision["uncertain"] is not False:
                raise ValueError(f"new_negative_semantic_review_not_pass:{qid}:{row['candidate_id']}")
            negatives.append({
                "candidate_id": row["candidate_id"],
                "chunk_id": row["chunk_id"],
                "canonical_family": row["canonical_family"],
                "source_group_id": row["source_group_id"],
                "passage": row["candidate_passage_visible"],
                "visible_sha": row["candidate_passage_sha256"],
                "query_sha256": row["query_sha256"],
                "fact_revision_sha256": fact_hash,
                "pair_tokens": row["pair_tokens"],
                "source_markdown": row["source_md"],
                "source_markdown_sha256": row["source_revision_sha256"],
                "source_excerpt_relation": decision["source_excerpt_relation"],
                "source_frontmatter_status": decision["source_frontmatter_status"],
                "source_document_approval": "pending_existing_document_review",
                "verdict": "negative",
                "support": "none",
                "uncertain": False,
                "needs_external_context": False,
                "review_receipt": decision,
                "reviewer": decision["reviewer"],
                "controller_admission": False,
                "train_admitted": False,
            })
            candidate_reviewers[decision["reviewer"]] += 1
            negative_source_statuses[decision["source_frontmatter_status"]] += 1
            relation_counts[decision["source_excerpt_relation"]] += 1
            added += 1

        positive_record = {
            "id": qid,
            "query": label["query"],
            "query_sha256": hashlib.sha256(label["query"].encode("utf-8")).hexdigest(),
            "required_facts": label["required_facts"],
            "required_fact_evidence": rebind[qid]["required_facts"],
            "fact_revision_sha256": fact_hash,
            "positive_chunk_id": audit["positive_chunk_id"],
            "positive_passage": positive_chunk["text"],
            "positive_passage_sha256": audit["positive_body_sha256"],
            "positive_pair_tokens": audit["positive_pair_tokens"],
            "canonical_family": proof["canonical_family"],
            "source_group_id": positive_group,
            "source_markdown": str(source_markdown),
            "source_markdown_sha256": audit["source_markdown_sha256"],
            "source_frontmatter_status": positive_status,
            "source_document_approval": "pending_existing_document_review",
            "split_witnesses": proof["split_witnesses"],
            "exact_positive_train_decision": True,
        }
        evidence_facts = [fact.get("fact") if isinstance(fact, dict) else fact for fact in positive_record["required_fact_evidence"]]
        if evidence_facts != label["required_facts"]:
            raise ValueError(f"required_fact_evidence_mismatch:{qid}")
        structural = ready_row(
            {"id": qid, "fact_revision_sha256": fact_hash, "query_complete": True, "pair_tokens": audit["positive_pair_tokens"]},
            {"protected": False, "source_group": positive_group, "canonical_family": proof["canonical_family"]},
            [{
                "candidate_id": n["candidate_id"], "fact_revision_sha256": n["fact_revision_sha256"],
                "verified_negative": True, "uncertain": n["uncertain"],
                "needs_external_context": n["needs_external_context"], "support": n["support"],
                "pair_tokens": n["pair_tokens"], "visible_sha": n["visible_sha"],
                "source": {"protected": False, "source_group": n["source_group_id"], "canonical_family": n["canonical_family"]},
            } for n in negatives],
        )
        if not structural["ready"] or len(negatives) != 2:
            raise ValueError(f"structural_admission_gate:{qid}:{structural}")
        structural_pass += 1
        package.append({
            "schema": "question-pool-negative-package-v67",
            "question_id": qid,
            "question_row_sha256": audit["question_row_sha256"],
            "positive": positive_record,
            "negatives": negatives,
            "structural_readiness": structural,
            "negative_source_approval_pending": True,
            "controller_admission": False,
            "train_admitted": False,
        })

    if (len(package), structural_pass, retained_old, added) != (66, 66, 83, 49):
        raise ValueError(f"package_counts:{len(package)}:{structural_pass}:{retained_old}:{added}")
    OUT.write_text("".join(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n" for row in package), encoding="utf-8")
    summary = {
        "schema": "question-pool-negative-package-v67",
        "status": "PASS_STRUCTURAL_NEGATIVE_REVIEW; SOURCE_APPROVAL_AND_CONTROLLER_PENDING",
        "exact_positive_rows": len(package),
        "rows_passing_ready_row_structural_gate": structural_pass,
        "negative_reviews_per_row": 2,
        "retained_existing_independent_negatives": retained_old,
        "new_codex_reviewed_negatives": added,
        "excluded_existing_nonindependent_negatives": excluded_nonindependent,
        "negative_source_markdown_frontmatter_status_counts": dict(sorted(negative_source_statuses.items())),
        "positive_source_markdown_frontmatter_status_counts": dict(sorted(positive_source_statuses.items())),
        "negative_source_excerpt_relation_counts": dict(sorted(relation_counts.items())),
        "reviewer_counts": dict(sorted(candidate_reviewers.items())),
        "provider_calls": 0,
        "source_approval_gate_pass": False,
        "controller_admission": False,
        "train_admitted": False,
        "limitations": [
            "The 49 added negatives were manually reviewed by Codex against the exact query, required facts and visible passage; this is not an independent-model review.",
            "Many train-source-edition-v3 Markdown files still carry unapproved_overlay_draft or unapproved_normalized_pilot frontmatter. Hash and excerpt matching do not certify OCR/source approval.",
            "ready_row is a structural negative-coverage gate only; it does not grant source admission, controller admission or TRAIN eligibility.",
        ],
    }
    SUMMARY.write_text(json.dumps(summary, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    input_paths = [LABELS, ELIGIBLE, V66, POSITIVE, REBIND, SHORTLIST, CODEx, OLD_CODEX, CHUNKS, TOKENIZER_PATH, ROOT / "tools/data/question_pool_admission_guard.py", ROOT / "tools/data/question_pool_current_admission.py", ROOT / "tools/data/amendment_train_labels.py", HERE / "build_v67.py", HERE / "build_v2.py", HERE / "review_v2.py", HERE / "verify_v2.py", HERE / "verify_v67.py"]
    manifest = {"schema": "question-pool-negative-package-v67-manifest", "inputs": {p.relative_to(ROOT).as_posix() if p.is_relative_to(ROOT) else str(p): sha(p) for p in input_paths}, "outputs": {p.name: sha(p) for p in (OUT, SUMMARY)}, "provider_calls": 0, "source_approval_gate_pass": False, "controller_admission": False, "train_admitted": False}
    MANIFEST.write_text(json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, sort_keys=True))


if __name__ == "__main__":
    main()
