from __future__ import annotations

import hashlib
import json
from collections import Counter
from pathlib import Path

from tokenizers import Tokenizer

from tools.data.question_pool_admission_guard import load_source_gate

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
SHORTLIST = HERE / "candidate-shortlist.jsonl"
DECISIONS = HERE / "codex-decisions-v2.jsonl"
ELIGIBLE = ROOT / "reports/question-pool-source-coverage-risk-closure-v1/dataset-source-eligible138.jsonl"
TOKENIZER_PATH = Path(r"C:\PROJECT\GP-corpus-clean-v2\models\legal-reranker-v2-int8\tokenizer.json")
MANIFEST = HERE / "manifest-v57.json"
SUMMARY = HERE / "summary-v57.json"


def sha_bytes(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def sha_text(value: str) -> str:
    return sha_bytes(value.encode("utf-8"))


def read_jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def capture(tokenizer: Tokenizer, query: str, passage: str) -> dict:
    tokenizer.no_padding()
    tokenizer.enable_truncation(max_length=384)
    encoded = tokenizer.encode(query, passage)
    ends = {
        seq: max((end for got, (_, end) in zip(encoded.sequence_ids, encoded.offsets) if got == seq), default=0)
        for seq in (0, 1)
    }
    return {
        "pair_tokens": len(encoded.ids),
        "query_visible_end": ends[0],
        "passage_visible_end": ends[1],
        "query_visible": query[: ends[0]],
        "candidate_passage_visible": passage[: ends[1]],
        "pair_token_ids": list(encoded.ids),
        "sequence_ids": list(encoded.sequence_ids),
        "offsets": [list(value) for value in encoded.offsets],
    }


def main() -> None:
    shortlist = read_jsonl(SHORTLIST)
    decisions = read_jsonl(DECISIONS)
    eligible = {row["id"]: row for row in read_jsonl(ELIGIBLE)}
    short_by_id = {row["question_id"]: row for row in shortlist}
    tokenizer = Tokenizer.from_file(str(TOKENIZER_PATH))
    tokenizer_hash = sha_bytes(TOKENIZER_PATH.read_bytes())
    gate = load_source_gate(ROOT)

    by_question: Counter[str] = Counter()
    for decision in decisions:
        qid = decision["question_id"]
        assert qid in short_by_id and qid in eligible, f"unknown_question:{qid}"
        q = short_by_id[qid]
        admitted_row = eligible[qid]
        assert decision["question_row_sha256"] == q["row_sha256"]
        assert decision["source_eligible_row_sha256"] == admitted_row["row_sha256"]
        assert decision["fact_revision_sha256"] == admitted_row["fact_revision_sha256"]
        assert decision["query"] == q["query"] and decision["required_facts"]
        matches = [c for c in q["candidates"] if c["chunk_id"] == decision["chunk_id"]]
        assert len(matches) == 1, f"candidate_not_exactly_bound:{qid}:{decision['chunk_id']}"
        c = matches[0]
        for field, key in (("candidate_body_sha256", "body_sha256"), ("canonical_family", "canonical_family"),
                           ("source_group_id", "source_group_id"), ("source_revision_sha256", "source_revision_sha256"),
                           ("source_md", "source_md"), ("page_start", "page_start"), ("page_end", "page_end"),
                           ("source_decision_sha256", "decision_sha256")):
            assert decision[field] == c[key], f"source_field_mismatch:{qid}:{field}"
        assert c["train_admitted"] is True and c["split"] == "train"
        assert gate.chunks.get(c["chunk_id"], {}).get("train_admitted") is True
        assert c["canonical_family"] != q["canonical_family"]
        capture_result = capture(tokenizer, q["query"], c["text"])
        assert capture_result["pair_tokens"] == decision["pair_tokens"] <= 384
        assert capture_result["query_visible_end"] == len(q["query"]) and decision["query_complete"] is True
        assert capture_result["passage_visible_end"] == decision["passage_visible_end"]
        assert capture_result["candidate_passage_visible"] == decision["candidate_passage_visible"]
        assert decision["query_visible_sha256"] == sha_text(capture_result["query_visible"])
        assert decision["candidate_visible_sha256"] == sha_text(capture_result["candidate_passage_visible"])
        assert decision["candidate_visible_chars"] == len(capture_result["candidate_passage_visible"])
        assert decision["tokenizer_sha256"] == tokenizer_hash
        assert decision["label"] == "negative" and decision["support"] == "none"
        assert decision["supported_fact_indices"] == [] and decision["evidence_quotes"] == []
        assert decision["uncertain"] is False and decision["needs_external_context"] is False
        assert decision["reviewer"] == "Codex /root" and decision["provider_calls"] == 0
        assert decision["train_admitted"] is False
        assert "?" not in decision["reason"] and len(decision["reason"]) >= 60
        by_question[qid] += 1

    assert len(decisions) == 96
    assert len(by_question) == 48
    assert set(by_question.values()) == {2}
    assert len({(d["question_id"], d["chunk_id"]) for d in decisions}) == len(decisions)

    inputs = {
        "shortlist": {"path": str(SHORTLIST.relative_to(ROOT)), "sha256": sha_bytes(SHORTLIST.read_bytes())},
        "source_eligible_rows": {"path": str(ELIGIBLE.relative_to(ROOT)), "sha256": sha_bytes(ELIGIBLE.read_bytes())},
        "tokenizer": {"path": str(TOKENIZER_PATH), "sha256": tokenizer_hash},
    }
    manifest = {
        "revision": "codex-negative-remine-v57",
        "provider_calls": 0,
        "train_admitted": False,
        "semantic_reviewer": "Codex /root",
        "decisions": len(decisions),
        "questions": len(by_question),
        "inputs": inputs,
        "outputs": {DECISIONS.name: sha_bytes(DECISIONS.read_bytes())},
    }
    summary = {
        "status": "PASS_SOURCE_TOKEN_PROVENANCE_ONLY_SEMANTIC_REVIEW_BY_CODEX",
        "questions_with_two_codex_negative_decisions": len(by_question),
        "codex_negative_decisions": len(decisions),
        "runtime_pair_max_tokens": max(d["pair_tokens"] for d in decisions),
        "all_queries_fully_visible": True,
        "all_candidates_exact_current_admitted_sources": True,
        "train_admitted": False,
        "controller_updated": False,
        "warning": "PASS confirms exact source, source admission and tokenizer visibility. It does not independently prove semantic correctness, dataset readiness, split closure, or TRAIN admission.",
    }
    MANIFEST.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    SUMMARY.write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"PASS v57: {len(decisions)} exact Codex decisions across {len(by_question)} questions; pair<=384; no TRAIN admission.")


if __name__ == "__main__":
    main()
