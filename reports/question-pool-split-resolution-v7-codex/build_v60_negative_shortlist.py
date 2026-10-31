from __future__ import annotations

import hashlib
import importlib.util
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
V7 = HERE
V56 = ROOT / "reports/question-pool-negative-remine-v56-codex"
RAW = ROOT / "reports/question-pool-reconciliation-v2/raw-rows.jsonl"
QDISP = HERE / "question-dispositions-v7.jsonl"
KEEP_IDS = {
    "coverage_5bf3ebf277c48b86",
    "coverage_79fd41ef083731ed",
    "coverage_85d9145161926ff1",
    "coverage_9354827f4f107409",
    "s500_0039",
    "s500_0180",
    "s500_0223",
    "s500_0239",
    "s500_0283",
    "s500_0348",
    "s500_0488",
}
DUPLICATES = {
    "s500_0308": "s500_0180",
    "s500_0431": "s500_0180",
    "s500_0452": "s500_0223",
    "s500_0461": "s500_0239",
}


def sha_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha(path: Path) -> str:
    return sha_bytes(path.read_bytes())


def read_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def read_jsonl(path: Path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def main():
    spec = importlib.util.spec_from_file_location("prepare_v56", V56 / "prepare_v56.py")
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)

    v56 = read_json(V56 / "manifest.json")
    v56_inputs = v56["inputs"]
    for name, record in v56_inputs.items():
        path = ROOT / record["path"]
        if not path.is_file() or sha(path) != record["sha256"]:
            raise ValueError(f"v56_input_pin_mismatch:{path}")
    if sha(V56 / "candidate-shortlist.jsonl") != v56["outputs"]["candidate-shortlist.jsonl"]:
        raise ValueError("v56_candidate_shortlist_hash_mismatch")

    old_shortlist = read_jsonl(V56 / "candidate-shortlist.jsonl")
    candidate_map = {}
    for row in old_shortlist:
        for c in row["candidates"]:
            if c.get("train_admitted") is not True or c.get("split") != "train":
                raise ValueError("non_admitted_source_in_v56_shortlist")
            candidate_map[c["chunk_id"]] = c
    candidates = list(candidate_map.values())
    if len(candidates) != 275:
        raise ValueError(f"v56_admitted_union_drift:{len(candidates)}")

    raw_by_id = {}
    for item in read_jsonl(RAW):
        row = item.get("row", {})
        if row.get("id"):
            raw_by_id[row["id"]] = row
    split_rows = {r["question_id"]: r for r in read_jsonl(QDISP)}
    if not KEEP_IDS.issubset(split_rows):
        raise ValueError("missing_resolved_question")

    out = []
    for question_id in sorted(KEEP_IDS):
        source_row = raw_by_id[question_id]
        if "query" in source_row:
            query = source_row["query"]
            facts = source_row["required_facts"]
            passage = source_row["passage"]
            positive_chunk_id = source_row["positive_chunk_id"]
        else:
            case = source_row["case"]
            query = case["question"]
            facts = case["required_facts"]
            passage = source_row["source"]["text"]
            positive_chunk_id = source_row["source"]["chunk_id"]
        source_group = split_rows[question_id]["source_group_id"]
        family = split_rows[question_id]["canonical_family"]
        if not passage.strip() or not facts:
            raise ValueError(f"missing_positive_evidence:{question_id}")
        for fact in facts:
            quote = fact.get("quote")
            if not quote or quote not in passage:
                raise ValueError(f"positive_quote_not_visible:{question_id}")

        # Candidate source pool is the V56 verified union of exact train-admitted
        # chunks. This is a bounded diagnostic shortlist, not production search.
        pool = [c for c in candidates if c["canonical_family"] != family
                and c["canonical_family"].split("::", 1)[0] != family.split("::", 1)[0]]
        ranked = module.bm25_scores(query + " " + " ".join(f["fact"] for f in facts), pool)
        selected = []
        for score, candidate in ranked[:12]:
            selected.append({"score": round(score, 8), **candidate})
        if len(selected) != 12:
            raise ValueError(f"shortlist_underflow:{question_id}")
        out.append({
            "question_id": question_id,
            "question_split_disposition_sha256": sha_bytes(json.dumps(split_rows[question_id], sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode("utf-8")),
            "positive_chunk_id": positive_chunk_id,
            "positive_body_sha256": sha_bytes(passage.encode("utf-8")),
            "canonical_family": family,
            "source_group_id": source_group,
            "query": query,
            "required_facts": facts,
            "positive_passage": passage,
            "shortlist_method": "diagnostic_unigram_BM25_over_275_verified_admitted_chunk_union; ranking_only_no_semantic_verdict",
            "reviewer": "Codex pending",
            "train_admitted": False,
            "candidates": selected,
        })

    dup_receipts = []
    for duplicate_id, retained_id in sorted(DUPLICATES.items()):
        dup = raw_by_id[duplicate_id]
        ret = raw_by_id[retained_id]
        def fields(row):
            if "query" in row:
                return row["query"], row["required_facts"], row["positive_chunk_id"]
            case = row["case"]
            return case["question"], case["required_facts"], row["source"]["chunk_id"]
        dq, df, dc = fields(dup)
        rq, rf, rc = fields(ret)
        dquotes = [str(x.get("quote") or "") for x in df]
        rquotes = [str(x.get("quote") or "") for x in rf]
        same_quote_scope = len(dquotes) == len(rquotes) and all(
            a and b and (a in b or b in a) for a, b in zip(dquotes, rquotes)
        )
        if dc != rc or not same_quote_scope:
            raise ValueError(f"duplicate_group_evidence_mismatch:{duplicate_id}")
        dup_receipts.append({
            "question_id": duplicate_id,
            "retained_question_id": retained_id,
            "positive_chunk_id": dc,
            "same_source_and_quote_scope": True,
            "duplicate_query": dq,
            "retained_query": rq,
            "disposition": "exclude_semantic_duplicate_from_train_pool",
            "reason": "Exact same positive chunk and required fact; quote is identical or a nested span within the same source clause. This is a redundant paraphrase, not new source-unit coverage.",
            "reviewer": "Codex /root",
            "train_admitted": False,
        })

    (HERE / "negative-shortlist-v60.jsonl").write_text("".join(json.dumps(x, ensure_ascii=False) + "\n" for x in out), encoding="utf-8")
    (HERE / "duplicate-dispositions-v60.jsonl").write_text("".join(json.dumps(x, ensure_ascii=False) + "\n" for x in dup_receipts), encoding="utf-8")
    summary = {
        "schema": "question-pool-negative-shortlist-v60-codex",
        "as_of": "2026-11-01",
        "reviewer": "Codex /root (local diagnostic shortlist and exact-duplicate review)",
        "provider_calls": 0,
        "candidate_source_pool_unique_chunks": len(candidates),
        "candidate_source_pool_provenance": "V56 verified exact source-admitted TRAIN shortlist union; 275 unique chunks; not the full 543 pool",
        "question_rows_shortlisted": len(out),
        "candidate_rows": sum(len(r["candidates"]) for r in out),
        "exact_semantic_duplicate_dispositions": len(dup_receipts),
        "question_rows_train_admitted": 0,
        "limitations": [
            "BM25 ranks candidates only; it does not decide negative labels.",
            "The 275-candidate union is a subset of the 543 admitted source chunks, so shortlist recall is not certified.",
            "Every selected negative must be Codex-reviewed against all required facts, then pair384 and token visibility rechecked.",
            "The 15 question rows remain outside the controller and TRAIN; 25 split-quarantined rows are not in this shortlist.",
        ],
    }
    (HERE / "summary-v60.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    manifest = {
        "schema": summary["schema"] + "-manifest",
        "inputs": {
            str((V56 / "manifest.json").relative_to(ROOT)): sha(V56 / "manifest.json"),
            str((V56 / "candidate-shortlist.jsonl").relative_to(ROOT)): sha(V56 / "candidate-shortlist.jsonl"),
            str((RAW).relative_to(ROOT)): sha(RAW),
            str((HERE / "manifest-v7.json").relative_to(ROOT)): sha(HERE / "manifest-v7.json"),
            str((HERE / "question-dispositions-v7.jsonl").relative_to(ROOT)): sha(QDISP),
            str(Path(__file__).resolve().relative_to(ROOT)): sha(Path(__file__).resolve()),
        },
        "outputs": {
            "negative-shortlist-v60.jsonl": sha(HERE / "negative-shortlist-v60.jsonl"),
            "duplicate-dispositions-v60.jsonl": sha(HERE / "duplicate-dispositions-v60.jsonl"),
            "summary-v60.json": sha(HERE / "summary-v60.json"),
        },
        "provider_calls": 0,
        "train_admitted": False,
    }
    (HERE / "manifest-v60.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: summary[k] for k in ("candidate_source_pool_unique_chunks", "question_rows_shortlisted", "candidate_rows", "exact_semantic_duplicate_dispositions", "question_rows_train_admitted")}, ensure_ascii=False))


if __name__ == "__main__":
    main()
