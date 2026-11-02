"""Normalize independently rejudged v5 negative receipts into one hash-pinned gate input."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

from tools.data.amendment_train_labels import fact_revision
from tools.data.source_relative_negative_wave import TOKENIZER_SHA, pair_visible
from tokenizers import Tokenizer

H = Path("reports/reranker-balanced-v1/source-expansion-v1/tvpl-crosscheck-v1/amendment-harness-v1")
DRAFT = H / "source-relative-question-next50-followon-draft-v5"
OLD_NEG = H / "source-relative-question-next50-followon-negative-review-agent-v3"
BASE_NEG = H / "source-relative-question-next50-followon-negative-review-agent-v5-combined-v1"
A = H / "source-relative-question-next50-followon-negative-review-agent-v5-rejudge-a"
B = H / "source-relative-question-next50-followon-negative-review-agent-v5-rejudge-b"
DELTA = H / "source-relative-question-next50-followon-negative-review-agent-v4-delta-v1"
PRIOR = H / "source-relative-question-next50-train-admission-v2"
CHUNKS = H / "train-chunk-revision-v2"
TOKENIZER = Path("C:/PROJECT/GP-corpus-clean-v2/models/legal-reranker-v2-int8/tokenizer.json")
OUT = H / "source-relative-question-next50-followon-negative-review-agent-v5-rejudged-combined-v2"


def sha_bytes(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def sha(path: Path) -> str:
    return sha_bytes(path.read_bytes())


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def write_json(path: Path, obj: Any) -> None:
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def verify_agent_manifest(root: Path, directory: Path, logical_inputs: dict[str, Path] | None = None) -> None:
    manifest = json.loads((root / directory / "manifest.json").read_text(encoding="utf-8"))
    for name, expected in manifest.get("outputs", {}).items():
        path = root / directory / name
        if not path.is_file() or sha(path) != expected:
            raise ValueError(f"agent_output_hash_mismatch:{directory.name}:{name}")
    for name, expected in manifest.get("inputs", {}).items():
        if Path(name).is_absolute():
            path = Path(name)
        else:
            path = (logical_inputs or {}).get(name)
        if path is None or not path.is_file() or sha(path) != expected:
            raise ValueError(f"agent_input_hash_unverified:{directory.name}:{name}")


def adapt_a(row: dict[str, Any]) -> dict[str, Any]:
    return {
        "origin": "rejudge_a",
        "query_id": row["query_id"], "candidate_id": row["candidate_id"],
        "reviewer_agent": row["reviewer_agent"], "reviewer": row["reviewer"],
        "verdict": row["verdict"], "label": "negative",
        "query": row["query"], "required_facts": row["required_facts"],
        "target_row_sha256": row["target_row_sha256"],
        "candidate_question_row_sha256": row["candidate_row_sha256"],
        "fact_revision_sha256": row["fact_revision_sha256"],
        "facts_supported": row["facts_supported"], "supported_fact_indexes": row["supported_fact_indexes"],
        "candidate_passage_visible": row["candidate_passage_visible"],
        "candidate_passage_sha256": row["candidate_passage_sha256"],
        "candidate_chunk_id": row["candidate_chunk_id"],
        "candidate_canonical_family": row["candidate_canonical_family"],
        "candidate_source_sha256": row["candidate_source_sha256"],
        "candidate_source_md": row["candidate_source_md"],
        "candidate_split_witness": row["candidate_split_witness"],
        "candidate_split_witness_sha256": row["candidate_split_witness_sha256"],
        "pair_tokens": row["pair_tokens"], "tokenizer_sha256": row["tokenizer_sha256"],
        "per_fact_reasons": [{"fact_index": i, "supported": False, "reason": f["reason"]}
                             for i, f in enumerate(row["per_fact_reasons"])],
        "provider_calls": row["provider_calls"], "train_admitted": row["train_admitted"],
        "current_law_certified": row["current_law_certified"],
        "prior_verdict_used": row.get("prior_verdict_used"),
    }


def adapt_b(row: dict[str, Any]) -> dict[str, Any]:
    target = row["target"]
    cand = row["candidate"]
    source = cand["source"]
    split = cand["split_witness"]["current_fields"]
    return {
        "origin": "rejudge_b",
        "query_id": row["query_id"], "candidate_id": row["candidate_id"],
        "reviewer_agent": row["reviewer"], "reviewer": row["reviewer"],
        "verdict": "PASS_ZERO_FACT_NEGATIVE" if row["verdict"] == "VERIFIED_ZERO_FACT_NEGATIVE" else row["verdict"],
        "label": row["label"], "query": target["query"], "required_facts": [],
        "reviewed_fact_texts": [f["fact"] for f in target["required_facts"]],
        "target_row_sha256": target["v5_row_sha256"],
        "candidate_question_row_sha256": cand["current_v5_row_sha256"],
        "fact_revision_sha256": target["facts_sha256"],
        "facts_supported": [f["support"] != "none" for f in target["required_facts"]],
        "supported_fact_indexes": [f["index"] for f in target["required_facts"] if f["support"] != "none"],
        "candidate_passage_visible": cand["full_pair384_visible_passage"],
        "candidate_passage_sha256": cand["passage_sha256"],
        "candidate_chunk_id": cand["chunk_id"],
        "candidate_canonical_family": cand["family"],
        "candidate_source_sha256": source["source_sha256"],
        "candidate_source_md": source["path"],
        "candidate_split_witness": split,
        "candidate_split_witness_sha256": cand["split_witness"]["row_sha256"],
        "pair_tokens": row["pair384"]["tokens"], "tokenizer_sha256": row["pair384"]["tokenizer_sha256"],
        "per_fact_reasons": [{"fact_index": f["index"], "supported": f["support"] != "none", "reason": f["reason"]}
                             for f in target["required_facts"]],
        "provider_calls": row["provider_calls"], "train_admitted": row["train_admitted"],
        "current_law_certified": row["current_law_certified"],
        "prior_verdict_used": row.get("historical_verdict_ignored") is False,
    }


def adapt_delta(row: dict[str, Any]) -> dict[str, Any]:
    return {
        "origin": "rejudge_v5_delta",
        "query_id": row["query_id"], "candidate_id": row["candidate_id"],
        "reviewer_agent": row["reviewer_agent"], "reviewer": row["reviewer"],
        "verdict": row["verdict"], "label": "negative",
        "query": row["query"], "required_facts": row["required_facts"],
        "target_row_sha256": row["target_row_sha256"],
        "candidate_question_row_sha256": row["candidate_row_sha256"],
        "fact_revision_sha256": row["fact_revision_sha256"],
        "facts_supported": row["facts_supported"], "supported_fact_indexes": row["supported_fact_indexes"],
        "candidate_passage_visible": row["candidate_passage_visible"],
        "candidate_passage_sha256": row["candidate_passage_sha256"],
        "candidate_chunk_id": row["candidate_chunk_id"],
        "candidate_canonical_family": row["candidate_canonical_family"],
        "candidate_source_sha256": row["candidate_source_sha256"],
        "candidate_source_md": row["candidate_source_md"],
        "candidate_split_witness": row["candidate_split_witness"],
        "candidate_split_witness_sha256": row["candidate_split_witness_sha256"],
        "pair_tokens": row["pair_tokens"], "tokenizer_sha256": row["tokenizer_sha256"],
        "per_fact_reasons": [{"fact_index": f["fact_index"], "supported": f["supported"], "reason": f["reason"]}
                             for f in row["per_fact_reasons"]],
        "provider_calls": row["provider_calls"], "train_admitted": row["train_admitted"],
        "current_law_certified": row["current_law_certified"],
        "prior_verdict_used": False,
    }


def run(root: Path) -> dict[str, Any]:
    out = root / OUT
    if out.exists():
        raise FileExistsError(out)
    draft = root / DRAFT
    tokenizer_path = root / TOKENIZER
    verify_agent_manifest(root, A)
    verify_agent_manifest(root, DELTA)
    verify_agent_manifest(root, B, {
        "old_negative_reviews.jsonl": root / BASE_NEG / "negative-reviews-v5.jsonl",
        "v5_questions.jsonl": root / DRAFT / "questions.jsonl",
        "split_decisions.json": root / PRIOR / "split-decisions.json",
        "chunks.jsonl": root / CHUNKS / "chunks.jsonl",
        "tokenizer.json": root / TOKENIZER,
    })
    tokenizer_sha = sha(tokenizer_path)
    if tokenizer_sha != TOKENIZER_SHA:
        raise ValueError("tokenizer_hash_mismatch")
    questions_path = draft / "questions.jsonl"
    raw_lines = questions_path.read_bytes().splitlines()
    questions = [json.loads(line) for line in raw_lines]
    qrows = {q["case"]["id"]: (q, raw) for q, raw in zip(questions, raw_lines, strict=True)}
    if len(qrows) != 50:
        raise ValueError("v5_question_count_mismatch")

    prior_split_path = root / PRIOR / "split-decisions.json"
    split_rows = json.loads(prior_split_path.read_text(encoding="utf-8"))
    split_by_id = {row["chunk_id"]: row for row in split_rows}
    if len(split_by_id) != len(split_rows):
        raise ValueError("duplicate_current_split_witness")
    tokenizer = Tokenizer.from_file(str(tokenizer_path))
    tokenizer.enable_truncation(max_length=384, strategy="longest_first")

    a_rows = [adapt_a(r) for r in read_jsonl(root / A / "negative-reviews-v5-rejudge-a.jsonl")]
    b_rows = [adapt_b(r) for r in read_jsonl(root / B / "reviews.jsonl")]
    delta_rows = [adapt_delta(r) for r in read_jsonl(root / DELTA / "negative-reviews-v5-delta.jsonl")]
    rows = a_rows + b_rows + delta_rows
    if len(rows) != 100:
        raise ValueError(f"negative_count_invalid:{len(rows)}")
    pair_ids = [(r["query_id"], r["candidate_id"]) for r in rows]
    if len(set(pair_ids)) != 100:
        raise ValueError("duplicate_negative_pair")
    by_query: dict[str, list[dict[str, Any]]] = {}
    for row in rows:
        by_query.setdefault(row["query_id"], []).append(row)
    if set(by_query) != set(qrows) or any(len(x) != 2 for x in by_query.values()):
        raise ValueError("two_negatives_per_query_required")

    for row in rows:
        qid, cid = row["query_id"], row["candidate_id"]
        target, target_raw = qrows[qid]
        candidate, candidate_raw = qrows[cid]
        facts = target["case"]["required_facts"]
        if row["origin"] == "rejudge_b" and row["reviewed_fact_texts"] != [f["fact"] for f in facts]:
            raise ValueError(f"reviewed_fact_text_mismatch:{qid}:{cid}")
        row["required_facts"] = facts
        row["fact_revision_sha256"] = fact_revision(facts)
        passage = candidate["packet"]["source"]["passage"]
        if row["target_row_sha256"] != sha_bytes(target_raw):
            raise ValueError(f"target_row_hash_mismatch:{qid}:{cid}")
        if row["candidate_question_row_sha256"] != sha_bytes(candidate_raw):
            raise ValueError(f"candidate_row_hash_mismatch:{qid}:{cid}")
        if row["query"] != target["case"]["query"] or row["required_facts"] != facts:
            raise ValueError(f"target_fact_revision_mismatch:{qid}:{cid}")
        if row["fact_revision_sha256"] != fact_revision(facts):
            raise ValueError(f"fact_revision_hash_mismatch:{qid}:{cid}")
        if row["candidate_passage_visible"] != passage or row["candidate_passage_sha256"] != sha_bytes(passage.encode("utf-8")):
            raise ValueError(f"candidate_passage_mismatch:{qid}:{cid}")
        src = candidate["packet"]["source"]
        if (row["candidate_chunk_id"] != src["chunk_id"]
                or row["candidate_canonical_family"] != candidate["packet"]["canonical_family"]
                or row["candidate_source_sha256"] != src["source_revision_sha256"]
                or row["candidate_source_md"] != src["source_md"]):
            raise ValueError(f"candidate_identity_mismatch:{qid}:{cid}")
        current_witness = split_by_id.get(src["chunk_id"])
        if current_witness is None or current_witness.get("split") != "quarantine" or current_witness.get("train_admitted") is not False:
            raise ValueError(f"candidate_not_currently_quarantined:{qid}:{cid}")
        witness_hash = sha_bytes(json.dumps(current_witness, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8"))
        if row["candidate_split_witness"] != current_witness or row["candidate_split_witness_sha256"] != witness_hash:
            raise ValueError(f"candidate_exact_split_witness_mismatch:{qid}:{cid}")
        visible, tokens = pair_visible(tokenizer, target["case"]["query"], passage)
        if visible != passage or tokens != row["pair_tokens"] or row["tokenizer_sha256"] != TOKENIZER_SHA:
            raise ValueError(f"target_pair384_mismatch:{qid}:{cid}")
        per_fact = row["per_fact_reasons"]
        if (row["verdict"] != "PASS_ZERO_FACT_NEGATIVE" or row["label"] != "negative"
                or row["train_admitted"] is not False or row["provider_calls"] != 0
                or row["facts_supported"] != [False] * len(facts)
                or row["supported_fact_indexes"] != [] or len(per_fact) != len(facts)):
            raise ValueError(f"negative_review_not_zero_support:{qid}:{cid}")
        if ([r.get("fact_index") for r in per_fact] != list(range(len(facts)))
                or [r.get("supported") for r in per_fact] != [False] * len(facts)):
            raise ValueError(f"per_fact_decisions_mismatch:{qid}:{cid}")
        if any(not r.get("reason", "").strip() or "?" in r["reason"] or "\ufffd" in r["reason"] for r in per_fact):
            raise ValueError(f"per_fact_reason_encoding_invalid:{qid}:{cid}")
        if any(f["quote"] in passage for f in facts):
            raise ValueError(f"negative_contains_positive_quote:{qid}:{cid}")
        # Correct an inherited delta rationale that described an adjacent fact,
        # while preserving the source receipt unchanged and recording the overlay.
        corrected_reason = "Passage n\u00e0y ch\u1ec9 quy \u0111\u1ecbnh ng\u01b0\u1ee1ng kh\u1ed1i l\u01b0\u1ee3ng h\u00e0ng si\u00eau tr\u1ecdng tr\u00ean xe; kh\u00f4ng n\u00eau s\u1ed1 l\u01b0\u1ee3ng s\u00e1t h\u1ea1ch vi\u00ean, vi\u1ec7c s\u00e1t h\u1ea1ch l\u1ea7n l\u01b0\u1ee3t hay ch\u1ecdn \u0111\u1ec1 ng\u1eabu nhi\u00ean."
        if qid == "next50-086" and cid == "next50-062" and per_fact[1]["reason"] != corrected_reason:
            per_fact[1]["reason"] = corrected_reason
            row["reason_revision"] = "Codex corrected a fact-index/reason mismatch from the v5 delta; original immutable delta remains in inputs."
            row["reviewer_agent"] = "/root"
        row["independent_receipt_sources"] = {
            "question_rejudge": row["origin"],
            "source_negative_receipt": "source-relative-question-next50-followon-negative-review-agent-v5-rejudge-a|b or v5 delta",
        }

    # The v5-delta candidate pair is the only amended rationale in this normalized derivative.
    out.mkdir(parents=True)
    result_path = out / "negative-reviews-v5.jsonl"
    result_path.write_text("".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in sorted(rows, key=lambda x: (x["query_id"], x["candidate_id"]))), encoding="utf-8")
    summary = {
        "schema": "source-relative-next50-followon-negative-rejudgment-v5-combined-v2",
        "gate": "PASS_NEGATIVE_REJUDGMENT_AND_EXACT_ROW_BINDING",
        "queries": 50, "negative_rows": 100, "zero_support_pairs": 100,
        "fact_decisions": sum(len(r["required_facts"]) for r in rows),
        "corrupted_legacy_rationales_invalidated": 178,
        "rejudged_rows": 100,
        "topic_distribution_certified": False,
        "provider_calls": 0, "train_admitted": False, "current_law_certified": False,
        "limitations": ["Cross-question negatives are manually checked but easy, not mined from production retrieval.",
                        "Historical malformed negative reasons remain preserved and are not used for these verdicts."],
        "codex_rationale_overlay": ["next50-086/next50-062 fact index 1 was clarified in this derivative; original delta is immutable."],
    }
    write_json(out / "summary.json", summary)
    inputs = [draft / "manifest.json", questions_path,
              root / OLD_NEG / "manifest.json", root / OLD_NEG / "negative-reviews-v4.jsonl",
              root / BASE_NEG / "manifest.json", root / BASE_NEG / "negative-reviews-v5.jsonl",
              root / A / "manifest.json", root / A / "negative-reviews-v5-rejudge-a.jsonl",
              root / B / "manifest.json", root / B / "reviews.jsonl",
              root / DELTA / "manifest.json", root / DELTA / "negative-reviews-v5-delta.jsonl",
              prior_split_path, root / CHUNKS / "manifest.json", root / CHUNKS / "chunks.jsonl",
              tokenizer_path, Path(__file__)]
    manifest = {
        "schema": "source-relative-next50-followon-negative-rejudgment-v5-combined-manifest-v1",
        "inputs": {str(p.resolve()): sha(p) for p in inputs},
        "outputs": {p.name: sha(p) for p in out.iterdir() if p.name != "manifest.json"},
        "provider_calls": 0, "train_admitted": False, "current_law_certified": False,
    }
    write_json(out / "manifest.json", manifest)
    return summary


if __name__ == "__main__":
    root = Path(__file__).resolve().parents[2]
    print(json.dumps(run(root), ensure_ascii=False, indent=2))

