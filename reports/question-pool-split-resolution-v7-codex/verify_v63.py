from __future__ import annotations

import hashlib
import json
from pathlib import Path, PureWindowsPath

from tokenizers import Tokenizer

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
CORPUS = Path(r"C:\PROJECT\GP-corpus-clean-v2")
V5 = ROOT / "reports/reranker-source-correction-20261027/candidate-v5"


def sha_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha(path: Path) -> str:
    return sha_bytes(path.read_bytes())


def digest(value) -> str:
    return sha_bytes(json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8"))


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


def parts(row: dict):
    if "query" in row:
        return row["query"], row["required_facts"], row["passage"], row["positive_chunk_id"]
    return row["case"]["question"], row["case"]["required_facts"], row["source"]["text"], row["source"]["chunk_id"]


def main():
    manifest = check_manifest(HERE / "manifest-v63.json")
    for name, expected in manifest["outputs"].items():
        assert sha(HERE / name) == expected, f"output pin mismatch:{name}"
    check_manifest(HERE / "manifest-v7.json", HERE)
    check_manifest(HERE / "manifest-v61.json", HERE)
    v60 = j(HERE / "manifest-v60.json")
    for raw, expected in v60["inputs"].items():
        p = Path(raw)
        if not p.is_absolute():
            p = ROOT / p
        assert p.is_file() and sha(p) == expected, f"V60 input mismatch:{p}"
    for name, expected in v60["outputs"].items():
        assert sha(HERE / name) == expected, f"V60 output mismatch:{name}"
    v5 = check_manifest(V5 / "manifest.json", V5)

    raw_items = {}
    for item in jl(ROOT / "reports/question-pool-reconciliation-v2/raw-rows.jsonl"):
        row = item.get("row", {})
        if row.get("id"):
            raw_items[row["id"]] = item
    registry = {r["id"]: r for r in jl(ROOT / "reports/question-pool-reconciliation-v2/registry.jsonl")}
    rebind = {r["id"]: r for r in jl(ROOT / "reports/question-pool-source-rebind-v4/source-rebind.jsonl")}
    q40 = {r["id"]: r for r in jl(ROOT / "reports/question-pool-supported-split-proof-v1/quarantined40.jsonl")}
    dispositions = {r["question_id"]: r for r in jl(HERE / "question-dispositions-v7.jsonl")}
    split = {r["chunk_id"]: r for r in jl(HERE / "source-split-decisions-v7.jsonl")}
    shortlist = {r["question_id"]: r for r in jl(HERE / "negative-shortlist-v60.jsonl")}
    duplicate_ids = {r["question_id"] for r in jl(HERE / "duplicate-dispositions-v60.jsonl")}
    v61 = jl(HERE / "codex-negative-decisions-v61.jsonl")
    positives = {r["question_id"]: r for r in jl(HERE / "positive-reviews-v63.jsonl")}
    negatives = jl(HERE / "negative-rebindings-v63.jsonl")
    secondary = {r["question_id"]: r for r in jl(HERE / "negative-second-pass-v63.jsonl")}
    candidates, line_hashes = {}, {}
    for line in (V5 / "source-corpus.candidate.jsonl").read_bytes().splitlines():
        if line.strip():
            row = json.loads(line)
            candidates[row["chunk_id"]] = row
            line_hashes[row["chunk_id"]] = sha_bytes(line)
    tokenizer_path = Path(r"C:\PROJECT\GP-corpus-clean-v2\models\legal-reranker-v2-int8\tokenizer.json")
    tokenizer = Tokenizer.from_file(str(tokenizer_path))
    tokenizer.no_padding()
    tokenizer.enable_truncation(max_length=384)
    doc_hashes = {
        PureWindowsPath(p).name.casefold(): h
        for p, h in v5["inputs"].items()
        if "documents\\normative\\" in str(PureWindowsPath(p)).lower()
    }

    selected = {qid for qid, d in dispositions.items() if d["new_split"] == "train"}
    assert len(selected) == 15 and set(positives) == selected
    for qid, out in positives.items():
        item = raw_items[qid]
        row = item["row"]
        query, facts, _, chunk_id = parts(row)
        reg, rb, old, disp = registry[qid], rebind[qid], q40[qid], dispositions[qid]
        assert item["raw_row_sha256"] == reg["selected_revision"]["raw_row_sha256"]
        assert disp["question_row_sha256"] == reg["row_sha256"] == rb["row_sha256"] == old["row_sha256"]
        assert rb["query"] == query and rb["required_facts"] == facts
        fact_hash = digest(facts)
        assert out["new_fact_revision_sha256"] == fact_hash
        assert out["old_q40_fact_revision_sha256"] == old["fact_revision_sha256"] != fact_hash
        assert out["old_raw_row_claimed_fact_revision_sha256"] == row.get("fact_revision_sha256")
        assert out["old_raw_row_claimed_fact_revision_sha256"] != fact_hash
        assert out["old_fact_revision_reused"] is False
        assert out["normalized_question_row_sha256"] == disp["question_row_sha256"]
        assert out["selected_raw_row_sha256"] == item["raw_row_sha256"]
        assert out["source_rebind_matches_exact_query_facts"] is True
        assert out["query"] == query and out["required_facts"] == facts
        assert out["positive_chunk_id"] == chunk_id
        candidate = candidates[chunk_id]
        assert out["positive_candidate_row_sha256"] == line_hashes[chunk_id]
        assert out["positive_candidate_text_sha256"] == sha_bytes(candidate["text"].encode("utf-8"))
        assert out["positive_source_document_id"] == candidate["doc_id"]
        assert out["positive_source_symbol"] == candidate["official_symbol"]
        assert out["positive_source_markdown"] == candidate["source_md"]
        source_path = CORPUS / Path(candidate["source_md"].replace("/", "\\"))
        assert out["positive_source_markdown_sha256"] == sha(source_path)
        assert doc_hashes[source_path.name.casefold()] == sha(source_path)
        assert out["page_start"] == candidate["page_start"] and out["page_end"] == candidate["page_end"]
        assert all(f["quote"] in candidate["text"] for f in facts)
        assert split[chunk_id]["split"] == "train" and split[chunk_id]["train_admitted"] is False
        assert split[chunk_id]["source_group_id"] == disp["source_group_id"]
        enc = tokenizer.encode(query, candidate["text"])
        ends = {s: max((end for got, (_, end) in zip(enc.sequence_ids, enc.offsets) if got == s), default=0) for s in (0, 1)}
        vis = candidate["text"][:ends[1]]
        assert ends[0] == len(query) and len(enc.ids) == out["runtime_pair_tokens"] <= 384
        assert all(f["quote"] in vis for f in facts)
        assert out["positive_semantic_verdict"] == "supported" and out["reviewer"] == "Codex /root"
        assert out["question_disposition"] == ("duplicate_variant_excluded" if qid in duplicate_ids else "pending_controller_source_admission")

    neg_by_key = {(d["question_id"], d["candidate_id"]): d for d in negatives}
    assert len(neg_by_key) == len(negatives) == len(v61) == 22
    assert set(secondary) == set(shortlist) and len(secondary) == 11
    for old in v61:
        key = old["question_id"], old["candidate_id"]
        new = neg_by_key[key]
        pos = positives[old["question_id"]]
        assert old["query"] == pos["query"] and old["required_facts"] == pos["required_facts"]
        assert old["fact_content_sha256"] == pos["new_fact_revision_sha256"] == new["current_fact_revision_sha256"]
        assert new["bound_by_exact_query_and_fact_bytes"] is True
        assert new["original_decision_bytes_preserved"] is True
        assert new["train_admitted"] is False
        assert secondary[old["question_id"]]["same_model_family"] is True
        assert secondary[old["question_id"]]["independent_model_family_review"] is False
        assert old["candidate_id"] in secondary[old["question_id"]]["candidate_decision_ids"]

    summary = j(HERE / "summary-v63.json")
    assert summary["exact_selected_raw_row_bindings"] == 15
    assert summary["source_rebind_query_fact_matches"] == 15
    assert summary["new_canonical_fact_revisions"] == summary["positive_facts_rejudged"] == 15
    assert summary["positive_quote_runtime384_pass"] == 15 and summary["max_positive_pair_tokens"] <= 384
    assert summary["negative_decisions_rebound"] == 22
    assert summary["negative_decisions_with_second_codex_pass"] == 22
    assert summary["duplicate_rows_excluded"] == 4 and summary["external_dependency_quarantine_rows"] == 25
    assert summary["controller_admission"] is False and summary["train_admitted"] is False and summary["train_ready"] is False
    print("PASS V63: 15 selected raw rows and source-rebind facts exact; 15 new fact revisions/positive reviews; all positive quotes visible at runtime384; 22 negative decisions bound to matching new fact hashes and second Codex pass; 4 duplicates excluded; no TRAIN admission.")


if __name__ == "__main__":
    main()
