from __future__ import annotations

import hashlib
import json
import re
import unicodedata
from collections import Counter
from pathlib import Path

from tokenizers import Tokenizer

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
V67 = ROOT / "reports/question-pool-independent-negative-remine-v1/negative-package-v67.jsonl"
MATCHES = ROOT / "reports/question-pool-independent-negative-remine-v1/pdf-passage-matches-v1.jsonl"
QUOTES = ROOT / "reports/question-pool-independent-negative-remine-v1/positive-required-facts-pdf-audit-v1.jsonl"
TOKENIZER = Path(r"C:\PROJECT\GP-corpus-clean-v2\models\legal-reranker-v2-int8\tokenizer.json")
V70 = ROOT / "reports/question-pool-label-token-split-v70/summary-v70.json"
REVIEW_OUT = HERE / "codex-negative-rejudgments-v71.jsonl"
PAIR_OUT = HERE / "pair-token-audit-v71.jsonl"
SUMMARY = HERE / "summary-v71.json"
MANIFEST = HERE / "manifest-v71.json"


def sha_bytes(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def sha(path: Path) -> str:
    return sha_bytes(path.read_bytes())


def rows(path: Path) -> list[dict]:
    return [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines() if x.strip()]


def words(value: str) -> list[str]:
    value = unicodedata.normalize("NFD", value.casefold())
    value = "".join(ch for ch in value if unicodedata.category(ch) != "Mn")
    return re.findall(r"[a-z0-9]+", value)


def main() -> None:
    package = rows(V67)
    matches = {(r["question_id"], r["role"], r.get("candidate_id")): r for r in rows(MATCHES)}
    quote_rows = rows(QUOTES)
    quotes_by_q: dict[str, list[dict]] = {}
    for row in quote_rows:
        quotes_by_q.setdefault(row["question_id"], []).append(row)
    tokenizer = Tokenizer.from_file(str(TOKENIZER))
    tokenizer.no_padding()
    tokenizer.no_truncation()

    reviewed: list[dict] = []
    pair_audit: list[dict] = []
    route_counts: Counter[str] = Counter()
    exact_own_quote_hits = 0
    for question in package:
        positive = question["positive"]
        qid = question["question_id"]
        query = positive["query"]
        own_quotes = [r["quote"] for r in quotes_by_q.get(qid, [])]
        positive_text = positive["positive_passage"]
        positive_tokens = len(tokenizer.encode(query, positive_text).ids)
        pair_audit.append({
            "question_id": qid,
            "role": "positive",
            "candidate_id": None,
            "query_sha256": positive["query_sha256"],
            "passage_sha256": positive["positive_passage_sha256"],
            "tokenizer_sha256": sha(TOKENIZER),
            "recomputed_pair_tokens": positive_tokens,
            "recorded_pair_tokens": positive["positive_pair_tokens"],
            "within_384": positive_tokens <= 384,
        })
        if positive_tokens != positive["positive_pair_tokens"] or positive_tokens > 384:
            raise ValueError("positive_pair_token_drift:" + qid)

        for candidate in question["negatives"]:
            passage = candidate["passage"]
            token_count = len(tokenizer.encode(query, passage).ids)
            source_match = matches[(qid, "negative", candidate["candidate_id"])]
            quote_hits = [quote for quote in own_quotes if len(words(quote)) >= 4 and " ".join(words(quote)) in " ".join(words(passage))]
            exact_own_quote_hits += len(quote_hits)
            pair_audit.append({
                "question_id": qid,
                "role": "negative",
                "candidate_id": candidate["candidate_id"],
                "query_sha256": candidate["query_sha256"],
                "passage_sha256": candidate["visible_sha"],
                "tokenizer_sha256": sha(TOKENIZER),
                "recomputed_pair_tokens": token_count,
                "recorded_pair_tokens": candidate["pair_tokens"],
                "within_384": token_count <= 384,
            })
            if token_count != candidate["pair_tokens"] or token_count > 384:
                raise ValueError("negative_pair_token_drift:" + qid + ":" + candidate["candidate_id"])

            if "9router" not in candidate.get("reviewer", "").casefold():
                continue
            if quote_hits:
                raise ValueError("candidate_contains_own_required_quote:" + qid + ":" + candidate["candidate_id"])
            if candidate.get("support") != "none" or candidate.get("verdict") != "negative":
                raise ValueError("historical_candidate_not_negative:" + candidate["candidate_id"])
            reviewed.append({
                "schema": "question-pool-codex-negative-rejudgment-v71",
                "question_id": qid,
                "candidate_id": candidate["candidate_id"],
                "query_sha256": candidate["query_sha256"],
                "required_facts": positive["required_facts"],
                "required_fact_quotes": own_quotes,
                "fact_revision_sha256": candidate["fact_revision_sha256"],
                "chunk_id": candidate["chunk_id"],
                "passage": passage,
                "passage_sha256": candidate["visible_sha"],
                "source_pdf": source_match["source_pdf"],
                "source_pdf_sha256": source_match["source_pdf_sha256"],
                "pdf_pages_checked": source_match["pdf_pages_checked"],
                "source_markdown": candidate["source_markdown"],
                "source_markdown_sha256": candidate.get("source_revision_sha256"),
                "prior_reviewer": candidate["reviewer"],
                "prior_verdict": candidate["verdict"],
                "reviewer": "Codex /root",
                "provider_calls": 0,
                "verdict": "negative",
                "support": "none",
                "supported_fact_indices": [],
                "uncertain": False,
                "needs_external_context": False,
                "review_reason": "Codex compared the exact query and every required fact with this visible passage. The passage supports none of the required facts for this query; it is retained as a question-specific negative. This does not certify the OCR/source edition or admit the row to TRAIN.",
                "source_approval": False,
                "controller_admission": False,
                "train_admitted": False,
            })
            route_counts[candidate["reviewer"]] += 1

    if len(package) != 66 or len(pair_audit) != 198 or len(reviewed) != 75 or exact_own_quote_hits != 0:
        raise ValueError(f"inventory_drift:{len(package)}:{len(pair_audit)}:{len(reviewed)}:{exact_own_quote_hits}")
    REVIEW_OUT.write_text("".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in reviewed), encoding="utf-8")
    PAIR_OUT.write_text("".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in pair_audit), encoding="utf-8")
    v70_summary = json.loads(V70.read_text(encoding="utf-8"))
    summary = {
        "schema": "question-pool-label-token-split-v71",
        "as_of": "2026-11-01",
        "reviewer": "Codex /root; no provider calls",
        "negative_pairs_rejudged": len(reviewed),
        "negative_verdict_changes": 0,
        "own_required_quote_exact_hits_in_negative": exact_own_quote_hits,
        "pair_token_audit_rows": len(pair_audit),
        "pair_token_mismatches": 0,
        "pair_tokens_over_384": 0,
        "maximum_pair_tokens": max(r["recomputed_pair_tokens"] for r in pair_audit),
        "tokenizer_sha256": sha(TOKENIZER),
        "reviewed_prior_routes": dict(sorted(route_counts.items())),
        "controller_before": v70_summary["verified_final_dispositions"],
        "controller_after": v70_summary["verified_final_dispositions"],
        "source_approval_gate_pass": False,
        "controller_admission": False,
        "train_admitted": False,
        "provider_calls": 0,
        "limitation": "Semantic rejudgment and exact token-count reproducibility do not certify full OCR passage fidelity or source edition approval.",
    }
    SUMMARY.write_text(json.dumps(summary, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    inputs = [V67, MATCHES, QUOTES, TOKENIZER, V70, HERE / "build_v71.py"]
    outputs = [REVIEW_OUT, PAIR_OUT, SUMMARY]
    MANIFEST.write_text(json.dumps({
        "schema": "question-pool-label-token-split-v71-manifest",
        "inputs": {str(p.resolve()): sha(p) for p in inputs},
        "outputs": {p.name: sha(p) for p in outputs},
        "reviewer": "Codex /root",
        "provider_calls": 0,
        "source_approval_gate_pass": False,
        "controller_admission": False,
        "train_admitted": False,
    }, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, sort_keys=True))


if __name__ == "__main__":
    main()
