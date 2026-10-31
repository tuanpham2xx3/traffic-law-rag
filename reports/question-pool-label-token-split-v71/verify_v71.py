from __future__ import annotations

import hashlib
import json
import re
import unicodedata
from pathlib import Path

from tokenizers import Tokenizer

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def rows(path: Path) -> list[dict]:
    return [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines() if x.strip()]


def words(value: str) -> list[str]:
    value = unicodedata.normalize("NFD", value.casefold())
    value = "".join(ch for ch in value if unicodedata.category(ch) != "Mn")
    return re.findall(r"[a-z0-9]+", value)


def main() -> None:
    manifest = json.loads((HERE / "manifest-v71.json").read_text(encoding="utf-8"))
    for path, expected in manifest["inputs"].items():
        p = Path(path)
        assert p.is_file() and sha(p) == expected, f"input_hash:{path}"
    for name, expected in manifest["outputs"].items():
        p = HERE / name
        assert p.is_file() and sha(p) == expected, f"output_hash:{name}"
    assert manifest["provider_calls"] == 0
    assert manifest["source_approval_gate_pass"] is False
    assert manifest["controller_admission"] is False and manifest["train_admitted"] is False

    package = rows(ROOT / "reports/question-pool-independent-negative-remine-v1/negative-package-v67.jsonl")
    matches = {(r["question_id"], r["role"], r.get("candidate_id")): r for r in rows(ROOT / "reports/question-pool-independent-negative-remine-v1/pdf-passage-matches-v1.jsonl")}
    quote_rows = rows(ROOT / "reports/question-pool-independent-negative-remine-v1/positive-required-facts-pdf-audit-v1.jsonl")
    quotes_by_q: dict[str, list[str]] = {}
    for row in quote_rows:
        quotes_by_q.setdefault(row["question_id"], []).append(row["quote"])
    reviewed = rows(HERE / "codex-negative-rejudgments-v71.jsonl")
    pair_audit = rows(HERE / "pair-token-audit-v71.jsonl")
    review_by_key = {(r["question_id"], r["candidate_id"]): r for r in reviewed}
    assert len(package) == 66 and len(reviewed) == 75 and len(review_by_key) == 75
    expected_keys = set()
    for question in package:
        qid = question["question_id"]
        positive = question["positive"]
        for candidate in question["negatives"]:
            if "9router" in candidate.get("reviewer", "").casefold():
                expected_keys.add((qid, candidate["candidate_id"]))
                row = review_by_key[(qid, candidate["candidate_id"])]
                source = matches[(qid, "negative", candidate["candidate_id"])]
                assert row["query_sha256"] == positive["query_sha256"] == candidate["query_sha256"]
                assert row["required_facts"] == positive["required_facts"]
                assert row["fact_revision_sha256"] == candidate["fact_revision_sha256"]
                assert row["passage_sha256"] == candidate["visible_sha"]
                assert hashlib.sha256(row["passage"].encode("utf-8")).hexdigest() == candidate["visible_sha"]
                assert row["source_pdf"] == source["source_pdf"] and row["source_pdf_sha256"] == source["source_pdf_sha256"]
                assert row["pdf_pages_checked"] == source["pdf_pages_checked"]
                assert row["prior_reviewer"] == candidate["reviewer"]
                assert row["reviewer"] == "Codex /root" and row["provider_calls"] == 0
                assert row["verdict"] == "negative" and row["support"] == "none"
                assert row["supported_fact_indices"] == [] and row["uncertain"] is False and row["needs_external_context"] is False
                assert row["source_approval"] is False and row["controller_admission"] is False and row["train_admitted"] is False
                for quote in quotes_by_q.get(qid, []):
                    normalized = " ".join(words(quote))
                    assert len(words(quote)) < 4 or normalized not in " ".join(words(candidate["passage"])), f"own_fact_quote_in_negative:{qid}:{candidate['candidate_id']}"
    assert set(review_by_key) == expected_keys

    tokenizer_path = Path(r"C:\PROJECT\GP-corpus-clean-v2\models\legal-reranker-v2-int8\tokenizer.json")
    assert sha(tokenizer_path) == manifest["inputs"][str(tokenizer_path.resolve())]
    tokenizer = Tokenizer.from_file(str(tokenizer_path))
    tokenizer.no_padding()
    tokenizer.no_truncation()
    assert len(pair_audit) == 198
    qmap = {r["question_id"]: r["positive"]["query"] for r in package}
    itemmap = {}
    for question in package:
        itemmap[(question["question_id"], "positive", None)] = question["positive"]["positive_passage"]
        for candidate in question["negatives"]:
            itemmap[(question["question_id"], "negative", candidate["candidate_id"])] = candidate["passage"]
    for audit in pair_audit:
        key = (audit["question_id"], audit["role"], audit.get("candidate_id"))
        passage = itemmap[key]
        computed = len(tokenizer.encode(qmap[audit["question_id"]], passage).ids)
        assert computed == audit["recomputed_pair_tokens"] == audit["recorded_pair_tokens"]
        assert audit["within_384"] is (computed <= 384)
        assert computed <= 384
        assert audit["tokenizer_sha256"] == sha(tokenizer_path)

    summary = json.loads((HERE / "summary-v71.json").read_text(encoding="utf-8"))
    assert summary["negative_pairs_rejudged"] == 75 and summary["negative_verdict_changes"] == 0
    assert summary["own_required_quote_exact_hits_in_negative"] == 0
    assert summary["pair_token_audit_rows"] == 198 and summary["pair_token_mismatches"] == 0
    assert summary["pair_tokens_over_384"] == 0 and summary["maximum_pair_tokens"] == 331
    assert summary["controller_before"] == summary["controller_after"] == 595
    assert summary["source_approval_gate_pass"] is False and summary["train_admitted"] is False
    print("PASS V71: 75 prior-provider negative pairs independently rejudged by Codex; no own required-quote overlap; 198/198 pair token counts reproduce under the pinned tokenizer and stay <=384. Source approval/controller/TRAIN remain unchanged.")


if __name__ == "__main__":
    main()
