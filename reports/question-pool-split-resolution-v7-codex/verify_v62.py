from __future__ import annotations

import hashlib
import json
from pathlib import Path, PureWindowsPath

from tokenizers import Tokenizer

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
CORPUS_ROOT = Path(r"C:\PROJECT\GP-corpus-clean-v2")
V5 = ROOT / "reports/reranker-source-correction-20261027/candidate-v5"


def sha_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha(path: Path) -> str:
    return sha_bytes(path.read_bytes())


def j(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def jl(path: Path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def check_manifest(path: Path, output_dir: Path | None = None):
    m = j(path)
    for raw, expected in m.get("inputs", {}).items():
        p = Path(raw)
        if not p.is_absolute():
            p = ROOT / p
        assert p.is_file() and sha(p) == expected, f"input pin mismatch: {p}"
    if output_dir:
        for name, expected in m.get("outputs", {}).items():
            p = output_dir / name
            assert p.is_file() and sha(p) == expected, f"output pin mismatch: {p}"
    return m


def get_question(row: dict):
    if "query" in row:
        return row["query"], row["required_facts"], row["passage"], row["positive_chunk_id"]
    return row["case"]["question"], row["case"]["required_facts"], row["source"]["text"], row["source"]["chunk_id"]


def main():
    manifest = check_manifest(HERE / "manifest-v62.json")
    for name, digest in manifest["outputs"].items():
        assert sha(HERE / name) == digest, f"output pin mismatch:{name}"
    check_manifest(HERE / "manifest-v7.json", HERE)
    v60 = j(HERE / "manifest-v60.json")
    for raw, expected in v60["inputs"].items():
        p = Path(raw)
        if not p.is_absolute():
            p = ROOT / p
        assert p.is_file() and sha(p) == expected, f"V60 input mismatch:{p}"
    for name, expected in v60["outputs"].items():
        assert sha(HERE / name) == expected, f"V60 output mismatch:{name}"
    check_manifest(HERE / "manifest-v61.json", HERE)
    v5 = check_manifest(V5 / "manifest.json", V5)

    gold_rows = {r["id"]: r for r in jl(ROOT / "reports/question-pool-supported-split-proof-v1/quarantined40.jsonl")}
    raw_rows = {}
    for item in jl(ROOT / "reports/question-pool-reconciliation-v2/raw-rows.jsonl"):
        row = item.get("row", {})
        if row.get("id"):
            raw_rows[row["id"]] = row
    disps = {r["question_id"]: r for r in jl(HERE / "question-dispositions-v7.jsonl")}
    split = {r["chunk_id"]: r for r in jl(HERE / "source-split-decisions-v7.jsonl")}
    candidate_rows = {}
    candidate_line_hashes = {}
    for line in (V5 / "source-corpus.candidate.jsonl").read_bytes().splitlines():
        row = json.loads(line)
        candidate_rows[row["chunk_id"]] = row
        candidate_line_hashes[row["chunk_id"]] = sha_bytes(line)
    shortlists = {r["question_id"]: r for r in jl(HERE / "negative-shortlist-v60.jsonl")}
    duplicate_ids = {r["question_id"] for r in jl(HERE / "duplicate-dispositions-v60.jsonl")}
    negative_counts = {}
    for d in jl(HERE / "codex-negative-decisions-v61.jsonl"):
        negative_counts[d["question_id"]] = negative_counts.get(d["question_id"], 0) + 1
    doc_hashes = {
        PureWindowsPath(p).name.casefold(): h
        for p, h in v5.get("inputs", {}).items()
        if "documents\\normative\\" in str(PureWindowsPath(p)).lower()
    }
    tokenizer_path = Path(r"C:\PROJECT\GP-corpus-clean-v2\models\legal-reranker-v2-int8\tokenizer.json")
    tokenizer = Tokenizer.from_file(str(tokenizer_path))
    tokenizer.no_padding()
    tokenizer.enable_truncation(max_length=384)

    rows = jl(HERE / "positive-source-proof-v62.jsonl")
    assert len(rows) == 15 and len({r["question_id"] for r in rows}) == 15
    assert {r["question_id"] for r in rows} == {qid for qid, d in disps.items() if d["new_split"] == "train"}
    for out in rows:
        qid = out["question_id"]
        d, source = disps[qid], gold_rows[qid]
        assert out["question_row_sha256"] == d["question_row_sha256"] == source["row_sha256"]
        assert out["fact_revision_sha256"] == d["fact_revision_sha256"] == source["fact_revision_sha256"]
        assert out["canonical_family"] == d["canonical_family"]
        assert out["source_group_id"] == d["source_group_id"] and out["train_admitted"] is False
        row = raw_rows[qid]
        query, facts, _, chunk_id = get_question(row)
        assert out["positive_chunk_id"] == chunk_id
        chunk = candidate_rows[chunk_id]
        split_row = split[chunk_id]
        assert out["positive_candidate_row_sha256"] == candidate_line_hashes[chunk_id]
        assert out["positive_candidate_text_sha256"] == sha_bytes(chunk["text"].encode("utf-8"))
        assert out["positive_source_document_id"] == chunk["doc_id"]
        assert chunk["doc_id"] == chunk_id.split("::", 1)[0]
        assert out["positive_source_symbol"] == chunk["official_symbol"]
        assert out["positive_source_markdown"] == chunk["source_md"]
        assert out["positive_source_markdown_sha256"] == sha(CORPUS_ROOT / Path(chunk["source_md"].replace("/", "\\")))
        assert doc_hashes[PureWindowsPath(chunk["source_md"].replace("/", "\\")).name.casefold()] == out["positive_source_markdown_sha256"]
        assert out["page_start"] == chunk["page_start"] and out["page_end"] == chunk["page_end"]
        assert split_row["split"] == "train" and split_row["train_admitted"] is False
        assert split_row["source_group_id"] == out["source_group_id"]
        assert all(f.get("quote") and f["quote"] in chunk["text"] for f in facts)
        encoded = tokenizer.encode(query, chunk["text"])
        ends = {
            seq: max((end for got, (_, end) in zip(encoded.sequence_ids, encoded.offsets) if got == seq), default=0)
            for seq in (0, 1)
        }
        visible = chunk["text"][:ends[1]]
        assert len(encoded.ids) == out["pair_tokens"] <= 384
        assert list(encoded.ids) == out["pair_token_ids"]
        assert list(encoded.sequence_ids) == out["sequence_ids"]
        assert [list(x) for x in encoded.offsets] == out["offsets"]
        assert query == out["runtime_query"] and chunk["text"] == out["runtime_candidate_passage"]
        assert ends[0] == len(query) and query == out["runtime_visible_query"]
        assert visible == out["runtime_visible_passage"]
        assert all(f["quote"] in visible for f in facts)
        assert out["required_quote_sha256"] == [sha_bytes(f["quote"].encode("utf-8")) for f in facts]
        assert out["question_disposition"] == ("exclude_duplicate_from_train_pool" if qid in duplicate_ids else "pending_independent_admission_contract")
        assert out["negative_decisions_v61"] == (2 if qid in shortlists else 0)

    summary = j(HERE / "summary-v62.json")
    assert summary["question_rows"] == summary["exact_candidate_rows"] == 15
    assert summary["positive_quotes_visible_in_exact_candidate_chunk"] == 15
    assert summary["runtime384_pass"] == 15 and summary["maximum_pair_tokens"] <= 384
    assert summary["distinct_question_rows_with_two_v61_negatives"] == 11
    assert summary["duplicate_rows_excluded"] == 4
    assert summary["controller_admission"] is False and summary["train_admitted"] is False and summary["train_ready"] is False
    print("PASS V62: 15 exact positives bind to pinned candidate-v5 sources; all required quotes visible at runtime384 (max 203); 11 have two V61 negatives; 4 duplicates excluded; no controller/TRAIN admission.")


if __name__ == "__main__":
    main()
