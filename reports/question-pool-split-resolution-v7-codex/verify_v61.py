from __future__ import annotations

import hashlib
import json
from collections import Counter, defaultdict
from pathlib import Path

from tokenizers import Tokenizer

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
V56 = ROOT / "reports/question-pool-negative-remine-v56-codex"
V60 = HERE / "negative-shortlist-v60.jsonl"
TOKENIZER_PATH = Path(r"C:\PROJECT\GP-corpus-clean-v2\models\legal-reranker-v2-int8\tokenizer.json")


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def sha_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def j(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def jl(path: Path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def main():
    manifest = j(HERE / "manifest-v61.json")
    for raw, expected in manifest["inputs"].items():
        p = Path(raw)
        if not p.is_absolute():
            p = ROOT / p
        assert p.is_file() and sha(p) == expected, f"input pin mismatch: {p}"
    for name, expected in manifest["outputs"].items():
        p = HERE / name
        assert p.is_file() and sha(p) == expected, f"output pin mismatch: {p}"

    v56 = j(V56 / "manifest.json")
    candidate_map = {}
    for row in jl(V56 / "candidate-shortlist.jsonl"):
        for c in row["candidates"]:
            candidate_map[c["chunk_id"]] = c
    assert len(candidate_map) == 275
    questions = {r["question_id"]: r for r in jl(V60)}
    decisions = jl(HERE / "codex-negative-decisions-v61.jsonl")
    assert len(decisions) == 22
    per_q = defaultdict(list)
    tokenizer = Tokenizer.from_file(str(TOKENIZER_PATH))
    tokenizer.no_padding()
    tokenizer.enable_truncation(max_length=384)
    tokenizer_hash = sha(TOKENIZER_PATH)
    for d in decisions:
        q = questions[d["question_id"]]
        c = candidate_map[d["chunk_id"]]
        assert d["candidate_id"] not in {x["candidate_id"] for x in per_q[d["question_id"]]}
        assert c["train_admitted"] is True and c["split"] == "train"
        assert c["canonical_family"] == d["candidate_canonical_family"]
        assert c["source_group_id"] == d["candidate_source_group_id"]
        assert c["body_sha256"] == d["candidate_body_sha256"]
        assert c["source_revision_sha256"] == d["source_revision_sha256"]
        assert c["source_md"] == d["source_md"]
        assert c["page_start"] == d["page_start"] and c["page_end"] == d["page_end"]
        assert c["decision_sha256"] == d["source_decision_sha256"]
        assert d["query"] == q["query"] and d["required_facts"] == q["required_facts"]
        assert d["candidate_canonical_family"] != d["canonical_family"]
        assert d["candidate_canonical_family"].split("::", 1)[0] != d["canonical_family"].split("::", 1)[0]
        assert d["label"] == "negative" and d["support"] == "none"
        assert d["supported_fact_indices"] == [] and d["uncertain"] is False and d["needs_external_context"] is False
        assert d["evidence_quotes"] == [] and d["reviewer"] == "Codex /root" and d["provider_calls"] == 0
        assert d["train_admitted"] is False and d["tokenizer_sha256"] == tokenizer_hash
        assert sha_text(d["query"]) == d["query_sha256"]
        encoded = tokenizer.encode(d["query"], c["text"])
        assert len(encoded.ids) == d["pair_tokens"] <= 384
        assert d["query_complete"] is True
        assert list(encoded.ids) == d["pair_token_ids"]
        assert list(encoded.sequence_ids) == d["sequence_ids"]
        assert [list(x) for x in encoded.offsets] == d["offsets"]
        assert d["candidate_passage_visible"] == d["query"][:0] + c["text"][:d["passage_visible_end"]]
        assert sha_text(d["candidate_passage_visible"]) == d["candidate_visible_sha256"]
        assert sha_text(d["query"]) == d["query_visible_sha256"]
        per_q[d["question_id"]].append(d)
    assert set(per_q) == set(questions) and all(len(v) == 2 for v in per_q.values())
    duplicates = jl(HERE / "duplicate-dispositions-v60.jsonl")
    assert len(duplicates) == 4 and all(d["train_admitted"] is False for d in duplicates)
    summary = j(HERE / "summary-v61.json")
    assert summary["decision_count"] == 22 and summary["pair384_count"] == 22
    print("PASS V61: 22 Codex negative decisions / 11 questions; exact current admitted candidates, pair384 and query visibility pass; 4 duplicates excluded; no TRAIN admission.")


if __name__ == "__main__":
    main()
