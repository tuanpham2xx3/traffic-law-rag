from __future__ import annotations

import hashlib
import json
from pathlib import Path, PureWindowsPath

from tokenizers import Tokenizer

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
CORPUS_ROOT = Path(r"C:\PROJECT\GP-corpus-clean-v2")
V5 = ROOT / "reports/reranker-source-correction-20261027/candidate-v5"
V59 = HERE
V60 = HERE
V61 = HERE
Q40 = ROOT / "reports/question-pool-supported-split-proof-v1/quarantined40.jsonl"
RAW = ROOT / "reports/question-pool-reconciliation-v2/raw-rows.jsonl"
TOKENIZER_PATH = CORPUS_ROOT / "models/legal-reranker-v2-int8/tokenizer.json"
OUT = HERE / "positive-source-proof-v62.jsonl"
SUMMARY = HERE / "summary-v62.json"
MANIFEST = HERE / "manifest-v62.json"


def sha_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha(path: Path) -> str:
    return sha_bytes(path.read_bytes())


def j(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def jl(path: Path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def verify_manifest(path: Path, output_dir: Path | None = None):
    manifest = j(path)
    for raw, expected in manifest.get("inputs", {}).items():
        p = Path(raw)
        if not p.is_absolute():
            p = ROOT / p
        if not p.is_file() or sha(p) != expected:
            raise ValueError(f"input_pin_mismatch:{p}")
    if output_dir:
        for name, expected in manifest.get("outputs", {}).items():
            p = output_dir / name
            if not p.is_file() or sha(p) != expected:
                raise ValueError(f"output_pin_mismatch:{p}")
    return manifest


def raw_question(row: dict):
    if "query" in row:
        return row["query"], row["required_facts"], row["passage"], row["positive_chunk_id"]
    case = row["case"]
    source = row["source"]
    return case["question"], case["required_facts"], source["text"], source["chunk_id"]


def main() -> None:
    v59 = verify_manifest(HERE / "manifest-v7.json", HERE)
    v60 = j(HERE / "manifest-v60.json")
    v61 = verify_manifest(HERE / "manifest-v61.json", HERE)
    for raw, expected in v60["inputs"].items():
        p = Path(raw)
        if not p.is_absolute():
            p = ROOT / p
        if not p.is_file() or sha(p) != expected:
            raise ValueError(f"v60_input_pin_mismatch:{p}")
    for name, expected in v60["outputs"].items():
        p = HERE / name
        if not p.is_file() or sha(p) != expected:
            raise ValueError(f"v60_output_pin_mismatch:{p}")

    v5 = verify_manifest(V5 / "manifest.json", V5)
    q40 = {r["id"]: r for r in jl(Q40)}
    raw_rows = {}
    for item in jl(RAW):
        row = item.get("row", {})
        if row.get("id"):
            raw_rows[row["id"]] = row
    qdisps = {r["question_id"]: r for r in jl(HERE / "question-dispositions-v7.jsonl")}
    split_rows = {r["chunk_id"]: r for r in jl(HERE / "source-split-decisions-v7.jsonl")}
    candidates = {}
    candidate_line_sha = {}
    candidate_path = V5 / "source-corpus.candidate.jsonl"
    for line in candidate_path.read_bytes().splitlines():
        if not line.strip():
            continue
        row = json.loads(line)
        candidates[row["chunk_id"]] = row
        candidate_line_sha[row["chunk_id"]] = sha_bytes(line)

    duplicates = {r["question_id"]: r for r in jl(HERE / "duplicate-dispositions-v60.jsonl")}
    shortlist = {r["question_id"]: r for r in jl(HERE / "negative-shortlist-v60.jsonl")}
    neg_counts = {}
    for d in jl(HERE / "codex-negative-decisions-v61.jsonl"):
        neg_counts[d["question_id"]] = neg_counts.get(d["question_id"], 0) + 1

    # Resolve each source markdown path against the separate corpus workspace,
    # then require its current bytes to match candidate-v5's frozen manifest.
    doc_input_hashes = {}
    for raw, digest in v5.get("inputs", {}).items():
        p = PureWindowsPath(raw)
        if "documents\\normative\\" in str(p).lower():
            doc_input_hashes[p.name.casefold()] = digest

    tokenizer = Tokenizer.from_file(str(TOKENIZER_PATH))
    tokenizer.no_padding()
    tokenizer.enable_truncation(max_length=384)
    tokenizer_hash = sha(TOKENIZER_PATH)

    selected = [d for d in qdisps.values() if d["new_split"] == "train"]
    if len(selected) != 15:
        raise ValueError(f"v59_split_reconciled_question_count:{len(selected)}")
    out = []
    token_counts = []
    for disp in sorted(selected, key=lambda x: x["question_id"]):
        qid = disp["question_id"]
        proof = q40[qid]
        row = raw_rows[qid]
        query, facts, historical_passage, positive_chunk_id = raw_question(row)
        if proof["row_sha256"] != disp["question_row_sha256"]:
            raise ValueError(f"question_row_hash_mismatch:{qid}")
        if proof["fact_revision_sha256"] != disp["fact_revision_sha256"]:
            raise ValueError(f"fact_revision_mismatch:{qid}")
        witnesses = [w for w in proof["split_witnesses"] if w["chunk_id"] == positive_chunk_id]
        if len(witnesses) != 1 or witnesses[0]["canonical_family"] != disp["canonical_family"]:
            raise ValueError(f"positive_witness_mismatch:{qid}")
        source_split = split_rows.get(positive_chunk_id)
        candidate = candidates.get(positive_chunk_id)
        if not source_split or not candidate:
            raise ValueError(f"positive_candidate_missing:{qid}")
        if source_split["canonical_family"] != disp["canonical_family"]:
            raise ValueError(f"positive_family_mismatch:{qid}")
        if source_split["source_group_id"] != disp["source_group_id"] or source_split["split"] != "train":
            raise ValueError(f"positive_split_revision_mismatch:{qid}")
        if candidate["doc_id"] != positive_chunk_id.split("::", 1)[0]:
            raise ValueError(f"candidate_doc_id_mismatch:{qid}")
        if source_split["road_domain_allowed"] is not True:
            raise ValueError(f"non_road_positive:{qid}")

        source_rel = candidate["source_md"]
        source_path = CORPUS_ROOT / Path(source_rel.replace("/", "\\"))
        if not source_path.is_file():
            raise ValueError(f"source_markdown_missing:{source_path}")
        source_sha = sha(source_path)
        if doc_input_hashes.get(source_path.name.casefold()) != source_sha:
            raise ValueError(f"source_markdown_manifest_mismatch:{source_path}")

        passage = candidate["text"]
        quotes = [f.get("quote") for f in facts]
        if not facts or any(not isinstance(q, str) or not q or q not in passage for q in quotes):
            raise ValueError(f"required_quote_not_in_exact_candidate_chunk:{qid}")
        encoded = tokenizer.encode(query, passage)
        ends = {
            seq: max((end for got, (_, end) in zip(encoded.sequence_ids, encoded.offsets) if got == seq), default=0)
            for seq in (0, 1)
        }
        visible_query = query[:ends[0]]
        visible_passage = passage[:ends[1]]
        if ends[0] != len(query) or len(encoded.ids) > 384 or any(q not in visible_passage for q in quotes):
            raise ValueError(f"positive_runtime384_quote_gate_fail:{qid}")
        token_counts.append(len(encoded.ids))

        if qid in shortlist:
            if shortlist[qid]["positive_chunk_id"] != positive_chunk_id or shortlist[qid]["query"] != query or shortlist[qid]["required_facts"] != facts:
                raise ValueError(f"v60_question_binding_mismatch:{qid}")
            if neg_counts.get(qid) != 2:
                raise ValueError(f"v61_negative_count_mismatch:{qid}")
        elif qid in duplicates:
            if neg_counts.get(qid, 0) != 0:
                raise ValueError(f"duplicate_has_negative_decisions:{qid}")
        else:
            raise ValueError(f"question_missing_shortlist_or_duplicate_disposition:{qid}")

        out.append({
            "question_id": qid,
            "question_row_sha256": disp["question_row_sha256"],
            "fact_revision_sha256": disp["fact_revision_sha256"],
            "canonical_family": disp["canonical_family"],
            "source_group_id": disp["source_group_id"],
            "split_revision": "question-pool-split-v7-codex",
            "positive_chunk_id": positive_chunk_id,
            "positive_candidate_row_sha256": candidate_line_sha[positive_chunk_id],
            "positive_candidate_text_sha256": sha_bytes(passage.encode("utf-8")),
            "positive_source_document_id": candidate["doc_id"],
            "positive_source_symbol": candidate["official_symbol"],
            "positive_source_markdown": source_rel,
            "positive_source_markdown_sha256": source_sha,
            "source_candidate_revision": "candidate-v5",
            "source_candidate_manifest_sha256": sha(V5 / "manifest.json"),
            "source_candidate_corpus_sha256": v5["outputs"]["source-corpus.candidate.jsonl"],
            "page_start": candidate["page_start"],
            "page_end": candidate["page_end"],
            "required_fact_count": len(facts),
            "required_quote_sha256": [sha_bytes(q.encode("utf-8")) for q in quotes],
            "required_quotes_visible_in_exact_candidate_chunk": True,
            "historical_positive_passage_sha256": sha_bytes(historical_passage.encode("utf-8")),
            "runtime_query": query,
            "runtime_candidate_passage": passage,
            "runtime_visible_query": visible_query,
            "runtime_visible_passage": visible_passage,
            "pair_tokens": len(encoded.ids),
            "query_complete": True,
            "tokenizer_sha256": tokenizer_hash,
            "pair_token_ids": list(encoded.ids),
            "sequence_ids": list(encoded.sequence_ids),
            "offsets": [list(x) for x in encoded.offsets],
            "question_disposition": "exclude_duplicate_from_train_pool" if qid in duplicates else "pending_independent_admission_contract",
            "negative_decisions_v61": neg_counts.get(qid, 0),
            "reviewer": "Codex /root",
            "review_scope": "exact source-candidate/hash and runtime-visibility checks; not independent semantic label adjudication",
            "train_admitted": False,
        })

    summary = {
        "schema": "question-pool-positive-source-proof-v62-codex",
        "as_of": "2026-11-01",
        "reviewer": "Codex /root",
        "provider_calls": 0,
        "question_rows": len(out),
        "exact_candidate_rows": len(out),
        "source_markdown_hashes_verified": len({r["positive_source_markdown"] for r in out}),
        "positive_quotes_visible_in_exact_candidate_chunk": sum(r["required_quotes_visible_in_exact_candidate_chunk"] for r in out),
        "runtime384_pass": sum(r["pair_tokens"] <= 384 and r["query_complete"] for r in out),
        "maximum_pair_tokens": max(token_counts),
        "distinct_question_rows_with_two_v61_negatives": sum(r["negative_decisions_v61"] == 2 for r in out),
        "duplicate_rows_excluded": sum(r["question_disposition"] == "exclude_duplicate_from_train_pool" for r in out),
        "controller_admission": False,
        "train_admitted": False,
        "train_ready": False,
        "limitations": [
            "The source-candidate revision is a candidate-only source edition; these checks do not alter its source/split admission gate.",
            "Codex checked hashes, exact candidate rows, required quote visibility and runtime384 only; this is not an independent semantic review receipt.",
            "Duplicate rows are retained in the audit output but excluded from the proposed question training pool.",
            "The 25 questions in two unresolved-reference components remain quarantined.",
        ],
    }

    (OUT).write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in out), encoding="utf-8")
    SUMMARY.write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    inputs = {
        str((HERE / "manifest-v7.json").relative_to(ROOT)): sha(HERE / "manifest-v7.json"),
        str((HERE / "manifest-v60.json").relative_to(ROOT)): sha(HERE / "manifest-v60.json"),
        str((HERE / "manifest-v61.json").relative_to(ROOT)): sha(HERE / "manifest-v61.json"),
        str(Q40.relative_to(ROOT)): sha(Q40),
        str(RAW.relative_to(ROOT)): sha(RAW),
        str((V5 / "manifest.json").relative_to(ROOT)): sha(V5 / "manifest.json"),
        str((V5 / "source-corpus.candidate.jsonl").relative_to(ROOT)): sha(candidate_path),
        str(TOKENIZER_PATH): tokenizer_hash,
    }
    outputs = {OUT.name: sha(OUT), SUMMARY.name: sha(SUMMARY)}
    MANIFEST.write_text(json.dumps({"schema": "question-pool-positive-source-proof-v62-codex-manifest", "inputs": inputs, "outputs": outputs, "provider_calls": 0, "controller_admission": False, "train_admitted": False}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False))


if __name__ == "__main__":
    main()
